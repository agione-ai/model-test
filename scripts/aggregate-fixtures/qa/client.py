"""Authenticated AGIOne Gateway transport; never emit credentials or response bodies."""
import hashlib
import hmac
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class Blocked(RuntimeError):
    pass


class RemoteFailure(Blocked):
    def __init__(self, path, status, business=None):
        self.status = status
        self.business = business
        tag = business if isinstance(business, (int, str)) and re.fullmatch(r'[A-Z0-9_]{1,70}', str(business)) else 'unknown'
        super().__init__(f'{path}: HTTP {status}, business status {tag}.')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


OPENER = build_opener(ProxyHandler({}), NoRedirect())


def address(value):
    result = urlsplit(value)
    if (result.scheme not in ('http', 'https') or not result.hostname or result.username or result.password
            or result.query or result.fragment or any(ord(c) <= 32 for c in value)):
        raise Blocked('Configure a valid URL without credentials, query or fragment.')
    return result


def signature(method, body, query, timestamp, ak, sk):
    source = (body if method in ('POST', 'PUT') else '') + ''.join(f'{k}={v}' for k, v in sorted(query.items()))
    return hmac.new(sk.encode(), (method + source + timestamp + ak + sk).encode(), hashlib.sha256).hexdigest()


class Gateway:
    def __init__(self, env=os.environ, *, require_inference=True):
        self.base = env.get('AGIONE_XAPI_BASE_URL', '').rstrip('/')
        base = address(self.base)
        self.inference = env.get('AGIONE_INFERENCE_URL') or self.base + '/api/v1/chat/completions'
        inference = address(self.inference)
        if (base.scheme, base.netloc) != (inference.scheme, inference.netloc):
            raise Blocked('Management and inference must use the same trusted Gateway origin.')
        if base.scheme == 'http' and env.get('AGIONE_ALLOW_HTTP') != '1':
            raise Blocked('HTTP credential use requires AGIONE_ALLOW_HTTP=1 on an authorized isolated network.')
        # 当前管理入口由 Gateway 的 XAPI 服务段与它之前的部署前缀组成。
        if not base.path.endswith('/xapi'):
            raise Blocked('AGIONE_XAPI_BASE_URL must end with /xapi.')
        self.prefix = self.base[:-len('/xapi')]
        self.keys = {}
        for role in ('operator', 'provider'):
            ak, sk = (env.get(f'AGIONE_{role.upper()}_API_{kind}', '') for kind in ('KEY', 'SECRET'))
            if not all(re.fullmatch(r'[!-~]{1,1024}', val) for val in (ak, sk)):
                raise Blocked(f'Missing or invalid {role} System AK/SK; supply it in .env.')
            self.keys[role] = (ak, sk)
        self.model_key = env.get('AGIONE_MODEL_API_KEY', '')
        if require_inference and not re.fullmatch(r'[!-~]{1,1024}', self.model_key):
            raise Blocked('Supply a test Model API Key in .env.')
        self.headers = {'Accept-Language': 'en-US', 'Content-Type': 'application/json'}
        for key, header in [('AGIONE_SHOST', 'shost'), ('AGIONE_STATIC_ROUTE', 'static_route')]:
            if val := env.get(key):
                if not re.fullmatch(r'[!-~]{1,256}', val):
                    raise Blocked(f'Invalid {key}.')
                self.headers[header] = val

    def identities(self):
        users = {}
        required = {'operator': {'admin_save_meta_model','admin_save_model_source','admin_save_model_source_endpoint'},
                    'provider': {'model_source_credential_manage','producter_private_model_save',
                                 'producter_private_aggregate_model_save'}}
        for role in ('operator', 'provider'):
            info = self.call(role, '/admin/user/info', admin=True)
            user = info.get('sysUser', {})
            if not user.get('tenantId') or not user.get('userId'):
                raise Blocked(f'The {role} signed identity could not be verified.')
            if not required[role].issubset(info.get('permissions') or []):
                raise Blocked(f'The {role} System Key is missing required test provisioning permissions.')
            users[role] = user
        if str(users['operator']['tenantId']) == str(users['provider']['tenantId']):
            raise Blocked('Operator and Provider must belong to different authorized test roles/tenants.')
        return users

    def call(self, role, path, method='GET', *, query=None, body=None, admin=False):
        if not re.fullmatch(r'/[a-zA-Z0-9_./-]+', path) or path.startswith('//') or '..' in path:
            raise ValueError('Invalid API path.')
        query = query or {}
        text = json.dumps(body, ensure_ascii=False, separators=(',', ':')) if body is not None else ''
        ts = str(time.time_ns() // 1_000_000)
        ak, sk = self.keys[role]
        headers = {**self.headers, 'Accept': 'application/json', 'x-request-verify-type': 'HmacSHA256',
                   'x-request-access-key': ak, 'x-request-timestamp': ts,
                   'x-request-sign': signature(method, text, query, ts, ak, sk)}
        url = (self.prefix if admin else self.base) + path + ('?' + urlencode(query) if query else '')
        req = Request(url, data=text.encode() if method in ('POST', 'PUT') else None,
                      headers=headers, method=method)
        try:
            with OPENER.open(req, timeout=12) as response:
                status = response.status
                payload = json.loads(response.read(4 * 1024 * 1024 + 1))
        except HTTPError as exc:
            with exc:
                status = exc.code
                try:
                    payload = json.loads(exc.read(65536))
                except (ValueError, OSError):
                    payload = {}
        except (OSError, ValueError) as exc:
            raise Blocked(f'{path}: {type(exc).__name__}; check connectivity and TLS. No automatic write retry.') from None
        if not isinstance(payload, dict):
            raise RemoteFailure(path, status)
        business = payload.get('status', payload.get('code'))
        if status not in (200, 201) or business not in (200, 0):
            raise RemoteFailure(path, status, business)
        return payload.get('result', payload.get('data'))

    def pages(self, role, path, **query):
        # 限制分页并拒绝不完整的结果，避免把未查到的存量误当成可创建。
        for page in range(1, 31):
            result = self.call(role, path, query={**query, 'current': page, 'size': 100})
            if not isinstance(result, dict) or not isinstance(result.get('records'), list):
                raise Blocked(f'{path}: unexpected listing response.')
            yield from result['records']
            if page >= int(result.get('pages', 1)):
                return
        raise Blocked(f'{path}: exact lookup exceeds the bounded page limit; narrow its filter.')
