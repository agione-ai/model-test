"""静态耗时与占比评估报告生成器：支持 JSON、多 Sheet Excel 与终端结构化结论表。"""
from datetime import datetime
import json
from pathlib import Path
import secrets
from zoneinfo import ZoneInfo

from .html_report import write_html_report

TZ = ZoneInfo('Asia/Shanghai')


def _fmt(val, suffix=''):
    if val is None:
        return '-'
    return f'{val}{suffix}'


class StaticLatencyReport:
    """收集初始化核验记录、静态耗时评估结果并导出 report.json / report.html / report.xlsx。"""

    def __init__(self, reports_root, *, namespace='', profile='core', report_kind='bench', run_tag=''):
        prefix = 'init-' if report_kind == 'init' else 'bench-'
        tag_part = f'{run_tag}-' if run_tag else ''
        self.report_kind = report_kind
        self.run_id = prefix + tag_part + datetime.now(TZ).strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(4)
        self.out_dir = Path(reports_root) / self.run_id
        self.namespace = namespace
        self.profile = profile
        self.checks = []
        self.benchmark = None

    def add_check(self, stage, target, status, detail):
        self.checks.append({
            'time': datetime.now(TZ).isoformat(timespec='seconds'),
            'stage': stage,
            'target': target,
            'status': status,
            'detail': detail,
        })

    def set_benchmark(self, benchmark_data):
        self.benchmark = benchmark_data

    def exit_code(self):
        statuses = {c['status'] for c in self.checks}
        if 'BLOCKED' in statuses:
            return 2
        if 'FAIL' in statuses:
            return 1
        if self.benchmark:
            for sc in self.benchmark.get('scenarios') or []:
                for side in ('direct', 'gateway'):
                    stats = sc.get(side)
                    if stats and stats.get('successRatePct', 100.0) < 95.0:
                        return 1
        return 0

    def finish(self):
        """落盘 JSON / Excel 报告并在终端打印关键耗时与占比结论摘要。"""
        self.out_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            'runId': self.run_id,
            'reportKind': self.report_kind,
            'generatedAt': datetime.now(TZ).isoformat(timespec='seconds'),
            'namespace': self.namespace,
            'profile': self.profile,
            'checks': self.checks,
            'benchmark': self.benchmark,
        }
        json_path = self.out_dir / 'report.json'
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')

        html_path = write_html_report(self.out_dir / 'report.html', payload)
        xlsx_path = self.out_dir / 'report.xlsx'
        excel_written = self._write_excel(xlsx_path, payload)
        self._print_terminal_summary(json_path, html_path, xlsx_path if excel_written else None)
        return self.exit_code()

    def _write_excel(self, xlsx_path, payload):
        return write_excel_report(xlsx_path, payload)

    def _print_terminal_summary(self, json_path, html_path, xlsx_path):
        print('\n================ AGIOne 网关静态耗时及占比评估概述 ================')
        sc_c = (self.benchmark or {}).get('scenarioConcurrency', 1)
        print(f'运行 ID: {self.run_id} | 命名空间: {self.namespace or "-"} | 档位: {self.profile} | 场景并发: C={sc_c}')
        if self.benchmark:
            cal = self.benchmark.get('calibration') or {}
            print(
                f'网络校准 RTT(ms): Client->Mocker={_fmt(cal.get("clientToMockerRttMs"))} | '
                f'Client->GW={_fmt(cal.get("clientToGatewayRttMs"))} | '
                f'GW->Mocker={_fmt(cal.get("gatewayToMockerRttMs"))} | '
                f'估算额外网络基线={_fmt(cal.get("estimatedExtraNetworkRttMs"))}'
            )
            print('--- 核心场景结果 ---')
            for sc in self.benchmark.get('scenarios') or []:
                d = sc.get('direct') or {}
                g = sc.get('gateway')
                ov = sc.get('overhead') or {}
                if g:
                    print(
                        f"- {sc['title']} ({sc['scenarioId']}): "
                        f"直连E2E P50={_fmt((d.get('e2e') or {}).get('p50'), 'ms')} | "
                        f"网关E2E P50={_fmt((g.get('e2e') or {}).get('p50'), 'ms')} | "
                        f"ΔTTFT P50={_fmt(ov.get('deltaTtftP50Ms'), 'ms')} | "
                        f"ΔE2E P50={_fmt(ov.get('deltaE2eP50Ms'), 'ms')} (P99={_fmt(ov.get('deltaE2eP99Ms'), 'ms')}) | "
                        f"QPS={_fmt(g.get('qps'))} | "
                        f"实测占比={_fmt(ov.get('measuredE2eRatioPct'), '%')} | "
                        f"成功率={_fmt(g.get('successRatePct'), '%')}"
                    )
                else:
                    print(
                        f"- [Direct-Only] {sc['title']} ({sc['scenarioId']}): "
                        f"TTFT P50={_fmt((d.get('ttft') or {}).get('p50'), 'ms')} | "
                        f"E2E P50={_fmt((d.get('e2e') or {}).get('p50'), 'ms')} | "
                        f"Mocker Server P50={_fmt(d.get('mockerServerP50'), 'ms')} | "
                        f"复用率={_fmt(d.get('connectionReusedPct'), '%')}"
                    )
            if self.benchmark.get('concurrency'):
                print('--- 并发拐点摘要 ---')
                for item in self.benchmark['concurrency']:
                    g = item.get('gateway') or item.get('direct') or {}
                    ov = item.get('overhead') or {}
                    print(
                        f"- {item['label']} C={item['concurrency']}: "
                        f"QPS={_fmt(g.get('qps'))} | E2E P50={_fmt((g.get('e2e') or {}).get('p50'), 'ms')} | "
                        f"P99={_fmt((g.get('e2e') or {}).get('p99'), 'ms')} | "
                        f"ΔE2E P50={_fmt(ov.get('deltaE2eP50Ms'), 'ms')} | "
                        f"P99膨胀={_fmt(item.get('p99InflationRatio'), 'x')}"
                    )
        else:
            for chk in self.checks:
                print(f"- [{chk['status']}] {chk['stage']} | {chk['target']}: {chk['detail']}")
        print('-------------------------------------------------------------------')
        print(f'HTML 报告:  {html_path}')
        print(f'JSON 报告:  {json_path}')
        if xlsx_path:
            print(f'Excel 报告: {xlsx_path}')
        else:
            print('Excel 报告: 未生成（宿主机未安装 XlsxWriter，可通过 qa 容器运行生成 Excel）')
        print('===================================================================\n')


def write_excel_report(xlsx_path, payload):
    """按运行类型生成结构清晰的 Excel 工作簿（纯初始化只输出初始化页，压测运行输出全部 6 张评估表）。"""
    try:
        import xlsxwriter
    except ImportError:
        return False

    wb = xlsxwriter.Workbook(str(xlsx_path))
    hdr = wb.add_format({'bold': True, 'bg_color': '#1F4E78', 'font_color': '#FFFFFF', 'border': 1, 'valign': 'vcenter'})
    cell = wb.add_format({'border': 1, 'valign': 'vcenter'})
    num = wb.add_format({'border': 1, 'num_format': '0.00', 'valign': 'vcenter'})
    note_fmt = wb.add_format({'italic': True, 'font_color': '#64748B', 'border': 1})

    benchmark = payload.get('benchmark')
    checks = payload.get('checks') or []

    # 仅执行数据初始化（未发起压测）时，不生成 5 张空压测 Sheet，避免误解为空报告。
    if not benchmark:
        ws_sum = wb.add_worksheet('初始化总览')
        ws_sum.freeze_panes(1, 0)
        ws_sum.write_row(0, 0, ['汇总项', '数值 / 说明'], hdr)
        created_cnt = sum(1 for c in checks if 'CREATED' in str(c.get('detail', '')))
        reused_cnt = sum(1 for c in checks if 'SKIPPED_EXISTING' in str(c.get('detail', '')))
        skipped_cnt = sum(1 for c in checks if c.get('status') == 'SKIPPED')
        blocked_cnt = sum(1 for c in checks if c.get('status') in ('BLOCKED', 'FAIL'))
        summary_rows = [
            ('运行 ID', payload.get('runId', '-')),
            ('生成时间', payload.get('generatedAt', '-')),
            ('命名空间', payload.get('namespace', '-')),
            ('模型档位', payload.get('profile', '-')),
            ('报告类型', '仅模型与平台资源初始化（未执行压测；压测报告请查看 bench-* 目录）'),
            ('新创建资源数 (CREATED)', created_cnt),
            ('已存在复用数 (SKIPPED_EXISTING)', reused_cnt),
            ('可选跳过数 (SKIPPED)', skipped_cnt),
            ('阻塞 / 失败数 (BLOCKED/FAIL)', blocked_cnt),
            ('总检查条数', len(checks)),
        ]
        for idx, (k, v) in enumerate(summary_rows, start=1):
            ws_sum.write(idx, 0, k, cell)
            ws_sum.write(idx, 1, v, cell)
        ws_sum.set_column(0, 0, 32)
        ws_sum.set_column(1, 1, 68)

        ws_chk = wb.add_worksheet('初始化与检查')
        ws_chk.freeze_panes(1, 0)
        ws_chk.write_row(0, 0, ['时间', '阶段', '对象', '状态', '说明'], hdr)
        for idx, chk in enumerate(checks, start=1):
            ws_chk.write_row(idx, 0, [chk['time'], chk['stage'], chk['target'], chk['status'], chk['detail']], cell)
        ws_chk.set_column(0, 0, 26)
        ws_chk.set_column(1, 1, 18)
        ws_chk.set_column(2, 2, 42)
        ws_chk.set_column(3, 3, 12)
        ws_chk.set_column(4, 4, 72)
        wb.close()
        return True

    # 完整压测报告：生成 6 张评估工作表
    scenarios = benchmark.get('scenarios') or []

    # Sheet 1: 总览结论
    ws1 = wb.add_worksheet('总览结论')
    ws1.freeze_panes(1, 0)
    headers1 = [
        '场景 ID', '场景名称', '分组', '协议', '流式', '并发度',
        '直连 TTFT P50(ms)', '网关 TTFT P50(ms)', '净增 ΔTTFT P50(ms)', '净增 ΔTTFT P99(ms)',
        '直连 E2E P50(ms)', '网关 E2E P50(ms)', '净增 ΔE2E P50(ms)', '净增 ΔE2E P99(ms)',
        '纯网关计算开销 P50(ms)', '流式单帧增量(ms/chunk)', '实测 E2E 占比(%)',
        '网关 QPS', '网关成功率(%)', '连接复用率(%)',
    ]
    ws1.write_row(0, 0, headers1, hdr)
    sc_concurrency = benchmark.get('scenarioConcurrency', 1)
    for idx, sc in enumerate(scenarios, start=1):
        d = sc.get('direct') or {}
        g = sc.get('gateway') or {}
        ov = sc.get('overhead') or {}
        row = [
            sc['scenarioId'], sc['title'], sc['group'], sc['protocol'], 'SSE' if sc['stream'] else 'JSON',
            sc.get('concurrency', sc_concurrency),
            (d.get('ttft') or {}).get('p50'), (g.get('ttft') or {}).get('p50'),
            ov.get('deltaTtftP50Ms'), ov.get('deltaTtftP99Ms'),
            (d.get('e2e') or {}).get('p50'), (g.get('e2e') or {}).get('p50'),
            ov.get('deltaE2eP50Ms'), ov.get('deltaE2eP99Ms'),
            ov.get('pureGatewayE2eP50Ms'), ov.get('deltaPerChunkMs'), ov.get('measuredE2eRatioPct'),
            g.get('qps') if g else d.get('qps'),
            g.get('successRatePct') if g else d.get('successRatePct'),
            g.get('connectionReusedPct') if g else d.get('connectionReusedPct'),
        ]
        for col, val in enumerate(row):
            ws1.write(idx, col, val, num if isinstance(val, float) else cell)
    ws1.set_column(0, 1, 24)
    ws1.set_column(2, 5, 13)
    ws1.set_column(6, 19, 18)

    # Sheet 2: 真实模型占比推算
    ws2 = wb.add_worksheet('真实模型占比推算')
    ws2.freeze_panes(1, 0)
    headers2 = [
        '基准场景', '静态 ΔTTFT P50(ms)', '静态 ΔE2E P50(ms)',
        '目标真实模型档位', '参考模型 TTFT(ms)', '参考模型 E2E(ms)',
        '推算 TTFT 占比(%)', '推算 E2E 占比(%)',
    ]
    ws2.write_row(0, 0, headers2, hdr)
    r_idx = 1
    for sc in scenarios:
        ov = sc.get('overhead') or {}
        for tier in sc.get('projectedRatios') or []:
            vals = [
                sc['title'], ov.get('deltaTtftP50Ms'), ov.get('deltaE2eP50Ms'),
                tier['tier'], tier['modelTtftMs'], tier['modelE2eMs'],
                tier['projectedTtftRatioPct'], tier['projectedE2eRatioPct'],
            ]
            for col, val in enumerate(vals):
                ws2.write(r_idx, col, val, num if isinstance(val, float) else cell)
            r_idx += 1
    if r_idx == 1:
        ws2.write(1, 0, '本次为 --direct-only 模式，未发起 AGIOne 网关调用，无网关占比推算数据。', note_fmt)
    ws2.set_column(0, 0, 26)
    ws2.set_column(1, 2, 18)
    ws2.set_column(3, 3, 38)
    ws2.set_column(4, 7, 18)

    # Sheet 3: 单模型 vs 聚合与特性增量
    ws3 = wb.add_worksheet('聚合与特性增量')
    ws3.freeze_panes(1, 0)
    headers3 = [
        '场景 ID', '场景名称', '分组', '网关 E2E P50(ms)', '网关 E2E P99(ms)',
        '相对单模型增量(ms)', '计费增量(ms)', '候选子模型命中分布',
    ]
    ws3.write_row(0, 0, headers3, hdr)
    r_idx = 1
    for sc in scenarios:
        if sc['group'] not in ('aggregate', 'failover', 'billing', 'protocol'):
            continue
        g = sc.get('gateway') or {}
        vals = [
            sc['scenarioId'], sc['title'], sc['group'],
            (g.get('e2e') or {}).get('p50'), (g.get('e2e') or {}).get('p99'),
            sc.get('extraVsSingleDirectP50Ms'), sc.get('billingOverheadP50Ms'),
            json.dumps(g.get('candidateDistribution') or {}, ensure_ascii=False),
        ]
        for col, val in enumerate(vals):
            ws3.write(r_idx, col, val, num if isinstance(val, float) else cell)
        r_idx += 1
    ws3.set_column(0, 2, 24)
    ws3.set_column(3, 6, 18)
    ws3.set_column(7, 7, 46)

    # Sheet 4: 并发拐点分析
    ws4 = wb.add_worksheet('并发拐点分析')
    ws4.freeze_panes(1, 0)
    headers4 = [
        '压测目标', '并发度 C', '样本数',
        '直连 QPS', '直连 E2E P50(ms)', '直连 E2E P99(ms)',
        '网关 QPS', '网关 E2E P50(ms)', '网关 E2E P99(ms)',
        'ΔE2E P50(ms)', 'ΔE2E P99(ms)', 'P99 膨胀倍率', '网关成功率(%)',
    ]
    ws4.write_row(0, 0, headers4, hdr)
    for idx, item in enumerate(benchmark.get('concurrency') or [], start=1):
        d = item.get('direct') or {}
        g = item.get('gateway') or {}
        ov = item.get('overhead') or {}
        vals = [
            item['label'], item['concurrency'], item['requests'],
            d.get('qps'), (d.get('e2e') or {}).get('p50'), (d.get('e2e') or {}).get('p99'),
            g.get('qps'), (g.get('e2e') or {}).get('p50'), (g.get('e2e') or {}).get('p99'),
            ov.get('deltaE2eP50Ms'), ov.get('deltaE2eP99Ms'),
            item.get('p99InflationRatio'), g.get('successRatePct') if g else d.get('successRatePct'),
        ]
        for col, val in enumerate(vals):
            ws4.write(idx, col, val, num if isinstance(val, float) else cell)
    ws4.set_column(0, 0, 28)
    ws4.set_column(1, 12, 16)

    # Sheet 5: 三点对账与网络校准
    ws5 = wb.add_worksheet('三点对账与校准')
    ws5.freeze_panes(1, 0)
    cal = benchmark.get('calibration') or {}
    ws5.write_row(0, 0, ['网络校准项', '数值(ms)'], hdr)
    for idx, (k, v) in enumerate(cal.items(), start=1):
        ws5.write(idx, 0, k, cell)
        ws5.write(idx, 1, v, num if isinstance(v, float) else cell)
    start = len(cal) + 3
    headers5 = [
        '场景 ID', 'Mocker Server-Timing P50(ms)', '客户端网关 TTFT P50(ms)', '客户端网关 E2E P50(ms)',
        'AGIOne 观测匹配数', 'AGIOne 观测 TTFT P50(ms)', 'AGIOne 观测 E2E P50(ms)', '冷启动首包 E2E(ms)',
    ]
    ws5.write_row(start, 0, headers5, hdr)
    for idx, sc in enumerate(scenarios, start=start + 1):
        d = sc.get('direct') or {}
        g = sc.get('gateway') or {}
        obs = sc.get('agioneObservation') or {}
        vals = [
            sc['scenarioId'], d.get('mockerServerP50'),
            (g.get('ttft') or {}).get('p50'), (g.get('e2e') or {}).get('p50'),
            obs.get('matchedCalls'), obs.get('ttftP50Ms'), obs.get('e2eP50Ms'),
            g.get('coldFirstE2eMs') if g else d.get('coldFirstE2eMs'),
        ]
        for col, val in enumerate(vals):
            ws5.write(idx, col, val, num if isinstance(val, float) else cell)
    ws5.set_column(0, 0, 28)
    ws5.set_column(1, 7, 24)

    # Sheet 6: 初始化与检查记录
    ws6 = wb.add_worksheet('初始化与检查')
    ws6.freeze_panes(1, 0)
    ws6.write_row(0, 0, ['时间', '阶段', '对象', '状态', '说明'], hdr)
    for idx, chk in enumerate(checks, start=1):
        ws6.write_row(idx, 0, [chk['time'], chk['stage'], chk['target'], chk['status'], chk['detail']], cell)
    ws6.set_column(0, 0, 26)
    ws6.set_column(1, 1, 18)
    ws6.set_column(2, 2, 42)
    ws6.set_column(3, 3, 12)
    ws6.set_column(4, 4, 72)

    wb.close()
    return True

