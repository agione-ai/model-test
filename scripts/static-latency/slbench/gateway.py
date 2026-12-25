"""独立的 AGIOne 管理与观测 API 客户端（HmacSHA256 验签，与原有 qa 包解耦）。"""
from datetime import timedelta
import hashlib
import hmac
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .config import BenchBlocked


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


OPENER = build_opener(ProxyHandler({}), NoRedirect())


def parse_url(value):
    parsed = urlsplit(value)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or any(ord(c) <= 32 for c in value)):
        raise BenchBlocked(f'Invalid URL configuration: {value}')
    return parsed


def normalized_url(value):
    if not isinstance(value, str) or not value:
        return value
    parsed = parse_url(value)
    host = parsed.hostname.lower()
    if ':' in host:
        host = '[' + host + ']'
    port = parsed.port
    if port is not None and port != {'http': 80, 'https': 443}[parsed.scheme]:
        host += ':' + str(port)
    return f'{parsed.scheme}://{host}{parsed.path.rstrip("/")}'


def hmac_signature(method, body_text, query, timestamp_ms, ak, sk):
    """按 AGIOne XAPI 规范生成 HmacSHA256 签名。"""
    source = (body_text if method in ('POST', 'PUT') else '') + ''.join(
        f'{k}={v}' for k, v in sorted(query.items())
    )
    payload = f'{method}{source}{timestamp_ms}{ak}{sk}'.encode('utf-8')
    return hmac.new(sk.encode('utf-8'), payload, hashlib.sha256).hexdigest()


class AgioneClient:
    """封装 AGIOne Operator/Provider 管理接口、多协议推理入口及 Provider 调用观测查询。"""

    def __init__(self, env=os.environ, *, require_inference=True):
        self.base = (env.get('AGIONE_XAPI_BASE_URL') or '').strip().rstrip('/')
        base = parse_url(self.base)
        if base.scheme == 'http' and env.get('AGIONE_ALLOW_HTTP') != '1':
            raise BenchBlocked('HTTP AGIOne access requires AGIONE_ALLOW_HTTP=1 on an authorized isolated network.')
        if not base.path.endswith('/xapi'):
            raise BenchBlocked('AGIONE_XAPI_BASE_URL must end with /xapi.')
        self.prefix = self.base[:-len('/xapi')]
        self.keys = {}
        for role in ('operator', 'provider'):
            ak = (env.get(f'AGIONE_{role.upper()}_API_KEY') or '').strip()
            sk = (env.get(f'AGIONE_{role.upper()}_API_SECRET') or '').strip()
            if not all(re.fullmatch(r'[!-~]{1,1024}', val) for val in (ak, sk)):
                raise BenchBlocked(f'Missing or invalid {role} System AK/SK in .env.')
            self.keys[role] = (ak, sk)
        self.model_key = (env.get('AGIONE_MODEL_API_KEY') or '').strip()
        if require_inference and not re.fullmatch(r'[!-~]{1,1024}', self.model_key):
            raise BenchBlocked('Missing AGIONE_MODEL_API_KEY in .env.')
        self.headers = {'Accept-Language': 'en-US', 'Content-Type': 'application/json'}
        for env_key, header_name in (('AGIONE_SHOST', 'shost'), ('AGIONE_STATIC_ROUTE', 'static_route')):
            val = (env.get(env_key) or '').strip()
            if val:
                self.headers[header_name] = val
        # 允许自定义各协议的网关推理前缀，默认位于 /xapi/api 下。
        self.inference_prefix = (env.get('STATIC_BENCH_INFERENCE_PREFIX') or (self.base + '/api')).rstrip('/')

    def inference_url(self, endpoint_path):
        """拼装指定协议的 AGIOne 网关推理 URL（例如 /v1/chat/completions、/v1/responses、/v1/messages）。"""
        path = endpoint_path if endpoint_path.startswith('/') else '/' + endpoint_path
        return self.inference_prefix + path

    def inference_headers(self, protocol):
        """根据协议类型返回网关推理鉴权请求头。"""
        headers = {**self.headers}
        if protocol == 'ANTHROPIC_MESSAGES':
            headers['x-api-key'] = self.model_key
            headers['anthropic-version'] = '2023-06-01'
            headers['Authorization'] = 'Bearer ' + self.model_key
        else:
            headers['Authorization'] = 'Bearer ' + self.model_key
        return headers

    def identities(self):
        """核验 Operator 与 Provider 身份及必需权限，并确认二者分属不同租户。"""
        users = {}
        required = {
            'operator': {'admin_save_meta_model', 'admin_save_model_source', 'admin_save_model_source_endpoint'},
            'provider': {'model_source_credential_manage', 'producter_private_model_save',
                         'producter_private_aggregate_model_save'},
        }
        for role in ('operator', 'provider'):
            info = self.call(role, '/admin/user/info', admin=True)
            user = info.get('sysUser') or {}
            if not user.get('tenantId') or not user.get('userId'):
                raise BenchBlocked(f'Unable to verify {role} identity from /admin/user/info.')
            perms = set(info.get('permissions') or [])
            if not required[role].issubset(perms):
                raise BenchBlocked(f'{role} System AK lacks required provisioning permissions.')
            users[role] = user
        if str(users['operator']['tenantId']) == str(users['provider']['tenantId']):
            raise BenchBlocked('Operator and Provider must belong to different authorized tenants.')
        return users

    def call(self, role, path, method='GET', *, query=None, body=None, admin=False):
        """向 AGIOne 发起 HmacSHA256 签名管理请求并解析统一响应体。"""
        if not re.fullmatch(r'/[a-zA-Z0-9_./-]+', path) or path.startswith('//') or '..' in path:
            raise ValueError(f'Invalid API path: {path}')
        query = query or {}
        text = json.dumps(body, ensure_ascii=False, separators=(',', ':')) if body is not None else ''
        ts = str(time.time_ns() // 1_000_000)
        ak, sk = self.keys[role]
        headers = {
            **self.headers,
            'Accept': 'application/json',
            'x-request-verify-type': 'HmacSHA256',
            'x-request-access-key': ak,
            'x-request-timestamp': ts,
            'x-request-sign': hmac_signature(method, text, query, ts, ak, sk),
        }
        url = (self.prefix if admin else self.base) + path + ('?' + urlencode(query) if query else '')
        req = Request(url, data=text.encode('utf-8') if method in ('POST', 'PUT') else None,
                      headers=headers, method=method)
        try:
            with OPENER.open(req, timeout=15) as response:
                status = response.status
                payload = json.loads(response.read(4 * 1024 * 1024))
        except HTTPError as exc:
            with exc:
                status = exc.code
                try:
                    payload = json.loads(exc.read(65536))
                except (ValueError, OSError):
                    payload = {}
        except (OSError, ValueError) as exc:
            raise BenchBlocked(f'{path}: {type(exc).__name__}; check network/TLS.') from None
        if not isinstance(payload, dict):
            raise BenchBlocked(f'{path}: HTTP {status}, non-JSON response.')
        # AGIOne 管理接口统一返回 status/code 与 result/data 字段，兼容两套字段名。
        biz = payload.get('status', payload.get('code'))
        if status not in (200, 201) or biz not in (0, 200, 'SUCCESS'):
            msg = payload.get('message') or payload.get('msg') or ''
            suffix = f' ({msg})' if msg else ''
            raise BenchBlocked(f'{path}: HTTP {status}, business status={biz}{suffix}.')
        return payload.get('result', payload.get('data'))

    def pages(self, role, path, **query):
        """通用分页拉取（对齐 AGIOne current/size + records/pages 契约）。"""
        for page in range(1, 31):
            data = self.call(role, path, query={**query, 'current': page, 'size': 100})
            if isinstance(data, list):
                yield from data
                return
            if not isinstance(data, dict):
                return
            items = data.get('records') or data.get('list') or data.get('rows') or []
            if not isinstance(items, list) or not items:
                return
            yield from items
            total_pages = data.get('pages')
            if total_pages is not None:
                if page >= int(total_pages):
                    return
            elif len(items) < 100:
                return

    def provider_calls(self, model_root_id, hour_start):
        """按整点窗口查询 AGIOne Provider 调用观测记录，用于三点耗时对账。"""
        query = {
            'requestedModelId': str(model_root_id),
            'startTime': hour_start.strftime('%Y-%m-%d %H:%M:%S'),
            'endTime': (hour_start + timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S'),
        }
        records = {}
        for row in self.pages('provider', '/model-observation/provider/calls', **query):
            if row.get('callId') is not None and str(row.get('requestedModelId')) == str(model_root_id):
                records[str(row['callId'])] = row
        return records
