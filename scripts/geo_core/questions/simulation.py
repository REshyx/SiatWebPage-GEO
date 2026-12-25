"""Pre-collection research. Only the diagnostic allocation sees research priorities."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from .. import study
from ..workbench import suite
from . import question_skill as qs
from ..study import checked, digest

ACTIONS = ('simPreview','simSave','simRefresh')


def local_stamp():
    return datetime.now(timezone(timedelta(hours=8))).strftime('%m-%d %H:%M:%S')


def number(v,lo,hi):
    checked(type(v) is int and lo<=v<=hi,'数字应为 %s 到 %s 的整数'%(lo,hi))
    return v


def ids(seq,valid):
    checked(isinstance(seq,list) and all(isinstance(k,str) and k in valid for k in seq)
            and len(set(seq))==len(seq),'题号无效或重复，请核对当前版本')
    return seq


def goals(s):
    review=s.get('questionSkill',{}).get('review',{})
    if review:
        return review['checks']
    return [dict(target=t,ids=[x['id'] for x in s['pool'] if x['intent']==t],
                 why='按历史题池主意图归组，尚未交叉复核') for t in dict.fromkeys(x['intent'] for x in s['pool'])]


def current_plan(s):
    if not s.get('v6'):
        return (s['manifests'] or [{}])[-1]
    # Recollections inherit the recipe, even when they contain just one position.
    return next((m for m in reversed(s['manifests']) if m.get('simulation')
                 and not m.get('originManifest') and m.get('poolRevision')==s['working']),{})


def initial(s):
    m=current_plan(s)
    if m.get('simulation'):
        return deepcopy(m['simulation'])
    rows=m.get('rows',[])
    excluded=m.get('excluded',sorted(qs.excluded(s)))
    primary=sum(not x.get('supplement') and x['id'] not in excluded for x in s['pool'])
    n=sum(bool(x['base']) for x in rows) or min(6,primary)
    hints=s.get('simulationHints',{})
    if hints:
        excluded=sorted((set(excluded)|set(hints['excluded']))-set(hints['locked']))
    targets=[]
    for x in goals(s):
        existing=next((t for t in targets if t['target']==x['target']),None)
        if existing:
            existing['ids']=list(dict.fromkeys(existing['ids']+x['ids']))
            continue
        old=hints.get('targets',{}).get(x['target'],{})
        targets.append(dict(target=x['target'],ids=x['ids'],weight=old.get('weight',x.get('weight',1)),
                            must=old.get('must',False)))
    if hints:
        previous=s['simPrevious']['simulation']
        for t in previous['targets']:
            if t['must'] and not any(x['target']==t['target'] for x in targets):
                targets.append(dict(t,ids=[]))
        return dict(previous,targets=targets,locked=hints['locked'],excluded=excluded,added=[],
                    groups=[dict(id=x['id'],members=x['members'],intent=x['intent']) for x in s['pool']])
    return dict(base=n,diagnostic=sum(not x['base'] for x in rows) if rows else
                max(0,min(2,len(s['pool'])-len(excluded)-n)),seed=m.get('seed',20261216),
                locked=hints.get('locked',[]),excluded=excluded,targets=targets,added=[],
                groups=[dict(id=x['id'],members=x.get('members') or [x['id']],intent=x['intent']) for x in s['pool']],
                models=m.get('models',s['models']),arkSearch=m.get('arkSearch','ai_search'),
                qwenSearch=m.get('qwenSearch','light' if m else 'medium'))


def text(row,k,n):
    return suite.line(row,k,n,True)


def prefix(s):
    used={k for x in s.get('simRoot',s['pool']) for k in x.get('members') or [x['id']]}
    tag='H'
    while any(k.startswith(tag) for k in used):
        tag+='H'
    return tag


def project(s,b):
    """Rebuild candidates from immutable originals. The browser only proposes membership."""
    checked(isinstance(b,dict),'缺少方案')
    root=s.get('simRoot',s['pool'])
    raw={x['id']:x['text'] for x in s['raw']}
    orig={k:x for x in root for k in x.get('members') or [x['id']]}
    manual=b.get('added',[])
    checked(isinstance(manual,list) and len(manual)<=80,'单版最多补 80 题')
    seen={qs.norm(t) for t in raw.values()}|{qs.norm(x['text']) for x in root}
    added=[]
    tag=prefix(s)
    for i,r in enumerate(manual,1):
        checked(isinstance(r,dict),'补题格式无效')
        k=tag+'%03d'%i
        t=text(r,'text',240)
        checked(qs.norm(t) and qs.norm(t) not in seen and k not in orig,'补题与已有原问重复或为空')
        seen.add(qs.norm(t))
        added.append(dict(text=t))
        orig[k]=dict(id=k,text=t,origin='顾问补题',supplement=True,phase='人工',score=1,
                     named=study.named(s,t),why='顾问补充，仅用于诊断',members=[k])
    pool=[]
    members=set()
    groups=[]
    checked(isinstance(b.get('groups'),list) and len(b['groups'])<=len(orig),'分组格式无效')
    for r in b['groups']:
        checked(isinstance(r,dict),'分组无效')
        seq=ids(r.get('members'),orig)
        k=r.get('id')
        checked(isinstance(k,str) and k in seq and not members.intersection(seq),'代表题必须在组内，原问不可重复归组')
        members.update(seq)
        x=orig[k]
        intent=text(r,'intent',32)
        t=raw.get(k,x['text'])
        checked(all(orig[j]['origin']==x['origin'] and orig[j]['named']==x['named']
                    and bool(orig[j].get('supplement'))==bool(x.get('supplement')) for j in seq),
                '请保留不同来源、点名条件或补题的独立分组')
        groups.append(dict(id=k,members=seq,intent=intent))
        pool.append(dict(x,id=k,text=t,members=seq,intent=intent))
    checked(members==set(orig),'有原问没有分组，请刷新版本')
    keys={x['id'] for x in pool}
    checked(len(keys)==len(pool),'重复题号')
    excluded=ids(b.get('excluded',[]),keys)
    locked=ids(b.get('locked',[]),keys)
    checked(not set(locked).intersection(excluded),'锁定题不能排除，请先解锁')
    targets=[]
    checked(isinstance(b.get('targets'),list) and 1<=len(b['targets'])<=160,'请保留 1 至 160 项观察目标')
    for r in b['targets']:
        checked(isinstance(r,dict),'目标格式无效')
        t=text(r,'target',90)
        checked(not any(x['target']==t for x in targets),'目标名称重复')
        targets.append(dict(target=t,ids=ids(r.get('ids'),keys),weight=number(r.get('weight'),0,10),must=r.get('must') is True))
    checked(sum(t['must'] for t in targets)<=12,'单次最多设 12 项必测目标')
    models=b.get('models')
    checked(isinstance(models,list) and models and all(isinstance(x,str) and x in s['models'] for x in models)
            and len(set(models))==len(models),'请选择有效采集平台')
    config=dict(base=number(b.get('base'),0 if s.get('v6') else 1,160),diagnostic=number(b.get('diagnostic'),0,160),
                seed=number(b.get('seed'),0,9007199254740991),locked=locked,excluded=excluded,added=added,
                groups=groups,targets=targets,models=models,arkSearch=study.ark_search(b),qwenSearch=study.qwen_search(b))
    return pool,config


def choose(s,pool,b):
    primary=[x for x in pool if not x.get('supplement')]
    n,d=b['base'],b['diagnostic']
    checked(n<=len(primary),'基准题不足，最多 %d 题。定向补题仅参与诊断'%len(primary))
    checked(n+d<=len(pool),'题量超出可用候选，请减少题数或补题')
    checked(n+d>0,'请至少选择一道题')
    base=study.sample(primary,n,0,b['seed']) if n else []
    by={x['id']:x for x in pool}
    order=[x['id'] for x in s.get('questionSkill',{}).get('review',{}).get('priority',[]) if x['id'] in by]
    order.extend(x['id'] for x in sorted(pool,key=lambda x:-x['score']) if x['id'] not in order)
    targets=b['targets']
    mapping={i:set() for i in by}
    for j,t in enumerate(targets):
        for k in t['ids']:
            if k in by:
                mapping[k].add(j)
    selected={x['id']:x for x in base}
    def take(k,reason):
        if k not in selected:
            selected[k]=dict(by[k],base=False,diagnostic=True,prob=None,why=reason)
    for k in b['locked']:
        take(k,'人工锁定')
    checked(len(selected)<=n+d,'锁定题超出诊断名额，至少需要 %d 道诊断题'%(len(selected)-n))
    seen=set().union(*(mapping[k] for k in selected))
    required=[i for i,t in enumerate(targets) if t['must'] and i not in seen]
    # Exact minimum set cover on at most 12 required targets, with stable rank ties.
    best={0:[]}
    for k in order:
        mask=sum(1<<j for j,i in enumerate(required) if i in mapping[k])
        if not mask:
            continue
        for old,path in list(best.items()):
            new=old|mask
            if new not in best or len(best[new])>len(path)+1:
                best[new]=path+[k]
    need=best.get((1<<len(required))-1)
    missing=[targets[i]['target'] for i in required if not any(i in x for x in mapping.values())]
    checked(need is not None,'必测目标缺题，请关联或补题 · '+'、'.join(missing))
    checked(len(selected)+len(need)<=n+d,'锁定与必测至少需要 %d 道诊断题'%(len(selected)+len(need)-n))
    for k in need:
        take(k,'补齐必测 · '+'、'.join(targets[i]['target'] for i in required if i in mapping[k]))
        seen.update(mapping[k])
    while len(selected)<n+d:
        def gain(k):
            return sum(targets[i]['weight'] for i in mapping[k]-seen)
        k=max((i for i in order if i not in selected),key=gain)
        names=[targets[i]['target'] for i in sorted(mapping[k]-seen) if targets[i]['weight']]
        take(k,('新增权重 %d · '%gain(k)+'、'.join(names)) if names else '没有新增正权重目标，按复核顺位与评分补足')
        seen.update(mapping[k])
    coverage=[dict(target=t['target'],weight=t['weight'],must=t['must'],
                   candidates=[k for k in t['ids'] if k in by],selected=[k for k in t['ids'] if k in selected]) for t in targets]
    return list(selected.values()),coverage


def prepare(w,s,body):
    pool,b=project(s,body.get('config'))
    active=[x for x in pool if x['id'] not in b['excluded']]
    rows,coverage=choose(s,active,b)
    args=dict(b,criteria='按新增目标权重补缺，锁定与必测优先')
    extra=dict(design='加权补缺',simulation=b,coverage=coverage,fill=True,spread=False,
               skillHash=s.get('questionSkill',{}).get('hash'),restore=sorted(qs.excluded(s).difference(b['excluded'])&{x['id'] for x in pool}))
    checked(len(rows)*len(b['models'])<=180,'首答请求超过单批 180 次，请减少题量或平台')
    m=w.freeze_plan(s,args,rows,active,b['excluded'],b['seed'],extra)
    if s.get('v6'):
        m.pop('stage',None)
        m.update(name='仿真选题',purpose='resample' if s['answers'] else 'initial',poolRevision=s['working'])
    m['simulationHash']=digest([b,rows])
    return pool,m


def change(w,p,s,b):
    action=b['action']
    checked(s['mode']=='live' and s['pool'] and not s.get('fromDemand') and
            not any(m.get('standard') for m in s['manifests']),'请选择普通问题仿真委托')
    checked(not s.get('questionSkill') or s['questionSkill'].get('review'),'请先完成本轮复核')
    mission=s.get('mission',{})
    stopped=mission.get('state')=='sample' and mission.get('sim53') and action=='simSave'
    if action!='simPreview':
        w.guard_wave(s)
        checked(stopped or mission.get('state') not in w.mission.LIVE,'请在工作台交还人工后再修订')
    if action=='simRefresh':
        return refresh(w,p,s,b)
    prior=(s['manifests'] or [{}])[-1]
    branch=bool(s['answers'] or any(m.get('started') for m in s['manifests']))
    if branch and action=='simSave' and not s.get('v6'):
        src=s
        s=suite.fork(w,p,src,dict(op='batch',taskName=(s['brand']+' · 仿真修订 '+local_stamp())[:100]))
        for k in ('simRoot','simChecks'):
            if k in src:
                s[k]=deepcopy(src[k])
        s['simPrevious']=dict(rows=prior.get('rows',[]),coverage=prior.get('coverage',[]),simulation=prior.get('simulation'))
    pool,m=prepare(w,s,b)
    if action=='simPreview':
        return dict(ok=True,plan=m,branch=branch)
    checked(m['simulationHash']==b.get('expected'),'预演已改变，请重新计算后保存')
    if not branch and prior.get('simulationHash')==m['simulationHash']:
        return s
    if stopped:
        checked(w.mission.valid(s) and prior.get('id')==mission.get('manifest'),'计划已变化，请转人工')
        config=m['simulation']
        checked(all(config[k]==prior['simulation'][k] for k in ('base','diagnostic','models','qwenSearch','arkSearch','seed')),
                '自动计划停点仅可调整内容与权重，修改题量、种子或平台请先交还人工')
        mission.update(manifest=m['id'],reason='已按修订方案重算，请在工作台确认采集。')
    store(s,pool,m)
    return s


def store(s,pool,m):
    s.setdefault('simRoot',s['pool'])
    s.setdefault('simChecks',goals(s))
    s['pool']=pool
    if s.get('questionSkill'):
        why={x['target']:x['why'] for x in s['simChecks']}
        s['questionSkill']['review']['checks']=[dict(t,why=why.get(t['target'],'人工调整')) for t in m['simulation']['targets']]
    s['manifests'].append(m)
    if s.get('mission',{}).get('state')=='plan':
        s['mission'].update(state='released',reason='仿真方案已调整，请重新拟定计划')
    return s


def automatic(w,s,params):
    cfg=initial(s)
    for k in ('base','diagnostic','seed','excluded','arkSearch'):
        cfg[k]=params[k]
    pool,m=prepare(w,s,dict(config=cfg))
    store(s,pool,m)


def check_selection(m,rows):
    if not m.get('simulation'):
        return
    selected={r['id'] for r in rows}
    cfg=m['simulation']
    checked(set(cfg['locked'])<=selected,'修订会移除锁定题，请先在问题仿真中解锁')
    checked(all(not t['must'] or selected.intersection(t['ids']) for t in cfg['targets']),
            '修订会移除必测项，请先在问题仿真中调整')


def refresh(w,p,s,b):
    """Branch before paying for any refresh. Reuse the worker's budget, pause and retry controls."""
    op=b.get('part')
    checked(op in ('scope','model','classify','audit','all'),'未知刷新范围')
    old=s.get('questionSkill',{})
    checked(old or op in ('all','scope'),'历史自然题请先推演需求')
    t=deepcopy(s) if s.get('v6') else suite.fork(w,p,s,dict(op='batch',taskName=(s['brand']+' · '+dict(scope='需求复核',model='单家重出',
                 classify='重归纳',audit='定向补查',all='重新仿真')[op]+' '+local_stamp())[:100]))
    if t.get('v6'):
        t['working']+=1
        for key in ('simRoot','simChecks','simulationHints'):
            t.pop(key,None)
    qs.begin(t)
    jobs=[]
    q=t['questionSkill']
    t['simFocus']=suite.line(b,'focus',300)
    if op in ('scope','all'):
        jobs.append(w.make('qScope'))
    else:
        q['scope']=deepcopy(old['scope'])
    if op in ('model','all','classify'):
        checked(len(t['raw'])==len(t['models'])*t['count'] and all(sum(r.get('model')==k for r in t['raw'])==t['count']
                for k in t['models']),'需有三家完整原问才可重出或重归纳')
        if op=='model':
            checked(b.get('model') in t['models'],'请选择来源模型')
        models=t['models'] if op=='all' else [b['model']] if op=='model' else []
        t['raw']=[x for x in t['raw'] if x['model'] not in models]
        jobs.extend(w.make('generate',model=k) for k in models)
        jobs.append(w.make('classify'))
        t['pool']=[]
    else:
        t['pool']=[x for x in t['pool'] if not (x['id'].startswith('R') and x.get('supplement'))]
    cfg=initial(s)
    prev=current_plan(s)
    t['simPrevious']=dict(rows=prev.get('rows',[]),coverage=prev.get('coverage',[]),simulation=cfg)
    t['simKeep']=[dict(x,locked=x['id'] in cfg['locked'],excluded=x['id'] in cfg['excluded'])
                  for x in s['pool'] if x['id'] in cfg['locked']+cfg['excluded'] or x['origin'] not in ('模拟','模拟补题')]
    t['simPart']=op
    jobs.extend([w.make('qAudit',model=t['models'][1]),w.make('qReview')])
    w.authorize(t,b,jobs)
    return t


def reconcile(s):
    if 'simKeep' not in s:
        return
    cfg=s['simPrevious']['simulation']
    lookup={x['text']:x for x in s['pool']}
    hints=dict(locked=[],excluded=[],targets={x['target']:x for x in cfg['targets']})
    for i,x in enumerate(s.pop('simKeep')):
        item=lookup.get(x['text'])
        if not item and (x['locked'] or x['origin'] not in ('模拟','模拟补题')):
            k='K'+str(i+1).zfill(3)
            while any(r['id']==k for r in s['pool']):
                k+='a'
            item=dict(id=k,text=x['text'],intent=x['intent'],named=x['named'],origin='沿用 · '+x['origin'],
                      supplement=True,phase='沿用',members=[k],why='原版本 '+x['id']+' · 仅用于诊断，请核对目标',score=1)
            s['pool'].append(item)
        if item:
            if x['locked']:
                hints['locked'].append(item['id'])
            if x['excluded']:
                hints['excluded'].append(item['id'])
    s['simulationHints']=hints
