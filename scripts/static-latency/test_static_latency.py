"""独立静态耗时与占比测试套件的单元测试及端到端本地仿真测试。"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from slbench.catalog import MOCKERS_BY_CODE, mockers_for_profile
from slbench.config import BenchBlocked, resolve_namespace
from slbench.http_probe import KeepAlivePool, build_request_body, execute_probe, parse_server_timing
from slbench.metrics import compare_gateway_vs_direct, percentile, project_real_model_ratios, summarize_samples
from slbench.mocker_sync import sync_static_mockers
from slbench.report import StaticLatencyReport
from slbench.runner import StaticLatencyRunner


class FakeMockerAndGatewayServer:
    """本地仿真服务：同时模拟 Model Tester (/api/mockers + /mocker/*) 与带固定 15ms 开销的 AGIOne 网关。"""

    def __init__(self, gateway_overhead_ms=15.0):
        self.gateway_overhead_ms = gateway_overhead_ms
        self.mockers = {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *_args):
                pass

            def _send_json(self, status, obj, extra_headers=None):
                data = json.dumps(obj).encode('utf-8')
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                for k, v in (extra_headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def _read_json(self):
                length = int(self.headers.get('Content-Length') or '0')
                raw = self.rfile.read(length) if length > 0 else b''
                return json.loads(raw.decode('utf-8')) if raw else {}

            def do_GET(self):
                if self.path == '/api/mockers':
                    self._send_json(200, {'code': 200, 'success': True, 'data': list(outer.mockers.values())})
                    return
                self._send_json(404, {'error': 'not_found'})

            def do_DELETE(self):
                if self.path.startswith('/api/mockers/'):
                    code = self.path.split('/')[-1]
                    outer.mockers.pop(code, None)
                    self._send_json(200, {'code': 200, 'success': True, 'data': None})
                    return
                self._send_json(404, {'error': 'not_found'})

            def do_POST(self):
                body = self._read_json()
                if self.path == '/api/mockers':
                    outer.mockers[body['code']] = body
                    self._send_json(200, {'code': 200, 'success': True, 'data': body})
                    return

                is_gateway = self.path.startswith('/hyperone/xapi/api/')
                if is_gateway:
                    # 模拟 AGIOne 网关引入的静态额外延迟。
                    time.sleep(outer.gateway_overhead_ms / 1000.0)

                stream = bool(body.get('stream'))
                model_name = body.get('model') or 'static-chat-0ms'
                if stream:
                    chunks = []
                    for i in range(4):
                        frame = {
                            'id': 'chatcmpl-test',
                            'model': model_name,
                            'choices': [{'index': 0, 'delta': {'content': f'tok{i} '}, 'finish_reason': None}],
                        }
                        chunks.append(f'data: {json.dumps(frame)}\n\n'.encode('utf-8'))
                    done_frame = {
                        'id': 'chatcmpl-test',
                        'model': model_name,
                        'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}],
                        'usage': {'completion_tokens': 16},
                    }
                    chunks.append(f'data: {json.dumps(done_frame)}\n\n'.encode('utf-8'))
                    chunks.append(b'data: [DONE]\n\n')
                    payload = b''.join(chunks)
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/event-stream')
                    self.send_header('Content-Length', str(len(payload)))
                    self.send_header('Server-Timing', 'mocker_plan;dur=0.250')
                    self.end_headers()
                    self.wfile.write(payload)
                    self.wfile.flush()
                    return

                resp = {
                    'id': 'chatcmpl-test',
                    'object': 'chat.completion',
                    'model': model_name,
                    'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': 'ok'}, 'finish_reason': 'stop'}],
                    'usage': {'completion_tokens': 16},
                }
                self._send_json(200, resp, {'Server-Timing': 'mocker_plan;dur=0.200, mocker_render;dur=0.100, mocker_total;dur=0.300'})

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.port = self.server.server_address[1]
        self.base_url = f'http://127.0.0.1:{self.port}'
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()


class FakeAgioneClient:
    """轻量假客户端，用于测试 Runner 经网关测速与观测汇总，不发起外部管理请求。"""

    def __init__(self, base_url):
        self.base = base_url + '/hyperone/xapi'
        self.model_key = 'test-key'

    def inference_url(self, endpoint_path):
        return self.base + '/api' + endpoint_path

    def inference_headers(self, _protocol):
        return {'Authorization': 'Bearer test-key'}

    def provider_calls(self, _root_id, _hour_start):
        return {}


class StaticLatencySuiteTest(unittest.TestCase):

    def test_catalog_uses_isolated_92xxx_codes(self):
        codes = [m.code for m in mockers_for_profile('full')]
        self.assertTrue(all(code.startswith('92') for code in codes))
        self.assertIn('92001', MOCKERS_BY_CODE)
        self.assertEqual(MOCKERS_BY_CODE['92001'].stream_pacing_mode, 'FIXED_CHUNKS')

    def test_namespace_validation(self):
        self.assertEqual(resolve_namespace({}), 'gw-static')
        with self.assertRaises(BenchBlocked):
            resolve_namespace({}, 'Bad_Namespace!')

    def test_parse_server_timing_and_metrics(self):
        parsed = parse_server_timing('mocker_plan;dur=0.412, mocker_render;dur=0.188, mocker_total;dur=0.600')
        self.assertAlmostEqual(parsed['mocker_plan'], 0.412)
        self.assertAlmostEqual(parsed['mocker_total'], 0.600)
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 50), 25.0)

        direct = {'ttft': {'p50': 2.0, 'p95': 3.0, 'p99': 4.0}, 'e2e': {'p50': 3.0, 'p95': 4.0, 'p99': 5.0},
                  'streamTailP50': 1.0, 'avgChunks': 32.0}
        gw = {'ttft': {'p50': 17.0, 'p95': 20.0, 'p99': 25.0}, 'e2e': {'p50': 21.0, 'p95': 25.0, 'p99': 30.0},
              'streamTailP50': 4.2, 'avgChunks': 32.0}
        comp = compare_gateway_vs_direct(direct, gw, extra_rtt_ms=1.0)
        self.assertEqual(comp['deltaTtftP50Ms'], 15.0)
        self.assertEqual(comp['deltaE2eP50Ms'], 18.0)
        self.assertEqual(comp['pureGatewayE2eP50Ms'], 17.0)
        self.assertAlmostEqual(comp['deltaPerChunkMs'], 0.1)
        self.assertAlmostEqual(comp['measuredE2eRatioPct'], 85.71)

        projected = project_real_model_ratios(15.0, 18.0)
        self.assertEqual(len(projected), 4)
        # 在 E2E=3000ms 常规对话模型下，18ms 网关开销占比约为 0.60%
        self.assertAlmostEqual(projected[1]['projectedE2eRatioPct'], 0.60)

    def test_mocker_sync_idempotency_conflict_and_rollback(self):
        with FakeMockerAndGatewayServer() as srv:
            s1 = sync_static_mockers(srv.base_url, {}, profile='quick', action='apply')
            self.assertGreater(len(s1['created']), 0)
            s2 = sync_static_mockers(srv.base_url, {}, profile='quick', action='apply')
            self.assertEqual(s2['created'], [])
            self.assertEqual(len(s2['matched']), len(s1['created']))

            # 修改存量配置应触发 CONFLICT 阻塞而不覆盖
            srv.mockers['92001']['name'] = 'Tampered Name'
            with self.assertRaises(BenchBlocked):
                sync_static_mockers(srv.base_url, {}, profile='quick', action='verify')
            srv.mockers['92001']['name'] = MOCKERS_BY_CODE['92001'].name

            s3 = sync_static_mockers(srv.base_url, {}, profile='quick', action='rollback')
            self.assertEqual(len(s3['removed']), len(s1['created']))

    def test_end_to_end_runner_and_report_measure_gateway_overhead(self):
        with FakeMockerAndGatewayServer(gateway_overhead_ms=15.0) as srv:
            sync_static_mockers(srv.base_url, {}, profile='quick', action='apply')
            inventory = {
                'direct': {
                    'chat-0ms': {'rootId': '1', 'platformModelId': 'gw-static-chat-0ms', 'endpointPath': '/v1/chat/completions'},
                    'chat-fixed-1s-a': {'rootId': '2', 'platformModelId': 'gw-static-fixed-1s', 'endpointPath': '/v1/chat/completions'},
                },
                'aggregate': {
                    'agg-rr-0ms': {'rootId': '3', 'platformModelId': 'gw-static-agg-rr', 'endpointPath': '/v1/chat/completions'},
                    'agg-fixed-1s': {'rootId': '4', 'platformModelId': 'gw-static-agg-fixed', 'endpointPath': '/v1/chat/completions'},
                },
            }
            runner = StaticLatencyRunner(
                app_url=srv.base_url,
                client=FakeAgioneClient(srv.base_url),
                inventory=inventory,
                samples=6,
                fixed_samples=3,
                warmup=2,
                concurrency_levels=(1, 3),
                direct_only=False,
            )
            result = runner.run(profile='quick')
            by_id = {s['scenarioId']: s for s in result['scenarios']}
            chat_json = by_id['chat-0ms-json']
            # 网关注入了 15ms 固定静态开销，测得的 ΔE2E P50 应明显大于 10ms 且连接复用率高。
            self.assertGreater(chat_json['overhead']['deltaE2eP50Ms'], 10.0)
            self.assertGreaterEqual(chat_json['gateway']['connectionReusedPct'], 80.0)
            self.assertAlmostEqual(chat_json['direct']['mockerServerP50'], 0.3)

            with tempfile.TemporaryDirectory() as tmpdir:
                report = StaticLatencyReport(Path(tmpdir), namespace='gw-static', profile='quick')
                report.set_benchmark(result)
                code = report.finish()
                self.assertEqual(code, 0)
                self.assertTrue((report.out_dir / 'report.json').is_file())
                html_file = report.out_dir / 'report.html'
                self.assertTrue(html_file.is_file())
                html_text = html_file.read_text(encoding='utf-8')
                self.assertIn('AGIOne 网关静态耗时及占比评估报告', html_text)
                self.assertIn('chat-0ms-json', html_text)
                self.assertIn('<svg', html_text)

    def test_init_only_report_omits_empty_benchmark_sheets(self):
        import zipfile
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as tmpdir:
            report = StaticLatencyReport(Path(tmpdir), namespace='gw-static', profile='core', report_kind='init')
            report.add_check('Mocker 初始化', '92001', 'PASS', 'CREATED 92001')
            report.add_check('AGIOne 初始化', 'gw-static-chat-0ms', 'PASS', 'CREATED rootId=1')
            self.assertEqual(report.finish(), 0)
            self.assertTrue(report.run_id.startswith('init-'))
            xlsx = report.out_dir / 'report.xlsx'
            if xlsx.is_file():
                with zipfile.ZipFile(xlsx) as zf:
                    wb = ET.fromstring(zf.read('xl/workbook.xml'))
                    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
                    names = [s.attrib['name'] for s in wb.findall('.//m:sheet', ns)]
                self.assertEqual(names, ['初始化总览', '初始化与检查'])
            html_text = (report.out_dir / 'report.html').read_text(encoding='utf-8')
            self.assertNotIn('全场景静态耗时与占比明细表', html_text)
            self.assertIn('CREATED 92001', html_text)


if __name__ == '__main__':
    unittest.main()
