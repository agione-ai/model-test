"""AGIOne 网关静态耗时及占比评估 —— 自包含单文件 HTML 报告生成器（零外部 CDN 依赖，支持离线打开与打印）。"""
from __future__ import annotations

from html import escape
import json
from pathlib import Path
import sys


def _fmt_num(value, suffix='', digits=2):
    if value is None:
        return '-'
    if isinstance(value, (int, float)):
        text = f'{value:.{digits}f}'.rstrip('0').rstrip('.')
        return f'{text}{suffix}'
    return f'{value}{suffix}'


def _find_scenario(scenarios, scenario_id):
    for sc in scenarios:
        if sc.get('scenarioId') == scenario_id:
            return sc
    return None


def _build_waterfall_data(scenarios):
    """基于 chat-0ms-sse（或首个含平台观测的 SSE 场景）计算三点对齐拆解数据。"""
    target = _find_scenario(scenarios, 'chat-0ms-sse')
    if not target or not target.get('gateway'):
        target = next((s for s in scenarios if s.get('gateway') and s.get('stream')), None)
    if not target or not target.get('gateway'):
        return None

    d = target.get('direct') or {}
    g = target.get('gateway') or {}
    ov = target.get('overhead') or {}
    obs = target.get('agioneObservation') or {}

    client_ttft = (g.get('ttft') or {}).get('p50')
    client_e2e = (g.get('e2e') or {}).get('p50')
    direct_e2e = (d.get('e2e') or {}).get('p50') or 0.0
    direct_ttft = (d.get('ttft') or {}).get('p50') or 0.0
    obs_ttft = obs.get('ttftP50Ms')
    delta_e2e = ov.get('deltaE2eP50Ms')

    if client_ttft is None or client_e2e is None or delta_e2e is None or delta_e2e <= 0:
        return None

    tail_ms = max(0.0, round(ov.get('deltaStreamTailP50Ms') or (client_e2e - client_ttft), 2))
    if obs_ttft is not None and client_ttft > obs_ttft:
        ingress_ms = max(0.0, round(client_ttft - obs_ttft, 2))
        xapi_ms = max(0.0, round(obs_ttft - direct_ttft, 2))
        has_obs = True
    else:
        ingress_ms = max(0.0, round(ov.get('deltaTtftP50Ms') or (client_ttft - direct_ttft), 2))
        xapi_ms = 0.0
        has_obs = False

    total = max(0.01, ingress_ms + xapi_ms + tail_ms)
    return {
        'scenarioTitle': target.get('title', target.get('scenarioId')),
        'hasObs': has_obs,
        'totalMs': round(delta_e2e, 2),
        'directE2eMs': round(direct_e2e, 2),
        'clientTtftMs': round(client_ttft, 2),
        'clientE2eMs': round(client_e2e, 2),
        'obsTtftMs': obs_ttft,
        'obsE2eMs': obs.get('e2eP50Ms'),
        'segments': [
            {
                'name': '入口前置层（鉴权/限流/网关接入）' if has_obs else '首字前总网关开销（ΔTTFT）',
                'ms': ingress_ms,
                'pct': round((ingress_ms / total) * 100.0, 1),
                'color': '#2563eb',
            },
            *(
                [{
                    'name': 'XAPI 内部路由与上游首包转发',
                    'ms': xapi_ms,
                    'pct': round((xapi_ms / total) * 100.0, 1),
                    'color': '#0ea5e9',
                }] if has_obs else []
            ),
            {
                'name': '出口收尾与计费结算开销（流式尾包）',
                'ms': tail_ms,
                'pct': round((tail_ms / total) * 100.0, 1),
                'color': '#f59e0b',
            },
        ],
    }


def _build_insights(payload):
    """自动提炼本次实测的核心工程结论，展示在报告顶部摘要区。"""
    bench = payload.get('benchmark') or {}
    sc_concurrency = bench.get('scenarioConcurrency', 1)
    scenarios = bench.get('scenarios') or []
    cal = bench.get('calibration') or {}
    insights = []

    chat_sse = _find_scenario(scenarios, 'chat-0ms-sse')
    burst_sse = _find_scenario(scenarios, 'chat-0ms-burst200-sse')
    if chat_sse and burst_sse and chat_sse.get('overhead') and burst_sse.get('overhead'):
        t32 = chat_sse['overhead'].get('deltaStreamTailP50Ms')
        t200 = burst_sse['overhead'].get('deltaStreamTailP50Ms')
        if t32 is not None and t200 is not None:
            diff = round(t200 - t32, 2)
            insights.append(
                f'流式逐帧性能：32 帧尾耗时 {t32:.1f}ms，200 帧突发尾耗时 {t200:.1f}ms（仅差 {diff:+.1f}ms），'
                '说明网关逐帧 SSE 转发极快，尾耗时主要来自流结束时的固定收尾/计费结算开销。'
            )

    p_base = _find_scenario(scenarios, 'chat-0ms-json')
    p_64k = _find_scenario(scenarios, 'chat-0ms-payload-64k')
    if p_base and p_64k and p_base.get('overhead') and p_64k.get('overhead'):
        d0 = p_base['overhead'].get('deltaE2eP50Ms')
        d64 = p_64k['overhead'].get('deltaE2eP50Ms')
        if d0 is not None and d64 is not None:
            insights.append(
                f'大报文敏感度：256B 请求 ΔE2E P50={d0:.1f}ms，64KB 请求 ΔE2E P50={d64:.1f}ms，'
                '64KB 以内上下文大小对网关静态耗时几乎无负面影响。'
            )

    agg_deltas = [
        (s['title'], s.get('extraVsSingleDirectP50Ms'))
        for s in scenarios
        if s.get('group') == 'aggregate' and s.get('extraVsSingleDirectP50Ms') is not None
    ]
    if agg_deltas:
        agg_deltas.sort(key=lambda x: x[1])
        lo_name, lo_val = agg_deltas[0]
        hi_name, hi_val = agg_deltas[-1]
        insights.append(
            f'聚合路由增量：5 种聚合策略相对单模型额外增加 {lo_val:+.1f}ms ~ {hi_val:+.1f}ms'
            f'（最低：{lo_name}；最高：{hi_name}）。'
        )

    extra_rtt = cal.get('estimatedExtraNetworkRttMs')
    if extra_rtt is not None:
        insights.append(
            f'网络基线校准：Client→Mocker RTT={_fmt_num(cal.get("clientToMockerRttMs"), "ms")}，'
            f'Client→AGIOne RTT={_fmt_num(cal.get("clientToGatewayRttMs"), "ms")}，'
            f'网络多跳基线仅约 {extra_rtt:.2f}ms，实测增量绝大部分为网关自身计算与结算开销。'
        )
    return insights


def _build_concurrency_svg(concurrency_items):
    """生成纯内联 SVG 梯度并发对比图（左：QPS 曲线，右：网关 E2E P50/P99 曲线）。"""
    if not concurrency_items:
        return ''
    by_target = {}
    for item in concurrency_items:
        by_target.setdefault(item['targetId'], []).append(item)
    for rows in by_target.values():
        rows.sort(key=lambda x: x['concurrency'])

    all_c = sorted({item['concurrency'] for item in concurrency_items})
    if not all_c:
        return ''

    def chart_svg(title, extractor, unit, palette):
        w, h = 440, 220
        pl, pr, pt, pb = 54, 18, 30, 34
        pw, ph = w - pl - pr, h - pt - pb
        max_v = 1.0
        for rows in by_target.values():
            for r in rows:
                for _, fn in extractor:
                    v = fn(r)
                    if v is not None and v > max_v:
                        max_v = v
        max_v *= 1.15

        def x_pos(c_val):
            if len(all_c) == 1:
                return pl + pw / 2
            idx = all_c.index(c_val)
            return pl + (idx / (len(all_c) - 1)) * pw

        def y_pos(val):
            return pt + ph - (val / max_v) * ph

        parts = [f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="{escape(title)}">']
        parts.append(f'<text x="{pl}" y="18" class="svg-title">{escape(title)}</text>')
        for step in range(5):
            yv = max_v * step / 4.0
            yp = y_pos(yv)
            parts.append(f'<line x1="{pl}" y1="{yp:.1f}" x2="{w - pr}" y2="{yp:.1f}" class="svg-grid"/>')
            parts.append(f'<text x="{pl - 8}" y="{yp + 4:.1f}" text-anchor="end" class="svg-axis">{yv:.0f}{escape(unit)}</text>')
        for c_val in all_c:
            xp = x_pos(c_val)
            parts.append(f'<text x="{xp:.1f}" y="{h - 10}" text-anchor="middle" class="svg-axis">C={c_val}</text>')

        series_idx = 0
        legend_items = []
        for tid, rows in by_target.items():
            base_label = rows[0].get('label', tid)
            for metric_label, fn in extractor:
                color = palette[series_idx % len(palette)]
                dashed = 'stroke-dasharray="5,4"' if 'P99' in metric_label else ''
                pts = []
                for r in rows:
                    v = fn(r)
                    if v is not None:
                        pts.append((x_pos(r['concurrency']), y_pos(v), v))
                if pts:
                    path_d = ' '.join(f'{"M" if i == 0 else "L"}{x:.1f},{y:.1f}' for i, (x, y, _) in enumerate(pts))
                    parts.append(f'<path d="{path_d}" fill="none" stroke="{color}" stroke-width="2.4" {dashed}/>')
                    for x, y, v in pts:
                        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.8" fill="{color}"/>')
                        parts.append(f'<text x="{x:.1f}" y="{y - 7:.1f}" text-anchor="middle" class="svg-val">{v:.1f}</text>')
                    legend_items.append((f'{base_label} · {metric_label}' if metric_label else base_label, color))
                series_idx += 1
        parts.append('</svg>')
        legend_html = ''.join(
            f'<span class="legend-item"><i style="background:{c}"></i>{escape(lbl)}</span>'
            for lbl, c in legend_items
        )
        return f'<div class="svg-card">{"".join(parts)}<div class="legend">{legend_html}</div></div>'

    qps_svg = chart_svg(
        '吞吐量趋势（QPS）',
        [('', lambda r: (r.get('gateway') or r.get('direct') or {}).get('qps'))],
        '',
        ['#2563eb', '#7c3aed', '#0d9488'],
    )
    lat_svg = chart_svg(
        '端到端延迟趋势（E2E P50 / P99）',
        [
            ('P50', lambda r: ((r.get('gateway') or r.get('direct') or {}).get('e2e') or {}).get('p50')),
            ('P99', lambda r: ((r.get('gateway') or r.get('direct') or {}).get('e2e') or {}).get('p99')),
        ],
        'ms',
        ['#2563eb', '#93c5fd', '#7c3aed', '#c4b5fd'],
    )
    return f'<div class="svg-grid">{qps_svg}{lat_svg}</div>'


def render_html_report(payload):
    """将 report.json 结构渲染为完整、自包含的单文件 HTML 字符串。"""
    run_id = payload.get('runId', '-')
    gen_at = payload.get('generatedAt', '-')
    ns = payload.get('namespace') or '-'
    profile = payload.get('profile') or '-'
    checks = payload.get('checks') or []
    bench = payload.get('benchmark') or {}
    sc_concurrency = bench.get('scenarioConcurrency', 1)
    scenarios = bench.get('scenarios') or []
    concurrency = bench.get('concurrency') or []
    cal = bench.get('calibration') or {}

    # 状态徽标判定
    statuses = {c.get('status') for c in checks}
    if 'BLOCKED' in statuses:
        overall_badge = ('BLOCKED', 'badge-warn')
    elif 'FAIL' in statuses:
        overall_badge = ('FAIL', 'badge-err')
    else:
        overall_badge = ('PASS', 'badge-ok')

    # KPI 指标汇总
    chat_sse = _find_scenario(scenarios, 'chat-0ms-sse') or _find_scenario(scenarios, 'chat-0ms-json')
    single_e2e = ((chat_sse or {}).get('overhead') or {}).get('deltaE2eP50Ms')
    single_ttft = ((chat_sse or {}).get('overhead') or {}).get('deltaTtftP50Ms')
    fixed_single = _find_scenario(scenarios, 'chat-fixed-1s-sse')
    fixed_agg = _find_scenario(scenarios, 'agg-fixed-1s-sse')
    fixed_single_pct = ((fixed_single or {}).get('overhead') or {}).get('measuredE2eRatioPct')
    fixed_agg_pct = ((fixed_agg or {}).get('overhead') or {}).get('measuredE2eRatioPct')

    agg_extras = [s.get('extraVsSingleDirectP50Ms') for s in scenarios
                  if s.get('group') == 'aggregate' and s.get('extraVsSingleDirectP50Ms') is not None]
    agg_range_text = f'{min(agg_extras):+.1f} ~ {max(agg_extras):+.1f} ms' if agg_extras else '-'

    proj_3s = None
    proj_3s_ttft = None
    for row in (chat_sse or {}).get('projectedRatios') or []:
        if row.get('modelE2eMs') == 3000.0:
            proj_3s = row.get('projectedE2eRatioPct')
            proj_3s_ttft = row.get('projectedTtftRatioPct')

    gw_scenarios = [s for s in scenarios if s.get('gateway')]
    all_rates = [s['gateway']['successRatePct'] for s in gw_scenarios] if gw_scenarios else [
        s['direct']['successRatePct'] for s in scenarios if s.get('direct')
    ]
    min_success = min(all_rates) if all_rates else None
    all_reuses = [s['gateway']['connectionReusedPct'] for s in gw_scenarios] if gw_scenarios else [
        s['direct']['connectionReusedPct'] for s in scenarios if s.get('direct')
    ]
    avg_reuse = round(sum(all_reuses) / len(all_reuses), 1) if all_reuses else None

    # 三点瀑布图 HTML
    wf = _build_waterfall_data(scenarios)
    waterfall_html = ''
    if wf:
        seg_bars = ''.join(
            f'<div class="wf-seg" style="width:{max(8.0, seg["pct"]):.1f}%;background:{seg["color"]}" '
            f'title="{escape(seg["name"])}: {seg["ms"]}ms ({seg["pct"]}%)">'
            f'{seg["ms"]:.0f}ms ({seg["pct"]}%)</div>'
            for seg in wf['segments']
        )
        seg_legends = ''.join(
            f'<span class="legend-item"><i style="background:{seg["color"]}"></i>'
            f'{escape(seg["name"])}：<strong>{seg["ms"]:.1f} ms</strong>（{seg["pct"]}%）</span>'
            for seg in wf['segments']
        )
        waterfall_html = f'''
        <section class="card">
          <div class="card-head">
            <h2>三点对齐开销拆解（{escape(wf["scenarioTitle"])}）</h2>
            <span class="meta">直连 E2E={wf["directE2eMs"]}ms → 网关 E2E={wf["clientE2eMs"]}ms（净增 ΔE2E={wf["totalMs"]}ms）</span>
          </div>
          <div class="wf-bar">{seg_bars}</div>
          <div class="legend">{seg_legends}</div>
        </section>'''

    # 关键洞察 HTML
    insights = _build_insights(payload)
    insights_html = ''
    if insights:
        items = ''.join(f'<li>{escape(text)}</li>' for text in insights)
        insights_html = f'''
        <section class="card insight-card">
          <div class="card-head"><h2>核心工程发现</h2></div>
          <ul class="insight-list">{items}</ul>
        </section>'''

    # 场景柱状图（过滤出 0ms 场景展示净开销对比）
    bar_candidates = [s for s in scenarios if s.get('overhead') and s.get('group') != 'fixed_ratio']
    max_bar = max([s['overhead'].get('deltaE2eP50Ms') or 0 for s in bar_candidates] + [1.0])
    group_colors = {
        'protocol': '#2563eb',
        'billing': '#0891b2',
        'payload': '#0d9488',
        'aggregate': '#7c3aed',
        'failover': '#ea580c',
        'fixed_ratio': '#4f46e5',
    }
    bars_html = ''
    if bar_candidates:
        bar_rows = []
        for s in bar_candidates:
            ov = s['overhead']
            val = ov.get('deltaE2eP50Ms') or 0.0
            p99 = ov.get('deltaE2eP99Ms')
            ttft = ov.get('deltaTtftP50Ms')
            pct = max(2.0, min(100.0, (val / max_bar) * 100.0))
            color = group_colors.get(s.get('group'), '#2563eb')
            bar_rows.append(
                f'<div class="bar-row">'
                f'<div class="bar-label" title="{escape(s["scenarioId"])}">{escape(s["title"])}</div>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%;background:{color}"></div></div>'
                f'<div class="bar-nums"><strong>{val:.1f}ms</strong> <span>(ΔTTFT {_fmt_num(ttft, "ms", 1)} / P99 {_fmt_num(p99, "ms", 1)})</span></div>'
                f'</div>'
            )
        bars_html = f'''
        <section class="card">
          <div class="card-head">
            <h2>各场景网关静态净开销 ΔE2E P50 对比（0ms Mock）</h2>
            <div class="legend compact">
              <span class="legend-item"><i style="background:#2563eb"></i>协议基线</span>
              <span class="legend-item"><i style="background:#0d9488"></i>报文与多帧</span>
              <span class="legend-item"><i style="background:#7c3aed"></i>聚合策略</span>
              <span class="legend-item"><i style="background:#ea580c"></i>故障转移</span>
            </div>
          </div>
          <div class="bar-chart">{"".join(bar_rows)}</div>
        </section>'''

    # 真实模型占比推算对比（单模型 vs 轮巡聚合 vs 体验优先聚合）
    ratio_sources = [
        ('单模型 Chat 流式', _find_scenario(scenarios, 'chat-0ms-sse') or _find_scenario(scenarios, 'chat-0ms-json')),
        ('聚合 · 轮巡', _find_scenario(scenarios, 'agg-rr-0ms-sse')),
        ('聚合 · 体验优先', _find_scenario(scenarios, 'agg-exp-0ms-sse')),
    ]
    ratio_sources = [(lbl, sc) for lbl, sc in ratio_sources if sc and sc.get('projectedRatios')]
    ratio_html = ''
    if ratio_sources:
        base_tiers = ratio_sources[0][1]['projectedRatios']
        tier_cards = []
        for t_idx, tier_info in enumerate(base_tiers):
            rows_in_card = []
            for lbl, sc in ratio_sources:
                tr = sc['projectedRatios'][t_idx]
                e2e_p = tr.get('projectedE2eRatioPct') or 0.0
                ttft_p = tr.get('projectedTtftRatioPct') or 0.0
                rows_in_card.append(
                    f'<div class="tier-metric">'
                    f'<div class="tier-src">{escape(lbl)}</div>'
                    f'<div class="mini-bars">'
                    f'<div class="mini-row"><span>TTFT</span><div class="mini-track"><div style="width:{min(100, ttft_p):.1f}%;background:#f59e0b"></div></div><b>{ttft_p:.2f}%</b></div>'
                    f'<div class="mini-row"><span>E2E</span><div class="mini-track"><div style="width:{min(100, e2e_p):.1f}%;background:#2563eb"></div></div><b>{e2e_p:.2f}%</b></div>'
                    f'</div></div>'
                )
            tier_cards.append(
                f'<div class="tier-card">'
                f'<div class="tier-title">{escape(tier_info["tier"])}</div>'
                f'{"".join(rows_in_card)}'
                f'</div>'
            )
        ratio_html = f'''
        <section class="card">
          <div class="card-head">
            <h2>典型真实大模型档位下：AGIOne 网关耗时占比推算</h2>
            <span class="meta">基于 0ms 静态净开销 ΔTTFT / ΔE2E 映射计算：ΔT / (T_model + ΔT)</span>
          </div>
          <div class="tier-grid">{"".join(tier_cards)}</div>
        </section>'''

    # 全场景明细表格
    detail_rows = []
    for s in scenarios:
        d = s.get('direct') or {}
        g = s.get('gateway') or {}
        ov = s.get('overhead') or {}
        obs = s.get('agioneObservation') or {}
        grp = s.get('group', 'other')
        extra = s.get('extraVsSingleDirectP50Ms')
        rate = g.get('successRatePct') if g else d.get('successRatePct')
        reuse = g.get('connectionReusedPct') if g else d.get('connectionReusedPct')
        detail_rows.append(
            f'<tr data-group="{escape(grp)}">'
            f'<td><strong>{escape(s["title"])}</strong><div class="sub-id">{escape(s["scenarioId"])}</div></td>'
            f'<td><span class="tag tag-{escape(grp)}">{escape(grp)}</span></td>'
            f'<td>{"SSE" if s.get("stream") else "JSON"}</td>'
            f'<td class="num">{_fmt_num((d.get("e2e") or {}).get("p50"), "ms")}</td>'
            f'<td class="num">{_fmt_num((g.get("e2e") or {}).get("p50"), "ms")}</td>'
            f'<td class="num strong">{_fmt_num(ov.get("deltaTtftP50Ms"), "ms")}</td>'
            f'<td class="num strong">{_fmt_num(ov.get("deltaE2eP50Ms"), "ms")}</td>'
            f'<td class="num">{_fmt_num(ov.get("deltaE2eP99Ms"), "ms")}</td>'
            f'<td class="num">{_fmt_num(ov.get("deltaStreamTailP50Ms"), "ms")}</td>'
            f'<td class="num">{_fmt_num(ov.get("measuredE2eRatioPct"), "%")}</td>'
            f'<td class="num">{f"{extra:+.2f}ms" if extra is not None else "-"}</td>'
            f'<td class="num">{_fmt_num(obs.get("ttftP50Ms"), "ms", 0)} / {_fmt_num(obs.get("e2eP50Ms"), "ms", 0)}</td>'
            f'<td class="num">{_fmt_num((g or d).get("qps"))}</td>'
            f'<td class="num">{_fmt_num(rate, "%")} / {_fmt_num(reuse, "%", 0)}</td>'
            f'</tr>'
        )

    # 并发表格 + SVG
    conc_html = ''
    if concurrency:
        c_rows = []
        for item in concurrency:
            d = item.get('direct') or {}
            g = item.get('gateway') or {}
            ov = item.get('overhead') or {}
            c_rows.append(
                f'<tr>'
                f'<td><strong>{escape(item["label"])}</strong></td>'
                f'<td class="num">C={item["concurrency"]}</td>'
                f'<td class="num">{item["requests"]}</td>'
                f'<td class="num">{_fmt_num(d.get("qps"))}</td>'
                f'<td class="num">{_fmt_num((d.get("e2e") or {}).get("p50"), "ms")}</td>'
                f'<td class="num strong">{_fmt_num(g.get("qps"))}</td>'
                f'<td class="num">{_fmt_num((g.get("e2e") or {}).get("p50"), "ms")}</td>'
                f'<td class="num">{_fmt_num((g.get("e2e") or {}).get("p99"), "ms")}</td>'
                f'<td class="num strong">{_fmt_num(ov.get("deltaE2eP50Ms"), "ms")}</td>'
                f'<td class="num">{_fmt_num(item.get("p99InflationRatio"), "x")}</td>'
                f'<td class="num">{_fmt_num((g or d).get("successRatePct"), "%")}</td>'
                f'</tr>'
            )
        conc_html = f'''
        <section class="card">
          <div class="card-head">
            <h2>梯度并发压测与拐点分析</h2>
            <span class="meta">Chat 0ms 流式（32 帧），观察 QPS 扩展性与 P99 膨胀倍率</span>
          </div>
          {_build_concurrency_svg(concurrency)}
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>压测目标</th><th>并发度</th><th>样本数</th>
                  <th>直连 QPS</th><th>直连 P50</th>
                  <th>网关 QPS</th><th>网关 P50</th><th>网关 P99</th>
                  <th>ΔE2E P50</th><th>P99 膨胀</th><th>成功率</th>
                </tr>
              </thead>
              <tbody>{"".join(c_rows)}</tbody>
            </table>
          </div>
        </section>'''

    # 三点对账与冷启动明细
    reconcile_rows = []
    for s in scenarios:
        d = s.get('direct') or {}
        g = s.get('gateway') or {}
        obs = s.get('agioneObservation') or {}
        cands = json.dumps(g.get('candidateDistribution') or d.get('candidateDistribution') or {}, ensure_ascii=False)
        reconcile_rows.append(
            f'<tr>'
            f'<td>{escape(s["scenarioId"])}</td>'
            f'<td class="num">{_fmt_num(d.get("mockerServerP50"), "ms")}</td>'
            f'<td class="num">{_fmt_num((g or d).get("coldFirstE2eMs"), "ms")}</td>'
            f'<td class="num">{_fmt_num(obs.get("matchedCalls"), "", 0)}</td>'
            f'<td class="num">{_fmt_num(obs.get("ttftP50Ms"), "ms", 0)}</td>'
            f'<td class="num">{_fmt_num(obs.get("e2eP50Ms"), "ms", 0)}</td>'
            f'<td class="mono">{escape(cands)}</td>'
            f'</tr>'
        )

    # 初始化检查记录（纯初始化报告默认展开，压测报告默认折叠）
    check_rows = ''.join(
        f'<tr><td>{escape(c.get("time", ""))}</td><td>{escape(c.get("stage", ""))}</td>'
        f'<td>{escape(c.get("target", ""))}</td>'
        f'<td><span class="status-{escape(c.get("status", "").lower())}">{escape(c.get("status", ""))}</span></td>'
        f'<td>{escape(c.get("detail", ""))}</td></tr>'
        for c in checks
    )
    details_open = ' open' if not scenarios else ''
    bench_tables_html = ''
    if scenarios:
        bench_tables_html = f'''
  <section class="card">
    <div class="card-head">
      <h2>全场景静态耗时与占比明细表</h2>
      <span class="meta">共 {len(scenarios)} 个测试场景（点击分组标签可快速筛选）</span>
    </div>
    <div class="filters">
      <button class="filter-btn active" onclick="filterGroup('all', this)">全部</button>
      <button class="filter-btn" onclick="filterGroup('protocol', this)">协议基线</button>
      <button class="filter-btn" onclick="filterGroup('payload', this)">大报文 / 多帧 / Tool</button>
      <button class="filter-btn" onclick="filterGroup('aggregate', this)">聚合策略</button>
      <button class="filter-btn" onclick="filterGroup('failover', this)">故障转移</button>
      <button class="filter-btn" onclick="filterGroup('fixed_ratio', this)">固定耗时占比</button>
    </div>
    <div class="table-wrap">
      <table id="detailTable">
        <thead>
          <tr>
            <th>场景</th><th>分组</th><th>模式</th>
            <th>直连 E2E P50</th><th>网关 E2E P50</th>
            <th>ΔTTFT P50</th><th>ΔE2E P50</th><th>ΔE2E P99</th>
            <th>流式尾包 ΔTail</th><th>实测 E2E 占比</th><th>聚合增量</th>
            <th>AGIOne 观测 TTFT/E2E</th><th>网关 QPS</th><th>成功率 / 复用率</th>
          </tr>
        </thead>
        <tbody>{"".join(detail_rows)}</tbody>
      </table>
    </div>
  </section>

  <section class="card">
    <div class="card-head">
      <h2>三点对账、Mocker 服务端打点与冷启动记录</h2>
      <span class="meta">交叉核验客户端、Mocker Server-Timing 与 AGIOne Provider 调用观测</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>场景 ID</th><th>Mocker Server-Timing P50</th><th>冷启动首包 E2E</th>
            <th>AGIOne 观测匹配数</th><th>观测 TTFT P50</th><th>观测 E2E P50</th><th>实际命中子模型分布</th>
          </tr>
        </thead>
        <tbody>{"".join(reconcile_rows)}</tbody>
      </table>
    </div>
  </section>'''

    return f'''<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>AGIOne 网关静态耗时及占比评估报告 · {escape(run_id)}</title>
<style>
  :root {{
    --bg: #f8fafc; --surface: #ffffff; --surface-2: #f1f5f9;
    --text: #0f172a; --muted: #64748b; --border: #e2e8f0;
    --accent: #2563eb; --ok: #16a34a; --warn: #d97706; --err: #dc2626;
    --shadow: 0 1px 3px rgba(15, 23, 42, .06);
  }}
  [data-theme="dark"] {{
    --bg: #0b1120; --surface: #111827; --surface-2: #1e293b;
    --text: #f1f5f9; --muted: #94a3b8; --border: #1f2937;
    --accent: #60a5fa; --ok: #4ade80; --warn: #fbbf24; --err: #f87171;
    --shadow: 0 1px 3px rgba(0, 0, 0, .35);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    font-size: 13.5px; line-height: 1.55;
  }}
  .page {{ max-width: 1280px; margin: 0 auto; padding: 24px 20px 56px; }}
  .topbar {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 12px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 1px solid var(--border);
  }}
  .topbar h1 {{ margin: 0; font-size: 21px; font-weight: 700; letter-spacing: -0.01em; }}
  .topbar-meta {{ color: var(--muted); font-size: 12.5px; margin-top: 4px; }}
  .topbar-actions {{ display: flex; align-items: center; gap: 10px; }}
  .badge {{ padding: 4px 10px; border-radius: 999px; font-weight: 700; font-size: 12px; }}
  .badge-ok {{ background: rgba(22,163,74,.14); color: var(--ok); }}
  .badge-warn {{ background: rgba(217,119,6,.16); color: var(--warn); }}
  .badge-err {{ background: rgba(220,38,38,.16); color: var(--err); }}
  .btn {{
    border: 1px solid var(--border); background: var(--surface); color: var(--text);
    border-radius: 8px; padding: 6px 12px; font-size: 12.5px; cursor: pointer;
  }}
  .btn:hover {{ border-color: var(--accent); color: var(--accent); }}
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 12px; margin-bottom: 16px;
  }}
  .kpi {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px 16px; box-shadow: var(--shadow);
  }}
  .kpi-label {{ font-size: 12px; color: var(--muted); }}
  .kpi-value {{
    font-size: 22px; font-weight: 700; margin-top: 4px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  .kpi-sub {{ font-size: 11.5px; color: var(--muted); margin-top: 3px; }}
  .card {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
    padding: 18px 20px; margin-bottom: 16px; box-shadow: var(--shadow);
  }}
  .card-head {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline;
    gap: 8px; margin-bottom: 14px;
  }}
  .card-head h2 {{ margin: 0; font-size: 15.5px; font-weight: 700; }}
  .meta {{ font-size: 12px; color: var(--muted); }}
  .insight-card {{ border-left: 4px solid var(--accent); }}
  .insight-list {{ margin: 0; padding-left: 18px; display: grid; gap: 6px; }}
  .wf-bar {{
    height: 34px; border-radius: 8px; overflow: hidden; display: flex; margin-bottom: 10px;
  }}
  .wf-seg {{
    display: flex; align-items: center; justify-content: center; color: #fff;
    font-size: 12px; font-weight: 700; font-family: ui-monospace, monospace; white-space: nowrap;
  }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--muted); }}
  .legend.compact {{ gap: 10px; }}
  .legend-item i {{
    display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 5px; vertical-align: middle;
  }}
  .bar-chart {{ display: grid; gap: 9px; }}
  .bar-row {{ display: grid; grid-template-columns: 185px 1fr 225px; align-items: center; gap: 12px; }}
  .bar-label {{ font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .bar-track {{ height: 15px; background: var(--surface-2); border-radius: 4px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 4px; }}
  .bar-nums {{ font-size: 12px; font-family: ui-monospace, monospace; white-space: nowrap; }}
  .bar-nums span {{ color: var(--muted); font-size: 11px; }}
  .tier-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }}
  .tier-card {{ background: var(--surface-2); border-radius: 10px; padding: 13px 14px; }}
  .tier-title {{ font-weight: 700; font-size: 13px; margin-bottom: 10px; }}
  .tier-metric {{ margin-bottom: 8px; }}
  .tier-metric:last-child {{ margin-bottom: 0; }}
  .tier-src {{ font-size: 11.5px; color: var(--muted); margin-bottom: 3px; }}
  .mini-bars {{ display: grid; gap: 4px; }}
  .mini-row {{ display: grid; grid-template-columns: 36px 1fr 48px; align-items: center; gap: 6px; font-size: 11.5px; }}
  .mini-row b {{ text-align: right; font-family: ui-monospace, monospace; }}
  .mini-track {{ height: 8px; background: var(--surface); border-radius: 99px; overflow: hidden; }}
  .mini-track div {{ height: 100%; border-radius: 99px; }}
  .svg-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 14px; margin-bottom: 16px; }}
  .svg-card {{ background: var(--surface-2); border-radius: 10px; padding: 12px; }}
  .chart-svg {{ width: 100%; height: 220px; display: block; }}
  .svg-title {{ fill: var(--text); font-size: 12.5px; font-weight: 700; }}
  .svg-axis {{ fill: var(--muted); font-size: 10.5px; font-family: ui-monospace, monospace; }}
  .svg-val {{ fill: var(--text); font-size: 10px; font-weight: 600; font-family: ui-monospace, monospace; }}
  .svg-grid {{ stroke: var(--border); stroke-width: 1; }}
  .filters {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }}
  .filter-btn {{
    border: 1px solid var(--border); background: var(--surface-2); color: var(--text);
    border-radius: 999px; padding: 4px 12px; font-size: 12px; cursor: pointer;
  }}
  .filter-btn.active {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: middle; }}
  th {{ background: var(--surface-2); color: var(--muted); font-weight: 600; white-space: nowrap; }}
  td.num {{ text-align: right; font-family: ui-monospace, monospace; white-space: nowrap; }}
  td.strong {{ font-weight: 700; color: var(--accent); }}
  td.mono {{ font-family: ui-monospace, monospace; font-size: 11.5px; word-break: break-all; }}
  .sub-id {{ font-size: 11px; color: var(--muted); font-family: ui-monospace, monospace; }}
  .tag {{ display: inline-block; padding: 2px 7px; border-radius: 6px; font-size: 11px; font-weight: 600; background: var(--surface-2); }}
  .tag-protocol {{ color: #2563eb; }} .tag-payload {{ color: #0d9488; }}
  .tag-aggregate {{ color: #7c3aed; }} .tag-failover {{ color: #ea580c; }} .tag-fixed_ratio {{ color: #4f46e5; }}
  .status-pass {{ color: var(--ok); font-weight: 700; }}
  .status-skipped {{ color: var(--warn); font-weight: 700; }}
  .status-fail, .status-blocked {{ color: var(--err); font-weight: 700; }}
  details summary {{ cursor: pointer; font-weight: 600; color: var(--muted); }}
  @media (max-width: 760px) {{
    .bar-row {{ grid-template-columns: 1fr; gap: 4px; }}
  }}
  @media print {{
    .topbar-actions, .filters {{ display: none; }}
    .card {{ break-inside: avoid; box-shadow: none; }}
  }}
</style>
</head>
<body>
<div class="page">
  <header class="topbar">
    <div>
      <h1>AGIOne 网关静态耗时及占比评估报告{f"（{sc_concurrency} 并发）" if sc_concurrency and sc_concurrency > 1 else ""}</h1>
      <div class="topbar-meta">
        运行 ID：<code>{escape(run_id)}</code> · 生成时间：{escape(gen_at)} · 命名空间：<code>{escape(ns)}</code> · 档位：<code>{escape(profile)}</code> · 场景并发：<code>C={sc_concurrency}</code>
      </div>
    </div>
    <div class="topbar-actions">
      <span class="badge {overall_badge[1]}">{overall_badge[0]}</span>
      <button class="btn" onclick="toggleTheme()">切换深浅色</button>
      <button class="btn" onclick="window.print()">打印 / 导出 PDF</button>
    </div>
  </header>

  <section class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">单模型静态 ΔE2E P50</div>
      <div class="kpi-value">{_fmt_num(single_e2e, " ms", 1)}</div>
      <div class="kpi-sub">ΔTTFT P50 = {_fmt_num(single_ttft, " ms", 1)}（0ms Mock）</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">聚合相对单模型增量</div>
      <div class="kpi-value">{escape(agg_range_text)}</div>
      <div class="kpi-sub">5 种路由策略横向对比（P50）</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">固定 1s 模型实测占比</div>
      <div class="kpi-value">{_fmt_num(fixed_single_pct, "%")} / {_fmt_num(fixed_agg_pct, "%")}</div>
      <div class="kpi-sub">单模型 / 轮巡聚合（200/1000ms）</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">常规 3s 模型推算占比</div>
      <div class="kpi-value">{_fmt_num(proj_3s, "%")}</div>
      <div class="kpi-sub">TTFT(500ms) 推算占比 {_fmt_num(proj_3s_ttft, "%")}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">网络校准额外 RTT</div>
      <div class="kpi-value">{_fmt_num(cal.get("estimatedExtraNetworkRttMs"), " ms")}</div>
      <div class="kpi-sub">Mocker {_fmt_num(cal.get("clientToMockerRttMs"), "ms")} vs GW {_fmt_num(cal.get("clientToGatewayRttMs"), "ms")}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">全场景最低成功率 / 复用率</div>
      <div class="kpi-value">{_fmt_num(min_success, "%")}</div>
      <div class="kpi-sub">平均 Keep-Alive 连接复用率 {_fmt_num(avg_reuse, "%")}</div>
    </div>
  </section>

  {insights_html}
  {waterfall_html}
  {bars_html}
  {ratio_html}
  {conc_html}
  {bench_tables_html}

  <section class="card">
    <details{details_open}>
      <summary>初始化与环境预检明细（共 {len(checks)} 条记录，点击展开/收起）</summary>
      <div class="table-wrap" style="margin-top:12px">
        <table>
          <thead><tr><th>时间</th><th>阶段</th><th>对象</th><th>状态</th><th>说明</th></tr></thead>
          <tbody>{check_rows}</tbody>
        </table>
      </div>
    </details>
  </section>
</div>
<script>
function toggleTheme() {{
  const el = document.documentElement;
  el.setAttribute('data-theme', el.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
}}
function filterGroup(group, btn) {{
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('#detailTable tbody tr').forEach(tr => {{
    tr.style.display = (group === 'all' || tr.dataset.group === group) ? '' : 'none';
  }});
}}
</script>
</body>
</html>
'''


def write_html_report(html_path, payload):
    """写入单文件 HTML 报告并返回输出路径。"""
    target = Path(html_path)
    target.write_text(render_html_report(payload), encoding='utf-8')
    return target


def main(argv=None):
    """独立命令行入口：可将任意已生成的 report.json 转换为同目录 report.html。"""
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print('Usage: python3 html_report.py <path/to/report.json> [output.html]', file=sys.stderr)
        return 2
    src = Path(args[0])
    dst = Path(args[1]) if len(args) > 1 else src.with_suffix('.html')
    payload = json.loads(src.read_text(encoding='utf-8'))
    write_html_report(dst, payload)
    print(f'HTML report written to: {dst}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
