"""只管理保留号段的三个私有直连夹具，不修改既有模型。"""
from dataclasses import replace
from ipaddress import ip_address
from urllib.parse import urlsplit

from .catalog import DirectModelBlueprint, MOCKERS_BY_CODE
from .config import BenchBlocked, resolve_app_url
from .gateway import normalized_url
from .mocker_sync import _diff_mocker, build_mocker_payload, mocker_api
from .provisioner import StaticModelProvisioner

NAMESPACE = 'gw-tool-contract'
SPECS = {
    slug: replace(MOCKERS_BY_CODE[old], code=code, model=f'tool-contract-{slug}', name=f'Tool Contract {slug}')
    for slug, old, code in [('chat', '92001', '93001'), ('responses', '92002', '93002'), ('messages', '92003', '93003')]
}


class ToolFixtureProvisioner(StaticModelProvisioner):
    @staticmethod
    def _supports_function(spec):
        return 1

    def provision(self):
        self.author_id = self._ensure_author()
        source = self._ensure_model_source()
        targets = {}
        blocked = []
        endpoints = {spec.code: self._ensure_endpoint(source, spec) for spec in SPECS.values()}
        bindings = self._ensure_credentials(source, endpoints)
        for slug, spec in SPECS.items():
            meta, name = self._ensure_meta_model(spec)
            platform_id = f'{self.ns}-{slug}'
            # 平台发布名称上限 20 字符；保留既有 Chat 名称，另外两条使用短名。
            display_name = {'chat': 'Tool Contract chat', 'responses': 'TC Responses', 'messages': 'TC Messages'}[slug]
            bp = DirectModelBlueprint(slug, display_name, spec.code)
            try:
                root = self._ensure_direct_model(bp=bp, spec=spec, platform_id=platform_id, meta_id=meta,
                                                 meta_name=name, source_id=source, endpoint_id=endpoints[spec.code],
                                                 binding_id=bindings[spec.code])
                current = self.client.call('provider', f'/v2/models/detail/{root}')
                targets[slug] = self.validate_target(current, spec, platform_id, source, meta, endpoints, bindings)
            except BenchBlocked as exc:
                blocked.append(str(exc))
        if blocked:
            raise BenchBlocked('; '.join(blocked))
        return targets

    def validate_target(self, detail, spec, platform_id, source, meta, endpoints, bindings):
        expected = {'platformModelId': platform_id, 'modelSourceId': source, 'tenantId': self.tenant_id,
                    'metaModelId': meta, 'endpointId': endpoints[spec.code], 'credentialEndpointBindingId': bindings[spec.code],
                    'supportFunction': 1, 'routingMode': 'DIRECT', 'isPublic': 0, 'providerModelId': spec.model}
        drift = [k for k, v in expected.items() if str(detail.get(k)) != str(v)]
        protocols = [(p.get('protocolId'), p.get('endpoint')) for p in detail.get('protocols', [])]
        if protocols != [(spec.agione_protocol_id, spec.agione_endpoint_path)]:
            drift.append('protocols')
        if normalized_url(detail.get('apiBase')) != normalized_url(f'{self.mock_base}/mocker/{spec.code}'):
            drift.append('apiBase')
        if drift:
            raise BenchBlocked(f'{platform_id}: configuration conflict in {", ".join(drift)}; not overwritten.')
        return {'model': platform_id, 'rootId': str(detail['modelsId'])}


def prepare_provisioner(client, env, mock_base, apply):
    # 只允许显式指定内网 Mock 源；不把隔离夹具挂到旧命名空间或默认代理地址上。
    u = urlsplit(mock_base)
    try:
        ip = ip_address(u.hostname or '')
    except ValueError as exc:
        raise BenchBlocked('Tool fixture Mock origin must have a private IPv4 literal.') from exc
    if u.scheme not in ('http', 'https') or ip.version != 4 or not ip.is_private or ip.is_loopback or u.path not in ('', '/') \
            or u.username is not None or u.query or u.fragment:
        raise BenchBlocked('Tool fixture Mock origin must be a private origin without credentials or a path.')
    key = env.get('MODEL_TESTER_TOOL_FIXTURE_UPSTREAM_KEY', '')
    if len(key) < 24 or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        raise BenchBlocked('Configure a dedicated high-entropy MODEL_TESTER_TOOL_FIXTURE_UPSTREAM_KEY.')
    app = resolve_app_url(env, None)
    existing = {x['code']: x for x in mocker_api(app, env) or []}
    for spec in SPECS.values():
        expected = {**build_mocker_payload(spec), 'accessKeyMode': 'SINGLE', 'accessKeys': [key]}
        found = existing.get(spec.code)
        if found is None and apply:
            mocker_api(app, env, method='POST', body=expected)
        elif found is None or _diff_mocker(found, expected):
            raise BenchBlocked(f'Mock {spec.code} missing or configuration conflict; not overwritten.')
    # 单独凭据只供应给这三个 Endpoint，不复用静态基准凭据。
    provision_env = {**env, 'MODEL_TESTER_UPSTREAM_API_KEY': key, 'AGIONE_MODEL_AUTHOR_UID': NAMESPACE,
                     'AGIONE_MODEL_AUTHOR_ID': ''}
    return ToolFixtureProvisioner(client, provision_env, lambda *args: print(*args, flush=True),
                                  namespace=NAMESPACE, mock_base_url=mock_base, read_only=not apply)
