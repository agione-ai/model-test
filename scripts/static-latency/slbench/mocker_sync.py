"""通过 Model Tester /api/mockers 管理接口幂等初始化、核验或清理 92xxx 静态基准 Mock。"""
import json
import time
from urllib.error import HTTPError
from urllib.request import Request

from .catalog import mockers_for_profile
from .config import BenchBlocked, admin_headers
from .gateway import OPENER


def _bucket(value, *, error=False):
    return [{'weight': 100, 'min': value, 'max': value, 'outcome': 'ERROR' if error else 'SUCCESS'}]


def build_mocker_payload(spec):
    """将 StaticMockerSpec 转换为 ModelMockerUpsertRequestDto JSON 结构。"""
    return {
        'code': spec.code,
        'name': spec.name,
        'protocol': spec.protocol,
        'model': spec.model,
        'accessKeyMode': 'ANY',
        'accessKeys': [],
        'firstTokenLatency': _bucket(spec.first_token_ms, error=spec.first_token_error),
        'completionLatency': _bucket(spec.completion_ms, error=spec.completion_error),
        'outputTokens': _bucket(spec.output_tokens),
        'streamPacingMode': spec.stream_pacing_mode,
        'minChunkIntervalMs': spec.min_chunk_param,
        'maxChunkIntervalMs': spec.max_chunk_param,
        'samplePath': spec.sample_path,
        'enabled': True,
    }


def wait_mocker_ready(app_url, env, timeout_seconds=30):
    """等待 Model Tester 服务及 /api/mockers 接口就绪。"""
    headers = admin_headers(env)
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            req = Request(app_url + '/api/mockers', headers=headers, method='GET')
            with OPENER.open(req, timeout=3) as resp:
                if resp.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.5)
    raise BenchBlocked(f'Model Tester did not become ready at {app_url}.')


def mocker_api(app_url, env, path='', method='GET', body=None):
    """调用 Model Tester /api/mockers 管理接口并校验 ResponseMessage。"""
    data = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
    headers = {'Accept': 'application/json', **admin_headers(env)}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = Request(app_url + '/api/mockers' + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=10) as resp:
            payload = json.loads(resp.read(4 * 1024 * 1024))
    except HTTPError as exc:
        raise BenchBlocked(f'Model Tester /api/mockers{path}: HTTP {exc.code}.') from None
    except (OSError, ValueError) as exc:
        raise BenchBlocked(f'Model Tester /api/mockers{path}: {type(exc).__name__}.') from None
    if not isinstance(payload, dict) or payload.get('code') not in (0, 200) or payload.get('success') is False:
        raise BenchBlocked(f'Model Tester /api/mockers{path}: invalid response body.')
    return payload.get('data')


def _diff_mocker(actual, expected):
    keys = (
        'name', 'protocol', 'model', 'accessKeyMode',
        'firstTokenLatency', 'completionLatency', 'outputTokens',
        'streamPacingMode', 'minChunkIntervalMs', 'maxChunkIntervalMs',
        'samplePath', 'enabled',
    )
    return [k for k in keys if actual.get(k) != expected.get(k)]


def sync_static_mockers(app_url, env, *, profile='core', action='apply', record=None):
    """幂等同步 92xxx 静态基准 Mock。

    action:
      - apply: 缺失则创建，存在且一致则跳过，存在但配置漂移报 CONFLICT 不覆盖。
      - verify: 只读校验，缺失或冲突均阻塞。
      - rollback: 仅删除内容完全匹配的 92xxx Mock，绝不影响 0001~0014 及 91001~91005。
    """
    wait_mocker_ready(app_url, env)
    existing = {str(x.get('code')): x for x in (mocker_api(app_url, env) or []) if isinstance(x, dict)}
    specs = mockers_for_profile(profile)
    summary = {'created': [], 'matched': [], 'removed': [], 'missing': []}

    for spec in specs:
        expected = build_mocker_payload(spec)
        found = existing.get(spec.code)
        if found is not None:
            diffs = _diff_mocker(found, expected)
            if diffs:
                msg = f'CONFLICT {spec.code}: differs in {", ".join(diffs)}; no overwrite performed.'
                if record:
                    record('Mocker 初始化', spec.code, 'BLOCKED', msg)
                raise BenchBlocked(msg)

        if action == 'rollback':
            if found is not None:
                mocker_api(app_url, env, '/' + spec.code, 'DELETE')
                summary['removed'].append(spec.code)
                if record:
                    record('Mocker 清理', spec.code, 'PASS', f'REMOVED {spec.code} ({spec.model})')
            continue

        if found is not None:
            summary['matched'].append(spec.code)
            if record:
                record('Mocker 初始化', spec.code, 'PASS', f'SKIPPED_EXISTING {spec.code} ({spec.model})')
        elif action == 'apply':
            mocker_api(app_url, env, '', 'POST', expected)
            summary['created'].append(spec.code)
            if record:
                record('Mocker 初始化', spec.code, 'PASS', f'CREATED {spec.code} ({spec.model})')
        else:
            summary['missing'].append(spec.code)
            if record:
                record('Mocker 初始化', spec.code, 'BLOCKED', f'MISSING {spec.code} ({spec.model})')

    if action == 'verify' and summary['missing']:
        raise BenchBlocked(
            'Missing static benchmark mockers: ' + ', '.join(summary['missing'])
            + '. Run init_static_models.py first.'
        )
    return summary
