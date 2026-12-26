#!/usr/bin/env python3
"""在已发布的隔离 Mock 重放参数矩阵和 SSE/错误画像；历史请求仅作夹具，不复用结果。"""
import argparse
from http.client import HTTPException
import json
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request
from uuid import uuid4

from slbench.config import BenchBlocked, load_env
from slbench.gateway import AgioneClient, OPENER
from slbench.header_fixture_probe import response_snapshot
from slbench.tool_fixture_probe import TOOL, extract_call, text_result
from slbench.tool_fixture_provision import SPECS, prepare_provisioner
from slbench.tool_sse_contract import check_stream, events


def materialize(parameters, sse):
    for line in parameters.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        yield {**row, 'suite': 'parameters', 'excluded': row['scenario'].startswith('store_')}
    for run in json.loads(sse.read_text(encoding='utf-8'))['runs']:
        for case in run['cases']:
            yield {'suite': 'sse', 'protocol': run['slug'], 'version': run['version'], 'scenario': case['profile'],
                   'phase': case['case'], 'entry': case['entry'], 'nonce': run['nonce'], 'sent': case['sent']}


BASELINES = Path(__file__).resolve().parent / 'fixtures' / 'tool-contract'
CHOICE_MODES = {'tool_choice_auto', 'tool_choice_none', 'tool_choice_required', 'tool_choice_any'}


def selected(row, suite):
    if suite == 'tool-choice-modes':
        return row['suite'] == 'parameters' and row['scenario'] in CHOICE_MODES and row['phase'] == 'call'
    return suite == 'all' or row['suite'] == suite


def request_payload(row, reuse_nonce=None):
    nonce = row['nonce']
    if not re.fullmatch(r'[a-f0-9]{32}', nonce):
        raise ValueError('Invalid synthetic nonce in baseline.')
    body = json.dumps(row['sent'], ensure_ascii=False)
    if not re.search(r'tool-fixture(?:-typed|-parameter)?:' + nonce, body):
        raise ValueError('Only synthetic tool fixture requests can be replayed.')
    fresh = reuse_nonce or uuid4().hex
    return fresh, json.loads(body.replace(nonce, fresh))


def run_case(client, models, origin, upstream, row, reuse_nonce=None, *, verify_success=False):
    slug, entry, phase = row['protocol'], row['entry'], row['phase']
    result = {k: row.get(k) for k in ('suite', 'protocol', 'version', 'scenario', 'phase', 'entry')}
    if row.get('excluded'):
        return {**result, 'status': 'excluded'}
    if row['suite'] == 'sse' and phase == 'result' and not reuse_nonce:
        return {**result, 'status': 'blocked', 'reason': 'no_validated_sse_tool_call_to_replay'}
    nonce, body = request_payload(row, reuse_nonce)
    spec = SPECS[slug]
    result['nonce'] = nonce
    if entry == 'gateway':
        body['model'] = models[slug]['model']
        auth = client.inference_headers(spec.protocol)
        url = client.inference_url(spec.agione_endpoint_path)
    elif entry == 'direct':
        body['model'] = spec.model
        auth = {'x-api-key': upstream} if slug == 'messages' else {'Authorization': 'Bearer ' + upstream}
        url = f'{origin.rstrip("/")}/mocker/{spec.code}{spec.agione_endpoint_path}'
    else:
        raise ValueError('Unknown replay entry.')
    result['sent'] = body
    headers = {'Content-Type': 'application/json', 'Accept': 'text/event-stream' if body.get('stream') else 'application/json', **auth}
    if slug == 'messages':
        headers['anthropic-version'] = row['version']
    req = Request(url, headers=headers, data=json.dumps(body).encode(), method='POST')
    try:
        try:
            response = OPENER.open(req, timeout=18)
        except HTTPError as exc:
            response = exc
        with response:
            observed = response_snapshot(response, (upstream, client.model_key))
            raw = response.read(256 * 1024 + 1)
            result.update(http=response.code, headers=observed)
        if len(raw) > 256 * 1024:
            return {**result, 'status': 'unverified', 'reason': 'response_size_limit'}
        if observed.get('content-type') == 'text/event-stream':
            frames = list(events(raw))
            result['eventTypes'] = [f.get('type') for f in frames]
            if (verify_success or row['suite'] == 'sse') and phase in ('call', 'result'):
                result['checks'] = check_stream(slug, phase, nonce, frames)
        else:
            try:
                payload = json.loads(raw)
                err = payload.get('error', {})
                result['error'] = {k: err.get(k) for k in ('code', 'type', 'param') if isinstance(err, dict) and k in err}
                if verify_success and response.code == 200:
                    result['checks'] = {'toolPayload': (extract_call(slug, payload) == (f'call_fixture_{nonce}', TOOL, {'nonce': nonce}, True)
                                                       if phase == 'call' else text_result(slug, payload) == 'fixture-ok:' + nonce)}
            except (ValueError, AttributeError):
                result['error'] = {}
            except (TypeError, KeyError, IndexError):
                result['checks'] = {'toolPayload': False}
        return result
    except (OSError, URLError, HTTPException) as exc:
        return {**result, 'status': 'blocked', 'transportError': type(exc).__name__}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mock-base-url', required=True)
    p.add_argument('--parameters', type=Path, default=BASELINES / 'parameters.jsonl')
    p.add_argument('--sse', type=Path, default=BASELINES / 'sse.json')
    p.add_argument('--suite', choices=('all', 'parameters', 'sse', 'tool-choice-modes'), default='all')
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--run', action='store_true')
    args = p.parse_args()
    if args.report.exists():
        p.error('--report must be a new file')
    try:
        cases = [row for row in materialize(args.parameters, args.sse) if selected(row, args.suite)]
        if args.suite == 'tool-choice-modes' and len(cases) != 24:
            raise ValueError('The frozen tool-choice baseline must have 24 cases.')
        for row in cases:
            if not row.get('excluded'):
                request_payload(row)
        if not args.run:
            print(f'{len(cases)} baseline entries; inference not sent.')
            return 0
        env = load_env()
        client = AgioneClient(env, require_inference=True)
        routes = prepare_provisioner(client, env, args.mock_base_url, False).provision()
        args.report.parent.mkdir(parents=True, exist_ok=True)
        calls = {}
        with args.report.open('x', encoding='utf-8', buffering=1) as out:
            for row in cases:
                scope = (row['entry'], row['protocol'], row['version'], row['nonce'])
                reuse = calls.get(scope) if row['suite'] == 'sse' and row['phase'] == 'result' else None
                item = run_case(client, routes, args.mock_base_url, env['MODEL_TESTER_TOOL_FIXTURE_UPSTREAM_KEY'], row, reuse)
                if row['suite'] == 'sse' and row['phase'] == 'call' and item.get('http') == 200 \
                        and item.get('checks', {}).get('payload'):
                    # 只有实际收齐并识别调用 ID 与入参才能回填；不让后续独立请求冒充成功的两轮链路。
                    calls[scope] = item['nonce']
                out.write(json.dumps(item, ensure_ascii=False) + '\n')
        return 0
    except (BenchBlocked, OSError, ValueError, KeyError) as exc:
        print(f'[BLOCKED] {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
