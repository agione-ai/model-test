#!/usr/bin/env python3
"""
AGIOne 5 个聚合模型路由策略测试与 Excel 报告生成脚本。

职责：
1. 读取本地 .env（凭据与定价）和 .local（网关与命名空间配置），同时支持宿主机直跑与 Docker qa 容器内运行。
2. 默认只读核验 Model Tester 夹具与目标 AGIOne 平台上已上架的 5 个聚合模型（传 --init-first 时可先自动初始化）。
3. 依次执行 5 种聚合模型路由策略的实测验证，并与 AGIOne Provider 调用明细逐批对账：
   - 1. 价格优先（routeStrategy=1）：验证低价权重 A 占比 > 50% 且 A > B >= C
   - 2. 成功率优先（routeStrategy=2）：传 --failure-contrast 时注入单次可恢复故障并验证恢复后低命中 B
   - 3. 体验优先（routeStrategy=3）：传 --experience-contrast 时先轮巡均衡预热再验证切换体验优先命中快模型 A
   - 4. 加权随机（routeStrategy=4）：验证命中方向满足 C > B > A
   - 5. 轮巡（routeStrategy=5）：验证整体分布均衡且相邻请求基本不重复
4. 将完整明细与汇总写入默认 reports/<run-id>/report.xlsx 及 report.json，并在终端输出 5 个策略的结论概述与报告路径。

常用示例：
  # 宿主机直接执行 5 策略基础跑测（需已先执行 init_platform_data.py 初始化资源）
  python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py --allow-paid-inference

  # 宿主机执行完整对照测试（含成功率故障注入对照 + 体验优先均衡预热专项）
  python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py \
      --allow-paid-inference --failure-contrast --experience-contrast

  # 一键先初始化数据与平台资源，再执行全量策略测试
  python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py \
      --init-first --allow-paid-inference --failure-contrast --experience-contrast

  # 通过 Docker qa 容器执行（默认挂载宿主机 reports/ 目录）
  docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa \
      run_aggregate_strategy_test.py --allow-paid-inference --failure-contrast --experience-contrast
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
from qa.provision import Provision
from qa.report import Report
from qa.runtime import (
    build_failure_contrast,
    default_reports_dir,
    load_runtime_env,
    run_strategy_suite,
    seed_environment,
)


def parse_args(argv=None):
    """解析 5 策略测试脚本命令行参数。"""
    parser = argparse.ArgumentParser(description='执行 5 个 AGIOne 聚合模型路由策略测试并生成 Excel 报告。')
    parser.add_argument('--allow-paid-inference', action='store_true',
                        help='显式确认允许消耗授权测试租户推理额度，向 Gateway 发送真实模型调用请求。')
    parser.add_argument('--samples', type=int, default=None, choices=range(6, 101), metavar='6..100',
                        help='统一指定每个策略的主测样本数（6~100）；未传时价格优先与加权随机默认 60，其余策略默认 30。')
    parser.add_argument('--failure-contrast', action='store_true',
                        help='为成功率优先启用单次可恢复故障对照（需在 .local 设置 AGIONE_ISOLATED_TEST=1）。')
    parser.add_argument('--experience-contrast', action='store_true',
                        help='为体验优先启用轮巡均衡预热（20/20/20）后再测快模型偏好（需 AGIONE_ISOLATED_TEST=1）。')
    parser.add_argument('--init-first', action='store_true',
                        help='测试前先执行一次夹具与 AGIOne 平台资源初始化；默认仅做只读核验。')
    parser.add_argument('--skip-mock-probe', action='store_true',
                        help='跳过前置 10 条 Mock JSON/SSE 冒烟检查以加速纯策略回归。')
    parser.add_argument('--env-file', default=None, help='凭据与定价文件路径（默认读取仓库根目录 .env）。')
    parser.add_argument('--local-file', default=None, help='部署与网关配置文件路径（默认读取仓库根目录 .local）。')
    parser.add_argument('--reports-dir', default=None, help='报告输出根目录（默认仓库根目录 reports/）。')
    return parser.parse_args(argv)


def run_strategy_tests(args, env, report):
    """执行 5 策略测试主流程：核验前置资源 -> 构造可选故障对照 -> 执行 5 策略并汇总。"""
    contrast = args.failure_contrast or env.get('AGIONE_ENABLE_FAILURE_CONTRAST') == '1'
    if (contrast or args.experience_contrast) and env.get('AGIONE_ISOLATED_TEST') != '1':
        raise Blocked('Contrast scenarios require AGIONE_ISOLATED_TEST=1 on isolated fixtures.')
    if not args.allow_paid_inference:
        raise Blocked('Review the configured prices and pass --allow-paid-inference to send Gateway requests.')

    # 仅在写入/故障注入/体验专项需要独占夹具或资源时申请写锁，其余场景可共享读锁。
    needs_write_lock = args.init_first or contrast or args.experience_contrast
    lock_ctx = run_lock(env, exclusive=needs_write_lock) if env.get('QA_IN_CONTAINER') == '1' else nullcontext()
    with lock_ctx:
        # 步骤 1：校验（或按 --init-first 初始化）Model Tester 聚合夹具。
        fixture_mode = 'apply' if args.init_first else 'verify'
        db = seed_environment(env, report, fixture_mode, probe=not args.skip_mock_probe)

        # 步骤 2：校验 AGIOne 凭据并获取目标命名空间下的 5 个聚合模型与 3 个直连模型主键。
        api = Gateway(env, require_inference=True)
        # 默认以只读方式核验已有平台资源，不修改基线配置；传 --init-first 时允许自动创建缺失资源。
        manager = Provision(api, env, report.add, read_only=not args.init_first)
        report.namespace = manager.ns
        aggregates, children = manager.run()
        # 体验专项需创建本轮独立的临时实验聚合模型（不改动基线模型），核验完成后再放开写权限。
        if args.experience_contrast:
            manager.read_only = False

        # 步骤 3：按需准备成功率故障注入器（自动适配容器 SQLite 与宿主机 HTTP 管理接口）。
        fault = build_failure_contrast(env, db) if contrast else None

        # 步骤 4：依次执行 5 种聚合策略测试并与 Provider 调用明细对账。
        run_strategy_suite(
            api,
            manager,
            aggregates,
            children,
            samples=args.samples,
            fault=fault,
            experience_contrast=args.experience_contrast,
            report=report,
        )


def main(argv=None):
    """命令行入口：加载配置、执行 5 策略测试、生成 Excel/JSON 报告并在终端输出结论概述。"""
    args = parse_args(argv)
    os.umask(0o027)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        env = load_runtime_env(env_file=args.env_file, local_file=args.local_file)
    except Blocked as exc:
        print(f'[BLOCKED] 配置加载失败: {exc}', file=sys.stderr)
        return 2

    reports_dir = default_reports_dir(env, args.reports_dir)
    report = Report(reports_dir, strategy_run=True)
    try:
        run_strategy_tests(args, env, report)
    except Blocked as exc:
        report.add('执行', '前置或冲突', 'BLOCKED', str(exc))
    except KeyboardInterrupt:
        report.add('执行', '中止', 'FAIL', 'Strategy test interrupted; check fixture recovery state before retrying.')
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report.add('执行', '任务失败', 'FAIL', type(exc).__name__)
    finally:
        # finish() 会生成 report.json / report.xlsx 并在终端打印 5 策略结论概述及详细存放路径。
        code = report.finish()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
