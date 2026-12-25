"""静态耗时与占比统计引擎：分位数计算、网关净开销拆解、流式单帧开销及真实模型占比映射。"""
from collections import Counter
import math

from .catalog import REAL_MODEL_TIERS


def percentile(values, p):
    """线性插值法计算百分位数（p 范围 0~100）。"""
    clean = sorted(v for v in values if v is not None)
    if not clean:
        return None
    if len(clean) == 1:
        return round(clean[0], 3)
    pos = (p / 100.0) * (len(clean) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return round(clean[lo], 3)
    val = clean[lo] + (clean[hi] - clean[lo]) * (pos - lo)
    return round(val, 3)


def mean_or_none(values):
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 3)


def summarize_samples(samples, *, duration_sec=None):
    """对一组 ProbeSample 聚合统计分布、连接复用率、吞吐量与候选命中分布。"""
    total = len(samples)
    ok = [s for s in samples if s.success]
    ttfts = [s.ttft_ms for s in ok if s.ttft_ms is not None]
    e2es = [s.e2e_ms for s in ok]
    headers = [s.header_ms for s in ok if s.header_ms is not None]
    tails = [max(0.0, s.e2e_ms - s.ttft_ms) for s in ok if s.ttft_ms is not None]
    itls = [s.itl_p99_ms for s in ok if s.itl_p99_ms is not None]
    mocker_totals = [s.mocker_total_ms if s.mocker_total_ms is not None else s.mocker_plan_ms for s in ok]
    chunks = [s.chunk_count for s in ok if s.chunk_count > 0]
    reused = sum(1 for s in samples if s.connection_reused)
    models = Counter(s.actual_model for s in ok if s.actual_model)
    errors = Counter(s.error for s in samples if not s.success and s.error)

    qps = round(len(ok) / duration_sec, 2) if duration_sec and duration_sec > 0 else None
    return {
        'total': total,
        'successCount': len(ok),
        'errorCount': total - len(ok),
        'successRatePct': round((len(ok) / total) * 100.0, 2) if total else 0.0,
        'connectionReusedPct': round((reused / total) * 100.0, 2) if total else 0.0,
        'qps': qps,
        'ttft': {
            'mean': mean_or_none(ttfts),
            'p50': percentile(ttfts, 50),
            'p90': percentile(ttfts, 90),
            'p95': percentile(ttfts, 95),
            'p99': percentile(ttfts, 99),
            'max': round(max(ttfts), 3) if ttfts else None,
        },
        'e2e': {
            'mean': mean_or_none(e2es),
            'p50': percentile(e2es, 50),
            'p90': percentile(e2es, 90),
            'p95': percentile(e2es, 95),
            'p99': percentile(e2es, 99),
            'max': round(max(e2es), 3) if e2es else None,
        },
        'headerP50': percentile(headers, 50),
        'streamTailP50': percentile(tails, 50),
        'itlP99': percentile(itls, 99),
        'avgChunks': mean_or_none(chunks),
        'mockerServerP50': percentile(mocker_totals, 50),
        'candidateDistribution': dict(models),
        'errorBreakdown': dict(errors),
    }


def _sub(a, b):
    if a is None or b is None:
        return None
    return round(a - b, 3)


def _ratio_pct(delta, total):
    if delta is None or total is None or total <= 0:
        return None
    return round((delta / total) * 100.0, 2)


def compare_gateway_vs_direct(direct_stats, gateway_stats, *, extra_rtt_ms=0.0):
    """计算 AGIOne 网关相对直连 Mocker 的净开销 ΔT、纯网关计算开销、流式单帧开销与实测耗时占比。"""
    if not direct_stats or not gateway_stats:
        return None

    delta_ttft_p50 = _sub(gateway_stats['ttft']['p50'], direct_stats['ttft']['p50'])
    delta_ttft_p95 = _sub(gateway_stats['ttft']['p95'], direct_stats['ttft']['p95'])
    delta_ttft_p99 = _sub(gateway_stats['ttft']['p99'], direct_stats['ttft']['p99'])
    delta_e2e_p50 = _sub(gateway_stats['e2e']['p50'], direct_stats['e2e']['p50'])
    delta_e2e_p95 = _sub(gateway_stats['e2e']['p95'], direct_stats['e2e']['p95'])
    delta_e2e_p99 = _sub(gateway_stats['e2e']['p99'], direct_stats['e2e']['p99'])
    delta_tail_p50 = _sub(gateway_stats['streamTailP50'], direct_stats['streamTailP50'])

    avg_chunks = gateway_stats.get('avgChunks') or direct_stats.get('avgChunks')
    per_chunk_ms = None
    if delta_tail_p50 is not None and avg_chunks and avg_chunks > 1:
        per_chunk_ms = round(delta_tail_p50 / avg_chunks, 4)

    pure_ttft_p50 = round(max(0.0, delta_ttft_p50 - extra_rtt_ms), 3) if delta_ttft_p50 is not None else None
    pure_e2e_p50 = round(max(0.0, delta_e2e_p50 - extra_rtt_ms), 3) if delta_e2e_p50 is not None else None

    return {
        'deltaTtftP50Ms': delta_ttft_p50,
        'deltaTtftP95Ms': delta_ttft_p95,
        'deltaTtftP99Ms': delta_ttft_p99,
        'deltaE2eP50Ms': delta_e2e_p50,
        'deltaE2eP95Ms': delta_e2e_p95,
        'deltaE2eP99Ms': delta_e2e_p99,
        'pureGatewayTtftP50Ms': pure_ttft_p50,
        'pureGatewayE2eP50Ms': pure_e2e_p50,
        'deltaStreamTailP50Ms': delta_tail_p50,
        'deltaPerChunkMs': per_chunk_ms,
        'measuredTtftRatioPct': _ratio_pct(delta_ttft_p50, gateway_stats['ttft']['p50']),
        'measuredE2eRatioPct': _ratio_pct(delta_e2e_p50, gateway_stats['e2e']['p50']),
        'extraNetworkRttMs': round(extra_rtt_ms, 3),
    }


def project_real_model_ratios(delta_ttft_ms, delta_e2e_ms):
    """基于 0ms 静态净开销 ΔT，推算在不同典型真实大模型耗时档位下的等效网关耗时占比。"""
    rows = []
    for tier_name, model_ttft_ms, model_e2e_ms in REAL_MODEL_TIERS:
        ttft_pct = None
        if delta_ttft_ms is not None and (model_ttft_ms + max(0.0, delta_ttft_ms)) > 0:
            ttft_pct = round((max(0.0, delta_ttft_ms) / (model_ttft_ms + max(0.0, delta_ttft_ms))) * 100.0, 2)
        e2e_pct = None
        if delta_e2e_ms is not None and (model_e2e_ms + max(0.0, delta_e2e_ms)) > 0:
            e2e_pct = round((max(0.0, delta_e2e_ms) / (model_e2e_ms + max(0.0, delta_e2e_ms))) * 100.0, 2)
        rows.append({
            'tier': tier_name,
            'modelTtftMs': model_ttft_ms,
            'modelE2eMs': model_e2e_ms,
            'projectedTtftRatioPct': ttft_pct,
            'projectedE2eRatioPct': e2e_pct,
        })
    return rows


def summarize_agione_observations(rows):
    """汇总 AGIOne /model-observation/provider/calls 返回的平台侧 ttftMs 与 e2eMs。"""
    if not rows:
        return None
    ttfts = [float(r['ttftMs']) for r in rows if r.get('ttftMs') is not None]
    e2es = [float(r['e2eMs']) for r in rows if r.get('e2eMs') is not None]
    statuses = Counter(str(r.get('resultStatus') or 'UNKNOWN') for r in rows)
    actuals = Counter(str(r.get('actualPlatformModelId') or 'unknown') for r in rows)
    return {
        'matchedCalls': len(rows),
        'ttftP50Ms': percentile(ttfts, 50),
        'e2eP50Ms': percentile(e2es, 50),
        'statuses': dict(statuses),
        'actualModels': dict(actuals),
    }
