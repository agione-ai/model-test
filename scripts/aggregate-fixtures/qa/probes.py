"""Bounded JSON/SSE probes and reconciliation against Provider call observations."""
from collections import Counter
from datetime import datetime, timedelta
import json
import math
import time
from urllib.error import HTTPError
from urllib.request import Request

from .client import Blocked, OPENER
from .report import TZ
from .schema import MEMBERS, STRATEGIES

TOKENS = 96
LABELS = dict(zip((model for _, model in MEMBERS), 'ABC'))


def invoke(url, model, stream, headers=None):
    request = Request(url, data=json.dumps(dict(model=model, stream=stream, max_tokens=100,
                      messages=[dict(role='user',content='Synthetic routing comparison. Reply briefly.')])).encode(),
                      headers={'Content-Type':'application/json', **(headers or {})}, method='POST')
    now = time.monotonic()
    result = dict(http=None,ttft=None,elapsed=None,tokens=None,hit=None,model=None,error=None,complete=False)
    try:
        try:
            response = OPENER.open(request, timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            result['http'] = response.status
            if response.status == 200 and stream:
                size = 0
                while raw := response.readline(128 * 1024):
                    size += len(raw)
                    if size > 1024*1024 or time.monotonic()-now > 20:
                        raise TimeoutError('SSE budget')
                    line = raw.decode().strip()
                    if not line.startswith('data:'):
                        continue
                    data = line[5:].strip()
                    if data == '[DONE]':
                        result['complete'] = True
                        break
                    block = json.loads(data)
                    result['model'] = block.get('model',result['model'])
                    result['tokens'] = (block.get('usage') or {}).get('completion_tokens',result['tokens'])
                    if result['ttft'] is None and any((c.get('delta') or {}).get('content') for c in block.get('choices',[])):
                        result['ttft'] = round((time.monotonic()-now)*1000)
            elif not stream:
                data = json.loads(response.read(1024*1024))
                result['model'] = data.get('model')
                result['tokens'] = (data.get('usage') or {}).get('completion_tokens')
                result['complete'] = bool(data.get('choices'))
                result['error'] = (data.get('error') or {}).get('code')
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        result['error'] = type(exc).__name__
    result['elapsed'] = round((time.monotonic()-now)*1000)
    result['hit'] = LABELS.get(result['model'])
    return result


def metrics(result):
    return {k:result[k] for k in ('http','ttft','elapsed','tokens')}


def mock_smoke(app, fixtures, add):
    ok = True
    for code, model, _, _, fail in fixtures:
        for stream in (False,True):
            p = invoke(f'{app}/mocker/{code}/v1/chat/completions',model,stream)
            if not fail:
                passed = (p['http']==200 and p['complete'] and p['tokens']==TOKENS and p['model']==model
                          and (not stream or p['ttft'] is not None))
            elif not stream:
                passed = p['http']==500 and p['error']=='model_mocker_error'
            else:
                passed = p['http']==200 and not p['complete'] and not p['error'] and ((p['ttft'] is None)==(code=='91004'))
            ok &= passed
            add('Mock HTTP',f'{code} {"SSE" if stream else "JSON"}','PASS' if passed else 'FAIL',
                'Completed' if p['complete'] else 'Incomplete by design' if passed else 'Unexpected response',**metrics(p))
    return ok


def actual_routes(api, ident, hour):
    # 按测试聚合及整小时窗口筛选，只保留证据字段，不接触业务请求和输出正文。
    q = dict(requestedModelId=ident, startTime=hour.strftime('%Y-%m-%d %H:%M:%S'),
             endTime=(hour+timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S'))
    return {str(r['callId']):r for r in api.pages('provider','/model-observation/provider/calls', **q)
            if r.get('callId') is not None and str(r.get('requestedModelId'))==ident}


def series(api, name, case, n, stream, add, *, primary=True):
    hits = []
    auth = {**api.headers, 'Authorization':'Bearer '+api.model_key}
    for i in range(1,n+1):
        p = invoke(api.inference,name,stream,auth)
        ok = (p['http']==200 and p['complete'] and p['tokens']==TOKENS and p['hit']
              and (not stream or p['ttft'] is not None))
        add('Gateway 请求',f'{case} #{i:02}', 'PASS' if ok else 'FAIL',
            '响应完整。' if p['complete'] else '响应未完成或无法验证。',
            kind='call', primary=primary, model=name, candidate=p['hit'], **metrics(p))
        if not ok:
            raise Blocked('Gateway response was not complete or did not identify an expected Mock.')
        hits.append(p['hit'])
    return hits


def establish_evidence(api, ns, ident, hour, before, counts):
    labels = {f'{ns}-{code}':v for (code,_),v in zip(MEMBERS,'ABC')}
    if datetime.now(TZ).replace(minute=0,second=0,microsecond=0) != hour:
        raise Blocked('Request batch crossed an hourly evidence boundary. Retry in a fresh hour window.')
    status = None
    for _ in range(6):
        rows = actual_routes(api,ident,hour)
        new = [r for k,r in rows.items() if k not in before]
        status = Counter(labels.get(r.get('actualPlatformModelId'),'unknown') for r in new
                         if r.get('resultStatus') == 'SUCCEEDED')
        if status == counts and len(new) == sum(counts.values()):
            return
        time.sleep(0.8)
    raise Blocked('Provider facts do not match this Gateway batch (missing, extra or ambiguous records).')


def evaluate_strategy(slug, hits, *, fault_enabled=False):
    """按策略特征评估主测样本命中序列，返回 (passed, reason)。"""
    n = len(hits)
    counts = Counter(hits)
    a, b, c = (counts[k] for k in 'ABC')
    if slug == 'price':
        # 权重 1/4/8 对应理论比例 8:2:1，容忍小样本下 B 与 C 打平，要求 A 占半数以上且不出现 C > B。
        return a > n / 2 and a > b and b >= c, '预期 A 占比大于 50%，且 A > B >= C。'
    if slug == 'random':
        # 权重 1/4/8 下 A 理论占比仅 7.7%，不因小概率 A=0 误判，重点验证 C > B > A 统计方向。
        return c > b > a, '预期 C > B > A；仅验证本轮样本的统计方向。'
    if slug == 'round-robin':
        # 兼容 XAPI 多实例本地游标偶尔切换相位：整体分布均衡且绝大多数相邻请求不重复命中同一候选。
        spread = max(a, b, c) - min(a, b, c)
        transitions = sum(1 for i in range(1, n) if hits[i] != hits[i - 1])
        non_repeat_ok = n <= 1 or transitions >= math.ceil((n - 1) * 0.9)
        return spread <= max(2, math.ceil(n * 0.1)) and non_repeat_ok, '预期整体分布均衡且相邻请求基本不重复（兼容多实例游标偶发切换）。'
    if slug == 'experience':
        return a >= math.ceil(n * 0.6) and a > max(b, c), '基线 SSE 冒烟，未验证单实例亲和或均衡预热；预期 A 至少占 60%。'
    if fault_enabled:
        # 故障转移已验证；恢复后允许健康平局向最快候选集中，要求曾故障的 B 明显低于健康候选均值且低于最优健康候选。
        return b < (a + c) / 2 and max(a, c) > b, '隔离 Mock 已证实 B 发生一次故障；恢复后预期 B 命中低于健康候选均值。'
    return None, None


def verify_case(api, ns, slug, ident, n, add, *, fault=None):
    label = next(name for key,_,name in STRATEGIES if key == slug)
    model = f'{ns}-route-{slug}'
    hour = datetime.now(TZ).replace(minute=0,second=0,microsecond=0)
    before = actual_routes(api,ident,hour)
    if slug == 'success' and fault:
        before = fault(api,model,ident,hour,before,add)
    elif slug == 'success':
        n = min(n,6)
    hits = series(api,model,label,n,slug=='experience',add)
    counts = Counter(hits)
    establish_evidence(api,ns,ident,hour,before,counts)
    a,b,c = (counts[k] for k in 'ABC')
    passed, why = evaluate_strategy(slug, hits, fault_enabled=bool(fault))
    if passed is None:
        add('策略断言',label,'NOT_RUN',f'健康请求已对账 A/B/C={a}/{b}/{c}；未启用故障对照。',kind='verdict')
        return
    add('策略断言',label,'PASS' if passed else 'FAIL', f'Gateway 与 Provider 已对账，n={n}。{why}',kind='verdict')
