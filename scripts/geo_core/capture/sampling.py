"""Read-only batch index and reuse of frozen sample designs."""
from copy import deepcopy
from ..workbench import suite
from .. import study
from ..questions import question_skill
from ..study import checked, digest, now


def index(w, conn, stage):
    batches = []
    from .positions import batches as waves
    for s in (waves(stage) if stage.get('v6') else suite.rows(conn, stage)):
        if not s.get('manifests') and not s.get('pool') and s['id'] != stage['id']:
            continue
        m = (s.get('manifests') or [{}])[-1]
        cells = [x for x in s['cells'] if x['kind'] == 'collect' and not x.get('replaced')]
        answers = [x for x in s['answers'].values() if x['kind'] == 'collect']
        summary = []
        for model in m.get('models', []):
            done = [a for a in answers if a['model'] == model]
            summary.append(dict(model=model, done=len(done),
                cited=sum(any(r.get('depth') == 'cited' and r.get('via') != 'text' for r in a['refs']) for a in done),
                failed=sum(x['state'] in ('failed','blocked','unknown') and x.get('model') == model for x in cells)))
        batches.append(dict(id=s['id'], name=suite.label(s), task=s.get('taskGroup') or s['brand']+'研究',
            date=s.get('taskDate') or str(suite.research_notes.day(s['at'])), brand=s['brand'], group=s['engagement'],
            models=summary, manifest=m.get('id'), channel=m.get('arkSearch','web_search'), qwenSearch=m.get('qwenSearch','light'),
            started=m.get('started'), status=s['status'], count=len(s['pool']), raw=len(s['raw']), inherited=bool(s.get('originStage')) and not any(j['kind']=='generate' for j in s['cells']),
            unnamed=sum(not study.named(s,r['text']) for r in s['raw']), research=bool(s.get('questionSkill')),
            questions=[dict(id=r['id'],text=r['text'],base=r['base'],diagnostic=r['diagnostic']) for r in m.get('rows',[])]))
    return dict(ok=True, batches=batches, maxRuns=w.G.RESEARCH_MAX_RUNS)


def copy_batch(w, conn, path, current, body):
    # Copy one exact design, never observations, grants or dispatched jobs.
    source = w.get(conn,body['sourceStage'],current['project'])
    checked(source['brand'] == current['brand'] and source['mode']=='live','请选择同一品牌的正式题单')
    w.guard_wave(source)
    m = suite.pick(source['manifests'],body['manifest'])
    t = suite.fork(w,path,source,dict(op='batch',taskName=body['taskName'],taskDate=suite.iso(body,'taskDate')))
    t['taskGroup'] = suite.line(body,'taskGroup',80,True)
    active = [x for x in t['pool'] if x['id'] not in m.get('excluded',[])]
    checked(digest(active)==m['poolHash'],'来源题池已变，请在来源批次重新预演')
    rows = deepcopy(m['rows'])
    strategy = '沿用原清单'
    if 'diagnosticIds' in body:
        ids = body['diagnosticIds']
        base = [x for x in rows if x['base']]
        by_id = {x['id']:x for x in active if x['id'] not in {q['id'] for q in base}}
        checked(isinstance(ids,list) and all(isinstance(k,str) for k in ids)
                and len(ids)==len(set(ids)) and set(ids)<=by_id.keys() and len(ids)<=60,
                '诊断题重复、与基准重合或不在入池范围')
        strategy = suite.line(body,'strategy',60,True)
        for x in base:
            x['diagnostic']=False
        rows=base+[dict(by_id[k],base=False,diagnostic=True,prob=None,why=strategy,hash=digest(by_id[k]['text'])) for k in ids]
    checked(rows,'请选择非空题单')
    w.simulation.check_selection(m,rows)
    extra = dict(originManifest=m['id'], design=strategy)
    if t.get('questionSkill'):
        extra.update(coverage=question_skill.coverage(t,active,rows), skillHash=t['questionSkill']['hash'],
                     restore=m.get('restore',[]), spread=False, fill=False)
    args = dict(arkSearch=study.ark_search(body), qwenSearch=study.qwen_search(body), models=body['models'], criteria=strategy)
    draft = w.freeze_plan(t,args,rows,active,m.get('excluded',[]),m['seed'],extra)
    t['manifests'].append(draft)
    return t
