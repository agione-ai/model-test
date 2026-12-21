#!/usr/bin/env python3
"""
Model Tester 聚合测试数据与目标 AGIOne 平台资源初始化脚本。

职责：
1. 读取本地 .env（凭据与定价）和 .local（部署地址与网关参数），同时兼容宿主机直跑与 Docker qa 容器内运行。
2. 初始化并校验 Model Tester 的 5 个聚合测试 Mock 夹具（91001~91005），并执行 10 条 JSON/SSE 冒烟验证。
3. 自动在目标 AGIOne 平台按依赖顺序幂等创建或复用全部 15 个资源：
   - 模型作者（未填纯数字 ID 时按 authorUid 查找，不存在自动创建）
   - 元模型（<namespace>-agg-chat-v1）
   - 模型源（<namespace>-mocker）
   - 3 个固定 Endpoint（91001 / 91002 / 91003）
   - Provider 上游 Credential 与 3 条 Endpoint Binding
   - 3 个私有直连子模型（A/B/C）
   - 5 个私有手工聚合模型（价格优先 / 成功率优先 / 体验优先 / 加权随机 / 轮巡）
4. 输出初始化核验报告到默认 reports/<run-id>/ 目录（包含 report.xlsx 与 report.json）。

常用示例：
  # 宿主机直接初始化（同时初始化 Mock 夹具 + 自动创建 AGIOne 全部资源）
  python3 scripts/aggregate-fixtures/init_platform_data.py

  # 仅初始化并验证本地 Model Tester Mock 夹具，不访问 AGIOne
  python3 scripts/aggregate-fixtures/init_platform_data.py --mock-only

  # 只读核对现有夹具与 AGIOne 资源，不做任何写入
  python3 scripts/aggregate-fixtures/init_platform_data.py --verify-existing

  # 通过 Docker qa 容器执行（兼容无宿主机 Python 依赖环境）
  docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa init_platform_data.py
"""
import argparse
from contextlib import nullcontext
import os
from pathlib import Path
import signal
import sys

# 确保从任意工作目录直接执行脚本时都能导入同级 fixture_db 与 qa 包。
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from qa.__main__ import interrupt, run_lock
from qa.client import Blocked, Gateway
from qa.local import database_owner, local_database, recover
from qa.provision import Provision
from qa.report import Report
from qa.runtime import default_reports_dir, load_runtime_env, seed_environment


def parse_args(argv=None):
    """解析初始化脚本命令行参数。"""
    parser = argparse.ArgumentParser(description='初始化 Model Tester 夹具并自动在目标 AGIOne 平台创建测试资源。')
    parser.add_argument('--action', choices=('apply', 'verify', 'plan', 'rollback', 'recover'), default='apply',
                        help='本地 Mock 夹具操作模式，默认 apply（幂等写入并核验）。')
    parser.add_argument('--mock-only', action='store_true',
                        help='仅初始化并验证 Model Tester 夹具，不创建或访问 AGIOne 平台资源。')
    parser.add_argument('--verify-existing', action='store_true',
                        help='只读核对模式：仅校验夹具和 AGIOne 存量资源，禁止任何写入操作。')
    parser.add_argument('--confirm-unused-fixtures', action='store_true',
                        help='执行 --action rollback 删除 91001~91005 夹具前的显式确认。')
    parser.add_argument('--env-file', default=None, help='凭据与定价文件路径（默认读取仓库根目录 .env）。')
    parser.add_argument('--local-file', default=None, help='部署与网关配置文件路径（默认读取仓库根目录 .local）。')
    parser.add_argument('--reports-dir', default=None, help='报告输出根目录（默认仓库根目录 reports/）。')
    return parser.parse_args(argv)


def run_initialization(args, env, report):
    """执行数据初始化主流程：本地夹具初始化 -> AGIOne 平台 15 个资源自动创建/复用。"""
    # 容器内共享卷需加文件锁避免并发写 SQLite；宿主机 HTTP 模式走无锁上下文。
    lock_ctx = run_lock(env, exclusive=not args.verify_existing) if env.get('QA_IN_CONTAINER') == '1' else nullcontext()
    with lock_ctx:
        # 场景 1：恢复异常中断遗留的夹具 B 故障注入标记。
        if args.action == 'recover':
            if args.verify_existing:
                raise Blocked('Recovery requires an exclusive write run.')
            if env.get('QA_IN_CONTAINER') != '1':
                raise Blocked('SQLite crash recovery only applies inside the qa container volume.')
            db = local_database(env)
            with database_owner(db):
                changed = recover(db)
            report.add('SQLite', '恢复夹具 B', 'PASS',
                       'Interrupted failure injection restored.' if changed else 'No recovery needed.')
            return {}, {}

        # 场景 2：确定本地 Mock 夹具同步模式并拦截非法只读写操作。
        mode = 'verify' if (args.verify_existing and args.action == 'apply') else args.action
        if args.verify_existing and mode in ('apply', 'rollback'):
            raise Blocked('--verify-existing does not permit writing or deleting Mock fixtures.')
        if mode == 'rollback' and not args.confirm_unused_fixtures:
            raise Blocked('Confirm test traffic is stopped and no published models reference these fixtures; '
                          'use --confirm-unused-fixtures.')

        # 步骤 1：初始化并校验 Model Tester 的 5 个聚合夹具（91001~91005）+ 10 条 Mock JSON/SSE 校验。
        seed_environment(env, report, mode, probe=True)
        if args.mock_only or mode in ('plan', 'rollback'):
            return {}, {}

        # 步骤 2：连接目标 AGIOne 网关（初始化不发送模型推理请求，不要求 Model API Key）。
        api = Gateway(env, require_inference=False)
        manager = Provision(api, env, report.add, read_only=args.verify_existing)
        report.namespace = manager.ns

        # 步骤 3：按依赖顺序幂等创建/复用全部 AGIOne 资源（作者 -> 元模型 -> 模型源 -> Endpoint -> Binding -> 直连 -> 聚合）。
        return manager.run()


def main(argv=None):
    """命令行入口：加载配置、执行初始化并输出报告与退出码（0=通过，1=失败，2=阻塞/冲突）。"""
    args = parse_args(argv)
    os.umask(0o027)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        env = load_runtime_env(env_file=args.env_file, local_file=args.local_file)
    except Blocked as exc:
        print(f'[BLOCKED] 配置加载失败: {exc}', file=sys.stderr)
        return 2

    reports_dir = default_reports_dir(env, args.reports_dir)
    report = Report(reports_dir, strategy_run=False)
    try:
        run_initialization(args, env, report)
    except Blocked as exc:
        report.add('执行', '前置或冲突', 'BLOCKED', str(exc))
    except KeyboardInterrupt:
        report.add('执行', '中止', 'FAIL', 'Initialization interrupted; check resource state before retrying.')
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report.add('执行', '任务失败', 'FAIL', type(exc).__name__)
    finally:
        code = report.finish()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
