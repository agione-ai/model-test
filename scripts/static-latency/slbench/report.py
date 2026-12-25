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
    """收集初始化核验记录、静态耗时评估结果并导出 report.json / report.xlsx。"""

    def __init__(self, reports_root, *, namespace='', profile='core'):
        self.run_id = datetime.now(TZ).strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(4)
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
        try:
            import xlsxwriter
        except ImportError:
            return False

        wb = xlsxwriter.Workbook(str(xlsx_path))
        hdr = wb.add_format({'bold': True, 'bg_color': '#1F4E78', 'font_color': '#FFFFFF', 'border': 1})
        cell = wb.add_format({'border': 1})
        num = wb.add_format({'border': 1, 'num_format': '0.00'})

        # Sheet 1: 总览结论
        ws1 = wb.add_worksheet('总览结论')
        headers1 = [
            '场景 ID', '场景名称', '分组', '协议', '流式',
            '直连 TTFT P50(ms)', '网关 TTFT P50(ms)', '净增 ΔTTFT P50(ms)', '净增 ΔTTFT P99(ms)',
            '直连 E2E P50(ms)', '网关 E2E P50(ms)', '净增 ΔE2E P50(ms)', '净增 ΔE2E P99(ms)',
            '纯网关计算开销 P50(ms)', '流式单帧增量(ms/chunk)', '实测 E2E 占比(%)',
            '网关成功率(%)', '连接复用率(%)',
        ]
        ws1.write_row(0, 0, headers1, hdr)
        scenarios = (payload.get('benchmark') or {}).get('scenarios') or []
        for idx, sc in enumerate(scenarios, start=1):
            d = sc.get('direct') or {}
            g = sc.get('gateway') or {}
            ov = sc.get('overhead') or {}
            row = [
                sc['scenarioId'], sc['title'], sc['group'], sc['protocol'], 'SSE' if sc['stream'] else 'JSON',
                (d.get('ttft') or {}).get('p50'), (g.get('ttft') or {}).get('p50'),
                ov.get('deltaTtftP50Ms'), ov.get('deltaTtftP99Ms'),
                (d.get('e2e') or {}).get('p50'), (g.get('e2e') or {}).get('p50'),
                ov.get('deltaE2eP50Ms'), ov.get('deltaE2eP99Ms'),
                ov.get('pureGatewayE2eP50Ms'), ov.get('deltaPerChunkMs'), ov.get('measuredE2eRatioPct'),
                g.get('successRatePct') if g else d.get('successRatePct'),
                g.get('connectionReusedPct') if g else d.get('connectionReusedPct'),
            ]
            for col, val in enumerate(row):
                ws1.write(idx, col, val, num if isinstance(val, float) else cell)
        ws1.set_column(0, 4, 18)
        ws1.set_column(5, 17, 16)

        # Sheet 2: 真实模型占比推算
        ws2 = wb.add_worksheet('真实模型占比推算')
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
        ws2.set_column(0, 0, 24)
        ws2.set_column(3, 3, 34)

        # Sheet 3: 单模型 vs 聚合与特性增量
        ws3 = wb.add_worksheet('聚合与特性增量')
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
        ws3.set_column(0, 2, 22)
        ws3.set_column(7, 7, 36)

        # Sheet 4: 并发拐点分析
        ws4 = wb.add_worksheet('并发拐点分析')
        headers4 = [
            '压测目标', '并发度 C', '样本数',
            '直连 QPS', '直连 E2E P50(ms)', '直连 E2E P99(ms)',
            '网关 QPS', '网关 E2E P50(ms)', '网关 E2E P99(ms)',
            'ΔE2E P50(ms)', 'ΔE2E P99(ms)', 'P99 膨胀倍率', '网关成功率(%)',
        ]
        ws4.write_row(0, 0, headers4, hdr)
        for idx, item in enumerate((payload.get('benchmark') or {}).get('concurrency') or [], start=1):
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
        ws4.set_column(0, 0, 26)

        # Sheet 5: 三点对账与网络校准
        ws5 = wb.add_worksheet('三点对账与校准')
        cal = (payload.get('benchmark') or {}).get('calibration') or {}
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
        ws5.set_column(0, 7, 24)

        # Sheet 6: 初始化与检查记录
        ws6 = wb.add_worksheet('初始化与检查')
        ws6.write_row(0, 0, ['时间', '阶段', '对象', '状态', '说明'], hdr)
        for idx, chk in enumerate(payload.get('checks') or [], start=1):
            ws6.write_row(idx, 0, [chk['time'], chk['stage'], chk['target'], chk['status'], chk['detail']], cell)
        ws6.set_column(0, 3, 20)
        ws6.set_column(4, 4, 60)

        wb.close()
        return True

    def _print_terminal_summary(self, json_path, html_path, xlsx_path):
        print('\n================ AGIOne 网关静态耗时及占比评估概述 ================')
        print(f'运行 ID: {self.run_id} | 命名空间: {self.namespace or "-"} | 档位: {self.profile}')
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
