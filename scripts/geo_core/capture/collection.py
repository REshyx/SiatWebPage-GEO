"""Immutable plans, historical candidates, sampling and comparable re-observation."""
import json
from copy import deepcopy
from ..study import checked, digest, now, named
from . import positions
from ..workbench import suite
from ..questions import question_skill


def plan(s,key=None):
    if not key:
        checked(s['manifests'],'没有题单')
        return s['manifests'][-1]
    return checked(next((x for x in s['manifests'] if x['id']==key),None),'没有这份题单')


def options(w,b):
    return dict(taskGroup=w.suite.line(b,'taskGroup',60),taskDate=w.suite.line(b,'taskDate',10))


def clone(w,s,b):
    from .. import project_store as ps
    old=plan(s,b.get('manifest'))
    matrix=b.get('matrix')
    if matrix is None and b.get('copy') is True:
        matrix={r['id']:positions.models(old,r['id']) for r in old['rows']}
    ids={r['id'] for r in old['rows']}
    checked(isinstance(matrix,dict) and set(matrix)<=ids and matrix,'请选择范围内的题目')
    for ms in matrix.values():
        checked(isinstance(ms,list) and ms and len(set(ms))==len(ms) and set(ms)<=set(s['models']),'所选平台不可用')
    models=[k for k in s['models'] if any(k in ms for ms in matrix.values())]
    rows=[r for r in old['rows'] if r['id'] in matrix]
    purpose=b.get('purpose') or ('supplement' if old.get('started') else old.get('purpose','initial'))
    label={'initial':'主采集','supplement':'定向补采','resample':'重新抽样','recollect':'原题复采'}.get(purpose)
    checked(label,'采集用途不正确')
    cfg=dict(old,**{k:b[k] for k in ('arkSearch','qwenSearch') if k in b})
    cfg.update(models=models)
    m=deepcopy(old)
    fresh=w.freeze_plan(s,cfg,deepcopy(rows),rows,[],old['seed'],{})
    for field in ('rows','models','scope','hash','id','at','arkSearch','qwenSearch','batches'):
        m[field]=fresh[field]
    m.pop('started',None)
    m.update(**options(w,b),matrix=matrix,originManifest=old['id'],purpose=purpose,
             calls=sum(map(len,matrix.values())),name=suite.line(b,'name',70) or label)
    m['changes']=[k for k in ('models','qwenSearch','arkSearch') if m[k]!=old.get(k)]
    if matrix!={r['id']:positions.models(old,r['id']) for r in old['rows']}:
        m['changes'].append('positions')
    m['hash']=ps.plan_hash(m)
    return m


def sources(c,s,detail=False):
    frames=[]
    def push(k,name,at,rows,ver,diagnostic=False):
        if not rows:return
        item=dict(id=k,name=name,day=at[:10],profile=ver,count=len(rows),origins=sorted({q['origin'] for q in rows}))
        if detail:item.update(rows=rows,diagnostic=diagnostic)
        frames.append(item)
    for oid,n,at,raw in c.execute("SELECT object_id,version,at,body FROM revisions WHERE project_id=? AND kind='pool' ORDER BY rowid",(s['id'],)):
        d=json.loads(raw)
        push('pool-'+oid+'-'+str(n),'仿真题池 '+oid+'.'+str(n),at,d['pool'],d.get('profileRev',1))
    for m in s['manifests']:
        push(m['id'],m.get('name','题单')+' · '+m['id'][-5:],m['at'],m['rows'],m.get('profileRev',1),m.get('purpose')=='supplement')
    return frames


def frame(w,c,s,b):
    ids=b.get('frames')
    rows=sources(c,s,True)
    checked(isinstance(ids,list) and ids and set(ids)<={r['id'] for r in rows},'请选择项目内候选版本')
    pool={}
    seen=0
    for item in rows:
        if item['id'] not in ids:continue
        for q in item['rows']:
            seen+=1
            if b.get('origin') and q['origin']!=b['origin']:continue
            norm=question_skill.norm(q['text'])
            if not norm:continue
            key='Q'+digest(norm)[:14]
            diagnostic=item['diagnostic'] or q.get('supplement') or q.get('origin') in ('顾问补题','召回推演')
            x=pool.setdefault(key,dict(id=key,text=q['text'],intent=q.get('intent','指定问题'),origin=q['origin'],
                       named=named(s,q['text']),task=q.get('task','指定'),phase=q.get('phase','指定'),score=q.get('score',1),
                       supplement=True,members=[key],sources=[]))
            if not diagnostic and x['supplement']:
                x.update(supplement=False,origin=q['origin'])
            x['sources'].append(dict(frame=item['id'],row=q['id'],origin=q['origin'],members=q.get('members',[]),profile=item['profile']))
    excluded=b.get('excluded',[])
    checked(isinstance(excluded,list) and set(excluded)<=pool.keys(),'排除项不在抽样框内')
    available=[pool[k] for k in sorted(pool) if k not in excluded]
    checked(available,'所选范围没有可用候选')
    return dict(rows=available,frames=ids,seen=seen,sourceCount=sum(len(x['sources']) for x in pool.values()),
                unique=len(pool),excluded=excluded,eligible=sum(not x['supplement'] for x in available),
                hash=digest([ids,available,excluded,s['profileRev']]))


def sample(w,c,s,b):
    from .. import project_store as ps
    f=frame(w,c,s,b)
    checked(b.get('frameHash')==f['hash'],'候选发生变化，请重新查看抽样框')
    args={k:b.get(k,0) for k in ('base','diagnostic','seed')}
    checked(all(type(n)==int and 0<=n<=10000000 for n in args.values()) and args['base']+args['diagnostic']<=180,'请核对抽样参数')
    locked=b.get('locked',[])
    checked(isinstance(locked,list) and set(locked)<={x['id'] for x in f['rows']},'锁定题不在范围内')
    targets=[]
    for intent in dict.fromkeys(x['intent'] for x in f['rows']):
        weight=b.get('weights',{}).get(intent,1)
        checked(type(weight)==int and 0<=weight<=10,'权重需为 0–10')
        targets.append(dict(target=intent,ids=[q['id'] for q in f['rows'] if q['intent']==intent],weight=weight,must=intent in b.get('must',[])))
    checked(sum(t['must'] for t in targets)<=12,'最多 12 项必测')
    args.update(locked=locked,targets=targets)
    rows,coverage=w.simulation.choose({},f['rows'],args)
    m=ps.freeze(w,s,dict(b,purpose='resample'),rows,'历史题池抽样')
    n=b.get('repeat',0)
    checked(type(n)==int and 0<=n<=len(rows),'复测题数不能超过本轮题量')
    m.update(frame=f,weights=args,coverage=coverage,repeatRows=[x['id'] for x in rows[:n]])
    return m


def repeat(w,s,b):
    ids=b.get('ids',[])
    checked(isinstance(ids,list) and ids and len(set(ids))==len(ids),'请选择待复测首答')
    jobs=[]
    for k in ids:
        a=checked(s['answers'].get(k),'原答不存在')
        checked(a['kind']=='collect','只可复测首答')
        n=sum(x.get('parent')==k and x['kind']=='repeat' for x in s['answers'].values())
        checked(b.get('previous',{}).get(k)==n,'复测轮次已变化')
        job=w.make('repeat',parent=k,model=a['model'],text=a['question'],qid=a['qid'],previous=n,manifest=a['batchId'])
        if a.get('alternate'):job['alternate']=a['alternate']
        jobs.append(job)
    checked(b.get('confirmed') is True and b['calls']==len(jobs),'请确认本轮复测次数')
    w.authorize(s,b,jobs)

