"""高精度 Keep-Alive HTTP/SSE 探测客户端：支持多协议、连接复用统计、Server-Timing 解析与网络 RTT 校准。"""
from __future__ import annotations

from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import json
import re
import ssl
import threading
import time
from urllib.parse import urlsplit


SERVER_TIMING_RE = re.compile(r'([a-zA-Z0-9_-]+)\s*;\s*dur=([0-9.]+)')


@dataclass
class ProbeSample:
    """单次请求的精细客户端 + Mocker 响应头打点结果。"""
    scenario_id: str
    target_kind: str  # 'direct' | 'gateway'
    model: str
    protocol: str
    stream: bool
    http_status: int | None
    success: bool
    connection_reused: bool
    connect_ms: float | None
    header_ms: float | None
    ttft_ms: float | None
    e2e_ms: float
    chunk_count: int
    itl_p99_ms: float | None
    output_tokens: int | None
    actual_model: str | None
    mocker_plan_ms: float | None
    mocker_total_ms: float | None
    error: str | None = None


def parse_server_timing(header_value):
    """解析标准 Server-Timing 头，返回 {metric_name: dur_ms}。"""
    result = {}
    if not header_value:
        return result
    for name, val in SERVER_TIMING_RE.findall(header_value):
        try:
            result[name] = float(val)
        except ValueError:
            continue
    return result


def build_request_body(protocol, model, *, stream=False, prompt_bytes=256, include_tools=False):
    """按协议与负载大小构造确定性测试请求体。"""
    base_text = 'Static latency benchmark payload. '
    repeat = max(1, (prompt_bytes + len(base_text) - 1) // len(base_text))
    prompt = (base_text * repeat)[:max(32, prompt_bytes)]

    if protocol == 'OPENAI_CHAT_COMPLETIONS':
        body = {
            'model': model,
            'stream': stream,
            'max_tokens': 256,
            'messages': [{'role': 'user', 'content': prompt}],
        }
        if include_tools:
            body['tools'] = [{
                'type': 'function',
                'function': {
                    'name': 'get_cluster_latency',
                    'parameters': {
                        'type': 'object',
                        'properties': {'region': {'type': 'string'}},
                    },
                },
            }]
        return body

    if protocol == 'OPENAI_RESPONSES':
        return {'model': model, 'stream': stream, 'input': prompt}

    if protocol == 'ANTHROPIC_MESSAGES':
        return {
            'model': model,
            'stream': stream,
            'max_tokens': 256,
            'messages': [{'role': 'user', 'content': prompt}],
        }

    if protocol in ('VOLC_IMAGE_GENERATIONS', 'ALI_IMAGE_GENERATIONS'):
        return {'model': model, 'prompt': prompt, 'size': '1024x1024', 'n': 1}

    if protocol in ('VOLC_VIDEO_TASKS', 'ALI_VIDEO_TASKS'):
        return {'model': model, 'content': [{'type': 'text', 'text': prompt}]}

    if protocol == 'MINIMAX_SPEECH_T2A':
        return {'model': model, 'text': prompt, 'stream': stream}

    raise ValueError(f'Unsupported protocol: {protocol}')


class KeepAlivePool:
    """线程局部 Keep-Alive 连接池，保证压测期高连接复用率并准确计量建连耗时。"""

    def __init__(self, timeout=30.0):
        self.timeout = timeout
        self._local = threading.local()
        self._lock = threading.Lock()
        self._all_conns = []

    def acquire(self, scheme, host, port):
        """获取或建立目标 (scheme, host, port) 的持久化连接，返回 (conn, reused, connect_ms)。"""
        cache = getattr(self._local, 'conns', None)
        if cache is None:
            cache = {}
            self._local.conns = cache
        key = (scheme, host, port)
        conn = cache.get(key)
        if conn is not None and conn.sock is not None:
            return conn, True, 0.0

        t0 = time.perf_counter()
        if scheme == 'https':
            ctx = ssl.create_default_context()
            conn = HTTPSConnection(host, port, timeout=self.timeout, context=ctx)
        else:
            conn = HTTPConnection(host, port, timeout=self.timeout)
        conn.connect()
        connect_ms = (time.perf_counter() - t0) * 1000.0
        cache[key] = conn
        with self._lock:
            self._all_conns.append(conn)
        return conn, False, connect_ms

    def invalidate(self, scheme, host, port):
        cache = getattr(self._local, 'conns', None)
        if not cache:
            return
        conn = cache.pop((scheme, host, port), None)
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass

    def close_all(self):
        with self._lock:
            for conn in self._all_conns:
                try:
                    conn.close()
                except OSError:
                    pass
            self._all_conns.clear()


def _extract_sse_event_info(protocol, data_text):
    """从各协议的 SSE data 载荷提取 (is_content, actual_model, output_tokens, is_done)。"""
    if data_text == '[DONE]':
        return False, None, None, True
    try:
        block = json.loads(data_text)
    except ValueError:
        return False, None, None, False

    if protocol == 'OPENAI_CHAT_COMPLETIONS':
        model = block.get('model')
        tokens = (block.get('usage') or {}).get('completion_tokens')
        has_content = any(
            (c.get('delta') or {}).get('content') or (c.get('delta') or {}).get('tool_calls')
            for c in (block.get('choices') or [])
        )
        return has_content, model, tokens, False

    if protocol == 'OPENAI_RESPONSES':
        ev_type = block.get('type') or ''
        resp = block.get('response') or {}
        model = resp.get('model') or block.get('model')
        tokens = (resp.get('usage') or {}).get('output_tokens')
        has_content = ev_type in ('response.output_text.delta', 'response.function_call_arguments.delta')
        return has_content, model, tokens, ev_type == 'response.completed'

    if protocol == 'ANTHROPIC_MESSAGES':
        ev_type = block.get('type') or ''
        msg = block.get('message') or {}
        model = msg.get('model')
        tokens = (block.get('usage') or {}).get('output_tokens')
        has_content = ev_type == 'content_block_delta'
        return has_content, model, tokens, ev_type == 'message_stop'

    if protocol == 'MINIMAX_SPEECH_T2A':
        has_content = bool((block.get('data') or {}).get('audio'))
        return has_content, block.get('model'), None, False

    return False, block.get('model'), None, False


def _extract_non_stream_info(protocol, payload):
    """从非流式 JSON 响应中提取 (complete, actual_model, output_tokens)。"""
    if not isinstance(payload, dict):
        return False, None, None
    if protocol == 'OPENAI_CHAT_COMPLETIONS':
        return bool(payload.get('choices')), payload.get('model'), (payload.get('usage') or {}).get('completion_tokens')
    if protocol == 'OPENAI_RESPONSES':
        return bool(payload.get('output')), payload.get('model'), (payload.get('usage') or {}).get('output_tokens')
    if protocol == 'ANTHROPIC_MESSAGES':
        return bool(payload.get('content')), payload.get('model'), (payload.get('usage') or {}).get('output_tokens')
    if protocol in ('VOLC_IMAGE_GENERATIONS', 'ALI_IMAGE_GENERATIONS'):
        ok = bool(payload.get('data') or payload.get('output'))
        return ok, payload.get('model'), None
    if protocol in ('VOLC_VIDEO_TASKS', 'ALI_VIDEO_TASKS'):
        ok = bool(payload.get('id') or (payload.get('output') or {}).get('task_id'))
        return ok, payload.get('model'), None
    if protocol == 'MINIMAX_SPEECH_T2A':
        ok = bool((payload.get('data') or {}).get('audio')) or (payload.get('base_resp') or {}).get('status_code') == 0
        return ok, payload.get('model'), None
    return True, payload.get('model'), None


def execute_probe(pool, *, scenario_id, target_kind, url, protocol, model, stream,
                  headers=None, body_bytes=None, method='POST'):
    """执行单次探测并记录精确纳秒级单调时钟指标（连接复用、首包、逐帧间隔、端到端与 Server-Timing）。"""
    parsed = urlsplit(url)
    scheme = parsed.scheme
    host = parsed.hostname
    port = parsed.port or (443 if scheme == 'https' else 80)
    path = parsed.path + ('?' + parsed.query if parsed.query else '')

    req_headers = {'Connection': 'keep-alive', **(headers or {})}
    if method == 'POST':
        req_headers.setdefault('Content-Type', 'application/json')

    t_start = time.perf_counter()
    reused = False
    connect_ms = None
    header_ms = None
    ttft_ms = None
    chunk_count = 0
    itl_list = []
    last_chunk_ts = None
    output_tokens = None
    actual_model = None
    http_status = None
    mocker_plan_ms = None
    mocker_total_ms = None
    success = False
    error = None

    try:
        conn, reused, connect_ms = pool.acquire(scheme, host, port)
        # 复用连接后以请求发送前作为逻辑请求起点，使新建连耗时可被独立观测。
        t_req = time.perf_counter()
        try:
            conn.request(method, path, body=body_bytes, headers=req_headers)
            response = conn.getresponse()
        except (HTTPException, OSError):
            # 服务端主动关闭空闲 Keep-Alive 连接时自动重建一次。
            pool.invalidate(scheme, host, port)
            conn, reused, connect_ms = pool.acquire(scheme, host, port)
            t_req = time.perf_counter()
            conn.request(method, path, body=body_bytes, headers=req_headers)
            response = conn.getresponse()

        header_ms = (time.perf_counter() - t_req) * 1000.0
        http_status = response.status
        timing_map = parse_server_timing(response.getheader('Server-Timing'))
        mocker_plan_ms = timing_map.get('mocker_plan')
        mocker_total_ms = timing_map.get('mocker_total')

        if http_status == 200 and stream:
            done_seen = False
            while True:
                raw_line = response.readline()
                if not raw_line:
                    break
                line = raw_line.decode('utf-8', errors='replace').strip()
                if not line.startswith('data:'):
                    continue
                data_text = line[5:].strip()
                is_content, m_name, tok, is_done = _extract_sse_event_info(protocol, data_text)
                if m_name:
                    actual_model = m_name
                if tok is not None:
                    output_tokens = tok
                if is_content:
                    now_ts = time.perf_counter()
                    if ttft_ms is None:
                        ttft_ms = (now_ts - t_req) * 1000.0
                    elif last_chunk_ts is not None:
                        itl_list.append((now_ts - last_chunk_ts) * 1000.0)
                    last_chunk_ts = now_ts
                    chunk_count += 1
                if is_done:
                    done_seen = True
                    # 读完剩余尾部换行确保连接可复用。
                    break
            # 若仍有剩余字节，消费完保持 Keep-Alive 连接干净。
            response.read()
            success = done_seen and ttft_ms is not None
            if not success:
                error = 'incomplete_sse_stream'
        else:
            raw_body = response.read()
            if http_status == 200:
                ttft_ms = (time.perf_counter() - t_req) * 1000.0
                if raw_body:
                    payload = json.loads(raw_body.decode('utf-8', errors='replace'))
                    complete, actual_model, output_tokens = _extract_non_stream_info(protocol, payload)
                    success = complete
                    if not success:
                        error = 'incomplete_json_response'
                else:
                    success = True
            else:
                error = f'http_{http_status}'
                if raw_body:
                    try:
                        err_doc = json.loads(raw_body.decode('utf-8', errors='replace'))
                        err_code = (err_doc.get('error') or {}).get('code') or err_doc.get('code')
                        if err_code:
                            error = f'http_{http_status}:{err_code}'
                    except ValueError:
                        pass

        e2e_ms = (time.perf_counter() - t_req) * 1000.0
        if response.will_close:
            pool.invalidate(scheme, host, port)
    except (OSError, HTTPException, ValueError) as exc:
        pool.invalidate(scheme, host, port)
        e2e_ms = (time.perf_counter() - t_start) * 1000.0
        error = f'{type(exc).__name__}:{exc}'

    itl_p99 = None
    if itl_list:
        sorted_itl = sorted(itl_list)
        idx = min(len(sorted_itl) - 1, int(round(0.99 * (len(sorted_itl) - 1))))
        itl_p99 = sorted_itl[idx]

    return ProbeSample(
        scenario_id=scenario_id,
        target_kind=target_kind,
        model=model,
        protocol=protocol,
        stream=stream,
        http_status=http_status,
        success=success,
        connection_reused=reused,
        connect_ms=round(connect_ms, 3) if connect_ms is not None else None,
        header_ms=round(header_ms, 3) if header_ms is not None else None,
        ttft_ms=round(ttft_ms, 3) if ttft_ms is not None else None,
        e2e_ms=round(e2e_ms, 3),
        chunk_count=chunk_count,
        itl_p99_ms=round(itl_p99, 3) if itl_p99 is not None else None,
        output_tokens=output_tokens,
        actual_model=actual_model,
        mocker_plan_ms=round(mocker_plan_ms, 3) if mocker_plan_ms is not None else None,
        mocker_total_ms=round(mocker_total_ms, 3) if mocker_total_ms is not None else None,
        error=error,
    )


def measure_tcp_rtt_ms(url, *, samples=10, timeout=5.0):
    """测量到目标 HTTP 端口的 TCP 握手 RTT 中位数（ms），用于网络基线校准。"""
    parsed = urlsplit(url)
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    rtts = []
    for _ in range(samples):
        conn = HTTPConnection(host, port, timeout=timeout)
        t0 = time.perf_counter()
        try:
            conn.connect()
            rtts.append((time.perf_counter() - t0) * 1000.0)
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass
    if not rtts:
        return None
    rtts.sort()
    return round(rtts[len(rtts) // 2], 3)
