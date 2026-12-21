"""Idempotent, read-before-write fixture provisioning via authorized AGIOne interfaces."""
import time

from .client import Blocked
from .pricing import load_prices, read_price_contract
from .schema import (CAPABILITIES, CHAT, MEMBERS, MODEL_SETTINGS, PROTOCOL, STRATEGIES, author_spec, differences,
                     member_config, members_contract, model_id, namespace, naming, normalized_url, only, protocols)


class Conflict(Blocked):
    pass


class Provision:
    def __init__(self, api, env, record, *, read_only=False):
        self.api, self.env, self.record, self.read_only = api, env, record, read_only
        self.ns = namespace(env)
        self.prices = load_prices(env)
        self.meta_name = 'Model Tester Aggregate Chat'
        self.source_name = naming('Model Tester Mocker', 'Model Tester Mock')
        self.author, self.author_uid = author_spec(env, self.ns)
        self.mock = normalized_url(env.get('MODEL_TESTER_MOCK_BASE_URL'))
        if not self.mock or '/mocker/' in self.mock or self.mock.endswith('/mocker'):
            raise Blocked('Set MODEL_TESTER_MOCK_BASE_URL to the inference origin before /mocker.')
        self.upstream_key = env.get('MODEL_TESTER_UPSTREAM_API_KEY') or 'model-tester-synthetic-upstream'
        self.tenant = model_id(self.api.identities()['provider']['tenantId'])

    def run(self):
        author = self.author or self.attempt('模型作者', self.ensure_author)
        if author:
            self.author = author
            meta = self.attempt('元模型', self.ensure_meta)
        else:
            meta = None
            self.record('AGIOne 初始化', '元模型', 'BLOCKED', 'Model Author is not available.')
        source = self.attempt('模型源', self.ensure_source)
        endpoints = {}
        if source:
            for code, _ in MEMBERS:
                endpoint = self.attempt('Endpoint ' + code, lambda: self.ensure_endpoint(source, code))
                if endpoint:
                    endpoints[code] = endpoint
        else:
            self.record('AGIOne 初始化', 'Endpoint / Binding', 'BLOCKED', 'Model Source is not available.')
        bindings = self.attempt('Credential / Binding', lambda: self.ensure_bindings(source, endpoints)) if endpoints else {}
        children = {}
        for code, model in MEMBERS:
            if meta and bindings and code in bindings:
                child = self.attempt('直连模型 ' + code,
                                     lambda: self.ensure_direct(meta, source, endpoints[code], bindings[code], code, model))
                if child:
                    children[code] = child
            else:
                self.record('AGIOne 初始化', '直连模型 ' + code, 'BLOCKED', 'Missing verified Meta Model or Binding.')
        aggregates = {}
        for slug, strategy, name in STRATEGIES:
            if len(children) == len(MEMBERS):
                model = self.attempt(name, lambda: self.ensure_aggregate(meta, list(children.values()), slug, strategy))
                if model:
                    aggregates[slug] = model
            else:
                self.record('AGIOne 初始化', name, 'BLOCKED', 'Three published direct models are required.')
        return aggregates, children

    def attempt(self, label, ensure):
        try:
            return ensure()
        except Conflict as exc:
            self.record('AGIOne 初始化', label, 'BLOCKED', f'CONFLICT: {exc}; no update attempted.')
        except Blocked as exc:
            self.record('AGIOne 初始化', label, 'BLOCKED', str(exc))
        return None

    def compare(self, key, obj_id, want, found):
        if drift := differences(want, found):
            raise Conflict(f'{key} ({obj_id}) differs in {", ".join(drift)}')

    def notice(self, key, obj_id, reused, extra=''):
        action = 'SKIPPED_EXISTING' if reused else 'CREATED'
        self.record('AGIOne 初始化', key, 'PASS', f'{action} id={obj_id}. {extra}'.strip())

    def write(self, role, path, body, query=None):
        if self.read_only:
            raise Blocked(f'{path}: absent resource; --verify-existing does not write.')
        return self.api.call(role, path, 'POST', body=body, query=query)

    def ensure_author(self):
        """按 authorUid 查找已启用作者；不存在时在写模式下自动创建并回读数字主键。"""
        uid = self.author_uid
        def lookup():
            items = self.api.call('operator', '/author/list')
            if not isinstance(items, list):
                raise Blocked('Unexpected Author list response.')
            return only(items, lambda x: x.get('authorUid') == uid)
        found = lookup()
        reused = found is not None
        if not found:
            body = {'authorUid': uid, 'displayName': naming(uid), 'status': 1}
            self.write('operator', '/author/save', body)
            found = lookup()
        if not found:
            raise Blocked(f'{uid}: missing after create. Retry by first reading the resource, not repeating POST.')
        ident = model_id(found.get('id'))
        if found.get('status') != 1:
            raise Conflict(f'{uid} ({ident}) differs in status')
        self.notice(uid, ident, reused)
        return ident

    def ensure_meta(self):
        uid = self.ns + '-agg-chat-v1'
        body = {**CAPABILITIES, 'metaModelUid': uid, 'authorId': self.author, 'series': 'Model Tester',
                'displayName': self.meta_name, 'protocols': [{'protocolId': PROTOCOL,'endpoint': CHAT}],
                'description': naming(self.meta_name), 'opennessType': 0, 'licenseType': 'Proprietary', 'status': 1}
        lookup = lambda: only(self.api.pages('operator','/meta-model/list', metaModelUids=uid, keyword=uid),
                              lambda x: x.get('metaModelUid') == uid)
        found = lookup()
        reused = found is not None
        if not found:
            self.write('operator','/meta-model/save',body)
            found = lookup()
        if not found:
            raise Blocked(f'{uid}: missing after create. Retry by first reading the resource, not repeating POST.')
        ident = model_id(found['id'])
        detail = self.api.call('operator', f'/meta-model/detail/{ident}')
        shape = {**detail, 'authorId': str(detail.get('authorId')), 'protocols': protocols(detail.get('protocols'))}
        for flag in ('supportFunction','supportReasoning','supportWebSearch'):
            shape[flag] = detail.get(flag) or 0
        shape['protocolOverrides'] = has_protocol_overrides(detail.get('protocols'))
        expected = {**CAPABILITIES, 'authorId': self.author, 'displayName': self.meta_name, 'series': 'Model Tester',
                    'protocols': [(PROTOCOL, CHAT)], 'protocolOverrides': False, 'status': 1}
        self.compare(uid, ident, expected, shape)
        self.notice(uid, ident, reused)
        return ident

    def ensure_source(self):
        code = self.ns + '-mocker'
        lookup = lambda: only(self.api.pages('operator','/model-source/list',code=code), lambda x: x.get('code') == code)
        found = lookup()
        reused = found is not None
        if not found:
            self.write('operator','/model-source/save',{'code':code,'displayName':self.source_name})
            found = lookup()
        if not found:
            raise Blocked(f'{code}: missing after create.')
        ident = model_id(found['id'])
        self.compare(code, ident, {'code':code,'displayName':self.source_name}, found)
        self.notice(code, ident, reused)
        return ident

    def ensure_endpoint(self, source, code):
        name = 'Model Tester ' + code
        base = f'{self.mock}/mocker/{code}'
        def lookup():
            eps = self.api.call('operator','/model-source/endpoint/list',query={'modelSourceId':source})
            if not isinstance(eps,list):
                raise Blocked('Unexpected Endpoint list response.')
            return only(eps, lambda x: (x.get('displayName', {}).get('en-US', {}).get('name') == name
                                        or normalized_url(x.get('baseUrl')) == base))
        found = lookup()
        reused = found is not None
        if not found:
            self.write('operator','/model-source/endpoint/save',dict(modelSourceId=source, displayName=naming(name),
                       official=False, regionTag='local-test', baseUrl=base, has_placeholder=False,
                       protocols=[dict(protocolId=PROTOCOL,modality='text',endpoint=CHAT,isConfigured=True,isAsync=False)]))
            found = lookup()
        if not found:
            raise Blocked(f'{name}: missing after create.')
        ident = model_id(found['id'])
        spec = found.get('protocols') or []
        shape = {**found,'baseUrl':normalized_url(found.get('baseUrl')), 'protocols': protocols(spec),
                 'mode': [p.get('modality') for p in spec], 'configured': [p.get('isConfigured') for p in spec],
                 'async': [p.get('isAsync') for p in spec], 'official': bool(found.get('official')),
                 'protocolOverrides': any(p.get('headers') or p.get('billing') or p.get('callbackPath') for p in spec)}
        self.compare(name, ident, {'baseUrl':base,'displayName':naming(name),'regionTag':'local-test','official':False,
                                  'protocols':[(PROTOCOL,CHAT)],'mode':['text'],'configured':[True], 'async':[False],
                                  'has_placeholder':False,'protocolOverrides':False}, shape)
        self.notice(name, ident, reused)
        return ident

    def ensure_bindings(self, source, endpoints):
        key = 'Model Tester Fixed Mock Credential'
        lookup = lambda: only(self.api.pages('provider','/model-source/credentials',modelSourceId=source,keyword=key),
                              lambda x: str(x.get('modelSourceId')) == source and x.get('displayName') == key)
        item = lookup()
        reused = item is not None
        if not item:
            response = self.write('provider','/model-source/credentials',
                                  dict(displayName=key,description='Model Tester fixed endpoint credential',modelSourceId=source,
                                       type=0,apiKey=self.upstream_key,bindings=[{'endpointId':e} for e in endpoints.values()]))
            item = {'id': response['id']}
        ident = model_id(item['id'])
        detail = self.api.call('provider',f'/model-source/credentials/{ident}')
        self.compare(key, ident, {'modelSourceId':source,'type':0,'status':1}, detail)
        verified = {}
        for code, endpoint in endpoints.items():
            binding = only(detail.get('bindings',[]), lambda b: str(b.get('endpointId')) == endpoint)
            if (binding and binding.get('status') == 1 and not binding.get('workspace')
                    and normalized_url(binding.get('effectiveUrl')) == f'{self.mock}/mocker/{code}'):
                verified[code] = model_id(binding['id'])
            else:
                self.record('AGIOne 初始化', f'Binding {code}', 'BLOCKED', f'CONFLICT: missing or incompatible binding for Endpoint {endpoint}.')
        # 固定夹具使用 ANY 模式；不尝试读回 Credential 明文，也不把掩码当作密钥相等的证明。
        self.notice(key, ident, reused, f'Usable Endpoint Bindings: {len(verified)}/{len(endpoints)}. Mock uses ANY auth.')
        return verified

    def model_body(self, meta, code, name, price_code):
        return {**CAPABILITIES, **MODEL_SETTINGS, 'platformModelId': code, 'name':name,
                'metaModelId':meta, 'metaModelName':self.meta_name,
                'billConfig':self.prices[price_code].config(),
                'protocols':[{'protocolId':PROTOCOL,'endpoint':CHAT}]}

    def ensure_direct(self, meta, source, endpoint, binding, code, provider_model):
        body = self.model_body(meta, f'{self.ns}-{code}', 'Model Tester ' + code, code)
        body.update(modelSourceId=source, endpointId=endpoint, credentialEndpointBindingId=binding,
                    providerModelId=provider_model, apiBase=f'{self.mock}/mocker/{code}')
        return self.ensure_model(body, '/v2/models/publish', 'DIRECT')

    def ensure_aggregate(self, meta, children, slug, strategy, *, price_code=None):
        body = self.model_body(meta, f'{self.ns}-route-{slug}', aggregate_name(slug), price_code or slug)
        body['hybridModelConfig'] = dict(routeStrategy=strategy, subModelConfigs=member_config(children,strategy))
        return self.ensure_model(body, '/v2/models/saveOrExamineAggregate', 'AGGREGATE')

    def ensure_model(self, body, path, mode):
        code = body['platformModelId']
        # 以租户内稳定平台 ID 查重，不用名称或只看第一页替代。
        item = only(self.api.pages('provider','/v2/models/my'), lambda x: x.get('platformModelId') == code)
        reused = item is not None
        if not item:
            item = self.write('provider',path,body,{'submitForReview':'true'})
        ident = model_id(item.get('modelsId'))
        for attempt in range(15):
            detail = self.api.call('provider',f'/v2/models/detail/{ident}')
            if not detail:
                raise Blocked(f'{code} ({ident}): model cannot be read in the authorized Provider tenant.')
            self.check_model(body, mode, ident, detail)
            if (detail.get('revisionRole'),detail.get('modelStatus'),detail.get('auditStatus')) == ('CURRENT',3,1):
                prices = read_price_contract(body['billConfig'])
                self.notice(code, ident, reused, f'Published v{model_id(detail.get("version"))}; '
                            f'input={prices["inputUnitPrice"]:f}, output={prices["outputUnitPrice"]:f} per 1M tokens.')
                return ident
            if detail.get('auditStatus') in (2,3,9) or detail.get('modelStatus') == 4:
                break
            if attempt == 0:
                self.record('AGIOne 初始化',code,'NOT_RUN',f'{"SKIPPED_EXISTING" if reused else "SUBMITTED"} id={ident}; waiting for its existing review.')
            time.sleep(1)
        raise Blocked(f'{code} ({ident}): not published; resume after approved review. No resubmission attempted.')

    def check_model(self, body, mode, ident, detail):
        code = body['platformModelId']
        keys = ('platformModelId','name','metaModelId', 'isPublic','isFree','billingRuleType','isAsync','publishType',
                'agioneSourceType','contextWindow','maxInputTokens','maxOutputTokens','inputModalities','outputModalities',
                'subType','supportFunction','supportReasoning','supportWebSearch')
        expected = {k:body[k] for k in keys}
        expected.update(type=1 if mode == 'DIRECT' else 51, routingMode=mode, protocols=[(PROTOCOL, CHAT)], tenantId=self.tenant)
        observed = {**detail,'protocols':protocols(detail.get('protocols')), 'tenantId':str(detail.get('tenantId'))}
        # 自定义协议请求头/输入改写会改变测试流量，不能把同路径的自定义模型当成同一夹具。
        expected.update(protocolOverrides=False, **read_price_contract(body['billConfig']))
        observed.update(protocolOverrides=has_protocol_overrides(detail.get('protocols')),
                        **read_price_contract(detail.get('billConfig')))
        for k in ('supportFunction','supportReasoning','supportWebSearch'):
            observed[k] = detail.get(k) or 0
        if mode == 'DIRECT':
            expected.update({k:body[k] for k in ('modelSourceId','endpointId','credentialEndpointBindingId','providerModelId','apiBase')})
            observed['apiBase'] = normalized_url(detail.get('apiBase'))
        else:
            expect_config = body['hybridModelConfig']
            config = detail.get('hybridModelConfig') or {}
            expected.update(routeStrategy=expect_config['routeStrategy'],subModelConfigs=members_contract(expect_config['subModelConfigs']))
            observed.update(routeStrategy=config.get('routeStrategy'),subModelConfigs=members_contract(config.get('subModelConfigs')))
        self.compare(code, ident, expected, observed)


def aggregate_name(slug):
    """AGIOne 聚合模型自定义标签（name）上限 20 字符，超长时使用 slug 本身。"""
    name = 'MT Route ' + slug
    return name if len(name) <= 20 else slug[:20]


def has_protocol_overrides(specs):
    keys = ('headersConfig','inputConfig','callbackPath','promptText')
    return any(p.get(k) not in (None,'','{}','[]') for p in specs or [] for k in keys)
