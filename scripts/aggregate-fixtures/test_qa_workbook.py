"""Validate the published workbook against structured call evidence, not display text."""
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from qa.report import Report
from qa.schema import STRATEGIES

NS = {'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


class WorkbookTest(TestCase):
    def test_summary_of_primary_calls_and_separate_detail_sheets(self):
        with TemporaryDirectory() as temp:
            report = Report(temp)
            report.namespace = 'qa-fixture'
            price = report.strategy('price')
            price('Gateway 请求','测量 #1','PASS','完成',kind='call',primary=True,model='qa-fixture-route-price',candidate='A',http=200,elapsed=500)
            price('Gateway 请求','测量 #2','PASS','完成',kind='call',primary=True,model='qa-fixture-route-price',candidate='B',http=200)
            price('Gateway 请求','测量 #3','FAIL','响应未完成',kind='call',primary=True,model='qa-fixture-route-price',candidate=None,http=502)
            price('Gateway 请求','故障对照','PASS','辅助请求',kind='call',primary=False,model='qa-fixture-route-price',candidate='C',http=200)
            price('策略断言','预期偏好','BLOCKED','部分请求未成功。',kind='verdict')
            report.strategy('success')('策略断言','只测健康','NOT_RUN','未启用故障。',kind='verdict')
            exp = report.strategy('experience')
            exp('体验专项','暖启动','PASS','验证通过。',kind='verdict')
            exp('体验专项','冷启动','FAIL','慢模型首选占比过高。',kind='verdict')
            self.assertEqual(report.finish(),1)
            data = json.loads((report.directory/'report.json').read_text())
            price_result = data['strategySummary'][0]
            self.assertEqual(price_result['status'],'FAIL')
            self.assertEqual((price_result['attempts'],price_result['hits'],price_result['unconfirmed']),(3,{'A':1,'B':1,'C':0},1))
            self.assertEqual(data['strategySummary'][2]['status'],'FAIL')
            with ZipFile(report.directory/'report.xlsx') as xlsx:
                wb = ET.fromstring(xlsx.read('xl/workbook.xml'))
                self.assertEqual([node.attrib['name'] for node in wb.findall('.//s:sheet',NS)],
                                 ['策略总览',*(s[2] for s in STRATEGIES),'基础检查'])
                s1 = ET.fromstring(xlsx.read('xl/worksheets/sheet1.xml'))
                self.assertEqual([s1.find(f".//s:c[@r='{key}9']/s:v",NS).text for key in 'DEFGH'],['3','1','1','0','1'])
                price_sheet = ET.fromstring(xlsx.read('xl/worksheets/sheet2.xml'))
                self.assertEqual(price_sheet.find(".//s:c[@r='F9']/s:v",NS).text,'502')
                names = xlsx.read('xl/sharedStrings.xml').decode()
                self.assertIn('qa-fixture-91001',names)
                self.assertNotIn('Bearer',names)

    def test_blocked_results_still_have_all_strategy_sheets(self):
        with TemporaryDirectory() as temp:
            report = Report(temp)
            report.add('执行','前置','BLOCKED','配置缺失。')
            self.assertEqual(report.finish(),2)
            data = json.loads((report.directory/'report.json').read_text())
            self.assertEqual({x['status'] for x in data['strategySummary']},{'BLOCKED'})
            with ZipFile(report.directory/'report.xlsx') as xlsx:
                self.assertEqual(len([x for x in xlsx.namelist() if x.startswith('xl/worksheets/sheet')]),7)
