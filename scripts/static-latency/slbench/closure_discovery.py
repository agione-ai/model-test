"""仅用 GET 探测不会存在的合成资源；404 不证明端点支持或不支持。"""
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request

from .gateway import OPENER
from .header_fixture_probe import response_snapshot


def management_endpoint_probes(client):
    headers = {**client.inference_headers('OPENAI_RESPONSES'), 'Accept': 'application/json'}
    for label, endpoint in (
        ('responses_read_only_endpoint', '/v1/responses/resp_scene3_nonexistent_contract'),
        ('conversations_read_only_endpoint', '/v1/conversations/conv_scene3_nonexistent_contract'),
    ):
        row = {'suite': 'endpoint-discovery', 'case': label, 'protocol': 'responses', 'entry': 'gateway'}
        req = Request(client.inference_url(endpoint), headers=headers, method='GET')
        try:
            try:
                response = OPENER.open(req, timeout=10)
            except HTTPError as exc:
                response = exc
            with response:
                safe = response_snapshot(response, (client.model_key,))
                yield {**row, 'status': 'observed', 'http': response.code, 'headers': safe,
                       'reason': 'readonly_synthetic_missing_id_not_capability_proof'}
        except (OSError, URLError, HTTPException) as exc:
            yield {**row, 'status': 'blocked', 'reason': type(exc).__name__}
