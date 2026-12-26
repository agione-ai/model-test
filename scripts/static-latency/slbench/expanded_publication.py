"""新隔离发布变体：不更新任何已存在的模型，不代替审核人。"""
import json

from .config import BenchBlocked
from .catalog import DirectModelBlueprint
from .gateway import normalized_url
from .provisioner import numeric_id, only_match
from .tool_fixture_provision import SPECS

INPUT = [
    {'id': 'expand_gate', 'code': 'expand_gate', 'apiCode': 'expand_gate', 'props': {'valueType': 'boolean'}},
    {'id': 'expand_value', 'code': 'expand_value', 'apiCode': 'top_p',
     'props': {'valueType': 'number', 'enabledWhen': {'id': 'expand_gate', 'value': True}}},
]


def parsed(value):
    return json.loads(value) if isinstance(value, str) and value.strip() else value


def publication_drift(detail, spec, body, expected_input=INPUT, reasoning=None):
    keys = ('platformModelId', 'modelSourceId', 'endpointId', 'credentialEndpointBindingId', 'providerModelId', 'metaModelId', 'isPublic')
    drift = [k for k in keys if str(detail.get(k)) != str(body[k])]
    if detail.get('routingMode') != 'DIRECT' or normalized_url(detail.get('apiBase')) != normalized_url(body['apiBase']):
        drift.append('route')
    protocols = detail.get('protocols') or []
    if (len(protocols) != 1 or protocols[0].get('protocolId') != spec.agione_protocol_id
            or protocols[0].get('endpoint') != spec.agione_endpoint_path
            or (parsed(protocols[0].get('inputConfig')) or []) != expected_input):
        drift.append('protocols.inputConfig')
    if reasoning is not None and detail.get('supportReasoning') != reasoning:
        drift.append('supportReasoning')
    return drift


def publication(provisioner, targets, submit=False, *, reasoning=False):
    client = provisioner.client
    entries = list(client.pages('provider', '/v2/models/my'))
    for slug, spec in SPECS.items():
        status = {'case': 'reasoning_capability_enabled' if reasoning else 'configure_publish_readback',
                  'protocol': slug, 'suite': 'reasoning-publication' if reasoning else 'publication'}
        platform_id = f'gw-scene3-{"reason" if reasoning else "config"}-{slug}'
        status['model'] = platform_id
        try:
            source = client.call('provider', f"/v2/models/detail/{numeric_id(targets[slug]['rootId'])}")
            if parsed(source.get('protocols')[0].get('inputConfig')) not in ([], None, ''):
                raise BenchBlocked('Baseline inputConfig changed; no write attempted.')
            meta_id = numeric_id(source['metaModelId'])
            name = {'chat': 'S3 Config Chat', 'responses': 'S3 Config Responses', 'messages': 'S3 Config Messages'}[slug]
            if reasoning:
                name = name.replace('Config', 'Reason')
            body = provisioner._common_model_body(platform_id=platform_id, name=name, meta_id=meta_id,
                                                   meta_name=source.get('metaModelName') or spec.model, spec=spec, is_free=1)
            for k in ('modelSourceId', 'endpointId', 'credentialEndpointBindingId'):
                body[k] = numeric_id(source[k])
            # v2 发布 DTO 不接收旧版模型 config；不能把未被 API 接收的字段当作发布回读差异。
            body.update(providerModelId=spec.model, apiBase=f'{provisioner.mock_base}/mocker/{spec.code}')
            body['protocols'][0]['inputConfig'] = json.dumps([] if reasoning else INPUT, separators=(',', ':'))
            if reasoning:
                body['supportReasoning'] = 1
            hit = only_match(entries, lambda r: r.get('platformModelId') == platform_id)
            if not hit and submit:
                # 不重试有副作用的提交；遇到不确定结果先由下次只读回查确认。
                hit = client.call('provider', '/v2/models/publish', 'POST', body=body, query={'submitForReview': 'true'})
                status['submitted'] = True
            if not hit:
                yield {**status, 'status': 'blocked', 'reason': 'isolated_variant_not_created'}
                continue
            root = numeric_id(hit.get('modelsId'))
            detail = client.call('provider', f'/v2/models/detail/{root}')
            status.update(rootId=root, version=detail.get('version'), revisionRole=detail.get('revisionRole'),
                          modelStatus=detail.get('modelStatus'), auditStatus=detail.get('auditStatus'))
            if (status['revisionRole'], status['modelStatus'], status['auditStatus']) != ('CURRENT', 3, 1):
                yield {**status, 'status': 'blocked', 'reason': 'not_current_published_requires_manual_review'}
                continue
            drift = publication_drift(detail, spec, body, [] if reasoning else INPUT, 1 if reasoning else None)
            status['supportReasoning'] = detail.get('supportReasoning')
            yield {**status, 'status': 'fail' if drift else 'pass', 'drift': drift}
        except (BenchBlocked, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
            # 管理接口错误描述可能包含配置正文，不写入外发报告。
            yield {**status, 'status': 'blocked', 'reason': 'publication_operation_failed_verify_before_retry', 'errorType': type(exc).__name__}
