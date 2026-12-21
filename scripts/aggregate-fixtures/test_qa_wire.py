"""Contract fake exercised through the real signed transport; no live credentials or platform needed."""
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit

from qa.client import Gateway, signature
from qa.provision import Provision
from test_qa import MemoryGateway, pricing_env


class StubHandler(BaseHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        self.app = args[2].app
        super().__init__(*args,**kwargs)

    def log_message(self,*_args):
        pass

    def do_GET(self):
        self.handle_api()

    def do_POST(self):
        self.handle_api()

    def send_json(self,status,data):
        data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_api(self):
        u = urlsplit(self.path)
        raw = self.rfile.read(int(self.headers.get('Content-Length',0))).decode()
        query = {k:v[0] for k,v in parse_qs(u.query).items()}
        ak = self.headers.get('x-request-access-key','')
        role = {'op-test':'operator','pd-test':'provider'}.get(ak)
        if not role:
            self.send_json(401,{'status':401})
            return
        ts = self.headers.get('x-request-timestamp','')
        if self.headers.get('x-request-sign')!=signature(self.command,raw,query,ts,ak,'test-only-secret'):
            self.send_json(403,{'status':403})
            return
        if u.path=='/admin/user/info':
            rights = ['admin_save_meta_model','admin_save_model_source','admin_save_model_source_endpoint'] if role=='operator' else ['model_source_credential_manage','producter_private_model_save','producter_private_aggregate_model_save']
            result = dict(sysUser={'tenantId':'1' if role=='operator' else '100','userId':'12345'},permissions=rights)
        else:
            path = u.path.removeprefix('/xapi')
            if path in ('/meta-model/list','/model-source/list','/model-source/credentials','/v2/models/my') and self.command=='GET':
                result = dict(records=list(self.app.pages(role,path,**query)),pages=1)
            else:
                result = self.app.call(role,path,self.command,query=query,body=json.loads(raw) if raw else None)
        self.send_json(200,dict(status=200,result=result))


class WireTest(TestCase):
    def test_fresh_and_replay_through_signed_http(self):
        backend = MemoryGateway()
        with ThreadingHTTPServer(('127.0.0.1',0),StubHandler) as server:
            server.app = backend
            thread = Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                env = dict(pricing_env(),AGIONE_XAPI_BASE_URL=f'http://127.0.0.1:{server.server_port}/xapi',AGIONE_ALLOW_HTTP='1',
                           AGIONE_OPERATOR_API_KEY='op-test',AGIONE_OPERATOR_API_SECRET='test-only-secret',
                           AGIONE_PROVIDER_API_KEY='pd-test',AGIONE_PROVIDER_API_SECRET='test-only-secret',
                           AGIONE_MODEL_API_KEY='integration-test',AGIONE_MODEL_AUTHOR_ID='488',
                           MODEL_TESTER_MOCK_BASE_URL='http://fake-mock.test:8082')
                all_rows = []
                provision = lambda: Provision(Gateway(env),env,lambda *r:all_rows.append(r)).run()
                ids = provision()
                self.assertEqual(tuple(map(len,ids)),(5,3))
                self.assertEqual(provision(),ids)
                self.assertEqual(Counter(r[3].split()[0] for r in all_rows),{'CREATED':14,'SKIPPED_EXISTING':14})
                self.assertEqual(Counter(role for role,_ in backend.posts),{'operator':5,'provider':9})
            finally:
                server.shutdown()
                thread.join(timeout=3)
