"""聚合夹具初始化与 5 策略测试的公共运行时辅助模块（同时兼容宿主机直跑与 Docker 容器运行）。"""
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request

from fixture_db import FIXTURES, FixtureConflict
from .client import Blocked, OPENER
from .experience import run_experience
from .local import admin_headers, failure_contrast, mock_errors, seed, wait_ready
from .probes import actual_routes, invoke, metrics, mock_smoke, verify_case
from .schema import STRATEGIES

# 概率型策略（价格优先、加权随机）在 n=30 下小样本统计误报率较高，默认使用 60 次提升稳定性；
# 其余策略（成功率优先、体验优先基线冒烟、轮巡）默认保持 30 次以平衡总耗时。
PROBABILITY_STRATEGIES = frozenset({'price', 'random'})
DEFAULT_PROBABILITY_SAMPLES = 60
DEFAULT_DETERMINISTIC_SAMPLES = 30


def resolve_strategy_samples(slug, override=None):
    """按策略类型返回主测样本数；显式传入 --samples 时以用户指定值为准。"""
    if override is not None:
        return override
    return DEFAULT_PROBABILITY_SAMPLES if slug in PROBABILITY_STRATEGIES else DEFAULT_DETERMINISTIC_SAMPLES


def repo_root():
    """定位仓库根目录：宿主机按相对层级上溯 3 级，容器精简目录（如 /qa/qa/runtime.py）回退为当前工作目录。"""
    parents = Path(__file__).resolve().parents
    if len(parents) > 3:
        return parents[3]
    return Path.cwd()


def parse_env_file(path):
    """安全解析 key=value 配置文件，不执行 shell；忽略空行与注释行。"""
    values = {}
    for raw in Path(path).read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip()
        if key:
            values[key] = value
    return values


def load_runtime_env(*, env_file=None, local_file=None, base_env=None):
    """合并配置优先级：进程环境变量 > .local > .env，与 Docker Compose 行为一致。"""
    process_env = dict(os.environ if base_env is None else base_env)
    merged = {}
    root = repo_root()
    default_env = root / '.env'
    default_local = root / '.local'
    env_path = Path(env_file) if env_file else default_env
    local_path = Path(local_file) if local_file else default_local
    if env_file and not env_path.is_file():
        raise Blocked(f'Specified env file not found: {env_path}')
    if local_file and not local_path.is_file():
        raise Blocked(f'Specified local config file not found: {local_path}')
    if env_path.is_file():
        merged.update(parse_env_file(env_path))
    if local_path.is_file():
        merged.update(parse_env_file(local_path))
    # 进程环境变量拥有最高优先级，避免覆盖容器注入或命令行临时传入的配置。
    merged.update(process_env)
    return merged


def default_reports_dir(env, override=None):
    """解析默认报告输出目录：显式参数 > QA_REPORTS > 容器 /reports > 仓库根目录 reports/。"""
    if override:
        return Path(override)
    if env.get('QA_REPORTS'):
        return Path(env['QA_REPORTS'])
    if env.get('QA_IN_CONTAINER') == '1':
        return Path('/reports')
    return repo_root() / 'reports'


def default_app_url(env):
    """解析 Model Tester 管理入口地址：容器内走服务名，宿主机走本地监听端口。"""
    if env.get('QA_APP_URL'):
        return env['QA_APP_URL'].rstrip('/')
    if env.get('QA_IN_CONTAINER') == '1':
        return 'http://model-tester:8080'
    port = env.get('MODEL_TESTER_PORT') or '8081'
    return f'http://127.0.0.1:{port}'


def _bucket_items(value, error=False):
    return [dict(weight=100, min=value, max=value, outcome='ERROR' if error else 'SUCCESS')]


def _http_fixture_payload(code, model, first, total, fail):
    """构造与 ModelMockerUpsertRequestDto 一致的管理接口请求体。"""
    return {
        'code': code,
        'name': 'Aggregate QA: ' + model,
        'protocol': 'OPENAI_CHAT_COMPLETIONS',
        'model': model,
        'accessKeyMode': 'ANY',
        'accessKeys': [],
        'firstTokenLatency': _bucket_items(first, fail and code == '91004'),
        'completionLatency': _bucket_items(total, fail and code == '91005'),
        'outputTokens': _bucket_items(96),
        'streamPacingMode': 'TOKEN_RATE',
        'minChunkIntervalMs': 40,
        'maxChunkIntervalMs': 40,
        'samplePath': 'mocker-samples/openai-chat-rich.json',
        'enabled': True,
    }


def _mocker_api(app, path='', method='GET', body=None, env=None):
    """调用 Model Tester 管理接口 /api/mockers，并校验 ResponseMessage.status。"""
    data = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
    headers = {'Accept': 'application/json', **admin_headers(env)}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = Request(app + '/api/mockers' + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=10) as response:
            payload = json.loads(response.read(2 * 1024 * 1024))
    except HTTPError as exc:
        raise Blocked(f'Model Tester /api/mockers{path}: HTTP {exc.code}.') from None
    except (OSError, ValueError) as exc:
        raise Blocked(f'Model Tester /api/mockers{path}: {type(exc).__name__}.') from None
    if not isinstance(payload, dict) or payload.get('code') not in (0, 200) or payload.get('success') is False:
        raise Blocked(f'Model Tester /api/mockers{path}: unexpected response.')
    return payload.get('data')


def _diff_http_fixture(actual, expected):
    """逐项比对 Model Tester 返回的 mocker 与预期夹具配置，防止静默覆盖第三方夹具。"""
    keys = ('name', 'protocol', 'model', 'accessKeyMode', 'firstTokenLatency', 'completionLatency',
            'outputTokens', 'streamPacingMode', 'minChunkIntervalMs', 'maxChunkIntervalMs',
            'samplePath', 'enabled')
    return [key for key in keys if actual.get(key) != expected.get(key)]


def seed_http_fixtures(app, report, mode, probe=True, env=None):
    """宿主机模式下通过 /api/mockers 幂等初始化或校验 5 个聚合夹具，再执行 Mock 冒烟测试。"""
    wait_ready(app, env)
    existing = {str(item.get('code')): item for item in (_mocker_api(app, env=env) or []) if isinstance(item, dict)}
    counts = dict(created=0, matched=0, missing=0, removed=0, matched_codes=[], created_codes=[])
    for fixture in FIXTURES:
        code = fixture[0]
        expected = _http_fixture_payload(*fixture)
        found = existing.get(code)
        if found is not None and (changes := _diff_http_fixture(found, expected)):
            err = FixtureConflict(code, changes)
            report.add('Model Tester', code, 'BLOCKED', str(err))
            raise Blocked('Model Tester fixture conflict; dependent operations stopped.') from None
        if mode == 'rollback' and found is not None:
            _mocker_api(app, '/' + code, 'DELETE', env=env)
            counts['removed'] += 1
        elif found is not None:
            counts['matched'] += 1
            counts['matched_codes'].append(code)
        elif mode == 'apply':
            _mocker_api(app, '', 'POST', expected, env=env)
            counts['created'] += 1
            counts['created_codes'].append(code)
        else:
            counts['missing'] += 1
    if mode == 'verify' and counts['missing']:
        raise Blocked('Expected Mock fixtures are missing; run init_platform_data.py first.')
    for code in counts['created_codes']:
        report.add('Model Tester', code, 'PASS', f'CREATED mocker_code={code}.')
    for code in counts['matched_codes']:
        report.add('Model Tester', code, 'PASS', f'SKIPPED_EXISTING mocker_code={code}: matching configuration.')
    if mode not in ('apply', 'verify'):
        report.add('Model Tester', mode, 'PASS',
                   f"Matched {counts['matched']}; missing {counts['missing']}; removed {counts['removed']}.")
    elif probe and not mock_smoke(app, FIXTURES, report.add):
        raise Blocked('One or more required Mock responses did not pass.')
    return None


def http_failure_contrast(app, env=None):
    """宿主机模式下通过 /api/mockers/91002 注入单次可恢复故障并核验监控错误计数。"""
    fixture_b = next(f for f in FIXTURES if f[0] == '91002')
    normal = _http_fixture_payload(*fixture_b)
    faulty = {**normal, 'firstTokenLatency': _bucket_items(650, True)}

    def inject(api, model, ident, hour, before, add):
        auth = {**api.headers, 'Authorization': 'Bearer ' + api.model_key}
        current = {str(x.get('code')): x for x in (_mocker_api(app, env=env) or [])}.get('91002')
        if not current or _diff_http_fixture(current, normal):
            raise Blocked('Fixture B changed; compare-and-set was refused.')
        errors_before = mock_errors(app, env)
        has_failure = False
        injected = False
        index = 0
        try:
            _mocker_api(app, '/91002', 'PUT', faulty, env=env)
            injected = True
            for index in range(1, 9):
                p = invoke(api.inference, model, False, auth)
                add('成功率故障注入', f'请求 {index:02}', 'PASS' if p['http'] == 200 else 'FAIL',
                    '故障注入请求，不计入策略主样本。',
                    kind='call', primary=False, model=model, candidate=p['hit'], **metrics(p))
                delta = 0
                for _ in range(4):
                    delta = mock_errors(app, env) - errors_before
                    if delta:
                        break
                    time.sleep(0.12)
                if delta == 1:
                    has_failure = True
                    add('成功率故障注入', 'Mock B 上游错误', 'PASS',
                        'One new B error observed in the isolated Mock monitor during the serial Gateway batch.')
                    break
                if delta != 0:
                    raise Blocked('Mock error counter changed unexpectedly; other traffic or rolling window interfered.')
        finally:
            restored = True
            if injected:
                try:
                    _mocker_api(app, '/91002', 'PUT', normal, env=env)
                except Blocked:
                    restored = False
            add('成功率故障注入', '恢复夹具 B', 'PASS' if restored else 'FAIL',
                'HTTP API compare-and-set recovery; check run evidence before retrying.')
        if not has_failure:
            raise Blocked('No isolated B error observed; no success-rate pass is claimed.')
        latest = actual_routes(api, ident, hour)
        if len(latest) - len(before) != index:
            raise Blocked('Provider observation count did not match the failure-injection batch.')
        return latest

    return inject


def seed_environment(env, report, mode, *, probe=True):
    """按运行环境自动选择夹具初始化通道：容器共享卷走 SQLite 事务，宿主机直跑走 HTTP 管理接口。"""
    if env.get('QA_IN_CONTAINER') == '1':
        return seed(env, report, mode, probe=probe)
    return seed_http_fixtures(default_app_url(env), report, mode, probe=probe, env=env)


def build_failure_contrast(env, db):
    """按运行环境返回对应的可恢复故障注入器。"""
    app = default_app_url(env)
    if db is not None:
        return failure_contrast(db, app, env)
    return http_failure_contrast(app, env)


def run_strategy_suite(api, manager, aggregates, children, *, samples=None, fault, experience_contrast, report,
                       verify_fn=None, experience_fn=None):
    """执行 5 种聚合路由策略测试与对账，并按需执行体验优先均衡预热专项。"""
    verify_fn = verify_fn or verify_case
    experience_fn = experience_fn or run_experience
    for slug, _, label in STRATEGIES:
        add = report.strategy(slug)
        if slug not in aggregates:
            add('策略断言', label, 'BLOCKED', '缺少符合配置且已上架的聚合模型，未发送请求。', kind='verdict')
            continue
        if slug == 'experience' and experience_contrast:
            continue
        strategy_samples = resolve_strategy_samples(slug, samples)
        try:
            verify_fn(api, manager.ns, slug, aggregates[slug], strategy_samples, add, fault=fault)
        except Blocked as exc:
            add('策略断言', label, 'BLOCKED', str(exc), kind='verdict')
    if experience_contrast:
        if len(children) != 3:
            report.strategy('experience')('体验专项', '前置条件', 'BLOCKED',
                                          '缺少 3 个已核验的直连模型，未执行专项。', kind='verdict')
            return
        add = report.strategy('experience')
        try:
            experience_fn(manager, children, report.run_id.rsplit('-', 1)[1], add)
        except Blocked as exc:
            add('策略断言', '体验专项', 'BLOCKED', str(exc), kind='verdict')
