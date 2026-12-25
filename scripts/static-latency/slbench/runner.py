"""静态耗时与占比测试执行编排器（环境校准 -> 预热 -> 单模型全场景 -> 聚合与 Failover -> 梯度并发）。"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
import json
import time
from zoneinfo import ZoneInfo

from .catalog import MOCKERS_BY_CODE, PROFILE_INCLUDES
from .http_probe import KeepAlivePool, build_request_body, execute_probe, measure_tcp_rtt_ms
from .metrics import (
    compare_gateway_vs_direct,
    project_real_model_ratios,
    summarize_agione_observations,
    summarize_samples,
)

TZ = ZoneInfo('Asia/Shanghai')


@dataclass(frozen=True)
class BenchmarkScenario:
    """单个静态耗时测试场景定义。"""
    scenario_id: str
    title: str
    group: str  # protocol | billing | payload | fixed_ratio | aggregate | failover
    mocker_code: str
    protocol: str
    stream: bool
    agione_kind: str  # 'direct' | 'aggregate'
    agione_slug: str
    prompt_bytes: int = 256
    include_tools: bool = False
    profile: str = 'core'


SCENARIOS = (
    # --- 1. 协议与流式基线（0ms） ---
    BenchmarkScenario('chat-0ms-json', 'Chat 0ms 非流式', 'protocol', '92001', 'OPENAI_CHAT_COMPLETIONS', False, 'direct', 'chat-0ms', profile='quick'),
    BenchmarkScenario('chat-0ms-sse', 'Chat 0ms 流式(32帧)', 'protocol', '92001', 'OPENAI_CHAT_COMPLETIONS', True, 'direct', 'chat-0ms', profile='quick'),
    BenchmarkScenario('responses-0ms-json', 'Responses 0ms 非流式', 'protocol', '92002', 'OPENAI_RESPONSES', False, 'direct', 'responses-0ms', profile='core'),
    BenchmarkScenario('responses-0ms-sse', 'Responses 0ms 流式(32帧)', 'protocol', '92002', 'OPENAI_RESPONSES', True, 'direct', 'responses-0ms', profile='core'),
    BenchmarkScenario('anthropic-0ms-json', 'Anthropic 0ms 非流式', 'protocol', '92003', 'ANTHROPIC_MESSAGES', False, 'direct', 'anthropic-0ms', profile='core'),
    BenchmarkScenario('anthropic-0ms-sse', 'Anthropic 0ms 流式(32帧)', 'protocol', '92003', 'ANTHROPIC_MESSAGES', True, 'direct', 'anthropic-0ms', profile='core'),
    # --- 2. 计费模式对照（免费 vs Token 收费） ---
    BenchmarkScenario('chat-0ms-free-json', 'Chat 0ms 免费对照组', 'billing', '92001', 'OPENAI_CHAT_COMPLETIONS', False, 'direct', 'chat-0ms-free', profile='core'),
    # --- 3. 负载大小、高频多帧与 Tool Call ---
    BenchmarkScenario('chat-0ms-payload-16k', 'Chat 0ms 大报文(16KB)', 'payload', '92001', 'OPENAI_CHAT_COMPLETIONS', False, 'direct', 'chat-0ms', prompt_bytes=16384, profile='core'),
    BenchmarkScenario('chat-0ms-payload-64k', 'Chat 0ms 大报文(64KB)', 'payload', '92001', 'OPENAI_CHAT_COMPLETIONS', False, 'direct', 'chat-0ms', prompt_bytes=65536, profile='core'),
    BenchmarkScenario('chat-0ms-payload-256k', 'Chat 0ms 超大报文(256KB)', 'payload', '92001', 'OPENAI_CHAT_COMPLETIONS', False, 'direct', 'chat-0ms', prompt_bytes=262144, profile='full'),
    BenchmarkScenario('chat-0ms-burst200-sse', 'Chat 0ms 高频流式(200帧)', 'payload', '92011', 'OPENAI_CHAT_COMPLETIONS', True, 'direct', 'chat-burst200', profile='core'),
    BenchmarkScenario('chat-0ms-tools-sse', 'Chat 0ms ToolCall 流式', 'payload', '92012', 'OPENAI_CHAT_COMPLETIONS', True, 'direct', 'chat-tools', include_tools=True, profile='core'),
    # --- 4. 固定常数耗时对照（实测真实占比与流式尾包） ---
    BenchmarkScenario('chat-fixed-1s-sse', 'Chat 固定1s 流式(200/1000ms)', 'fixed_ratio', '92021', 'OPENAI_CHAT_COMPLETIONS', True, 'direct', 'chat-fixed-1s-a', profile='quick'),
    BenchmarkScenario('chat-fixed-5s-sse', 'Chat 固定5s 流式(1000/5000ms)', 'fixed_ratio', '92022', 'OPENAI_CHAT_COMPLETIONS', True, 'direct', 'chat-fixed-5s', profile='full'),
    # --- 5. 聚合模型 5 大策略 + Failover + 固定1s聚合 ---
    BenchmarkScenario('agg-rr-0ms-sse', '聚合-轮巡(0ms 流式)', 'aggregate', '92001', 'OPENAI_CHAT_COMPLETIONS', True, 'aggregate', 'agg-rr-0ms', profile='quick'),
    BenchmarkScenario('agg-price-0ms-sse', '聚合-价格优先(0ms 流式)', 'aggregate', '92001', 'OPENAI_CHAT_COMPLETIONS', True, 'aggregate', 'agg-price-0ms', profile='core'),
    BenchmarkScenario('agg-success-0ms-sse', '聚合-成功率优先(0ms 流式)', 'aggregate', '92001', 'OPENAI_CHAT_COMPLETIONS', True, 'aggregate', 'agg-success-0ms', profile='core'),
    BenchmarkScenario('agg-exp-0ms-sse', '聚合-体验优先(0ms 流式)', 'aggregate', '92001', 'OPENAI_CHAT_COMPLETIONS', True, 'aggregate', 'agg-exp-0ms', profile='core'),
    BenchmarkScenario('agg-random-0ms-sse', '聚合-加权随机(0ms 流式)', 'aggregate', '92001', 'OPENAI_CHAT_COMPLETIONS', True, 'aggregate', 'agg-random-0ms', profile='core'),
    BenchmarkScenario('agg-failover-0ms-json', '聚合-故障转移(0ms 非流式)', 'failover', '92001', 'OPENAI_CHAT_COMPLETIONS', False, 'aggregate', 'agg-failover-0ms', profile='core'),
    BenchmarkScenario('agg-fixed-1s-sse', '聚合-固定1s轮巡(流式)', 'fixed_ratio', '92021', 'OPENAI_CHAT_COMPLETIONS', True, 'aggregate', 'agg-fixed-1s', profile='quick'),
)


def scenarios_for_profile(profile):
    allowed = PROFILE_INCLUDES[profile]
    return [sc for sc in SCENARIOS if sc.profile in allowed]


class StaticLatencyRunner:
    """编排直连基线与 AGIOne 网关成对压测、三点对账与并发阶梯分析。"""

    def __init__(self, *, app_url, client=None, inventory=None, env=None,
                 samples=30, fixed_samples=10, warmup=5, scenario_concurrency=1,
                 concurrency_levels=(1, 10), direct_only=False, extra_gw_mocker_rtt_ms=0.0):
        self.app_url = app_url.rstrip('/')
        self.client = client
        self.inventory = inventory or {'direct': {}, 'aggregate': {}}
        self.env = env or {}
        self.samples = max(1, samples)
        self.fixed_samples = max(1, fixed_samples)
        self.warmup = max(0, warmup)
        self.scenario_concurrency = max(1, int(scenario_concurrency))
        self.concurrency_levels = tuple(concurrency_levels)
        self.direct_only = direct_only
        self.gw_to_mocker_rtt_ms = float(extra_gw_mocker_rtt_ms or 0.0)
        self.calibration = {}

    def run(self, *, profile='core'):
        """执行完整静态耗时评估并返回结构化结果字典。"""
        pool = KeepAlivePool(timeout=45.0)
        try:
            self._calibrate_network()
            scenario_results = []
            for sc in scenarios_for_profile(profile):
                if sc.group in ('aggregate', 'failover') and self.direct_only:
                    continue
                res = self._run_scenario(pool, sc)
                scenario_results.append(res)

            self._enrich_relative_deltas(scenario_results)
            concurrency_results = self._run_concurrency_ladder(pool, profile=profile)
            return {
                'scenarioConcurrency': self.scenario_concurrency,
                'calibration': self.calibration,
                'scenarios': scenario_results,
                'concurrency': concurrency_results,
            }
        finally:
            pool.close_all()

    def _calibrate_network(self):
        """Stage 0：测量客户端到 Mocker 与客户端到 AGIOne 的基础 TCP RTT，用于扣除网络多跳基线。"""
        direct_rtt = measure_tcp_rtt_ms(self.app_url, samples=8)
        gw_rtt = None
        if self.client and not self.direct_only:
            gw_rtt = measure_tcp_rtt_ms(self.client.base, samples=8)
        extra_rtt = 0.0
        if direct_rtt is not None and gw_rtt is not None:
            # 网关链路额外网络基线 ≈ (Client->GW + GW->Mocker - Client->Mocker)
            extra_rtt = max(0.0, gw_rtt + self.gw_to_mocker_rtt_ms - direct_rtt)
        self.calibration = {
            'clientToMockerRttMs': direct_rtt,
            'clientToGatewayRttMs': gw_rtt,
            'gatewayToMockerRttMs': self.gw_to_mocker_rtt_ms,
            'estimatedExtraNetworkRttMs': round(extra_rtt, 3),
        }

    def _direct_endpoint(self, mocker_code):
        spec = MOCKERS_BY_CODE[mocker_code]
        return f'{self.app_url}/mocker/{spec.code}{spec.agione_endpoint_path}', spec.model

    def _gateway_target(self, sc):
        if self.direct_only or not self.client:
            return None
        bucket = self.inventory.get(sc.agione_kind) or {}
        entry = bucket.get(sc.agione_slug)
        if not entry:
            return None
        return {
            'url': self.client.inference_url(entry['endpointPath']),
            'model': entry['platformModelId'],
            'rootId': entry['rootId'],
            'headers': self.client.inference_headers(sc.protocol),
        }

    def _execute_batch(self, pool, *, scenario_id, target_kind, url, protocol, model,
                       stream, headers, body_bytes, count, concurrency):
        """按指定并发度批量执行请求，返回 (samples, elapsed_sec, cold_first_e2e_ms)。"""
        cold_ms = None
        # Stage 1：预热连接池与服务端缓存；记录第 1 条冷请求耗时但不计入稳态样本。
        if self.warmup > 0:
            warm_count = min(max(self.warmup, concurrency), 20)
            warm_samples = self._dispatch(pool, scenario_id, target_kind, url, protocol,
                                          model, stream, headers, body_bytes, warm_count, min(concurrency, warm_count))
            if warm_samples and warm_samples[0].success:
                cold_ms = warm_samples[0].e2e_ms

        t0 = time.perf_counter()
        measured = self._dispatch(pool, scenario_id, target_kind, url, protocol,
                                  model, stream, headers, body_bytes, count, concurrency)
        elapsed = time.perf_counter() - t0
        return measured, elapsed, cold_ms

    def _dispatch(self, pool, scenario_id, target_kind, url, protocol, model,
                  stream, headers, body_bytes, count, concurrency):
        if concurrency <= 1:
            return [
                execute_probe(
                    pool,
                    scenario_id=scenario_id,
                    target_kind=target_kind,
                    url=url,
                    protocol=protocol,
                    model=model,
                    stream=stream,
                    headers=headers,
                    body_bytes=body_bytes,
                )
                for _ in range(count)
            ]

        samples = []
        with ThreadPoolExecutor(max_workers=concurrency) as executor:
            futures = [
                executor.submit(
                    execute_probe,
                    pool,
                    scenario_id=scenario_id,
                    target_kind=target_kind,
                    url=url,
                    protocol=protocol,
                    model=model,
                    stream=stream,
                    headers=headers,
                    body_bytes=body_bytes,
                )
                for _ in range(count)
            ]
            for fut in as_completed(futures):
                samples.append(fut.result())
        return samples

    def _run_scenario(self, pool, sc):
        """执行单个场景的直连基线 + AGIOne 网关成对测量，并拉取 AGIOne 观测对账。"""
        sc_c = self.scenario_concurrency
        if sc.group == 'fixed_ratio':
            count = max(self.fixed_samples, sc_c)
        else:
            count = max(self.samples, sc_c * 2 if sc_c > 1 else self.samples)
        direct_url, direct_model = self._direct_endpoint(sc.mocker_code)
        direct_body = json.dumps(
            build_request_body(sc.protocol, direct_model, stream=sc.stream,
                               prompt_bytes=sc.prompt_bytes, include_tools=sc.include_tools),
            separators=(',', ':'),
        ).encode('utf-8')

        direct_samples, direct_elapsed, direct_cold = self._execute_batch(
            pool,
            scenario_id=sc.scenario_id,
            target_kind='direct',
            url=direct_url,
            protocol=sc.protocol,
            model=direct_model,
            stream=sc.stream,
            headers={},
            body_bytes=direct_body,
            count=count,
            concurrency=sc_c,
        )
        direct_stats = summarize_samples(direct_samples, duration_sec=direct_elapsed)
        direct_stats['coldFirstE2eMs'] = direct_cold

        gw_stats = None
        comparison = None
        projected_ratios = []
        agione_obs = None
        gw_target = self._gateway_target(sc)
        if gw_target:
            hour_start = datetime.now(TZ).replace(minute=0, second=0, microsecond=0)
            before_obs = {}
            try:
                before_obs = self.client.provider_calls(gw_target['rootId'], hour_start)
            except Exception:
                before_obs = {}

            gw_body = json.dumps(
                build_request_body(sc.protocol, gw_target['model'], stream=sc.stream,
                                   prompt_bytes=sc.prompt_bytes, include_tools=sc.include_tools),
                separators=(',', ':'),
            ).encode('utf-8')
            gw_samples, gw_elapsed, gw_cold = self._execute_batch(
                pool,
                scenario_id=sc.scenario_id,
                target_kind='gateway',
                url=gw_target['url'],
                protocol=sc.protocol,
                model=gw_target['model'],
                stream=sc.stream,
                headers=gw_target['headers'],
                body_bytes=gw_body,
                count=count,
                concurrency=sc_c,
            )
            gw_stats = summarize_samples(gw_samples, duration_sec=gw_elapsed)
            gw_stats['coldFirstE2eMs'] = gw_cold
            extra_rtt = self.calibration.get('estimatedExtraNetworkRttMs', 0.0)
            comparison = compare_gateway_vs_direct(direct_stats, gw_stats, extra_rtt_ms=extra_rtt)
            if comparison and sc.group != 'fixed_ratio':
                projected_ratios = project_real_model_ratios(
                    comparison.get('deltaTtftP50Ms'),
                    comparison.get('deltaE2eP50Ms'),
                )
            agione_obs = self._fetch_new_observations(gw_target['rootId'], hour_start, before_obs, count)

        return {
            'scenarioId': sc.scenario_id,
            'title': sc.title,
            'group': sc.group,
            'protocol': sc.protocol,
            'stream': sc.stream,
            'concurrency': sc_c,
            'mockerCode': sc.mocker_code,
            'agioneModel': gw_target['model'] if gw_target else None,
            'direct': direct_stats,
            'gateway': gw_stats,
            'overhead': comparison,
            'projectedRatios': projected_ratios,
            'agioneObservation': agione_obs,
        }

    def _fetch_new_observations(self, root_id, hour_start, before_obs, expected_count):
        """等待并汇总本批次在 AGIOne 侧落盘的调用观测记录，用于三点耗时对账。"""
        if not self.client:
            return None
        new_rows = []
        for _ in range(2):
            try:
                after = self.client.provider_calls(root_id, hour_start)
                new_rows = [row for cid, row in after.items() if cid not in before_obs]
                if len(new_rows) >= expected_count:
                    break
            except Exception:
                return None
            time.sleep(0.5)
        return summarize_agione_observations(new_rows)

    def _enrich_relative_deltas(self, results):
        """计算派生相对增量：聚合相对单模型额外耗时、收费相对免费计费开销。"""
        by_id = {r['scenarioId']: r for r in results}
        single_sse_gw = (by_id.get('chat-0ms-sse') or {}).get('gateway')
        single_json_gw = (by_id.get('chat-0ms-json') or {}).get('gateway')
        free_json_gw = (by_id.get('chat-0ms-free-json') or {}).get('gateway')

        for r in results:
            gw = r.get('gateway')
            if not gw:
                continue
            if r['group'] == 'aggregate' and single_sse_gw:
                agg_e2e = gw['e2e']['p50']
                base_e2e = single_sse_gw['e2e']['p50']
                if agg_e2e is not None and base_e2e is not None:
                    r['extraVsSingleDirectP50Ms'] = round(agg_e2e - base_e2e, 3)
            elif r['group'] == 'failover' and single_json_gw:
                f_e2e = gw['e2e']['p50']
                base_e2e = single_json_gw['e2e']['p50']
                if f_e2e is not None and base_e2e is not None:
                    r['extraVsSingleDirectP50Ms'] = round(f_e2e - base_e2e, 3)
            elif r['scenarioId'] == 'chat-0ms-free-json' and single_json_gw:
                paid_e2e = single_json_gw['e2e']['p50']
                free_e2e = free_json_gw['e2e']['p50'] if free_json_gw else None
                if paid_e2e is not None and free_e2e is not None:
                    r['billingOverheadP50Ms'] = round(paid_e2e - free_e2e, 3)

    def _run_concurrency_ladder(self, pool, *, profile):
        """Stage 4：梯度并发压测（单模型 0ms 流式 + 轮巡聚合 0ms 流式），观察 QPS 与 P99 膨胀拐点。"""
        targets = [
            ('single-chat-0ms-sse', '单模型 Chat 0ms 流式', '92001', 'direct', 'chat-0ms'),
        ]
        if not self.direct_only:
            targets.append(('agg-rr-0ms-sse', '聚合模型 轮巡 0ms 流式', '92001', 'aggregate', 'agg-rr-0ms'))

        ladder = []
        extra_rtt = self.calibration.get('estimatedExtraNetworkRttMs', 0.0)
        for target_id, label, mocker_code, kind, slug in targets:
            baseline_p99 = None
            sc_stub = BenchmarkScenario(
                scenario_id=target_id,
                title=label,
                group='concurrency',
                mocker_code=mocker_code,
                protocol='OPENAI_CHAT_COMPLETIONS',
                stream=True,
                agione_kind=kind,
                agione_slug=slug,
                profile=profile,
            )
            direct_url, direct_model = self._direct_endpoint(mocker_code)
            direct_body = json.dumps(
                build_request_body('OPENAI_CHAT_COMPLETIONS', direct_model, stream=True),
                separators=(',', ':'),
            ).encode('utf-8')
            gw_target = self._gateway_target(sc_stub)

            for c in self.concurrency_levels:
                req_count = max(self.samples, c * 4)
                d_samples, d_elapsed, _ = self._execute_batch(
                    pool,
                    scenario_id=f'{target_id}-c{c}',
                    target_kind='direct',
                    url=direct_url,
                    protocol='OPENAI_CHAT_COMPLETIONS',
                    model=direct_model,
                    stream=True,
                    headers={},
                    body_bytes=direct_body,
                    count=req_count,
                    concurrency=c,
                )
                d_stats = summarize_samples(d_samples, duration_sec=d_elapsed)

                g_stats = None
                overhead = None
                p99_inflation = None
                if gw_target:
                    g_body = json.dumps(
                        build_request_body('OPENAI_CHAT_COMPLETIONS', gw_target['model'], stream=True),
                        separators=(',', ':'),
                    ).encode('utf-8')
                    g_samples, g_elapsed, _ = self._execute_batch(
                        pool,
                        scenario_id=f'{target_id}-c{c}',
                        target_kind='gateway',
                        url=gw_target['url'],
                        protocol='OPENAI_CHAT_COMPLETIONS',
                        model=gw_target['model'],
                        stream=True,
                        headers=gw_target['headers'],
                        body_bytes=g_body,
                        count=req_count,
                        concurrency=c,
                    )
                    g_stats = summarize_samples(g_samples, duration_sec=g_elapsed)
                    overhead = compare_gateway_vs_direct(d_stats, g_stats, extra_rtt_ms=extra_rtt)
                    cur_p99 = g_stats['e2e']['p99']
                    if baseline_p99 is None and cur_p99 and cur_p99 > 0:
                        baseline_p99 = cur_p99
                    if baseline_p99 and cur_p99 is not None:
                        p99_inflation = round(cur_p99 / baseline_p99, 2)

                ladder.append({
                    'targetId': target_id,
                    'label': label,
                    'concurrency': c,
                    'requests': req_count,
                    'direct': d_stats,
                    'gateway': g_stats,
                    'overhead': overhead,
                    'p99InflationRatio': p99_inflation,
                })
        return ladder
