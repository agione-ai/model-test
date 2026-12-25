"""静态耗时测试套件配置加载、定价与环境参数校验。"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import os
from pathlib import Path
import re


class BenchBlocked(RuntimeError):
    """前置条件缺失、配置冲突或权限不足导致的受控中止异常。"""


def repo_root():
    """定位仓库根目录；容器内脚本目录精简时回退到当前工作目录。"""
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if (candidate / 'pom.xml').is_file() or (candidate / 'docker-compose.yaml').is_file():
            return candidate
    return Path.cwd()


def parse_env_file(path):
    """安全解析 key=value 配置文件，不执行 shell；忽略空行与 # 注释行。"""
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


def load_env(*, env_file=None, local_file=None, base_env=None):
    """按优先级合并配置：进程环境变量 > .local > .env。"""
    process_env = dict(os.environ if base_env is None else base_env)
    merged = {}
    root = repo_root()
    env_path = Path(env_file) if env_file else root / '.env'
    local_path = Path(local_file) if local_file else root / '.local'
    if env_file and not env_path.is_file():
        raise BenchBlocked(f'Specified env file not found: {env_path}')
    if local_file and not local_path.is_file():
        raise BenchBlocked(f'Specified local config file not found: {local_path}')
    if env_path.is_file():
        merged.update(parse_env_file(env_path))
    if local_path.is_file():
        merged.update(parse_env_file(local_path))
    merged.update(process_env)
    return merged


def resolve_namespace(env, override=None):
    """静态耗时测试专用命名空间，默认与原有聚合测试隔离，避免覆盖或冲突。"""
    value = (override or env.get('STATIC_BENCH_NAMESPACE') or 'gw-static').strip()
    if not re.fullmatch(r'[a-z][a-z0-9-]{1,18}', value) or value.endswith('-'):
        raise BenchBlocked('STATIC_BENCH_NAMESPACE must be 2–19 lowercase letters, digits or hyphens.')
    return value


def resolve_app_url(env, override=None):
    """解析 Model Tester 管理及直连基准地址。"""
    if override:
        return override.rstrip('/')
    if env.get('STATIC_BENCH_APP_URL'):
        return env['STATIC_BENCH_APP_URL'].rstrip('/')
    if env.get('QA_APP_URL'):
        return env['QA_APP_URL'].rstrip('/')
    if env.get('QA_IN_CONTAINER') == '1':
        return 'http://model-tester:8080'
    port = env.get('MODEL_TESTER_PORT') or '8081'
    return f'http://127.0.0.1:{port}'


def resolve_mock_base_url(env, override=None):
    """解析 AGIOne XAPI 可访问的 Model Tester Mock 入口地址（不含 /mocker）。

    静态耗时测试优先使用 STATIC_BENCH_MOCK_BASE_URL（建议直连高性能内网入口或 8081），
    未设置时回退到 MODEL_TESTER_MOCK_BASE_URL。
    """
    raw = (override or env.get('STATIC_BENCH_MOCK_BASE_URL') or env.get('MODEL_TESTER_MOCK_BASE_URL') or '').strip()
    url = raw.rstrip('/')
    if not url or '/mocker/' in url or url.endswith('/mocker'):
        raise BenchBlocked('Set STATIC_BENCH_MOCK_BASE_URL or MODEL_TESTER_MOCK_BASE_URL (origin before /mocker).')
    return url


def resolve_reports_dir(env, override=None):
    """静态耗时测试默认输出到独立子目录 reports/static-latency/，与原有聚合报告隔离。"""
    if override:
        return Path(override)
    if env.get('STATIC_BENCH_REPORTS'):
        return Path(env['STATIC_BENCH_REPORTS'])
    if env.get('QA_REPORTS'):
        return Path(env['QA_REPORTS']) / 'static-latency'
    if env.get('QA_IN_CONTAINER') == '1':
        return Path('/reports/static-latency')
    return repo_root() / 'reports' / 'static-latency'


def admin_headers(env):
    """构造 Model Tester 管理接口认证头。"""
    token = (env.get('MODEL_TESTER_ADMIN_TOKEN') or '').strip()
    return {'X-Model-Tester-Admin-Token': token} if token else {}


@dataclass(frozen=True)
class UnitPrice:
    """AGIOne Token 计费单价配置（单位：每百万 token）。"""
    input_per_mtok: Decimal
    output_per_mtok: Decimal

    def bill_config_json(self):
        inp = format(self.input_per_mtok, 'f')
        out = format(self.output_per_mtok, 'f')
        return (
            '{"price_compare_enabled":false,"token_billing":{"cache_enabled":false,'
            '"tier_enabled":false,"price_matrix":[{"conditions":{},"prices":'
            f'{{"input":{{"unit_price":{inp}}},"output":{{"unit_price":{out}}}}}'
            '}]},"websearch_billing":{"enabled":false}}'
        )


def resolve_unit_price(env):
    """读取静态耗时测试用的默认隔离测试单价，避免为几十个基准模型逐个配置环境变量。"""
    raw_in = (env.get('STATIC_BENCH_INPUT_PRICE_PER_MTOK') or '0.10').strip()
    raw_out = (env.get('STATIC_BENCH_OUTPUT_PRICE_PER_MTOK') or '0.20').strip()
    for label, raw in (('STATIC_BENCH_INPUT_PRICE_PER_MTOK', raw_in),
                       ('STATIC_BENCH_OUTPUT_PRICE_PER_MTOK', raw_out)):
        try:
            val = Decimal(raw)
        except InvalidOperation:
            raise BenchBlocked(f'Invalid decimal price for {label}: {raw}') from None
        if not re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,6})?', raw) or val <= 0:
            raise BenchBlocked(f'{label} must be a positive decimal with up to 6 fractional digits.')
    return UnitPrice(Decimal(raw_in), Decimal(raw_out))
