"""针对独立初始化脚本、5 策略测试脚本、默认 reports 目录与终端汇总输出的单元测试。"""
from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import init_platform_data
import run_aggregate_strategy_test
from qa.ingress import DEFAULT_ALLOWED_SOURCE, parse_allowed_networks
from qa.local import ADMIN_TOKEN_HEADER, admin_headers, mock_errors, wait_ready
from qa.report import Report
from qa.runtime import _mocker_api, default_reports_dir, load_runtime_env, resolve_strategy_samples
from qa.schema import STRATEGIES


class RuntimeAndReportOutputTest(TestCase):
    def test_default_reports_dir_uses_reports_on_host(self):
        path = default_reports_dir({})
        self.assertEqual(path.name, 'reports')
        self.assertNotEqual(path.name, '.local-reports')
        self.assertEqual(default_reports_dir({'QA_IN_CONTAINER': '1'}), Path('/reports'))
        self.assertEqual(default_reports_dir({'QA_REPORTS': '/custom/out'}), Path('/custom/out'))

    def test_resolve_strategy_samples_uses_60_for_probability_strategies(self):
        self.assertEqual(resolve_strategy_samples('price'), 60)
        self.assertEqual(resolve_strategy_samples('random'), 60)
        self.assertEqual(resolve_strategy_samples('success'), 30)
        self.assertEqual(resolve_strategy_samples('round-robin'), 30)
        self.assertEqual(resolve_strategy_samples('experience'), 30)
        self.assertEqual(resolve_strategy_samples('random', 100), 100)
        self.assertEqual(resolve_strategy_samples('round-robin', 45), 45)
        self.assertIsNone(run_aggregate_strategy_test.parse_args([]).samples)
        self.assertEqual(run_aggregate_strategy_test.parse_args(['--samples', '100']).samples, 100)

    def test_load_runtime_env_respects_precedence(self):
        with TemporaryDirectory() as tmp:
            env_file = Path(tmp) / '.env'
            local_file = Path(tmp) / '.local'
            env_file.write_text('A=from_env\nB=from_env\n# comment\n', encoding='utf-8')
            local_file.write_text('B=from_local\nC=from_local\n', encoding='utf-8')
            loaded = load_runtime_env(env_file=env_file, local_file=local_file, base_env={'C': 'from_proc'})
            self.assertEqual((loaded['A'], loaded['B'], loaded['C']), ('from_env', 'from_local', 'from_proc'))

    def test_admin_token_header_is_sent_only_to_management_api_routes(self):
        self.assertEqual(admin_headers({}), {})
        self.assertEqual(admin_headers({'MODEL_TESTER_ADMIN_TOKEN': '  '}), {})
        self.assertEqual(admin_headers({'MODEL_TESTER_ADMIN_TOKEN': 'tok-123'}), {ADMIN_TOKEN_HEADER: 'tok-123'})

        seen = []

        class _Resp:
            status = 200

            def __init__(self, body):
                self._body = body

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, *_args):
                return self._body

        def fake_open(req, timeout=None):
            seen.append((req.full_url, dict(req.header_items())))
            if req.full_url.endswith('/api/mockers'):
                return _Resp(b'{"code":200,"success":true,"data":[]}')
            if '/api/mocker-monitor/overview' in req.full_url:
                return _Resp(b'{"code":200,"success":true,"data":{"totals":{"errorCount":2}}}')
            return _Resp(b'ok')

        env = {'MODEL_TESTER_ADMIN_TOKEN': 'tok-123'}
        with mock.patch('qa.local.OPENER.open', side_effect=fake_open), \
             mock.patch('qa.runtime.OPENER.open', side_effect=fake_open):
            wait_ready('http://model-tester:8080', env)
            self.assertEqual(mock_errors('http://model-tester:8080', env), 2)
            self.assertEqual(_mocker_api('http://model-tester:8080', env=env), [])

        by_url = {url: headers for url, headers in seen}
        self.assertNotIn('X-model-tester-admin-token', by_url['http://model-tester:8080/'])
        self.assertEqual(by_url['http://model-tester:8080/api/mockers'].get('X-model-tester-admin-token'), 'tok-123')
        self.assertEqual(
            by_url['http://model-tester:8080/api/mocker-monitor/overview?minutes=30&model=agg-slow-first'].get(
                'X-model-tester-admin-token'
            ),
            'tok-123',
        )

    def test_ingress_allowed_source_defaults_to_private_and_loopback_networks(self):
        expected = [x.strip() for x in DEFAULT_ALLOWED_SOURCE.split(',')]
        for raw in (None, '', '   '):
            self.assertEqual([str(net) for net in parse_allowed_networks(raw)], expected)
        self.assertEqual([str(net) for net in parse_allowed_networks('192.168.5.146')], ['192.168.5.146/32'])
        with self.assertRaises(SystemExit):
            parse_allowed_networks('0.0.0.0/0')

    def test_report_finish_prints_five_strategy_summary_and_paths(self):
        with TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with redirect_stdout(buf):
                report = Report(tmp, strategy_run=True)
                report.namespace = 'model-tester'
                for slug, _, label in STRATEGIES:
                    add = report.strategy(slug)
                    add('Gateway 请求', f'{label} #01', 'PASS', '响应完整。', kind='call', primary=True,
                        model=f'model-tester-route-{slug}', candidate='A', http=200, elapsed=120)
                    add('策略断言', label, 'PASS', f'{label} 验证通过。', kind='verdict')
                code = report.finish()
            text = buf.getvalue()
            self.assertEqual(code, 0)
            self.assertIn('聚合策略测试结果概述', text)
            for _, number, label in STRATEGIES:
                self.assertIn(f'- [PASS] {number}. {label} | 主测=1 | 命中 A/B/C=1/0/0', text)
            self.assertIn(f'报告目录: {report.directory}', text)
            self.assertIn(f'Excel: {report.directory / "report.xlsx"}', text)
            self.assertIn(f'JSON: {report.directory / "report.json"}', text)


class StandaloneScriptsTest(TestCase):
    def test_init_platform_data_seeds_and_provisions_without_inference(self):
        args = init_platform_data.parse_args([])
        report = mock.Mock()
        with mock.patch.object(init_platform_data, 'seed_environment') as seed_fn, \
             mock.patch.object(init_platform_data, 'Gateway') as gw_cls, \
             mock.patch.object(init_platform_data, 'Provision') as prov_cls:
            prov_cls.return_value.ns = 'model-tester-test'
            prov_cls.return_value.run.return_value = ({'price': '1'}, {'91001': '2'})
            aggregates, children = init_platform_data.run_initialization(args, {}, report)
            seed_fn.assert_called_once_with({}, report, 'apply', probe=True)
            gw_cls.assert_called_once_with({}, require_inference=False)
            prov_cls.assert_called_once_with(gw_cls.return_value, {}, report.add, read_only=False)
            self.assertEqual(report.namespace, 'model-tester-test')
            self.assertEqual((aggregates, children), ({'price': '1'}, {'91001': '2'}))

    def test_strategy_script_runs_all_five_strategies_and_generates_excel(self):
        with TemporaryDirectory() as tmp:
            reports_dir = Path(tmp) / 'reports'
            fake_aggregates = {slug: str(100 + i) for i, (slug, _, _) in enumerate(STRATEGIES)}
            fake_children = {'91001': '1', '91002': '2', '91003': '3'}

            def fake_verify(_api, _ns, _slug, _ident, _samples, add, fault=None):
                add('Gateway 请求', '样本 #01', 'PASS', '响应完整。', kind='call', primary=True,
                    candidate='A', http=200, elapsed=100)
                add('策略断言', _slug, 'PASS', '模拟通过。', kind='verdict')

            buf = io.StringIO()
            with redirect_stdout(buf), \
                 mock.patch.object(run_aggregate_strategy_test, 'load_runtime_env', return_value={'AGIONE_ISOLATED_TEST': '1'}), \
                 mock.patch.object(run_aggregate_strategy_test, 'seed_environment', return_value=None) as seed_fn, \
                 mock.patch.object(run_aggregate_strategy_test, 'Gateway') as gw_cls, \
                 mock.patch.object(run_aggregate_strategy_test, 'Provision') as prov_cls, \
                 mock.patch('qa.runtime.verify_case', side_effect=fake_verify):
                prov_cls.return_value.ns = 'model-tester-test'
                prov_cls.return_value.run.return_value = (fake_aggregates, fake_children)
                code = run_aggregate_strategy_test.main([
                    '--allow-paid-inference',
                    '--reports-dir', str(reports_dir),
                ])

            output = buf.getvalue()
            self.assertEqual(code, 0)
            seed_fn.assert_called_once()
            gw_cls.assert_called_once()
            prov_cls.assert_called_once_with(gw_cls.return_value, {'AGIONE_ISOLATED_TEST': '1'}, mock.ANY, read_only=True)
            self.assertIn('聚合策略测试结果概述', output)
            created_xlsx = list(reports_dir.glob('*/report.xlsx'))
            created_json = list(reports_dir.glob('*/report.json'))
            self.assertEqual(len(created_xlsx), 1)
            self.assertEqual(len(created_json), 1)
