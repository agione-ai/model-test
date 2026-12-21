"""Opt-in experimental aggregates; keep baseline identities and revisions unchanged."""
from collections import Counter
from datetime import datetime
import time

from .client import Blocked
from .probes import actual_routes, establish_evidence, series
from .report import TZ


def run_experience(manager, children, token, add):
    if not isinstance(token,str) or len(token)!=8 or any(c not in '0123456789abcdef' for c in token):
        raise Blocked('Invalid experiment run tag.')
    child = manager.api.call('provider',f'/v2/models/detail/{next(iter(children.values()))}')
    meta = str(child['metaModelId'])
    ids = list(children.values())
    ns = manager.ns
    slug = f'exp-warm-{token}'
    model = f'{ns}-route-{slug}'
    # 每轮使用实验专属的新 ID 预热；只修改同一轮刚创建的模型，永远不更新基线。
    if any(m.get('platformModelId') == model for m in manager.api.pages('provider','/v2/models/my')):
        raise Blocked('Experiment ID already exists; refusing to switch an existing model.')
    ident = manager.ensure_aggregate(meta,ids,slug,5,price_code='experience')
    hour = datetime.now(TZ).replace(minute=0,second=0,microsecond=0)
    start = time.monotonic()
    before = actual_routes(manager.api,ident,hour)
    warmed = Counter(series(manager.api,model,'均衡预热',60,True,add,primary=False))
    establish_evidence(manager.api,ns,ident,hour,before,warmed)
    if min(warmed[k] for k in 'ABC') < 20:
        raise Blocked('Round-robin did not provide 20 verified SSE samples per candidate.')
    detail = manager.api.call('provider',f'/v2/models/detail/{ident}')
    v0 = str(detail['version'])
    if detail['platformModelId']!=model or detail['isPublic']!=0 or detail['hybridModelConfig']['routeStrategy']!=5:
        raise Blocked('Warm experiment ownership or revision changed.')
    body = manager.model_body(meta,model,detail['name'],'experience')
    body.update(modelsId=ident,hybridModelConfig={**detail['hybridModelConfig'],'routeStrategy':3})
    change = manager.write('provider','/v2/models/saveOrExamineAggregate',body,{'submitForReview':'true'})
    if str(change.get('modelsId'))!=ident:
        raise Blocked('Strategy switch changed the root ID.')
    for _ in range(20):
        detail = manager.api.call('provider',f'/v2/models/detail/{ident}')
        if (detail['revisionRole']=='CURRENT' and detail['modelStatus']==3 and detail['auditStatus']==1
                and detail['hybridModelConfig']['routeStrategy']==3 and str(detail['version'])!=v0):
            manager.check_model(body,'AGGREGATE',ident,detail)
            break
        time.sleep(0.8)
    else:
        raise Blocked('Strategy 3 was not approved on the same experiment root.')
    before = actual_routes(manager.api,ident,hour)
    measured = Counter(series(manager.api,model,'预热后体验',24,True,add))
    establish_evidence(manager.api,ns,ident,hour,before,measured)
    passed = time.monotonic()-start < 570 and measured['A']>=15 and measured['A']>max(measured['B'],measured['C'])
    add('体验专项','同根聚合轮巡预热后选快模型','PASS' if passed else 'FAIL',
        f'聚合 ID={ident}；预热 20/20/20，测量 {tally(measured)}；未验证 XAPI 单实例亲和。',kind='verdict')


def tally(counts):
    return '/'.join(str(counts[k]) for k in 'ABC')
