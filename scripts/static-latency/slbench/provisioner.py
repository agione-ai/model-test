"""在 AGIOne 平台按依赖顺序幂等创建静态耗时测试所需的元模型、模型源、单模型与聚合模型。"""
import re
import time

from .catalog import (
    MOCKERS_BY_CODE,
    aggregate_models_for_profile,
    direct_models_for_profile,
)
from .config import BenchBlocked, resolve_mock_base_url, resolve_namespace, resolve_unit_price
from .gateway import normalized_url


def naming(en, zh=None):
    return {'en-US': {'name': en}, 'zh-CN': {'name': zh or en}}


def numeric_id(value):
    ident = str(value or '')
    if not re.fullmatch(r'[0-9]{1,30}', ident):
        raise BenchBlocked(f'Expected unambiguous numeric resource ID, got: {value!r}')
    return ident


def only_match(items, predicate):
    matches = [item for item in items if isinstance(item, dict) and predicate(item)]
    if len(matches) > 1:
        raise BenchBlocked('Multiple AGIOne records matched the same business identifier.')
    return matches[0] if matches else None


def short_name(prefix, slug):
    """AGIOne 聚合模型名称存在 20 字符上限，超长时安全截断。"""
    candidate = f'{prefix} {slug}'
    return candidate if len(candidate) <= 20 else slug[:20]


class StaticModelProvisioner:
    """按依赖顺序幂等创建/复用静态耗时测试专用 AGIOne 资源（使用独立命名空间，与 91xxx 隔离）。"""

    def __init__(self, client, env, record, *, namespace=None, mock_base_url=None, read_only=False):
        self.client = client
        self.env = env
        self.record = record
        self.read_only = read_only
        self.ns = resolve_namespace(env, namespace)
        self.mock_base = resolve_mock_base_url(env, mock_base_url)
        self.unit_price = resolve_unit_price(env)
        self.upstream_key = env.get('MODEL_TESTER_UPSTREAM_API_KEY') or 'static-bench-synthetic-key'
        self.tenant_id = numeric_id(self.client.identities()['provider']['tenantId'])
        self.author_id = None

    def run(self, *, profile='core'):
        """创建或核验指定档位的全部单模型和聚合模型，返回 {direct: {...}, aggregate: {...}}。"""
        direct_blueprints = direct_models_for_profile(profile)
        agg_blueprints = aggregate_models_for_profile(profile)

        self.author_id = self._ensure_author()
        source_id = self._ensure_model_source()

        # 按协议维度创建元模型（每个协议一个元模型，避免协议列表交叉冲突）。
        needed_protocols = {}
        needed_mocker_codes = []
        for bp in direct_blueprints:
            spec = MOCKERS_BY_CODE[bp.mocker_code]
            needed_protocols.setdefault(spec.agione_protocol_id, spec)
            if spec.code not in needed_mocker_codes:
                needed_mocker_codes.append(spec.code)

        meta_ids = {}
        meta_names = {}
        for proto_id, sample_spec in needed_protocols.items():
            mid, mname = self._ensure_meta_model(sample_spec)
            meta_ids[proto_id] = mid
            meta_names[proto_id] = mname

        endpoint_ids = {}
        for code in needed_mocker_codes:
            endpoint_ids[code] = self._ensure_endpoint(source_id, MOCKERS_BY_CODE[code])

        binding_ids = self._ensure_credentials(source_id, endpoint_ids)

        direct_models = {}
        for bp in direct_blueprints:
            spec = MOCKERS_BY_CODE[bp.mocker_code]
            platform_id = f'{self.ns}-{bp.slug}'
            try:
                root_id = self._ensure_direct_model(
                    bp=bp,
                    spec=spec,
                    platform_id=platform_id,
                    meta_id=meta_ids[spec.agione_protocol_id],
                    meta_name=meta_names[spec.agione_protocol_id],
                    source_id=source_id,
                    endpoint_id=endpoint_ids[spec.code],
                    binding_id=binding_ids[spec.code],
                )
            except BenchBlocked as exc:
                if bp.optional:
                    self.record('AGIOne 初始化', platform_id, 'SKIPPED', f'Optional model skipped: {exc}')
                    continue
                raise
            direct_models[bp.slug] = {
                'rootId': root_id,
                'platformModelId': platform_id,
                'mockerCode': spec.code,
                'protocol': spec.protocol,
                'endpointPath': spec.agione_endpoint_path,
                'isFree': bp.is_free,
            }

        aggregate_models = {}
        chat_meta_id = meta_ids.get('openai/chat_completions')
        chat_meta_name = meta_names.get('openai/chat_completions')
        for agg in agg_blueprints:
            if not chat_meta_id:
                continue
            member_root_ids = [direct_models[slug]['rootId'] for slug in agg.member_slugs]
            platform_id = f'{self.ns}-{agg.slug}'
            root_id = self._ensure_aggregate_model(
                agg=agg,
                platform_id=platform_id,
                meta_id=chat_meta_id,
                meta_name=chat_meta_name,
                member_root_ids=member_root_ids,
            )
            aggregate_models[agg.slug] = {
                'rootId': root_id,
                'platformModelId': platform_id,
                'routeStrategy': agg.route_strategy,
                'members': [direct_models[s]['platformModelId'] for s in agg.member_slugs],
                'endpointPath': '/v1/chat/completions',
            }

        return {'namespace': self.ns, 'direct': direct_models, 'aggregate': aggregate_models}

    def _write(self, role, path, body, query=None):
        if self.read_only:
            raise BenchBlocked(f'{path}: resource missing and --verify-existing forbids writes.')
        return self.client.call(role, path, 'POST', body=body, query=query)

    def _ensure_author(self):
        raw_id = (self.env.get('AGIONE_MODEL_AUTHOR_ID') or '').strip()
        uid = (self.env.get('AGIONE_MODEL_AUTHOR_UID') or '').strip()
        if not uid and raw_id and re.fullmatch(r'[0-9]{1,30}', raw_id):
            self.record('AGIOne 初始化', '模型作者', 'PASS', f'REUSED numeric id={raw_id}')
            return raw_id
        target_uid = uid or raw_id or self.ns

        def lookup():
            items = self.client.call('operator', '/author/list')
            return only_match(items if isinstance(items, list) else [], lambda x: x.get('authorUid') == target_uid)

        found = lookup()
        reused = found is not None
        if not found:
            self._write('operator', '/author/save', {'authorUid': target_uid, 'displayName': naming(target_uid), 'status': 1})
            found = lookup()
        if not found:
            raise BenchBlocked(f'Author {target_uid} missing after creation.')
        ident = numeric_id(found.get('id'))
        self.record('AGIOne 初始化', f'作者 {target_uid}', 'PASS', f'{"SKIPPED_EXISTING" if reused else "CREATED"} id={ident}')
        return ident

    def _ensure_meta_model(self, spec):
        proto_slug = spec.agione_protocol_id.replace('/', '-').replace('_', '-')
        uid = f'{self.ns}-meta-{proto_slug}'
        display_name = f'Static Bench {proto_slug}'

        def lookup():
            return only_match(
                self.client.pages('operator', '/meta-model/list', metaModelUids=uid, keyword=uid),
                lambda x: x.get('metaModelUid') == uid,
            )

        found = lookup()
        reused = found is not None
        if not found:
            body = {
                'metaModelUid': uid,
                'authorId': self.author_id,
                'series': 'Static Latency Bench',
                'displayName': display_name,
                'type': 1,
                'subType': 1,
                'supportFunction': self._supports_function(spec),
                'supportReasoning': 0,
                'supportWebSearch': 0,
                'contextWindow': 131072,
                'maxInputTokens': 65536,
                'maxOutputTokens': 8192,
                'inputModalities': ['text'],
                'outputModalities': ['text'],
                'protocols': [{'protocolId': spec.agione_protocol_id, 'endpoint': spec.agione_endpoint_path}],
                'description': naming(display_name),
                'opennessType': 0,
                'licenseType': 'Proprietary',
                'status': 1,
            }
            self._write('operator', '/meta-model/save', body)
            found = lookup()
        if not found:
            raise BenchBlocked(f'MetaModel {uid} missing after creation.')
        ident = numeric_id(found.get('id'))
        self.record('AGIOne 初始化', f'元模型 {uid}', 'PASS', f'{"SKIPPED_EXISTING" if reused else "CREATED"} id={ident}')
        return ident, display_name

    def _ensure_model_source(self):
        code = f'{self.ns}-mocker'
        disp = naming('Static Bench Mocker', '静态耗时测试 Mock')

        def lookup():
            return only_match(self.client.pages('operator', '/model-source/list', code=code), lambda x: x.get('code') == code)

        found = lookup()
        reused = found is not None
        if not found:
            self._write('operator', '/model-source/save', {'code': code, 'displayName': disp})
            found = lookup()
        if not found:
            raise BenchBlocked(f'ModelSource {code} missing after creation.')
        ident = numeric_id(found.get('id'))
        self.record('AGIOne 初始化', f'模型源 {code}', 'PASS', f'{"SKIPPED_EXISTING" if reused else "CREATED"} id={ident}')
        return ident

    def _ensure_endpoint(self, source_id, spec):
        name = f'Static Bench {spec.code}'
        base_url = f'{self.mock_base}/mocker/{spec.code}'

        def lookup():
            eps = self.client.call('operator', '/model-source/endpoint/list', query={'modelSourceId': source_id})
            return only_match(
                eps if isinstance(eps, list) else [],
                lambda x: (
                    (x.get('displayName') or {}).get('en-US', {}).get('name') == name
                    or normalized_url(x.get('baseUrl')) == normalized_url(base_url)
                ),
            )

        found = lookup()
        reused = found is not None
        if not found:
            self._write('operator', '/model-source/endpoint/save', {
                'modelSourceId': source_id,
                'displayName': naming(name),
                'official': False,
                'regionTag': 'static-bench',
                'baseUrl': base_url,
                'has_placeholder': False,
                'protocols': [{
                    'protocolId': spec.agione_protocol_id,
                    'modality': spec.modality,
                    'endpoint': spec.agione_endpoint_path,
                    'isConfigured': True,
                    'isAsync': spec.is_async,
                }],
            })
            found = lookup()
        if not found:
            raise BenchBlocked(f'Endpoint {name} missing after creation.')
        ident = numeric_id(found.get('id'))
        self.record('AGIOne 初始化', f'Endpoint {spec.code}', 'PASS', f'{"SKIPPED_EXISTING" if reused else "CREATED"} id={ident}')
        return ident

    def _ensure_credentials(self, source_id, endpoint_ids):
        key_name = f'{self.ns} Static Bench Credential'

        def lookup():
            return only_match(
                self.client.pages('provider', '/model-source/credentials', modelSourceId=source_id, keyword=key_name),
                lambda x: str(x.get('modelSourceId')) == source_id and x.get('displayName') == key_name,
            )

        item = lookup()
        reused = item is not None
        if not item:
            created = self._write('provider', '/model-source/credentials', {
                'displayName': key_name,
                'description': 'Static latency benchmark upstream credential',
                'modelSourceId': source_id,
                'type': 0,
                'apiKey': self.upstream_key,
                'bindings': [{'endpointId': eid} for eid in endpoint_ids.values()],
            })
            item = {'id': created['id']}
        ident = numeric_id(item['id'])
        detail = self.client.call('provider', f'/model-source/credentials/{ident}')
        bindings = {}
        for code, eid in endpoint_ids.items():
            matched = only_match(detail.get('bindings') or [], lambda b: str(b.get('endpointId')) == eid)
            if not matched or matched.get('status') != 1:
                raise BenchBlocked(f'Credential {ident} missing active binding for Endpoint {eid} ({code}).')
            bindings[code] = numeric_id(matched['id'])
        self.record('AGIOne 初始化', 'Credential/Bindings', 'PASS',
                    f'{"SKIPPED_EXISTING" if reused else "CREATED"} id={ident}, bindings={len(bindings)}')
        return bindings

    def _common_model_body(self, *, platform_id, name, meta_id, meta_name, spec, is_free):
        body = {
            'type': 1,
            'subType': 1,
            'supportFunction': self._supports_function(spec),
            'supportReasoning': 0,
            'supportWebSearch': 0,
            'contextWindow': 131072,
            'maxInputTokens': 65536,
            'maxOutputTokens': 8192,
            'inputModalities': ['text'],
            'outputModalities': ['text'],
            'isPublic': 0,
            'isFree': is_free,
            'isAsync': 1 if spec.is_async else 0,
            'publishType': 1,
            'agioneSourceType': 0,
            'platformModelId': platform_id,
            'name': name,
            'metaModelId': meta_id,
            'metaModelName': meta_name,
            'protocols': [{'protocolId': spec.agione_protocol_id, 'endpoint': spec.agione_endpoint_path}],
        }
        if is_free == 1:
            body['billingRuleType'] = 1
            body['billConfig'] = self.unit_price.bill_config_json()
        return body

    @staticmethod
    def _supports_function(spec):
        return int(spec.protocol == 'OPENAI_CHAT_COMPLETIONS')

    def _ensure_direct_model(self, *, bp, spec, platform_id, meta_id, meta_name, source_id, endpoint_id, binding_id):
        body = self._common_model_body(
            platform_id=platform_id,
            name=bp.display_name,
            meta_id=meta_id,
            meta_name=meta_name,
            spec=spec,
            is_free=bp.is_free,
        )
        body.update({
            'modelSourceId': source_id,
            'endpointId': endpoint_id,
            'credentialEndpointBindingId': binding_id,
            'providerModelId': spec.model,
            'apiBase': f'{self.mock_base}/mocker/{spec.code}',
        })
        return self._ensure_published_model(platform_id, body, '/v2/models/publish')

    def _ensure_aggregate_model(self, *, agg, platform_id, meta_id, meta_name, member_root_ids):
        chat_spec = MOCKERS_BY_CODE['92001']
        body = self._common_model_body(
            platform_id=platform_id,
            name=short_name('SB', agg.slug),
            meta_id=meta_id,
            meta_name=meta_name,
            spec=chat_spec,
            is_free=1,
        )
        body['hybridModelConfig'] = {
            'routeStrategy': agg.route_strategy,
            'subModelConfigs': [
                {
                    'modelId': mid,
                    'enable': True,
                    'successRate': 80,
                    'concurrencyLimit': 200,
                    'maxModelLen': 131072,
                    'inputPriceWeight': w,
                    'outputPriceWeight': w,
                    'priceWeight': 0,
                }
                for mid, w in zip(member_root_ids, agg.weights)
            ],
        }
        return self._ensure_published_model(platform_id, body, '/v2/models/saveOrExamineAggregate')

    def _ensure_published_model(self, platform_id, body, publish_path):
        found = only_match(self.client.pages('provider', '/v2/models/my'), lambda x: x.get('platformModelId') == platform_id)
        reused = found is not None
        if not found:
            found = self._write('provider', publish_path, body, {'submitForReview': 'true'})
        root_id = numeric_id(found.get('modelsId'))
        for _ in range(15):
            detail = self.client.call('provider', f'/v2/models/detail/{root_id}')
            if detail and (detail.get('revisionRole'), detail.get('modelStatus'), detail.get('auditStatus')) == ('CURRENT', 3, 1):
                self.record('AGIOne 初始化', platform_id, 'PASS',
                            f'{"SKIPPED_EXISTING" if reused else "CREATED"} rootId={root_id} v{detail.get("version")}')
                return root_id
            if detail and (detail.get('auditStatus') in (2, 3, 9) or detail.get('modelStatus') == 4):
                break
            time.sleep(1)
        raise BenchBlocked(f'{platform_id} (rootId={root_id}) is not published (modelStatus=3, auditStatus=1).')
