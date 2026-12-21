import copy
from argparse import Namespace
from contextlib import nullcontext
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from qa.client import Blocked, Gateway, signature
from qa.__main__ import execute
from qa.provision import Provision
from qa.pricing import load_prices, price_key, read_price_contract
from qa.report import Report
from qa.local import inject_once, recover, set_outcome
from fixture_db import bucket, update_fixtures
from qa.schema import MEMBERS, STRATEGIES
import test_fixture_db


def pricing_env():
    codes = [key for key,_ in MEMBERS]+[key for key,_,_ in STRATEGIES]
    return {price_key(key,side):f'0.{index+1}{mark}'
            for index,key in enumerate(codes) for side,mark in (('input',1),('output',2))}


class MemoryGateway:
    """Small behavioral double of the observed XAPI endpoint contracts."""
    def __init__(self):
        self.objects = {'authors':{}, 'meta':{}, 'sources':{}, 'endpoints':{},'credentials':{},'models':{}}
        self.posts = []
        self.active = True
        self.delay_first = None

    def identities(self):
        return {'provider':{'tenantId':'100'}}

    def new(self, collection, body, **extra):
        num = str(sum(map(len,self.objects.values()))+100)
        self.objects[collection][num] = dict(copy.deepcopy(body),id=num,**extra)
        return num

    def pages(self, role, path, **query):
        name = {'/meta-model/list':'meta','/model-source/list':'sources',
                '/model-source/credentials':'credentials','/v2/models/my':'models'}[path]
        yield from self.objects[name].values()

    def call(self, role, path, method='GET', *, query=None, body=None):
        if method=='GET':
            if path=='/author/list':
                return list(self.objects['authors'].values())
            if path=='/model-source/endpoint/list':
                return [x for x in self.objects['endpoints'].values() if x['modelSourceId']==query['modelSourceId']]
            name = {'/meta-model/detail/':'meta','/v2/models/detail/':'models','/model-source/credentials/':'credentials'}
            prefix = next(key for key in name if path.startswith(key))
            return self.objects[name[prefix]][path[len(prefix):]]
        self.posts.append((role,path))
        if path=='/author/save':
            self.new('authors',body)
            return None
        if path=='/meta-model/save':
            self.new('meta',body)
            return None
        if path=='/model-source/save':
            return self.new('sources',body)
        if path=='/model-source/endpoint/save':
            self.new('endpoints',body)
            return None
        if path=='/model-source/credentials':
            d = copy.deepcopy(body)
            for i,binding in enumerate(d['bindings']):
                binding.update(id=str(1200+i),status=1,effectiveUrl=self.objects['endpoints'][binding['endpointId']]['baseUrl'])
            return {'id':self.new('credentials',d,status=1)}
        d = copy.deepcopy(body)
        d.update(routingMode='DIRECT' if path.endswith('/publish') else 'AGGREGATE',tenantId='100',
                 revisionRole='CURRENT' if self.active else 'PENDING',modelStatus=3 if self.active else 2,
                 auditStatus=1 if self.active else 0,version='1')
        d['type'] = 51 if d['routingMode']=='AGGREGATE' else 1
        ident = self.new('models',d)
        self.objects['models'][ident]['modelsId'] = ident
        if self.delay_first == path:
            self.delay_first = None
            raise Blocked('Connection closed after remote write.')
        return {'modelsId':ident}


class ProvisionTest(TestCase):
    def setUp(self):
        self.api = MemoryGateway()
        self.env = dict(pricing_env(), AGIONE_MODEL_AUTHOR_ID='488',MODEL_TESTER_MOCK_BASE_URL='http://mocker.example.internal:8082')
        self.rows = []

    def run_steps(self, read_only=False):
        return Provision(self.api,self.env,lambda *args,**kwargs:self.rows.append(args),read_only=read_only).run()

    def test_create_then_reuse_all_14_resources(self):
        first = self.run_steps()
        self.assertEqual(tuple(map(len,first)),(5,3))
        self.assertEqual(len(self.api.posts),14)
        self.assertEqual(sum(r[3].startswith('CREATED') for r in self.rows),14)
        self.rows.clear()
        self.assertEqual(self.run_steps(),first)
        self.assertEqual(len(self.api.posts),14)
        self.assertEqual(sum(r[3].startswith('SKIPPED_EXISTING') for r in self.rows),14)

    def test_meta_drift_blocks_model_only_and_does_not_overwrite(self):
        self.run_steps()
        next(iter(self.api.objects['meta'].values()))['contextWindow'] = 16
        self.rows.clear()
        self.assertEqual(self.run_steps(),({},{}))
        self.assertEqual(len(self.api.posts),14)
        self.assertTrue(any('CONFLICT' in row[3] and 'contextWindow' in row[3] for row in self.rows))
        self.assertTrue(any('SKIPPED_EXISTING' in row[3] for row in self.rows))

    def test_model_drift_does_not_prevent_other_independent_aggregates(self):
        models,_ = self.run_steps()
        self.api.objects['models'][models['price']]['hybridModelConfig']['routeStrategy'] = 5
        self.rows.clear()
        existing,_ = self.run_steps()
        self.assertEqual(set(existing), set(models)-{'price'})
        self.assertEqual(len(self.api.posts),14)
        self.assertTrue(any('CONFLICT' in row[3] and 'routeStrategy' in row[3] for row in self.rows))

    def test_every_model_carries_its_own_paid_token_prices(self):
        aggregates, direct = self.run_steps()
        for code,ident in {**aggregates,**direct}.items():
            body = self.api.objects['models'][ident]
            config = json.loads(body['billConfig'],parse_float=Decimal)
            prices = read_price_contract(config)
            self.assertEqual(body['isFree'],1)
            self.assertEqual(body['billingRuleType'],1)
            self.assertEqual(prices['inputUnitPrice'],Decimal(self.env[price_key(code,'input')]))
            self.assertEqual(prices['outputUnitPrice'],Decimal(self.env[price_key(code,'output')]))

    def test_price_drift_and_existing_free_never_overwrite(self):
        initial, direct = self.run_steps()
        self.env[price_key('price','output')] = '0.66'
        updated,_ = self.run_steps()
        self.assertNotIn('price',updated)
        self.assertTrue(any('CONFLICT' in row[3] and 'outputUnitPrice' in row[3] for row in self.rows))
        self.api.objects['models'][direct['91001']].update(isFree=0,billConfig=None)
        self.assertEqual(self.run_steps()[0],{})
        self.assertTrue(any('CONFLICT' in row[3] and 'isFree' in row[3] for row in self.rows))
        self.assertEqual(len(self.api.posts),14)
        self.assertEqual(self.api.objects['models'][initial['price']]['isFree'],1)

    def test_validate_all_prices_before_any_platform_write(self):
        price = price_key('91001','input')
        for raw in ('','0','-0.01','NaN','1e-4','0.1234567'):
            with self.subTest(price=raw):
                self.env[price] = raw
                with self.assertRaisesRegex(Blocked,price):
                    self.run_steps()
        self.assertEqual(self.api.posts,[])

    def test_price_shape_normalizes_equivalent_decimal_but_rejects_tiers(self):
        expected = load_prices(self.env)['91001']
        same = json.loads(expected.config(),parse_float=Decimal)
        same['token_billing']['price_matrix'][0]['prices']['input']['unit_price'] = '0.110000'
        self.assertEqual(read_price_contract(same),read_price_contract(expected.config()))
        same['token_billing']['tier_enabled'] = True
        self.assertFalse(read_price_contract(same)['tokenPricingShape'])

    def test_pending_model_not_submitted_twice(self):
        self.run_steps()
        item = next(iter(self.api.objects['models'].values()))
        item.update(revisionRole='PENDING',modelStatus=2,auditStatus=0)
        with mock.patch('qa.provision.time.sleep'):
            self.run_steps()
        self.assertEqual(len(self.api.posts),14)
        self.assertTrue(any('waiting for its existing review' in r[3] for r in self.rows))

    def test_resume_after_commit_but_no_response(self):
        self.api.delay_first = '/v2/models/publish'
        self.assertEqual(tuple(map(len,self.run_steps())),(0,2))
        self.assertEqual(tuple(map(len,self.run_steps())),(5,3))
        self.assertEqual(len(self.api.posts),14)

    def test_verify_existing_never_writes(self):
        self.assertEqual(self.run_steps(read_only=True),({},{}))
        self.assertEqual(self.api.posts,[])

    def test_author_auto_created_when_blank_and_reused_by_uid(self):
        self.env['AGIONE_MODEL_AUTHOR_ID'] = ''
        first = self.run_steps()
        self.assertEqual(tuple(map(len,first)),(5,3))
        self.assertEqual(len(self.api.posts),15)
        author = next(iter(self.api.objects['authors'].values()))
        self.assertEqual(author['authorUid'],'model-tester')
        meta = next(iter(self.api.objects['meta'].values()))
        self.assertEqual(meta['authorId'],author['id'])
        self.rows.clear()
        self.assertEqual(self.run_steps(),first)
        self.assertEqual(len(self.api.posts),15)
        self.assertTrue(any(r[1]=='model-tester' and r[3].startswith('SKIPPED_EXISTING') for r in self.rows))

    def test_author_uid_reuses_existing_and_conflicts_when_disabled(self):
        existing_id = self.api.new('authors',{'authorUid':'mock-models','displayName':{'en-US':{'name':'Mock Models'}},'status':1})
        self.env['AGIONE_MODEL_AUTHOR_ID'] = 'mock-models'
        aggregates, direct = self.run_steps()
        self.assertEqual((len(aggregates),len(direct)),(5,3))
        self.assertNotIn(('operator','/author/save'),self.api.posts)
        meta = next(iter(self.api.objects['meta'].values()))
        self.assertEqual(meta['authorId'],existing_id)
        self.api.objects['authors'][existing_id]['status'] = 0
        self.rows.clear()
        self.assertEqual(self.run_steps(),({},{}))
        self.assertTrue(any('CONFLICT' in r[3] and 'status' in r[3] for r in self.rows))

    def test_author_missing_in_read_only_mode_blocks_without_write(self):
        self.env['AGIONE_MODEL_AUTHOR_ID'] = ''
        self.assertEqual(self.run_steps(read_only=True),({},{}))
        self.assertEqual(self.api.posts,[])

    def test_aggregate_custom_tag_never_exceeds_20_chars(self):
        from qa.provision import aggregate_name
        for slug in [s for s, _, _ in STRATEGIES] + ['exp-warm-12345678']:
            self.assertLessEqual(len(aggregate_name(slug)), 20, slug)

    def test_strategy_assertions_handle_calibrated_edge_cases(self):
        from qa.probes import evaluate_strategy
        # 价格优先：小样本下 B == C 打平可通过，但权重反转或 A 不过半应失败
        self.assertTrue(evaluate_strategy('price', list('A'*22 + 'B'*4 + 'C'*4))[0])
        self.assertFalse(evaluate_strategy('price', list('A'*16 + 'B'*3 + 'C'*11))[0])
        self.assertFalse(evaluate_strategy('price', list('A'*14 + 'B'*10 + 'C'*6))[0])
        # 成功率优先故障对照：B 明显低于健康候选均值即通过，与均值打平或偏高则失败
        self.assertTrue(evaluate_strategy('success', list('A'*18 + 'B'*6 + 'C'*6), fault_enabled=True)[0])
        self.assertFalse(evaluate_strategy('success', list('A'*10 + 'B'*10 + 'C'*10), fault_enabled=True)[0])
        # 加权随机：验证 C > B > A 方向，不因小概率 A=0 误判
        self.assertTrue(evaluate_strategy('random', list('B'*20 + 'C'*40))[0])
        self.assertTrue(evaluate_strategy('random', list('A'*5 + 'B'*18 + 'C'*37))[0])
        self.assertFalse(evaluate_strategy('random', list('A'*5 + 'B'*30 + 'C'*25))[0])
        # 轮巡：允许偶发单次多实例相位切换，但拒绝严重偏斜或连续锁定
        self.assertTrue(evaluate_strategy('round-robin', list('BCABCABCABCABCABCABCBCABCABCAB'))[0])
        self.assertFalse(evaluate_strategy('round-robin', list('A'*10 + 'B'*10 + 'C'*10))[0])
        self.assertFalse(evaluate_strategy('round-robin', list('AB'*10 + 'AC'*5))[0])

    def test_transport_requires_http_opt_in_and_same_origin(self):
        with self.assertRaisesRegex(Blocked,'ALLOW_HTTP'):
            Gateway(dict(AGIONE_XAPI_BASE_URL='http://example.internal/xapi'))
        with self.assertRaisesRegex(Blocked,'trusted Gateway origin'):
            Gateway(dict(AGIONE_XAPI_BASE_URL='https://example.internal/xapi',AGIONE_INFERENCE_URL='https://other.test/chat'))
        self.assertEqual(signature('POST','{"a":1}',{'z':'z','a':'a'},'12221','ak','sk'),
                         'c7b8107970c91da1c9cce07dc8cda464b111b975ade9c843e4314dd98f299bf6')

    def test_report_written_even_when_blocked(self):
        with TemporaryDirectory() as temp:
            report = Report(temp)
            report.add('test','conflict','BLOCKED','CONFLICT: fixture differs')
            self.assertEqual(report.finish(),2)
            self.assertTrue((report.directory/'report.xlsx').is_file())
            self.assertTrue((report.directory/'report.json').is_file())

    def test_neither_run_without_consent_nor_provision_sends_inference(self):
        args = Namespace(command='run',mock_only=False,failure_contrast=False,experience_contrast=False,
                         verify_existing=False,allow_paid_inference=False,confirm_unused_fixtures=False)
        env = {'QA_IN_CONTAINER':'1'}
        report = mock.Mock()
        with mock.patch('qa.__main__.run_lock',return_value=nullcontext()), mock.patch('qa.__main__.seed'), \
             mock.patch('qa.__main__.Gateway'), mock.patch('qa.__main__.Provision') as provisioning, \
             mock.patch('qa.__main__.verify_case') as inference, mock.patch('qa.__main__.run_experience') as experience:
            provisioning.return_value.run.return_value = ({'price':'1'}, {})
            with self.assertRaisesRegex(Blocked,'allow-paid-inference'):
                execute(args,env,report)
            args.command = 'provision'
            execute(args,env,report)
            self.assertEqual(provisioning.return_value.run.call_count,2)
            inference.assert_not_called()
            experience.assert_not_called()


class RecoveryTest(test_fixture_db.FixtureDbTest):
    def test_fault_restored_even_on_exception(self):
        update_fixtures(self.db,'apply')
        with self.assertRaises(KeyboardInterrupt):
            with inject_once(self.db):
                raise KeyboardInterrupt
        self.assertEqual(update_fixtures(self.db,'verify')['matched'],5)

    def test_explicit_crash_recovery(self):
        update_fixtures(self.db,'apply')
        self.db.with_name('.fixture-failure-intent').write_text('91002 first_token_latency_json\n')
        set_outcome(self.db,bucket(650),bucket(650,True))
        self.assertTrue(recover(self.db))
        self.assertEqual(update_fixtures(self.db,'verify')['matched'],5)
