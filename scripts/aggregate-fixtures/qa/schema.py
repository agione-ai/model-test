"""Stable fixture identities, normalized readback and expected model contracts."""
import re

from .client import Blocked, address

PROTOCOL = 'openai/chat_completions'
CHAT = '/v1/chat/completions'
MEMBERS = [('91001', 'agg-fast'), ('91002', 'agg-slow-first'), ('91003', 'agg-slow-generation')]
STRATEGIES = [('price', 1, '价格优先'), ('success', 2, '成功率优先'), ('experience', 3, '体验优先'),
              ('random', 4, '加权随机'), ('round-robin', 5, '轮巡')]
CAPABILITIES = dict(type=1, subType=1, supportFunction=0, supportReasoning=0, supportWebSearch=0,
                    contextWindow=32768, maxInputTokens=8192, maxOutputTokens=4096,
                    inputModalities=['text'], outputModalities=['text'])
MODEL_SETTINGS = dict(isPublic=0, isFree=1, billingRuleType=1, isAsync=0, publishType=1, agioneSourceType=0)


def naming(en, zh=None):
    return {'en-US': {'name': en}, 'zh-CN': {'name': zh or en}}


def namespace(env):
    value = env.get('AGIONE_FIXTURE_NAMESPACE', 'model-tester')
    if not re.fullmatch(r'[a-z][a-z0-9-]{1,22}', value) or value.endswith('-'):
        raise Blocked('AGIONE_FIXTURE_NAMESPACE must be 2–23 lowercase letters, digits or hyphens.')
    return value


def normalized_url(value):
    if not isinstance(value, str) or not value:
        return value
    parsed = address(value)
    host = parsed.hostname.lower()
    if ':' in host:
        host = '[' + host + ']'
    port = parsed.port
    if port is not None and port != {'http': 80, 'https': 443}[parsed.scheme]:
        host += ':' + str(port)
    return f'{parsed.scheme}://{host}{parsed.path.rstrip("/")}'


def protocols(specs):
    return sorted((str(p.get('protocolId') or ''), str(p.get('endpoint') or '')) for p in (specs or []))


def model_id(value):
    ident = str(value or '')
    if not re.fullmatch(r'[0-9]{1,30}', ident):
        raise Blocked('The platform did not return an unambiguous numeric resource ID.')
    return ident


def author_spec(env, default_uid):
    """解析作者配置：纯数字直接作为主键 ID；否则或置空时按 authorUid 查找并在缺失时自动创建。"""
    uid = (env.get('AGIONE_MODEL_AUTHOR_UID') or '').strip()
    raw_id = (env.get('AGIONE_MODEL_AUTHOR_ID') or '').strip()
    if not uid and raw_id and re.fullmatch(r'[0-9]{1,30}', raw_id):
        return raw_id, None
    target_uid = uid or raw_id or default_uid
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}', target_uid):
        raise Blocked('AGIONE_MODEL_AUTHOR_UID / AGIONE_MODEL_AUTHOR_ID must be a numeric ID or valid authorUid.')
    return None, target_uid


def only(records, predicate):
    found = [x for x in records if isinstance(x, dict) and predicate(x)]
    if len(found) > 1:
        raise Blocked('Multiple records match the same business identity. No record was overwritten.')
    return found[0] if found else None


def differences(expected, observed):
    return [key for key, value in expected.items() if observed.get(key) != value]


def member_config(ids, strategy):
    weights = (1, 4, 8) if strategy in (1, 4) else (1, 1, 1)
    return [dict(modelId=mid, enable=True, successRate=80, concurrencyLimit=100, maxModelLen=32768,
                 inputPriceWeight=w, outputPriceWeight=w, priceWeight=0)
            for mid, w in zip(ids, weights)]


def members_contract(items):
    return sorted((str(x.get('modelId')), x.get('enable'), x.get('successRate'),
                   x.get('concurrencyLimit'), x.get('maxModelLen'), x.get('inputPriceWeight'),
                   x.get('outputPriceWeight'), x.get('priceWeight') or 0) for x in (items or []))
