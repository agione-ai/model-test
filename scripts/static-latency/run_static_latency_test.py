#!/usr/bin/env python3
"""
AGIOne 网关静态耗时及占比评估 —— 独立测试执行与报告生成脚本（与原有聚合策略测试完全隔离）。

职责：
1. Stage 0：测量客户端 -> Mocker 与客户端 -> AGIOne 网络 RTT，校准纯网关开销基线。
2. Stage 1：自动执行连接池与路由缓存预热，记录冷启动首包但不污染稳态样本。
3. Stage 2：成对执行 Direct Mocker vs Via AGIOne（多协议 / 免费vs收费 / 大报文 / 200帧突发 / ToolCall / 固定1s与5s占比）。
4. Stage 3：测试 5 种聚合策略与 Failover 聚合，计算聚合相对单模型的额外耗时并与 AGIOne 调用观测三点对账。
5. Stage 4：执行梯度并发压测（默认 1,10,30），输出 QPS、ΔE2E P50/P99、P99 膨胀倍率及真实模型占比推算表。
6. 导出多 Sheet Excel 报告与 JSON 报告至 reports/static-latency/<run-id>/。

常用示例：
  # 仅在本地对 Model Tester 92xxx 执行直连基线自测（无需 AGIOne 凭据）
  python3 scripts/static-latency/run_static_latency_test.py --direct-only --init-first --profile quick --samples 20

  # 执行 AGIOne 全场景静态耗时与占比评估（需已先执行 init_static_models.py 或加 --init-first）
  python3 scripts/static-latency/run_static_latency_test.py \
      --allow-paid-inference --profile core --samples 50 --concurrency 1,10,30

  # 通过 Docker qa 容器执行（自动生成 Excel 报告至宿主机 reports/static-latency/）
  docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa \
      static-latency/run_static_latency_test.py --allow-paid-inference --profile core --samples 50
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
from slbench.runner import StaticLatencyRunner


def parse_concurrency(raw):
    values = []
    for part in raw.split(','):
        text = part.strip()
        if not text:
            continue
        val = int(text)
        if val < 1 or val > 500:
            raise argparse.ArgumentTypeError('Concurrency values must be in 1..500.')
        values.append(val)
    if not values:
        raise argparse.ArgumentTypeError('Provide at least one concurrency level.')
    return tuple(values)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='执行 AGIOne 网关静态耗时及占比独立评估并导出 Excel/JSON 报告。')
    parser.add_argument('--profile', choices=('quick', 'core', 'full'), default='core',
                        help='测试档位：quick / core(默认) / full。')
    parser.add_argument('--allow-paid-inference', action='store_true',
                        help='显式确认允许向目标 AGIOne 网关发起测试租户模型调用。')
    parser.add_argument('--direct-only', action='store_true',
                        help='仅对本地 Model Tester 92xxx 执行直连基准与 Server-Timing 校验，不调用 AGIOne。')
    parser.add_argument('--init-first', action='store_true',
                        help='测试前自动执行一次 92xxx Mock 及 AGIOne 测试模型初始化；默认只读核验。')
    parser.add_argument('--samples', type=int, default=30,
                        help='每个 0ms 静态场景的稳态采样次数（默认 30，正式评估建议 50~100）。')
    parser.add_argument('--fixed-samples', type=int, default=10,
                        help='固定耗时对照场景（1s/5s）的采样次数（默认 10）。')
    parser.add_argument('--warmup', type=int, default=5,
                        help='每个场景正式计时前的预热请求数（默认 5）。')
    parser.add_argument('--scenario-concurrency', type=int, default=1,
                        help='全场景统一压测并发度（例如 10 / 50 / 100；默认 1 表示单路静态基线）。')
    parser.add_argument('--run-tag', default='',
                        help='可选报告目录标签（如 c10 / c50 / c100；未传且 scenario-concurrency>1 时自动按并发度命名）。')
    parser.add_argument('--concurrency', type=parse_concurrency, default=(1, 10, 30),
                        help='梯度并发压测档位，逗号分隔（默认 1,10,30）。')
    parser.add_argument('--gw-to-mocker-rtt-ms', type=float, default=None,
                        help='已知的 AGIOne 到 Mocker 内网单跳 RTT（ms），用于扣除网络基线计算纯网关耗时。')
    parser.add_argument('--namespace', default=None, help='AGIOne 独立资源命名空间（默认 gw-static）。')
    parser.add_argument('--app-url', default=None, help='Model Tester 直连地址（默认 http://127.0.0.1:8081）。')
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

    run_tag = args.run_tag.strip() or (f'c{args.scenario_concurrency}' if args.scenario_concurrency > 1 else '')
    report = StaticLatencyReport(
        resolve_reports_dir(env, args.reports_dir),
        namespace=ns,
        profile=args.profile,
        report_kind='bench',
        run_tag=run_tag,
    )
    try:
        if not args.direct_only and not args.allow_paid_inference:
            raise BenchBlocked('Pass --allow-paid-inference to run against AGIOne, or --direct-only for local Mocker baseline.')

        # 步骤 1：核验（或按 --init-first 自动创建）92xxx 静态基准 Mock。
        sync_static_mockers(
            app_url,
            env,
            profile=args.profile,
            action='apply' if args.init_first else 'verify',
            record=report.add_check,
        )

        # 步骤 2：非 direct-only 时核验（或创建）AGIOne 静态测试单模型与聚合模型。
        client = None
        inventory = None
        if not args.direct_only:
            client = AgioneClient(env, require_inference=True)
            provisioner = StaticModelProvisioner(
                client,
                env,
                report.add_check,
                namespace=ns,
                mock_base_url=args.mock_base_url,
                read_only=not args.init_first,
            )
            inventory = provisioner.run(profile=args.profile)

        # 步骤 3：执行五阶段静态耗时与占比测试。
        gw_to_mocker_rtt = args.gw_to_mocker_rtt_ms
        if gw_to_mocker_rtt is None:
            gw_to_mocker_rtt = float(env.get('STATIC_BENCH_GW_TO_MOCKER_RTT_MS') or 0.0)

        runner = StaticLatencyRunner(
            app_url=app_url,
            client=client,
            inventory=inventory,
            env=env,
            samples=args.samples,
            fixed_samples=args.fixed_samples,
            warmup=args.warmup,
            scenario_concurrency=args.scenario_concurrency,
            concurrency_levels=args.concurrency,
            direct_only=args.direct_only,
            extra_gw_mocker_rtt_ms=gw_to_mocker_rtt,
        )
        result = runner.run(profile=args.profile)
        report.set_benchmark(result)
    except BenchBlocked as exc:
        report.add_check('执行', '前置或冲突', 'BLOCKED', str(exc))
    except KeyboardInterrupt:
        report.add_check('执行', '中止', 'FAIL', 'Benchmark interrupted by user.')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report.add_check('执行', '异常失败', 'FAIL', f'{type(exc).__name__}: {exc}')
    finally:
        code = report.finish()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
