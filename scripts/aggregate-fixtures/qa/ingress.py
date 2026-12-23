"""Narrow HTTP relay for the five synthetic chat fixtures, isolated from management routes."""
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address, ip_network
import os
import re
from threading import BoundedSemaphore
import time
from urllib.parse import urlsplit


class MockerRelay(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *_args):
        pass

    def do_POST(self):
        if not re.fullmatch(r'/mocker/9100[1-5]/v1/chat/completions', self.path):
            self.send_error(404)
            return
        if not any(ip_address(self.client_address[0]) in network for network in self.server.allowed):
            self.send_error(403)
            return
        size = self.headers.get('Content-Length', '')
        if (self.headers.get('Transfer-Encoding') or not re.fullmatch(r'[0-9]{1,6}',size)
                or not 0 < int(size) <= 131072):
            self.send_error(413)
            return
        if not self.server.slots.acquire(blocking=False):
            self.send_error(503)
            return
        try:
            self.forward(int(size))
        finally:
            self.server.slots.release()

    def forward(self,size):
        upstream = self.server.upstream
        conn = HTTPConnection(upstream.hostname, upstream.port or 80, timeout=10)
        started = False
        try:
            req = self.rfile.read(size)
            if len(req) != size:
                self.send_error(400)
                return
            conn.request('POST', self.path, body=req, headers={'Content-Type':'application/json'})
            with conn.getresponse() as response:
                self.send_response(response.status)
                self.send_header('Content-Type',response.getheader('Content-Type','application/json'))
                self.send_header('Cache-Control','no-cache')
                self.send_header('X-Accel-Buffering','no')
                self.end_headers()
                started = True
                # read1 让 SSE 原样分块流出；不转发认证头或客户端伪造的来源地址。
                deadline = time.monotonic() + 25
                while time.monotonic() < deadline and (part := response.read1(16384)):
                    self.wfile.write(part)
                    self.wfile.flush()
        except OSError:
            if not started:
                try:
                    self.send_error(502)
                except OSError:
                    pass
        finally:
            conn.close()

    def do_GET(self):
        self.send_error(404)


DEFAULT_ALLOWED_SOURCE = '10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8'


def parse_allowed_networks(raw_value=None):
    """解析允许访问 Mock 代理的来源网段；留空时默认放行 RFC1918 私有内网与回环网段，仍禁止 0.0.0.0/0。"""
    raw = (raw_value or '').strip() or DEFAULT_ALLOWED_SOURCE
    networks = [ip_network(x.strip(), strict=False) for x in raw.split(',') if x.strip()]
    if not networks or any(n.prefixlen == 0 for n in networks):
        raise SystemExit('Set an explicit trusted XAPI source network/IP. An open ingress is not supported.')
    return networks


def serve():
    networks = parse_allowed_networks(os.environ.get('MODEL_TESTER_MOCK_ALLOWED_SOURCE'))
    upstream = urlsplit(os.environ['QA_APP_URL'])
    if upstream.scheme!='http' or not upstream.hostname or upstream.path not in ('','/'):
        raise SystemExit('Expected an internal HTTP-only Model Tester origin.')
    with ThreadingHTTPServer(('0.0.0.0',8080), MockerRelay) as server:
        server.allowed = networks
        server.slots = BoundedSemaphore(32)
        server.upstream = upstream
        print('Mock relay listening; all management and other paths are rejected.',flush=True)
        server.serve_forever()
