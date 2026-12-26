"""仅对本套件已发布的私有配置变体保存草稿，不提交审核。"""
import json

from .config import BenchBlocked
from .expanded_publication import INPUT, parsed, publication_drift
from .provisioner import numeric_id, only_match
from .tool_fixture_provision import SPECS

DRAFT_INPUT = [{**row, 'apiCode': 'temperature'} if row['code'] == 'expand_value' else row for row in INPUT]


def draft_check(manager, variant, save):
    slug = variant['protocol']
    spec = SPECS[slug]
    status = {'case': 'draft_revision_isolation', 'protocol': slug, 'suite': 'draft-publication', 'model': variant['model']}
    if variant['status'] != 'pass' or variant['model'] != f'gw-scene3-config-{slug}':
        return {**status, 'status': 'blocked', 'reason': 'requires_verified_private_config_variant'}
    try:
        root = numeric_id(variant['rootId'])
        status['rootId'] = root
        client = manager.client
        versions_path = f'/v2/models/versions/{root}'
        versions = client.call('provider', versions_path)
        current = only_match(versions, lambda x: x.get('revisionRole') == 'CURRENT')
        pending = only_match(versions, lambda x: x.get('revisionRole') != 'CURRENT')
        if (not current or str(current.get('version')) != str(variant['version'])
                or current.get('tenantId') is not None and str(current['tenantId']) != manager.tenant_id):
            return {**status, 'status': 'blocked', 'reason': 'current_version_changed_or_not_in_test_tenant'}
        if not pending and save:
            body = manager._common_model_body(platform_id=variant['model'], name=current['name'], meta_id=numeric_id(current['metaModelId']),
                                              meta_name=current.get('metaModelName') or spec.model, spec=spec, is_free=1)
            for k in ('modelSourceId', 'endpointId', 'credentialEndpointBindingId'):
                body[k] = numeric_id(current[k])
            body.update(modelsId=root, providerModelId=spec.model, apiBase=f'{manager.mock_base}/mocker/{spec.code}')
            if publication_drift(current, spec, body):
                return {**status, 'status': 'blocked', 'reason': 'current_model_binding_or_protocol_drift'}
            body['protocols'][0]['inputConfig'] = json.dumps(DRAFT_INPUT, separators=(',', ':'))
            client.call('provider', '/v2/models/publish', 'POST', body=body, query={'submitForReview': 'false'})
            status['savedDraft'] = True
            versions = client.call('provider', versions_path)
            current = only_match(versions, lambda x: x.get('revisionRole') == 'CURRENT')
            pending = only_match(versions, lambda x: x.get('revisionRole') != 'CURRENT')
        if not current or not pending:
            return {**status, 'status': 'blocked', 'reason': 'no_draft_to_verify'}
        status.update(version=current.get('version'), draftVersion=pending.get('version'), revisionRole=pending.get('revisionRole'),
                      draftAuditStatus=pending.get('auditStatus'))
        def config(row):
            return parsed((row.get('protocols') or [{}])[0].get('inputConfig'))
        # /versions 的待生效槽位可以统一标为 PENDING；auditStatus=3 才证明仍是草稿。
        if (config(pending) != DRAFT_INPUT or status['revisionRole'] not in ('DRAFT', 'PENDING')
                or status['draftAuditStatus'] != 3):
            return {**status, 'status': 'blocked', 'reason': 'existing_pending_revision_not_owned_draft'}
        unchanged = (str(current.get('version')) == str(variant['version']) and config(current) == INPUT
                     and str(pending.get('version')) != str(current.get('version')))
        return {**status, 'status': 'pass' if unchanged else 'fail', 'reason': None if unchanged else 'current_revision_changed'}
    except (BenchBlocked, KeyError, IndexError, ValueError, AttributeError, TypeError) as exc:
        return {**status, 'status': 'blocked', 'reason': 'draft_operation_failed_readback_before_retry', 'errorType': type(exc).__name__}
