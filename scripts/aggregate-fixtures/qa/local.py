"""Local runtime startup, SQLite fixture migration and reversible failure contrast."""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import time
import json
from urllib.request import Request

from fixture_db import FIXTURES, FixtureConflict, bucket, update_fixtures
from .client import Blocked, OPENER
from .probes import actual_routes, invoke, metrics, mock_smoke


def local_database(env):
    db = Path(env.get('QA_DB','/data/benchmark.db'))
    if db != Path('/data/benchmark.db') or not db.with_name('.model-tester-volume').is_file():
        raise Blocked('Use the isolated Compose data mount; refusing to write a sample or arbitrary database.')
    return db


@contextmanager
def database_owner(db):
    # QA 以 root 写入宿主机报告；SQLite 写事务应与应用保持同一个所有者，
    # 避免中断后留下应用无法处理的 journal、WAL 或恢复标记。
    if os.geteuid() != 0:
        yield
        return
    st = db.parent.stat()
    group, user = os.getegid(), os.geteuid()
    os.setegid(st.st_gid)
    try:
        os.seteuid(st.st_uid)
        try:
            yield
        finally:
            os.seteuid(user)
    finally:
        os.setegid(group)


ADMIN_TOKEN_HEADER = 'X-Model-Tester-Admin-Token'


def admin_headers(env=None):
    """按配置构造 Model Tester 管理接口鉴权头；未配置令牌时返回空字典。"""
    source = os.environ if env is None else env
    token = (source.get('MODEL_TESTER_ADMIN_TOKEN') or '').strip()
    return {ADMIN_TOKEN_HEADER: token} if token else {}


def wait_ready(app, env=None):
    headers = admin_headers(env)
    for tries in range(30):
        try:
            for route in ('/','/api/mockers'):
                # 仅对管理 API 携带管理令牌，避免向非管理路径透传敏感请求头。
                req = Request(app + route, headers=headers if route.startswith('/api') else {})
                with OPENER.open(req, timeout=2) as response:
                    if response.status!=200:
                        raise OSError('not ready')
            return
        except OSError:
            time.sleep(1)
    raise Blocked('Model Tester did not become ready; check Compose and Flyway logs.')


def seed(env, report, mode, probe=True):
    db = local_database(env)
    app = env.get('QA_APP_URL','http://model-tester:8080').rstrip('/')
    wait_ready(app, env)
    try:
        with database_owner(db):
            data = update_fixtures(db,mode)
            if mode in ('apply','verify'):
                update_fixtures(db,'verify')
    except FixtureConflict as exc:
        report.add('SQLite',exc.code,'BLOCKED',str(exc))
        raise Blocked('SQLite fixture conflict; dependent operations stopped.') from None
    except (OSError,sqlite3.Error,ValueError) as exc:
        raise Blocked(f'SQLite fixture check failed: {type(exc).__name__}.') from None
    for code in data['created_codes']:
        report.add('SQLite',code,'PASS',f'CREATED mocker_code={code}.')
    for code in data['matched_codes']:
        report.add('SQLite',code,'PASS',f'SKIPPED_EXISTING mocker_code={code}: matching configuration.')
    if mode not in ('apply','verify'):
        report.add('SQLite',mode,'PASS',f"Matched {data['matched']}; missing {data['missing']}; removed {data['removed']}.")
    elif probe and not mock_smoke(app,FIXTURES,report.add):
        raise Blocked('One or more required Mock responses did not pass.')
    return db


def set_outcome(db, expected, target):
    with closing(sqlite3.connect(db.as_uri()+'?mode=rw',uri=True,timeout=5)) as con, con:
        con.execute('BEGIN IMMEDIATE')
        r = con.execute('SELECT model, first_token_latency_json FROM model_mocker WHERE mocker_code=?',('91002',)).fetchone()
        if r != ('agg-slow-first',expected):
            raise Blocked('Fixture B changed; compare-and-set was refused.')
        con.execute('UPDATE model_mocker SET first_token_latency_json=? WHERE mocker_code=?',(target,'91002'))


@contextmanager
def inject_once(db):
    # 先保存本轮恢复意图；进程正常结束或收到 SIGTERM 时会恢复，不静默改写第三方改动。
    old,error = bucket(650),bucket(650,True)
    journal = db.with_name('.fixture-failure-intent')
    with journal.open('x') as mark:
        mark.write('91002 first_token_latency_json\n')
        mark.flush()
        os.fsync(mark.fileno())
    injected = False
    try:
        set_outcome(db,old,error)
        injected = True
        yield
    finally:
        if injected:
            set_outcome(db,error,old)
        journal.unlink()


def recover(db):
    journal = db.with_name('.fixture-failure-intent')
    if not journal.exists():
        return False
    if journal.read_text() != '91002 first_token_latency_json\n':
        raise Blocked('Unexpected recovery journal; no SQLite changes made.')
    try:
        set_outcome(db,bucket(650,True),bucket(650))
    except Blocked:
        set_outcome(db,bucket(650),bucket(650))
    journal.unlink()
    return True


def mock_errors(app, env=None):
    req = Request(app+'/api/mocker-monitor/overview?minutes=30&model=agg-slow-first', headers=admin_headers(env))
    with OPENER.open(req, timeout=5) as response:
        doc = json.loads(response.read(2*1024*1024))
    return int(doc['data']['totals']['errorCount'])


def failure_contrast(db, app, env=None):
    def inject(api, model, ident, hour, before, add):
        auth = {**api.headers,'Authorization':'Bearer '+api.model_key}
        latest = before
        has_failure = False
        errors_before = mock_errors(app, env)
        try:
            with database_owner(db), inject_once(db):
                for index in range(1,9):
                    p = invoke(api.inference,model,False,auth)
                    add('成功率故障注入',f'请求 {index:02}','PASS' if p['http']==200 else 'FAIL',
                        '故障注入请求，不计入策略主样本。',
                        kind='call', primary=False, model=model, candidate=p['hit'], **metrics(p))
                    for _ in range(4):
                        delta = mock_errors(app, env)-errors_before
                        if delta:
                            break
                        time.sleep(0.12)
                    if delta == 1:
                        has_failure = True
                        add('成功率故障注入','Mock B 上游错误','PASS',
                            'One new B error observed in the isolated Mock monitor during the serial Gateway batch.')
                        break
                    if delta != 0:
                        raise Blocked('Mock error counter changed unexpectedly; other traffic or rolling window interfered.')
        finally:
            add('成功率故障注入','恢复夹具 B','PASS' if not db.with_name('.fixture-failure-intent').exists() else 'FAIL',
                'Compare-and-set recovery; check run evidence before retrying.')
        if not has_failure:
            raise Blocked('No isolated B error observed; no success-rate pass is claimed.')
        latest = actual_routes(api,ident,hour)
        if len(latest)-len(before) != index:
            raise Blocked('Provider did not reconcile all fault-injection Gateway calls before the next phase.')
        return latest
    return inject
