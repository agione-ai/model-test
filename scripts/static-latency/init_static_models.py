#!/usr/bin/env python3
"""
AGIOne 网关静态耗时及占比测试 —— 独立测试模型初始化脚本（与原有 91xxx 聚合策略测试完全隔离）。

职责：
1. 在 Model Tester 中按 92xxx 独立号段幂等创建静态基准 Mock（0ms 多协议 / 0ms 高频 200 帧 / 固定 1s/5s / 0ms 必败模型）。
2. 在 AGIOne 平台按独立命名空间（默认 gw-static）幂等创建各场景直连单模型（免费/收费/多协议/多帧/工具/固定基线）
   及聚合模型（5 大策略 0ms + Failover 0ms + 固定 1s 聚合）。
3. 导出初始化核验报告至 reports/static-latency/<run-id>/。

常用示例：
  # 仅初始化并校验本地 92xxx 静态基准 Mock（不访问 AGIOne）
  python3 scripts/static-latency/init_static_models.py --mock-only

  # 初始化 92xxx Mock + 在 AGIOne 自动创建 core 档位全部单模型与聚合模型
  python3 scripts/static-latency/init_static_models.py --profile core

  # 只读核对现有静态测试资源，不做任何写入
  python3 scripts/static-latency/init_static_models.py --verify-existing

  # 停测后清理 92xxx 静态基准 Mock（不影响 0001~0014 内置模拟器及 91001~91005 聚合夹具）
  python3 scripts/static-latency/init_static_models.py --action rollback --confirm-unused-mockers --mock-only
"""
import argparse
import os
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from slbench.config import (
    BenchBlocked,
    load_env,
    resolve_app_url,
    resolve_namespace,
    resolve_reports_dir,
)
from slbench.gateway import AgioneClient
from slbench.mocker_sync import sync_static_mockers
from slbench.provisioner import StaticModelProvisioner
from slbench.report import StaticLatencyReport


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='初始化 AGIOne 网关静态耗时评估专用测试模型（92xxx 独立号段）。')
    parser.add_argument('--profile', choices=('quick', 'core', 'full'), default='core',
                        help='模型集合档位：quick(快速) / core(默认核心全场景) / full(含多模态与 5s 基线)。')
    parser.add_argument('--action', choices=('apply', 'verify', 'rollback'), default='apply',
                        help='92xxx Mock 同步动作，默认 apply。')
    parser.add_argument('--mock-only', action='store_true',
                        help='仅同步本地 Model Tester 的 92xxx 静态 Mock，不访问 AGIOne。')
    parser.add_argument('--verify-existing', action='store_true',
                        help='只读核对模式：禁止创建或删除任何 Mock 与 AGIOne 资源。')
    parser.add_argument('--confirm-unused-mockers', action='store_true',
                        help='执行 --action rollback 删除 92xxx Mock 前的显式确认。')
    parser.add_argument('--namespace', default=None, help='AGIOne 独立资源命名空间（默认 gw-static）。')
    parser.add_argument('--app-url', default=None, help='Model Tester 管理地址（默认 http://127.0.0.1:8081）。')
    parser.add_argument('--mock-base-url', default=None, help='AGIOne 可访问的 Mock 基址（不含 /mocker）。')
    parser.add_argument('--env-file', default=None, help='AGIOne 凭据文件路径（默认仓库根目录 .env）。')
    parser.add_argument('--local-file', default=None, help='部署配置文件路径（默认仓库根目录 .local）。')
    parser.add_argument('--reports-dir', default=None, help='报告输出根目录（默认 reports/static-latency/）。')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    os.umask(0o027)
    try:
        env = load_env(env_file=args.env_file, local_file=args.local_file)
        ns = resolve_namespace(env, args.namespace)
        app_url = resolve_app_url(env, args.app_url)
    except BenchBlocked as exc:
        print(f'[BLOCKED] 配置加载失败: {exc}', file=sys.stderr)
        return 2

    report = StaticLatencyReport(
        resolve_reports_dir(env, args.reports_dir),
        namespace=ns,
        profile=args.profile,
        report_kind='init',
    )
    try:
        mode = 'verify' if (args.verify_existing and args.action == 'apply') else args.action
        if args.verify_existing and mode in ('apply', 'rollback'):
            raise BenchBlocked('--verify-existing forbids write or delete operations.')
        if mode == 'rollback' and not args.confirm_unused_mockers:
            raise BenchBlocked('Pass --confirm-unused-mockers after confirming no AGIOne model still references 92xxx.')

        # 步骤 1：幂等同步 Model Tester 92xxx 静态基准 Mock。
        sync_static_mockers(app_url, env, profile=args.profile, action=mode, record=report.add_check)

        if not args.mock_only and mode != 'rollback':
            # 步骤 2：按依赖顺序在 AGIOne 创建或核验各场景单模型与聚合模型。
            client = AgioneClient(env, require_inference=False)
            provisioner = StaticModelProvisioner(
                client,
                env,
                report.add_check,
                namespace=ns,
                mock_base_url=args.mock_base_url,
                read_only=args.verify_existing,
            )
            provisioner.run(profile=args.profile)
    except BenchBlocked as exc:
        report.add_check('执行', '前置或冲突', 'BLOCKED', str(exc))
    except KeyboardInterrupt:
        report.add_check('执行', '中止', 'FAIL', 'Initialization interrupted by user.')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report.add_check('执行', '异常失败', 'FAIL', f'{type(exc).__name__}: {exc}')
    finally:
        code = report.finish()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
