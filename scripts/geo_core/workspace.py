"""Project-local stages with a transactional queue. Single server process, durable workers."""
import contextlib
import json
import os
import re
import sqlite3
import sys
import threading
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from copy import deepcopy
from pathlib import Path
from urllib.parse import quote

from . import monitor, project_store as ps, study as f
from .agents import routes
from .capture import rolling, sampling, standard
from .capture.planning import plan_batches
from .design import cover, graphics
from .evidence import vl_search as vl
from .questions import question_skill as qs, simulation
from .reports import delivery, depth, edition as ed, feature, strategy_press as press
from .research import (
    blackboard as board, brand_research as br, competition, demand, methods,
    recall, research_flow as rf, research_notes, research_tasks, source_study,
    specialist as lab,
)
from .studio import content
from .study import checked, digest, dump, now
from .workbench import director, mission, suite

G=None
workers=ThreadPoolExecutor(max_workers=4,thread_name_prefix='study')
lock=threading.RLock()
running=set()
ACTIVE=('queued','running','paused','unknown')
OBS=('collect','follow','repeat')
SCHEMA=monitor.SCHEMA+"""
CREATE TABLE IF NOT EXISTS method_reads (project_id TEXT, at TEXT, queryhash TEXT, hits TEXT);
CREATE TABLE IF NOT EXISTS stages (id TEXT PRIMARY KEY, project TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS commands (project TEXT, key TEXT, hash TEXT, response TEXT, PRIMARY KEY(project,key));
CREATE TABLE IF NOT EXISTS events (n INTEGER PRIMARY KEY, project_id TEXT, at TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY, project_id TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, project_id TEXT, snapshot TEXT, html TEXT, pdf BLOB);
CREATE INDEX IF NOT EXISTS stage_events ON events(project_id,n);
PRAGMA user_version=1;
"""


class Conflict(Exception):
    pass


def six():
    return getattr(G,"V6",False)


def uid(prefix):
    return prefix+'-'+uuid.uuid4().hex


@contextlib.contextmanager
def db(write=False,team=False):
    file="geo-v3.sqlite3" if team or not six() else "geo-v6.sqlite3"
    conn=sqlite3.connect(str(G.PROJECTS.parent/file),timeout=15)
    try:
        with conn:
            if write:
                conn.execute('BEGIN IMMEDIATE')
            yield conn
    finally:
        conn.close()


def save(c,s,msg):
    if s.get('blackboard',{}).get('pending'):
        board.sync(s)
    if s.get('v6'):
        return ps.save(c,s,msg)
    c.execute('INSERT INTO stages VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',
              (s['id'],s['project'],dump(s)))
    c.execute('INSERT INTO events(project_id,at,data) VALUES(?,?,?)',(s['id'],now(),msg))


def get(c,sid,project=None):
    if six():
        return ps.load(c,sid,project)
    row=c.execute('SELECT body,project FROM stages WHERE id=?',(sid,)).fetchone()
    if not row or (project and project!=row[1]):
        raise FileNotFoundError
    return json.loads(row[0])


def marker(p):
    if six():
        return p.name if (p/'meta.json').is_file() and not p.is_symlink() else None
    path=p/'.research-v3'
    return path.read_text('ascii').strip() if path.is_file() and not path.is_symlink() else None


def managed(p):
    if G is None or not marker(p):
        return False
    with db() as c:
        if six():
            return bool(c.execute('SELECT 1 FROM projects WHERE id=?',(marker(p),)).fetchone())
        return bool(c.execute("SELECT 1 FROM stages WHERE project=? AND json_extract(body,'$.mode')='live' LIMIT 1",(marker(p),)).fetchone())


def protect(p):
    if managed(p):
        with db() as c:
            states=c.execute("SELECT status FROM projects WHERE id=?" if six() else "SELECT json_extract(body,'$.status') FROM stages WHERE project=?",(marker(p),))
            if any(row[0] in ACTIVE for row in states):
                raise ValueError('研究任务进行中，请先处理研究任务')


def guard(p):
    if managed(p):
        raise ValueError('请在采集与证据中预演并授权。')


def event_list(c,sid,after):
    return [dict(n=i,at=t,text=x) for i,t,x in c.execute(
        'SELECT n,at,data FROM events WHERE project_id=? AND n>? ORDER BY n LIMIT 200',(sid,after))]


def recover(g):
    global G
    G=g
    if six():
        return ps.init(sys.modules[__name__],g)
    wake=[]
    with db(True) as c:
        c.executescript(SCHEMA)
        for row, in c.execute('SELECT body FROM stages').fetchall():
            s=json.loads(row)
            unknown=False
            for cell in s['cells']:
                if cell['state']=='running':
                    cell['state']='unknown'
                    unknown=True
            if unknown:
                s.update(status='unknown',rev=s['rev']+1)
                save(c,s,'服务中断，已发请求结果未知。已暂停，人工对账后才可继续。')
            elif s['status']=='queued':
                wake.append(s['id'])
    for sid in wake:
        kick(sid)


def facts_source(p,name):
    if not name:
        return ''
    raw=G.source_text(p,name)
    if 'company_full_name' in raw and '填写内容' in raw:
        allow=set('company_full_name company_short_name industry industry_detail region promo_subject_name promo_product_detail target_region_detail core_products qualifications customer_faq region_expansion promo_subject_type target_region_level key_entities official_urls client_goals content_inventory content_gap'.split())
        rows=[line.split('|') for line in raw.splitlines()]
        raw='\n'.join(r[1].strip()+' '+r[4].strip() for r in rows if len(r)>=6 and r[1].strip() in allow and r[4].strip())
    raw=re.sub(r'(?im)^.*(?:电话|联系|微信号|竞品|客户编号|竞争对手|competitor|contact).*$','',raw)
    return re.sub(r'\d{7,}|[\w.+-]+@[\w.-]+','[已隐去]',raw)[:9000]


def documents(p,b):
    selected=b.get('files',[b['source']] if b.get('source') else [])
    checked(isinstance(selected,list) and len(selected)<=8 and all(isinstance(x,str) and x for x in selected)
            and len(selected)==len(set(selected)),'每次可选 1 至 8 份不同资料，也可留空')
    files={row['name']:row for row in G.list_sources(p)} if selected else {}
    copies=[]
    for name in selected:
        checked(name in files and files[name].get('status')!='pending','资料不可用或仍在解析')
        raw=checked(facts_source(p,name).strip(),'资料没有可用文字，请先检查解析结果或补充文本')
        # Share the context allowance equally. All downstream readers use this immutable excerpt.
        excerpt=raw[:min(9000,18000//len(selected))]
        keys=[m.group(1) for m in re.finditer(r'(?m)^([a-z_]{3,})\s+\S',excerpt)]
        copies.append(dict(name=name,text=excerpt,sha=digest(excerpt),fields=keys,truncated=len(raw)>len(excerpt)))
    material='\n\n'.join('材料 '+str(i+1)+'\n'+r['text'] for i,r in enumerate(copies))
    return dict(source=selected[0] if selected else '',sourceCopies=copies,material=material,sourceHash=digest(material))


def new(p,project,b):
    brand=checked(str(b.get('brand') or '').strip(),'输入研究对象')
    checked(len(brand)<=50,'研究对象过长')
    return dict(project=project,id=uid('stage'),engagement=uid('eng'),product='用户提问洞察 v1',rev=0,
                at=now(),brand=brand,region=suite.line(b,'region',80),taskName=suite.line(b,'taskName',100),goal=str(b.get('goal') or '用户如何发现、判断和选择'+brand)[:500],
                exclude=str(b.get('exclude') or '')[:300],**documents(p,b),
                brief='',lines=[],gaps=[],signals=[],raw=[],pool=[],manifests=[],answers={},reports=[],cells=[],
                models=list(G.DEFAULT_PLATFORMS),status='ready',history=[],grants=[],count=24,mode='live',version='natural-v1')


def make(kind,**kw):
    return dict(id=uid('obs' if kind in OBS else 'job'),kind=kind,state='queued',**kw)


def guard_wave(s):
    if s['status'] in ACTIVE:
        raise Conflict('仍有任务在途或暂停，请先处理当前任务')


def authorize(s,b,jobs):
    checked(jobs,'没有可执行任务')
    checked(len(jobs)<=int(b.get('calls',0))<=180,'本次授权不足，需要 '+str(len(jobs))+' 次。请缩小范围或调整上限')
    checked(os.getenv('GEO_V3_EXEC','on')=='on','服务端暂停了新执行')
    # Server-side per-stage guard in addition to each explicit batch approval.
    ceiling=int(os.getenv('GEO_V3_STAGE_CALLS','240'))
    used=0 if s.get("v6") else sum(1 for j in s['cells'] if not j.get('local') and (j.get('attempt') or j['state']=='queued'))
    if s.get('v6'):
        retry_of={j['retryOf'] for j in jobs if j.get('retryOf')}
        originals=[x for x in s['cells'] if x['id'] in retry_of]
        parents={x.get('rootGrant',x['grant']) for x in originals}
        linked={x['planId'] for x in originals if x.get('planId')}
        if linked:
            checked(len(linked)==1,'请按计划分别重试')
            s['_plan']=next(iter(linked))
        used=sum(bool(j.get('attempt')) for j in s['cells'] if j.get('rootGrant',j['grant']) in parents
                 or s.get('_plan') and j.get('planId')==s['_plan'])
    checked(used+len(jobs)<=ceiling,'超出阶段请求上限，剩余 '+str(max(0,ceiling-used))+' 次')
    grant=uid('grant')
    s['grants'].append(dict(id=grant,at=now(),reserved=len(jobs),cap=int(b['calls']),scope='委托研究',
                            kind=b['action'],actor='内部工作区',basis='请求次数',cost=None))
    if s.get('v6') and s.get('_plan'):
        plan=ps.planner.find(s,s['_plan'])
        if originals and plan['state']=='需处理':
            step=plan['steps'][plan['index']]
            if any(j['grant'] in step['grants'] for j in originals):
                step['grants'].append(grant)
                step['state']=plan['state']='执行中'
    for j in jobs:
        if s.get('v6'):
            if routes.research_max(j['kind']):
                j.update(model=rf.pipe.FLASH,reportMax=True,researchMax=True)
            if s.get('_plan'):j['planId']=s['_plan']
            if j.get('retryOf'):
                original=next(x for x in originals if x['id']==j['retryOf'])
                j['rootGrant']=original.get('rootGrant',original['grant'])
        if j['kind']=='recommendColors':j['model']=rf.pipe.preferred(G,s)
        j.update(grant=grant,model=j.get('model') or ('' if j['kind'] in ('signal','labPage') else s['models'][0]))
    s['cells']+=jobs
    s.update(status='queued',taskId=grant)


def preview(s,b):
    exclude=b.get('excluded',[])
    checked(isinstance(exclude,list) and set(exclude)<={r['id'] for r in s['pool']},'未知排除题号')
    skill=s.get('questionSkill')
    if skill:
        restore=b.get('restore',[])
        barred=qs.excluded(s)
        checked(isinstance(restore,list) and all(isinstance(k,str) and k in barred for k in restore)
                and not set(restore).intersection(exclude),'请检查恢复题号与排除范围')
        exclude=sorted(set(exclude)|(barred-set(restore)))
        spread=b.get('spread') is True
    pool=[r for r in s['pool'] if r['id'] not in exclude]
    seed=int(b.get('seed',20261216))
    n,d=int(b.get('base',6)),int(b.get('diagnostic',2))
    rows=qs.select(s,pool,n,d,seed,spread,b.get('fill') is True) if skill else f.sample(pool,n,d,seed)
    if 'selected' in b:
        member={x['id']:x for x in pool}
        keep={x['id']:x for x in rows}
        keys=b['selected']
        checked(isinstance(keys,list) and keys and set(keys)<=member.keys() and len(set(keys))==len(keys),'题单无效')
        checked({x['id'] for x in rows if x['base']}<=set(keys),'不能单独删减基准题，请调整抽样参数')
        rows=[keep[k] if k in keep else dict(member[k],base=False,diagnostic=True,prob=None,why='顾问指定') for k in keys]
    extra=dict(coverage=qs.coverage(s,pool,rows),skillHash=skill['hash'],restore=sorted(set(restore)),spread=spread,fill=b.get('fill') is True) if skill else {}
    return freeze_plan(s,b,rows,pool,exclude,seed,extra)


def freeze_plan(s,b,rows,pool,exclude,seed,extra):
    ark=f.ark_search(b)
    targets=b.get('models',s['models'])
    batches=plan_batches([r['id'] for r in rows],targets,known_queries=[r['id'] for r in pool],
                         allowed_models=s['models'],max_runs=G.RESEARCH_MAX_RUNS,remaining_calls=180)
    for row in rows:
        row['hash']=digest(row['text'])
    scope='仅原问 · 原生搜索可用'
    if any(model.startswith('ark/') for model in targets):
        scope+=' · '+('豆包助手联网' if ark=='ai_search' else '豆包原搜索')
    qwen=f.qwen_search(b)
    if any(model.startswith('qwen/') for model in targets):
        scope+=' · 千问'+{'auto':'平台默认','medium':'中等思考 medium','low':'低思考 low','light':'关闭思考'}[qwen]
    plan=dict(**extra,id=uid('plan'),at=now(),arkSearch=ark,qwenSearch=qwen,rows=rows,seed=seed,models=targets,batches=[list(v.query_ids) for v in batches],
                calls=sum(v.calls for v in batches),mode='native',scope=scope,
                revision=s['rev']+1,excluded=exclude,criteria=str(b.get('criteria',''))[:400],version=s['version'],poolHash=digest(pool),stage=s['id'])
    plan['hash']=f.plan_hash(plan)
    return plan


def change(c,p,s,b):
    a=b['action']
    if a in ('pause','cancel','resume','resolve'):
        states={'pause':['queued','running'],'resume':['paused'],'cancel':['paused','queued','running'],'resolve':['unknown']}
        checked(s['status'] in states[a],'任务状态已变化')
        if a=='resume':
            checked(not any(j['state']=='running' for j in s['cells']),'等待在途请求结束后继续')
        if a=='cancel' and any(j['state']=='running' for j in s['cells']):
            raise Conflict('请先暂停并等待在途请求返回')
        s['status']=dict(pause='paused',resume='queued',cancel='cancelled',resolve='paused')[a]
        for j in s['cells']:
            if a=='cancel' and j['state']=='queued':
                if s.get('standardFlow'):
                    s['standardFlow']['phase']='stopped'
                j['state']='cancelled'
                methods.failed(s,j,'已取消')
            if a=='resolve' and j['state']=='unknown':
                j.update(state='failed',error='人工确认结果不可用，费用待对账')
                methods.failed(s,j,j['error'])
        return
    if a=='prioritize':
        checked(s['status']=='paused','请先暂停')
        queue=[x for x in s['cells'] if x['state']=='queued' and x.get('qid')==b['qid'] and x['kind']=='collect' and (not b.get('manifest') or x.get('manifest')==b['manifest'])]
        checked(queue,'没有可调整的待采题目')
        s['cells']=queue+[x for x in s['cells'] if x not in queue]
        return
    guard_wave(s)
    if a=='researchTask':
        return research_tasks.run(sys.modules[__name__],c,s,b,b.get('level',1))
    if a in delivery.ACTIONS:
        return delivery.change(sys.modules[__name__],c,s,b)
    if a in press.ACTIONS:
        return press.change(sys.modules[__name__],c,s,b)
    if a in board.ACTIONS:
        return board.change(sys.modules[__name__],c,p,s,b)
    if a in source_study.ACTIONS:
        return source_study.change(sys.modules[__name__],s,b)
    if a in competition.ACTIONS:
        return competition.change(sys.modules[__name__],s,b)
    if a in recall.ACTIONS:
        return recall.change(sys.modules[__name__],s,b)
    if a in demand.ACTIONS:
        return demand.change(sys.modules[__name__],s,b)
    if a=='brandStudy':
        return br.start(sys.modules[__name__],s,b)
    if a=='researchDecision':
        return br.review(sys.modules[__name__],s,b)
    if a=='snapshotCreate':
        return monitor.create(sys.modules[__name__],c,s,b)
    if a in ('geoIndex','geoSearch'):
        return vl.change(sys.modules[__name__],c,s,b,p)
    if a in ('geoRun','geoProbe','geoResume'):
        if a=='geoRun' and b.get('snapshot'):
            return rf.change(sys.modules[__name__],s,b,c,monitor.reference(c,s,b['snapshot']))
        return rf.change(sys.modules[__name__],s,b,c)
    if a in ('standardPlan','standardLaunch','standardQuestions','standardRepeat','standardReports'):
        checked(s['mode']=='live','仅支持在线委托')
        if a=='standardLaunch':
            return director.launch(sys.modules[__name__],c,p,s,b)
        if a=='standardQuestions':
            checked(director.fresh(s),'请在新委托拟题')
            for j in s['cells']:
                if j['kind']=='stdQuestions' and j['state']=='failed':
                    j['replaced']='standardQuestions'
            return authorize(s,b,[make('stdQuestions',model=s['models'][0])])
    if a=='standardPlan':
        return standard.freeze(sys.modules[__name__],s,b)
    if a=='standardReports':
        checked(s['mode']=='live' and os.getenv('GEO_V3_REPORT','on')=='on','未开放标准报告')
        if s.get('standardDraft'):
            return standard.begin(sys.modules[__name__],s,b)
        standard.records(s)
        return rf.schedule(sys.modules[__name__],s,dict(b,action='geoRun',mode='review',
                         keys=list(rf.iq.MODULES)),c,volumes=list(rf.VOLUMES))
    if a=='standardRepeat':
        return authorize(s,b,standard.repeat_jobs(sys.modules[__name__],s))
    if a=='record5':
        return research_notes.record(s,b,G.media_load(p))
    if a.startswith('method'):
        return methods.change(sys.modules[__name__],c,s,b)
    if a=='edReflow':
        checked(s['mode']=='live' and os.getenv('GEO_V3_REPORT','on')=='on','当前未开放报告排版')
        return depth.reflow(sys.modules[__name__],c,s,b)
    if a in (cover.JOB,graphics.JOB):
        checked(s['mode']=='live' and os.getenv('GEO_V3_REPORT','on')=='on','当前委托未开放报告设计')
        cover.source(c,s,b.get('report'),b.get('edition'))
        job=cover.enqueue(sys.modules[__name__],s,b,report=b['report'])
        job['kind']=a
        if a==graphics.JOB and b.get('coverOnly') is True:
            job['coverOnly']=True
        return authorize(s,b,[job])
    if a=='edFeature':
        return feature.start(sys.modules[__name__],p,s,b)
    if a=='edSupplement':
        return ed.supplement(sys.modules[__name__],s,b)
    if a.startswith('ed') and a!='edit':
        return ed.change(sys.modules[__name__],c,s,b)
    if a.startswith('lab') and a!='label':
        return lab.change(sys.modules[__name__],c,s,b)
    if a=='documents':
        checked(not s['raw'] and not s['answers'] and not s['manifests'] and not any(x['kind'] not in br.JOBS+demand.JOBS for x in s['cells']),'委托已开始执行，请保留快照并另建委托')
        s.update(documents(p,b))
        return
    if s.get('questionSkill') and a in ('edit','discover','questions','candidate') and not s['questionSkill'].get('review'):
        raise ValueError('本轮提问研究尚未完成，请在记录中补齐或另建委托')
    if a=='edit':
        checked(str(b.get('brief',s['brief'])).strip(),'简述不能为空')
        checked(not s['raw'] and not s['answers'],'问句已冻结，请另建委托')
        for k in ('brief','goal','exclude'):
            if k in b:
                s[k]=str(b[k])[:800]
        return
    if a=='reindex':
        # Rebuild derived entities from archived judge responses, preserving manual labels.
        for j in s['cells']:
            if j['kind']!='review' or j['state']!='done':
                continue
            raw=json.loads(c.execute('SELECT detail FROM attempts WHERE id=? AND project_id=?',(j['attempt'],s['id'])).fetchone()[0])['raw']
            for row in json.loads(raw[raw.index('{'):raw.rindex('}')+1])['rows']:
                item=s['answers'][j['ids'][int(row[0])]]
                item['other']=f.entities(s['brand'],item['answer'],row[4])
                if item['reason']=='顾问复核':
                    item['reason']='工作台复核'
        return
    if a=='label':
        r=s['answers'][b['id']]
        checked(b['label'] in f.LABELS,'无效评审')
        excerpt=str(b.get('quote','')).strip()
        checked((b['label'] in ('未提及','待复核') and not excerpt) or (excerpt and excerpt in r['answer']),'摘录必须为原答连续原文')
        checked(b['label'] not in ('候选','明确推荐','提及','劝退') or f.named(s,excerpt),'摘录需含目标品牌')
        checked(b['label']!='未提及' or not f.named(s,r['answer']),'出现目标字面，需核定提及或主体待核')
        r.setdefault('previous',[]).append({k:r.get(k) for k in ('label','quote','reason','reviewed','offset','judgedAt')})
        r.update(judgedAt=now(),label=b['label'],quote=excerpt,offset=r['answer'].find(excerpt) if excerpt else -1,
                 reason='工作台复核',reviewed=b['label']!='待复核')
        return
    if a=='report':
        checked(not b.get('externalCheck'),'首期报告不自动外查')
        checked(s['answers'] and os.getenv('GEO_V3_REPORT','on')=='on','还没有研究证据或报告未开放')
        if b.get('reuse'):
            from .reports import publication
            last=next((j for j in reversed(s['cells']) if j['kind']=='report' and j['state']=='done'),None)
            checked(last and last.get('inputHash')==digest(s['answers']),'没有匹配当前证据的研判')
            raw=json.loads(c.execute('SELECT detail FROM attempts WHERE id=? AND project_id=?',(last['attempt'],s['id'])).fetchone()[0])['raw']
            return publish(c,s,publication.compose(s,None,json.loads(raw[raw.index('{'):raw.rindex('}')+1])))
        if b.get('offline'):
            from .reports import publication
            return publish(c,s,publication.compose(s,None))
        checked(s['mode']=='live','历史回放只提供离线报告')
        return authorize(s,b,[make('report',model=s.get('writer'),inputHash=digest(s['answers']))])
    checked(s['mode']=='live','回放模式禁用付费执行')
    jobs=[]
    if a=='discover':
        checked(not s['raw'],'范围已冻结')
        jobs=[make('discover')]
        if b.get('web') is True:
            jobs.extend(make('signal',channel=ch) for ch in ('百度','360','必应'))
    elif a=='questions':
        checked(s['brief'].strip() and not s['raw'],'需先确认业务简述，或已有问句')
        s['count']=int(b['count'])
        checked(5<=s['count']<=40,'每家 5 至 40 条')
        checked(not any(j['kind']=='generate' and j['state']=='failed' for j in s['cells']),'请在失败列表单独重试')
        jobs=[make('generate',model=m) for m in s['models']]+[make('classify')]
        if qs.mode(b)==qs.MODE:
            qs.begin(s)
            jobs=[make('qScope')]+jobs+[make('qAudit',model=s['models'][1]),make('qReview')]
    elif a=='candidate':
        checked(not s.get('simRoot'),'请在问题仿真内补题，以便保留版本')
        checked(s['pool'] and not s['answers'],'需已完成归纳且尚未启动采集')
        text=checked(str(b.get('text','')).strip(),'请填写问题')
        intent=checked(str(b.get('intent','')).strip(),'请选择意图')
        checked(len(text)<=200 and len(intent)<=22 and not any(text==r['text'] for r in s['pool']),'问题重复或过长')
        origin='顾问'
        if b.get('channel'):
            decision=next((x for x in reversed(s.get('ledger',[])) if x['op']=='decision' and x['source']==b['channel'] and x['text']==text),{})
            checked(decision.get('status') not in ('噪声','排除'),'请在联想去噪中先恢复该信号')
            checked(any(text in r['items'] and r['channel']==b['channel'] for r in s['signals']),'公开证据不存在')
            origin='联想'
        k='P'+str(1+len(s['pool']))
        s['pool'].append(dict(id=k,text=text,origin=origin,named=f.named(s,text),channel=b.get('channel'),
                              intent=intent,phase='待核',score=1,why='顾问核定相关',members=[k]))
        return
    elif a=='preview':
        checked(not s.get('simRoot'),'请在问题仿真内调整已保存方案')
        checked(not s['answers'] and not any(m.get('started') for m in s['manifests']),'首答已冻结')
        s['manifests'].append(preview(s,b))
        return
    elif a=='start':
        m=s['manifests'][-1]
        checked(m['poolHash']==digest([q for q in s['pool'] if q['id'] not in m.get('excluded',[])]) and b['manifest']==m['id'] and not m.get('started'),'请选择当前未启动清单')
        byid={r['id']:r for r in m['rows']}
        simulation.check_selection(m,m['rows'])
        checked(f.plan_hash(m)==m['hash'],'清单不一致')
        for n,batch in enumerate(m['batches']):
            for q in batch:
                jobs.extend(make('collect',model=model,qid=q,text=byid[q]['text'],batch=n,manifest=m['id']) for model in m['models'])
        checked(len(jobs)==m['calls'],'清单不完整')
        m['started']=now()
    elif a=='review':
        ids=[k for k,v in s['answers'].items() if 'suggested' not in v and not v['reviewed']]
        for j in s['cells']:
            if j['kind']=='review' and j['state']=='failed' and not j.get('replaced') and (not s.get('v6') or set(j['ids'])<=set(ids)):
                j['replaced']='regroup'
        jobs=[make('review',ids=ids[i:i+3]) for i in range(0,len(ids),3)]
    elif a in ('follow','repeat'):
        checked(a!='repeat' or not (s.get('manifests') or [{}])[-1].get('standard'),'标准研究按清单整组复测')
        r=s['answers'][b['id']]
        checked(r['kind']=='collect' or a=='follow','仅可复测首答')
        text=checked(r.get('next'),'没有可用自然追问') if a=='follow' else r['question']
        previous=[x for x in s['answers'].values() if x.get('parent')==r['id'] and x['kind']==a]
        checked(not previous or a=='repeat' and b.get('previous')==len(previous),'已执行，请刷新后确认新的复测轮次')
        jobs=[make(a,model=r['model'],text=text,qid=r['qid'],parent=r['id'],previous=len(previous))]
    elif a=='retry':
        failed=[j for j in s['cells'] if j['state'] in ('failed','blocked') and not j.get('replaced') and j['id'] in b['ids']]
        for j in failed:
            checked(j['kind'] not in press.JOBS+board.JOBS+br.JOBS+demand.JOBS+recall.JOBS+competition.JOBS+source_study.JOBS,'请从对应研究页新建调查')
            checked(j['kind']!=monitor.JOB,'请新建快照，自动复用成功的判读')
            checked(j['kind'] not in rf.JOBS,'请在报告编制中继续未完成的分册' if j.get('book') else '请在研究组合中按缺项继续')
            checked(j['kind'] not in standard.JOBS,'请用标准研究补齐缺少的主题')
            checked(j['kind'] not in (cover.JOB,graphics.JOB),'原文保留，请从报告编制重新设计')
            checked(j['kind'] not in feature.STEPS,'请从报告编制重新生成自动长文')
            checked(j['kind'] not in methods.JOBS,'请从方法页重新授权对照')
            if j['kind'] in ed.JOBS:
                e=ed.entry(s,j['edition'])
                checked(not e['report'] and not ed.changed(s,e),'报告已冻结或证据过期')
                item=make(j['kind'],edition=e['id'],model=j['model'],**{k:j[k] for k in ('keys','recheck') if k in j})
                j['replaced']=item['id']
                jobs.append(item)
                continue
            if j['kind'] in lab.TYPES:
                lname=j['lab']
                study=lab.locate(s,lname)
                checked(j['kind']!='labAsk' or j['unit'] not in study['obs'],'观测已完成')
                if j['kind']=='labVote':
                    missing=[k for k in j['units'] if k in lab.indexed(s,study) and j['model'] not in study['votes'].get(k,{})]
                    if not missing:
                        continue
                item=make(j['kind'],**{k:j[k] for k in ('lab','phase','block','model','unit','qid','units','text','path','turn') if k in j})
                if j['kind']=='labVote':
                    item['units']=missing
                j['replaced']=item['id']
                jobs.append(item)
                continue
            checked(j['kind']!='review' or all(not s['answers'][k]['reviewed'] for k in j['ids']),'相关原答已复核')
            checked(j['kind']!='discover' or not s['raw'],'已冻结简述')
            checked(j['kind']!='generate' or not any(r['model']==j['model'] for r in s['raw']),'该模型已经收齐')
            checked(j['kind']!='collect' or ((s.get('v6') or j.get('manifest')==s['manifests'][-1]['id']) and not any(
                r['kind']=='collect' and r['qid']==j['qid'] and r['model']==j['model'] and (not s.get('v6') or r.get('batchId')==j.get('manifest')) for r in s['answers'].values()
            )),'题单过期或已采集')
            checked(j['kind'] not in ('follow','repeat') or sum(r['kind']==j['kind'] and r.get('parent')==j.get('parent') for r in s['answers'].values())==j.get('previous',0),'已执行该补充观察')
            item=make(j['kind'],**{k:j[k] for k in ('qid','ids','model','channel','text','parent','batch','manifest','previous','target','url','needle') if k in j})
            item['retryOf']=j['id']
            if j.get('alternate') or b.get('arkFallback') is True:
                checked((j['kind']=='collect' or (j['kind']=='repeat' and j.get('alternate'))) and j['model'].startswith('ark/') and
                        (s.get('v6') or s['manifests'][-1].get('standard')) and (ps.collection.plan(s,j.get('manifest')) if s.get('v6') else s['manifests'][-1]).get('arkSearch')=='ai_search'
                        and (j.get('alternate') or 'HTTP 5' in j.get('error','')),'仅可切换豆包助手服务端失败项')
                item['alternate']='web_search'
            j['replaced']=item['id']
            jobs.append(item)
    else:
        raise ValueError('未知操作')
    authorize(s,b,jobs)


def command(p,b,actor='operator'):
    if six():
        return ps.execute(sys.modules[__name__],p,b,actor)
    with lock:
        project=marker(p)
        key=checked(b.get('key'),'缺少请求键')
        if not project:
            checked(b['action']=='create','请先建立委托')
            checked(str(b.get('brand') or '').strip() and len(str(b['brand']))<=50,'请填写有效研究对象')
            documents(p,b)
            checked(b['action']=='create','需新建研究')
            project=uid('project')
            with (p/'.research-v3').open('x',encoding='ascii') as fp:
                fp.write(project)
        with db(True) as c:
            old=c.execute('SELECT hash,response FROM commands WHERE project=? AND key=?',(project,key)).fetchone()
            if old:
                if old[0]!=digest(b):
                    raise Conflict('请求键重复但内容不一致')
                return json.loads(old[1])
            if b['action']=='create':
                s=new(p,project,b)
            else:
                s=get(c,b['stage'],project)
                if b.get('rev')!=s['rev']:
                    raise Conflict('计划已变更，请刷新后操作')
                checked(b['action'] not in ('geoReport','labPublish','strategyBook','edNew')
                        and not (b['action']=='geoRun' and b.get('books')),
                        '请刷新页面，到交付中心的报告编制生成报告')
                track=b['action'] in ('deliveryResearch','researchTask') or b['action'] in board.ACTIONS+board.NATIVE+('geoRun','geoResume') or (b['action'].startswith('lab') and b['action']!='label')
                if track:
                    board.setup(s)
                    start=len(s['cells'])
                if b['action'] in simulation.ACTIONS:
                    s=simulation.change(sys.modules[__name__],p,s,b)
                    if b['action']=='simPreview':
                        return s
                elif b['action'] in ('snapshotCreate','researchDecision','demandHandoff')+board.NATIVE+board.ACTIONS+press.ACTIONS:
                    checked(s.get('mission',{}).get('state') not in mission.LIVE,'工作台正在运行')
                    if b['action']=='demandHandoff':
                        s=demand.handoff(sys.modules[__name__],c,p,s,b)
                    else:
                        change(c,p,s,b)
                elif b['action']=='suite':
                    s=suite.change(sys.modules[__name__],c,p,s,b)
                elif b['action'].startswith('mission'):
                    s=mission.control(sys.modules[__name__],c,p,s,b)
                else:
                    mission.manual(sys.modules[__name__],c,p,s,b)
                if track:
                    board.capture(s,b,start)
            s['rev']+=1
            if b['action'] in ('edit','documents','discover','preview','candidate','prioritize','create'):
                s['history'].append({k:s.get(k) for k in ('rev','brief','goal','exclude','version','sourceHash')})
            save(c,s,'操作 · '+b['action'])
            result=dict(ok=True,stage=s['id'],rev=s['rev'],taskId=s.get('taskId'))
            c.execute('INSERT INTO commands VALUES(?,?,?,?)',(project,key,digest(b),dump(result)))
    if s['status']=='queued':
        kick(s['id'])
    return result


def kick(sid):
    with lock:
        if sid not in running:
            running.add(sid)
            workers.submit(drain,sid)


def can_roll(j):
    return j['kind']=='collect' or (j['kind']=='repeat' and j.get('manifest') and 'batch' in j)


def boundary(j):
    return tuple(j.get(k) for k in ('kind','manifest','batch','grant','mission'))


def next_queue(s):
    # Postpone transient retries within the same grid. Never reorder the ledger or cross a grant.
    q=[x for x in s['cells'] if x['state']=='queued']
    if not q or not q[0].get('planId') or not can_roll(q[0]) or not q[0].get('failures'):return q
    key=boundary(q[0])
    end=next((i for i,x in enumerate(q) if boundary(x)!=key or x.get('checkpoint')),len(q))
    return sorted(q[:end],key=lambda x:len(x.get('failures',[])))+q[end:]

def dispatch(c,s,batch):
    for cell in batch:
        # An attempt has its own definition snapshot. A retry may run a newer revision.
        cell.pop('agent', None)
        cell.update(state='running',at=now(),attempt=uid('try'))
    s['status']='running'
    save(c,s,'派发 · '+'、'.join(dict.fromkeys(x['kind'] for x in batch))+' · '+str(len(batch))+' 个请求')


def refill(sid,key):
    # Re-read under the write lock. A paused, cancelled or expired run cannot refill.
    with db(True) as c:
        s=get(c,sid)
        if s['status'] not in ('running','queued'):
            return
        queue=next_queue(s)
        if not queue or boundary(queue[0])!=key:
            return
        j=queue[0]
        if os.getenv('GEO_V3_EXEC','on')!='on' or (j.get('mission') and
                (s['mission']['state']!='running' or not mission.valid(s))):
            # The main loop handles the pause once all in-flight work finishes.
            return
        batch=[x for x in queue if boundary(x)==key and x['qid']==j['qid']]
        dispatch(c,s,batch)
        return [(s,x) for x in batch]


def volume_batch(s,queue,anchor):
    """Only ready paid steps in this authorised run. Printing stays single-threaded."""
    if not s.get('v6') or not anchor.get('grant') or anchor.get('coverDraft'):return []
    def same(x):
        return (x['kind'] in rf.pipe.JOBS and x['kind']!='geoPrint' and not x.get('coverDraft')
                and not x.get('mission') and all(x.get(k)==anchor.get(k) for k in ('grant','run','planId')))
    active=[x for x in s['cells'] if x['state']=='running']
    if any(not same(x) for x in active):return []
    ready=[]
    covers=any(x['kind']=='geoArt' for x in active)
    for x in queue:
        if not same(x) or x.get('checkpoint'):break
        if x['kind']=='geoArt':
            if covers:continue
            # Keep the two commissions ordered, even if editor two finishes first.
            covers=True
        if not rf.blocked(s,x):ready.append(x)
        if len(ready)+len(active)>=3:break
    return ready[:max(0,3-len(active))]


DIRECTION_STEPS=('geoPlan','geoVector','geoRerank','geoAnalyse')


def direction_batch(s,queue,anchor):
    if not s.get('v6') or not anchor.get('grant') or anchor.get('book'):return []
    p=s.get('geoPending',{}).get(anchor.get('run'),{})
    if p.get('depth')!='deep':return []
    def same(x):
        return (x['kind'] in DIRECTION_STEPS and x.get('slot') in p['keys']
                and not x.get('book') and not x.get('mission')
                and all(x.get(k)==anchor.get(k) for k in ('grant','run','planId')))
    active=[x for x in s['cells'] if x['state']=='running']
    if any(not same(x) for x in active):return []
    busy={x['slot'] for x in active}
    ready=[]
    for x in queue:
        if not same(x) or x.get('checkpoint') or len(busy)>=6:break
        if x['slot'] in busy:continue
        busy.add(x['slot'])
        if not rf.blocked(s,x):ready.append(x)
    return ready


def run_parallel(sid,s,batch,select):
    anchor=batch[0]
    with ThreadPoolExecutor(max_workers=6 if select is direction_batch else 3) as pool:
        pending=set()
        while True:
            for job in batch:
                # Rendering and evidence projection may mutate a snapshot.
                pending.add(pool.submit(settle,sid,deepcopy(s),job))
            if not pending:return
            done,pending=wait(pending,return_when=FIRST_COMPLETED)
            for future in done:future.result()
            batch=[]
            with db(True) as c:
                s=get(c,sid)
                if s['status'] in ('running','queued') and os.getenv('GEO_V3_EXEC','on')=='on':
                    batch=select(s,next_queue(s),anchor)
                    if batch:dispatch(c,s,batch)


def drain(sid):
    try:
        while True:
            with db(True) as c:
                s=get(c,sid)
                if s['status']!='queued':
                    return
                queue=next_queue(s)
                if not queue:
                    s.update(status='done',rev=s['rev']+1)
                    flow=s.get('standardFlow',{})
                    if flow.get('phase') in ('collect','repeat','reports') and flow['grant']==s.get('taskId'):
                        director.advance(sys.modules[__name__],s,c)
                        save(c,s,'标准研究 · '+flow['phase'])
                        if s['status']=='queued':
                            continue
                        return
                    if s.get('mission',{}).get('state')=='running':
                        mission.finish_wave(sys.modules[__name__],c,s)
                        m=s['mission']
                        save(c,s,'工作台 · '+m['step']+' · '+m['state'])
                        if s['status']=='queued':
                            continue
                    else:
                        save(c,s,'本轮完成')
                    return
                if os.getenv('GEO_V3_EXEC','on')!='on':
                    s['status']='paused'
                    save(c,s,'全局暂停')
                    return
                j=queue[0]
                if j.pop('checkpoint',False):
                    s.update(status='paused',rev=s['rev']+1)
                    save(c,s,'研究检查点 · '+j['kind'])
                    return
                if j.get('mission') and (s['mission']['state']!='running' or not mission.valid(s)):
                    s.update(status='paused',rev=s['rev']+1)
                    s['mission'].update(state='paused',reason='授权已到期或范围有变，请转人工核对。')
                    save(c,s,'自动派发暂停')
                    return
                if s.get('questionSkill'):
                    required=dict(generate='scope',qReview='audit').get(j['kind'])
                    if (required and required not in s['questionSkill']) or (j['kind']=='qAudit' and (not s['pool'] or not s['questionSkill'].get('scope'))):
                        j.update(state='blocked',error='待上一步完成后补齐提问研究')
                        save(c,s,j['error'])
                        continue
                if j['kind'] in ('pressEdit','pressPolish') and not press.route(s,j):
                    save(c,s,j.get('skip') or j.get('error'))
                    continue
                if (j['kind']=='classify' and len(s['raw'])!=s['count']*len(s['models']) and
                        not (s.get('v6') and ps.planner.commission.allow_partial_questions(s,j))):
                    j.update(state='blocked',error='三家未收齐，补齐后重新归纳')
                    save(c,s,j['error'])
                    continue
                if j['kind']=='edRevise' and any(x['id']==j.get('afterWrite') and x['state']=='done' for x in s['cells']):
                    if not ed.revision_keys(ed.entry(s,j['edition'])):
                        j.update(state='skipped',skip='没有需要自动修订的未锁定章节')
                        for child in queue:
                            if child.get('grant')==j['grant'] and child.get('recheck'):
                                child.update(state='skipped',skip='原稿未改动，沿用审读')
                        save(c,s,'审读完成，无需自动修订')
                        continue
                if j.get('afterWrite') and not any(v['id']==j['afterWrite'] and v['state']=='done' for v in s['cells']):
                    j.update(state='skipped',skip='等待主笔完成后重新审读')
                    save(c,s,'研判未完成，未发起审读')
                    continue
                batch=[j]
                if j['kind'] in lab.TYPES:
                    batch=lab.batch(s,j,queue)
                    if not batch:
                        save(c,s,'条件未触发或缺少输入 · '+j['phase'])
                        continue
                if j['kind'] in rf.JOBS and rf.blocked(s,j):
                    j.update(state='blocked',error='前序任务未完成，请在报告编制中恢复底稿' if j['kind'] in rf.pipe.JOBS else '上游未完成，请回到研究组合继续')
                    save(c,s,j['error'])
                    continue
                if j['kind'] in ('brandSearch','brandPage'):
                    batch=[x for x in queue if x['kind']==j['kind'] and x.get('study')==j['study']][:3]
                if j['kind'] in competition.JOBS+source_study.JOBS:
                    batch=[x for x in queue if x['kind']==j['kind'] and x['grant']==j['grant']][:3]
                if j['kind']=='recallRead':
                    batch=[x for x in queue if x['kind']=='recallRead' and x['grant']==j['grant']][:3]
                if j['kind']=='fieldPage':
                    batch=[x for x in queue if x['kind']=='fieldPage' and x['grant']==j['grant']][:5]
                if j['kind']=='geoJudge':
                    batch=[x for x in queue if x['kind']=='geoJudge' and x['grant']==j['grant']][:3]
                if j['kind'] in standard.JOBS and director.blocked(s,j):
                    j.update(state='blocked',error='保留已完成部分，请补齐标准研究')
                    save(c,s,j['error'])
                    continue
                if j['kind'] in ('stdChapter','stdAudit','stdDesign'):
                    batch=[x for x in queue if x['kind']==j['kind'] and x['grant']==j['grant']
                           and not director.blocked(s,x)][:3]
                if j['kind']=='review':
                    batch=[x for x in queue if x['kind']=='review'][:3]
                rolling_batch=can_roll(j)
                if rolling_batch:
                    candidates=[x for x in queue if boundary(x)==boundary(j)]
                    window=max(1,min(3,int(os.getenv('GEO_V3_GROUPS','3'))))
                    ids=list(dict.fromkeys(x['qid'] for x in candidates))[:window]
                    batch=[x for x in candidates if x['qid'] in ids]
                if j['kind'] in ('pressRead','pressProof'):
                    batch=[x for x in queue if x['kind']==j['kind'] and x.get('press')==j['press']][:3]
                select=direction_batch if j['kind'] in DIRECTION_STEPS and not j.get('book') else volume_batch
                parallel=select(s,queue,j) if j['kind'] in rf.pipe.JOBS+DIRECTION_STEPS else []
                if parallel:
                    batch=parallel
                elif not s.get('v6') and j['kind'] in ('geoEditor','geoWrite','geoProof','geoTaste') and not j.get('planId'):
                    batch=[x for x in queue if x['kind']==j['kind'] and x['grant']==j['grant']
                           and not rf.blocked(s,x)][:2]
                if any(x.get('checkpoint') for x in batch):
                    batch=[j]
                dispatch(c,s,batch)
            if parallel:
                run_parallel(sid,s,batch,select)
            elif rolling_batch:
                groups=[[(s,x) for x in batch if x['qid']==qid] for qid in ids]
                rolling.run(groups,lambda:refill(sid,boundary(j)),lambda item:settle(sid,*item))
            else:
                with ThreadPoolExecutor(max_workers=min(9,len(batch))) as group:
                    list(group.map(lambda cell:settle(sid,s,cell),batch))
    except Exception:
        G.log.exception('study worker failed %s',sid)
        with db(True) as c:
            live=get(c,sid)
            for j in live['cells']:
                if j['state']=='running':
                    j['state']='unknown'
            live['status']='unknown'
            save(c,live,'保存异常，已挂起，请对账')
    finally:
        with lock:
            running.discard(sid)
            with db() as c:
                if get(c,sid)['status']=='queued':
                    kick(sid)
        if six():
            ps.planner.follow(sys.modules[__name__],G.PROJECTS/sid)


def settle(sid,s,j):
    log={}
    if j.get('failures'):log['previousError']=j['failures'][-1].get('error') or ''
    error=''
    result=None
    try:
        if s.get('v6') and any(x['id']==j.get('grant') and x.get('selection') for x in s['grants']):
            s=dict(s)
            ps.scope.focus(s)
        if j['kind']=='geoProof' and j.get('failures'):
            prior=j['failures'][-1]['attempt']
            with db() as c:
                row=c.execute('SELECT detail FROM attempts WHERE project_id=? AND id=?',(sid,prior)).fetchone()
            old=json.loads(row[0]) if row else {}
            if old.get('shortSections') and old.get('raw'):
                j=dict(j,repairReview=old)
        result=execute(s,j,log)
    except Exception as exc:
        error=type(exc).__name__
        if type(exc) is ValueError and 'substring' not in str(exc):
            error+=' '+str(exc)[:90]
        if str(exc).startswith('HTTP '):
            error+=' '+str(exc)[:8]
        G.log.warning('research %s %s %s',j['kind'],j['attempt'],error)
    with db(True) as c:
        live=get(c,sid)
        if live.get('v6') and any(x['id']==j.get('grant') and x.get('selection') for x in live['grants']):
            ps.scope.focus(live)
        job=next(x for x in live['cells'] if x['id']==j['id'])
        if job['state']!='running' or job['attempt']!=j['attempt']:
            return
        job.update(ended=now(),usage=log.get('usage'),received=log.get('received'))
        if j['kind']==monitor.JOB:
            job['ms']=log.get('ms',0)
        if j['kind'] in vl.JOBS:
            job.update(ms=log.get('ms'),yuan=log.get('yuan'))
        if 'agent' in log:
            job['agent'] = log['agent']
        c.execute('INSERT INTO attempts VALUES(?,?,?)',(j['attempt'],sid,dump(log)))
        if error:
            job.update(state='failed',error=error)
            methods.failed(live,job,error)
            if live.get('v6'):ps.planner.commission.retry(live,job)
        else:
            if job['kind']=='geoTaste' and result.get('state')=='unavailable' and not job.get('failures'):
                job.update(error='视觉评审格式或服务不可用',state='failed')
                ps.planner.commission.retry(live,job)
                if job['state']!='queued':job.pop('error',None)
            if job['state']!='queued':
                merge(c,live,job,result)
                job['state']='done'
        live['rev']+=1
        if live['status']=='running' and not any(x['state']=='running' for x in live['cells']):
            live['status']='queued'
        save(c,live,('失败 · '+error if error else '完成')+' · '+job['kind']+' '+f.short(job['model']))


# Adapters keep the existing provider and workspace signatures. Attribute lookup
# stays late so that tests, retries and optional dependencies use the live module.
_MODEL_HANDLERS = {
    'commission': ps.planner.commission, 'board': board, 'source': source_study,
    'competition': competition, 'recall': recall, 'demand': demand, 'brand': br,
    'methods': methods, 'flow': rf, 'standard': standard, 'feature': feature,
    'edition': ed, 'lab': lab,
}
_WORKSPACE_HANDLERS = {
    'press': press, 'monitor': monitor, 'retrieval': vl, 'graphics': graphics, 'cover': cover,
}


def execute(s,j,log):
    k = j['kind']
    if s.get('v6') and routes.research_max(k):
        j=dict(j,model=rf.pipe.FLASH,reportMax=True)
        log.update(reportMax=True,researchMax=True)
    handler = routes.begin(j, log)
    if handler in _MODEL_HANDLERS:
        return _MODEL_HANDLERS[handler].execute(G,s,j,log)
    if handler in _WORKSPACE_HANDLERS:
        return _WORKSPACE_HANDLERS[handler].execute(sys.modules[__name__],s,j,log)
    if handler == 'check':
        page=lab.read_page(G,j)
        body=page.pop('text','')
        i=body.find(j['needle'])
        return dict(op='page',id=j['id'],target=j['target'],needle=j['needle'],match=i>=0 if body else None,
                    excerpt=body[max(0,i-80):i+160] if i>=0 else '',**page)
    if handler == 'colors':
        from .design import report_colors
        return report_colors.recommend(G,s,j,log)
    if handler == 'discover':
        return f.discover(G,s,log)
    if handler == 'signal':
        return f.signal(j['channel'],s['brand'])
    if handler == 'questions' and s.get('questionSkill'):
        return qs.run(G,s,j,log)
    if k=='generate':
        return f.generate(G,s,j['model'],log)
    if k=='classify':
        return f.classify(G,s,log)
    if handler == 'answer':
        if s.get('v6'):
            mid=j.get('manifest') or s['answers'][j['parent']]['batchId']
            s=dict(s,manifests=[next(m for m in s['manifests'] if m['id']==mid)])
        if j.get('alternate'):
            route=dict(s['manifests'][-1],arkSearch=j['alternate'])
            r=f.answer(G,dict(s,manifests=[route]),j,log)
            r['alternate']=j['alternate']
            return r
        return f.answer(G,s,j,log)
    if handler == 'review':
        return f.review(G,s,j['ids'],log)
    if handler == 'summary':
        from .reports import publication
        return publication.compose(s,(G,log))
    raise ValueError('未知任务')


def merge(c,s,j,r):
    kind=j['kind']
    if kind in ps.planner.commission.JOBS:return ps.planner.commission.merge(s,j,r)
    if kind in press.JOBS:
        return press.merge(sys.modules[__name__],c,s,j,r)
    if kind in board.JOBS:
        return board.merge(s,j,r)
    if kind in source_study.JOBS:
        return source_study.merge(s,j,r)
    if kind in competition.JOBS:
        return competition.merge(s,j,r)
    if kind in recall.JOBS:
        return recall.merge(s,j,r)
    if kind in demand.JOBS:
        return demand.merge(s,j,r)
    if kind in br.JOBS:
        return br.merge(s,j,r)
    if kind==monitor.JOB:
        return monitor.merge(c,s,j,r)
    if kind=='pageCheck':
        s.setdefault('ledger',[]).append(r)
        return
    if kind in methods.JOBS:
        return methods.merge(s,j,r)
    if kind in rf.JOBS:
        if kind in vl.JOBS:
            return vl.merge(c,s,j,r)
        return rf.merge(sys.modules[__name__],c,s,j,r)
    if kind in standard.JOBS:
        return standard.merge(sys.modules[__name__],c,s,j,r)
    if kind in (cover.JOB,graphics.JOB):
        feature.publish(sys.modules[__name__],c,s,r)
        if j.get('afterWrite'):
            for reading in s['readings']:
                if reading['id']==j['sourceReport']:
                    reading['baseFor']=s['readings'][0]['id']
        return
    if kind in feature.STEPS:
        return feature.merge(sys.modules[__name__],c,s,j,r)
    if kind in ed.JOBS:
        return ed.merge(s,j,r)
    if kind in lab.TYPES:
        return lab.merge(s,j,r)
    if kind in ('qScope','qAudit','qReview'):
        qs.merge(s,kind,r)
        if kind=='qReview':
            simulation.reconcile(s)
    elif kind=='recommendColors':
        from .design import report_colors
        report_colors.install(s,r,j['model'],True)
    elif kind=='discover':
        from .design import report_colors
        options=r.pop('colorOptions',[])
        report_colors.install(s,options,G.DEFAULT_PLATFORMS[0])
        s.update(r)
    elif kind=='signal':
        s['signals'].append(r)
    elif kind=='generate':
        m=j['model']
        idx=s['models'].index(m)
        s['raw'].extend(dict(id='DQB'[idx]+str(i+1).zfill(2),model=m,text=t,origin='assumed') for i,t in enumerate(r))
        s['raw'].sort(key=lambda q:s['models'].index(q['model']))
    elif kind=='classify':
        s['pool']=r
    elif kind in OBS:
        if s.get('v6'):
            r['batchId']=j.get('manifest') or s['answers'].get(j.get('parent'),{}).get('batchId')
            r['protocol']=ps.positions.protocol(next(m for m in s['manifests'] if m['id']==r['batchId']),r['model'],r.get('alternate'))
        s['answers'][r['id']]=r
    elif kind=='review':
        for k,v in r.items():
            s['answers'][k].update(v)
    elif kind=='report':
        publish(c,s,r)


def publish(c,s,r):
    snap,html,pdf=r
    rid=uid('report')
    c.execute('INSERT INTO reports VALUES(?,?,?,?,?)',(rid,s['id'],dump(snap),html,pdf))
    s['reports'].append(dict(id=rid,at=now(),version=len(s['reports'])+1,pdf=bool(pdf),hash=digest(s['answers'])))


def present_editions(s):
    # A draft made by another writer version must not block collection and evidence.
    # Do not relax audit, mutate persisted reports or expose their unvalidated content.
    try:
        ed.view(s)
    except ValueError:
        good,bad=[],[]
        for item in s.get('editions',[]):
            try:
                ed.audit(item)
                good.append(item)
            except ValueError:
                bad.append(item['id'])
        if not bad:
            raise
        s.update(editions=good,unavailableEditions=bad)
        ed.view(s)


def view(p,sid,after=0,selection=None):
    project=marker(p)
    response=dict(ok=True,project=project,stages=[],models=G.DEFAULT_PLATFORMS,
        files=[x['name'] for x in G.list_sources(p)],canRun=os.getenv('GEO_V3_EXEC','on')=='on')
    if not project:
        return response
    with db() as c:
        if six():
            sid=project
            s=get(c,project)
            ps.scope.request(s,selection)
            ps.present(s)
            s["coverModel"]=ps.cover_model(G,s)
            s['frameSources']=ps.collection.sources(c,s)
            s['outputCatalog']=ps.outputs.list_for(sys.modules[__name__],c,p,s)
            ps.planner.show(sys.modules[__name__],s)
            s['affected']=ps.outputs.affected(s)
            ps.scope.focus(s)
        else:
            for i,brand,at,goal,name in c.execute("SELECT id,json_extract(body,'$.brand'),json_extract(body,'$.at'),json_extract(body,'$.goal'),json_extract(body,'$.taskName') FROM stages WHERE project=? ORDER BY rowid DESC",(project,)):
                response['stages'].append(dict(id=i,brand=brand,at=at,goal=goal,name=name))
            if not response['stages']:
                return response
            s=get(c,sid or response['stages'][0]['id'],project)
            if not sid and s.get('fromDemand'):
                s=get(c,s['fromDemand']['stage'],project)
        for m in s.get('_original',s)['manifests']:
            m.pop('sourcePool',None)
        s.pop('featureDraft',None)
        index=vl.status(c,G,s)
        references=source_study.menu(s)+competition.menu(s)+recall.menu(s)+demand.menu(s)+br.menu(s)
        references=board.menu(s,references)
        s['boardHeads']=s.get('blackboard',{}).get('heads',{})
        s['researchTasks']=research_tasks.plans(s)
        press.present(s)
        s.pop('blackboard',None)
        for field in ('sourceStudies','sourceFrames','competitions','recallStudies','demandRuns','demandLog','demandBindings'):
            s.pop(field,None)
        s.pop('brandStudies',None)
        s.pop('researchDecisions',None)
        s['publicationFlow']=rf.pipe.options(G,s)
        rf.present(s,index['batches'],s['publicationFlow']['vision'])
        s['inquiry']['references']=references
        s['inquiry']['index']=index
        s['frames']=monitor.history(c,s)
        s['inquiry']['images']=[name for name in response['files'] if name.lower().endswith(('.jpg','.jpeg','.png','.webp'))]
        if s.get('geoSearch'):
            s['geoSearch'].pop('projectName',None)
        s['canStandard']=director.fresh(s) and s.get('mode')=='live'
        if s.get('version')=='standard-40-v1':
            for q in s['raw']:
                q.setdefault('model','模拟题导入')
        if s.get('standardDraft'):
            d=s.pop('standardDraft')
            s['pendingStandard']=standard.pending(d) if d.get('version')==3 else 19
        for reading in s.get('readings',[]):
            if reading.get('edition'):
                row=c.execute("SELECT json_extract(snapshot,'$.layout') FROM reports WHERE id=? AND project_id=?",(reading['id'],sid)).fetchone()
                reading['coverEligible']=bool(row and row[0]=='feature-v3')
        s['attachments']=[dict(name=x['name'],chars=len(x['text']),hash=x['sha'],fields=x.get('fields',[]),truncated=x.get('truncated',False)) for x in s.pop('sourceCopies',[])]
        if not s['attachments'] and s.get('source'):
            s['attachments']=[dict(name=s['source'],chars=len(s['material']),hash=s['sourceHash'])]
        s.pop('material')
        for k in ('fieldSources','fieldChecks','fieldPairs'):s.pop(k,None)
        ps.scope.restore(s)
        if s['pool'] and not s.get('fromDemand') and not any(m.get('standard') for m in s['manifests']):
            s['simDefaults']=simulation.initial(s)
            s['simPrefix']=simulation.prefix(s)
        s.pop('simRoot',None)
        if s.get('questionSkill'):
            s['questionSkill'].pop('prompts',None)
            s['questionSkill']['excluded']=sorted(qs.excluded(s))
        s['canReuse']=any(j['kind']=='report' and j.get('inputHash')==digest(s['answers']) and j['state']=='done' for j in s['cells'])
        s['events']=event_list(c,s['id'],after)
        if not after and len(s['events'])==200:
            s['events']=[dict(n=i,at=t,text=x) for i,t,x in reversed(c.execute(
                'SELECT n,at,data FROM events WHERE project_id=? ORDER BY n DESC LIMIT 200',(s['id'],)).fetchall())]
        mission.present(s)
        methods.view(c,s)
        sizes={item['id']:depth.coverage(item['pack']) for item in s.get('editions',[]) if item.get('pack')}
        present_editions(s)
        for item in s.get('editions',[]):
            item['sampleSize']=sizes.get(item['id'])
        ed.extras(s)
        lab.view(s)
        fingerprint=digest(s['answers'])
        from .reports.publication import codes
        for k,code in codes(s).items():
            s['answers'][k]['code']=code
        s['callLimit']=int(os.getenv('GEO_V3_STAGE_CALLS','240'))
        for report in s['reports']:
            report['stale']=any(x['id']==report['id'] for x in s['affected']) if six() else report['hash']!=fingerprint
        for r in s['signals']:
            r.pop('raw',None)
        research_notes.present(s)
        suite.present(s)
        for r in s['answers'].values():
            r['refN']=len(r.pop('refs'))
            r.pop('answer')
            r.pop('trace')
        if six():
            response.pop('stages')
            s.pop('sourceCopies',None)
            s.pop('material',None)
            s.pop('engagement',None)
            for field in list(s):
                if field.startswith('_'):
                    del s[field]
            response['workspace']=s
        else:
            response['stage']=s
    return response


def chat(p,stage_id='',question='',selection=''):
    if not managed(p):
        return ''
    with db() as c:
        if six():
            s=get(c,marker(p))
            ps.scope.request(s,selection)
            ps.scope.focus(s)
        else:
            row=c.execute('SELECT body FROM stages WHERE project=? ORDER BY rowid DESC LIMIT 1',(marker(p),)).fetchone()
            if not row:
                return ''
            s=get(c,stage_id,marker(p)) if stage_id else json.loads(row[0])
            if not stage_id and s.get('fromDemand'):
                s=get(c,s['fromDemand']['stage'],marker(p))
        from .reports.publication import facts
        stats,ev=facts(s)
        special=None
        if s.get('labs'):
            latest=s['labs'][-1]
            summary=lab.summary(s,latest)
            special=dict(protocol=latest['plan']['protocol'],hypothesis=latest['plan']['hypothesis'],status=s['status'],
                        pairs=summary['pairs'],gates=latest['gates'],verdict=summary['verdict'],checks=latest['checks'],
                        matches=summary['matches'],reports=len(latest['reports']))
        reports=[dict(type=ed.MODES[e['spec']['mode']],focus=e['spec']['focus'],version=e['number'],frozen=bool(e['report']),
                      chapters=[r['title'] for r in e['chapters']],changed=ed.changed(s,e)) for e in s.get('editions',[])[-3:]]
        return dump(dict(scope={k:s.get(k) for k in ('region','store','counter','aliases','matter','taskName')},workspaceNotes=research_notes.context(s),research=rf.iq.current(s),background=methods.record_read(c,s,question),deliveries=reports,groups=stats,evidence=ev,special=special,project=s['id'],counts=s.get('counts',[])[-3:],taskId=s.get('taskId'),status=s['status'],brand=s['brand'],goal=s['goal'],
            mission=mission.states(s) if s.get('mission') else None,brief=s['brief'],questions=len(s['raw']),pool=len(s['pool']),answers=len(s['answers']),
            gaps=s['gaps'],reports=len(s['reports'])))


def http(h,parts,qs,body=None):
    try:
        checked(len(parts)>=4 and parts[1]=='projects','路径无效')
        p=G.project_dir(parts[2])
        if not p.is_dir():
            raise FileNotFoundError
        op=parts[3]
        origin=h.headers.get('Origin')
        if origin and origin not in G.WORKSPACE_ORIGINS:
            return h._json(403,dict(ok=False,error='仅限内部工作区'))
        if six():
            qs=dict(qs,stage=[marker(p)])
        if op=='content':
            return content.http(sys.modules[__name__],h,p,parts,qs,body)
        if body is not None:
            checked(h.headers.get_content_type()=='application/json','必须使用 JSON')
            if op=='preview' and six() and isinstance(body,dict):
                with db() as c:
                    return h._json(200,ps.preview(sys.modules[__name__],get(c,marker(p)),body))
            checked(isinstance(body,dict) and op=='commands','无效命令')
            if str(body.get('action','')).startswith('mission') and h.headers.get('X-Geo-Action')!='consultant':
                return h._json(403,dict(ok=False,error='请从顾问工作台确认'))
            return h._json(200,command(p,body,h.user['name']))
        sid=qs.get('stage',[''])[0]
        after=int(qs.get('after',['0'])[0])
        if op=='workspace':
            return h._json(200,view(p,sid,after,qs.get('selection',[''])[0]))
        with db() as c:
            s=get(c,sid,marker(p) or 'missing')
            if six():
                ps.scope.request(s,qs.get('selection',[''])[0])
            if op in ('blackboard','source-study','competition','competition-plan','recall','demand','research-desk','snapshots','special','editions','evidence-query'):
                if not (op=='research-desk' and 'answer' in qs):
                    ps.scope.focus(s)
            if six() and op=='project-find':
                from .reports.outputs import project_find
                return h._json(200,dict(ok=True,items=project_find(sys.modules[__name__],c,p,s,qs.get('q',[''])[0])))
            if op=='blackboard':
                return h._json(200,dict(ok=True,board=board.view(s,qs.get('module',['blackboard'])[0],
                    qs.get('version',[''])[0],qs.get('compare',[''])[0])))
            if op=='source-study':
                return h._json(200,dict(ok=True,desk=source_study.view(s,qs.get('version',[''])[0])))
            if op=='competition':
                return h._json(200,dict(ok=True,desk=competition.view(s,qs.get('version',[''])[0])))
            if op=='competition-plan':
                return h._json(200,dict(ok=True,plan=competition.plan(s,qs.get('recall',[''])[0],qs.get('demand',[''])[0],qs.get('web',[''])[0])))
            if op=='recall':
                return h._json(200,dict(ok=True,desk=recall.view(s,qs.get('version',[''])[0])))
            if op=='demand':
                return h._json(200,dict(ok=True,desk=demand.view(sys.modules[__name__],c,s,qs.get('version',[''])[0])))
            if op=='research-desk':
                if 'answer' in qs:
                    from .reports.publication import codes
                    aid=next((k for k,v in codes(s).items() if v==qs['answer'][0]),None)
                    if not aid:
                        raise FileNotFoundError
                    return h._json(200,dict(ok=True,text=s['answers'][aid]['answer']))
                return h._json(200,dict(ok=True,desk=br.view(s,qs.get('version',[''])[0])))
            if op=='snapshots' and len(parts)==5:
                fid=parts[4]
                if fid=='estimate':
                    raw=qs.get('modes',['{}'])[0]
                    checked(len(raw)<=300,'判读参数超限')
                    cost=monitor.plan(c,s,monitor.frame(s),G.DEFAULT_PLATFORMS[0],json.loads(raw))[0]
                    return h._json(200,dict(ok=True,cost=cost))
                return h._json(200,dict(ok=True,frame=monitor.read(c,s,fid)))
            if op=='collections':
                return h._json(200,sampling.index(sys.modules[__name__],c,s))
            if op=='suite':
                if len(parts)==5:
                    return suite.download(sys.modules[__name__],h,c,s,parts[4],qs)
                return h._json(200,suite.project(c,s))
            if op=='events':
                return h._json(200,dict(ok=True,events=event_list(c,sid,after),status=s['status'],rev=s['rev']))
            if op=='special' and len(parts)==6:
                return h._json(200,dict(ok=True,**lab.inspect(s,parts[4],parts[5])))
            if op=='editions' and len(parts)>=6:
                e=ed.entry(s,parts[4])
                if parts[5]=='evidence' and len(parts)==7:
                    return h._json(200,dict(ok=True,item=ed.evidence(s,e,parts[6])))
                if parts[5]=='diff' and len(parts)==7:
                    return h._json(200,dict(ok=True,changes=ed.diff(ed.entry(s,parts[6]),e)))
                if parts[5] in ('preview','draft.pdf'):
                    as_pdf=parts[5]=='draft.pdf'
                    if as_pdf and e['report']:
                        raise FileNotFoundError
                    _,html,pdf=ed.render(s,e,draft=not e['report'])
                    data=pdf if as_pdf else html.encode()
                    h.send_response(200)
                    h.send_header('Content-Type','application/pdf' if as_pdf else 'text/html; charset=utf-8')
                    h.send_header('Cache-Control','private, no-store')
                    h.send_header('Content-Length',str(len(data)))
                    h.end_headers()
                    return h.wfile.write(data)
            if op=='evidence-query' and len(parts)==4:
                from .evidence.evidence_store import Store
                spec=qs.get('spec',['{}'])[0]
                checked(len(spec)<=5000,'查询参数过长')
                if qs.get('compare')==['project']:
                    args=json.loads(spec)
                    checked(isinstance(args,dict) and args.get('op')=='aggregate','跨委托仅返回分组统计')
                    comparisons=[]
                    for row in (s.get('_original',s)['manifests'] if six() else c.execute('SELECT id FROM stages WHERE project=? ORDER BY rowid DESC LIMIT 12',(s['project'],))):
                        if six():
                            if not row.get('started'):
                                continue
                            item=get(c,sid)
                            item.update(taskName=row.get('name',''),at=row['at'])
                            if not any(a['batchId']==row['id'] for a in item['answers'].values()):
                                continue
                            ps.scope.select_for_comparison(item,row)
                        else:
                            item=get(c,row[0],s['project'])
                        with Store(item) as store:
                            comparisons.append(dict(stage=item['id'],name=item.get('taskName') or item['brand'],
                                                    at=item.get('at'),**store.query(args)))
                    return h._json(200,dict(ok=True,result=dict(comparisons=comparisons)))
                with Store(s) as dbq:
                    return h._json(200,dict(ok=True,result=dbq.query(json.loads(spec))))
            if op=='research-extra' and len(parts)==5:
                item=next((x for x in s.get('geoExtras',[]) if x['id']==parts[4]),None)
                if not item:
                    raise FileNotFoundError
                return h._json(200,dict(ok=True,item=item))
            if op=='observations':
                return h._json(200,dict(ok=True,item=s['answers'][parts[4]]))
            if op=='reports' and parts[-1]=='evidence':
                row=c.execute('SELECT snapshot FROM reports WHERE project_id=? AND id=?',(sid,parts[4])).fetchone()
                if not row:
                    raise FileNotFoundError
                snapshot=json.loads(row[0])
                return h._json(200,dict(ok=True,evidence=snapshot['evidence'],stats=snapshot['stats']))
            if op=='reports':
                special=next((r for l in s.get('labs',[]) for r in l['reports'] if r['id']==parts[4]),None)
                book=next((x for x in s.get('editions',[]) if (x.get('report') or {}).get('id')==parts[4]),None)
                suffix=ed.MODES[book['spec']['mode']]+'-v'+str(book['number']) if book else '提问洞察'
                reading=next((r for r in s.get('readings',[]) if r['id']==parts[4]),None)
                if reading:
                    suffix=reading.get('standard') or '用户搜索洞察报告'+('-自动长文-'+reading['id'][-6:] if reading.get('edition') else '')
                if parts[-1]=='zip':
                    data=ed.archive(c,s,parts[4])
                    h.send_response(200)
                    h.send_header('Content-Type','application/zip')
                    h.send_header('Content-Length',str(len(data)))
                    h.send_header('Cache-Control','private, no-store')
                    h.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(s['brand']+'-'+suffix+'.zip',safe=''))
                    h.end_headers()
                    return h.wfile.write(data)
                if special:
                    suffix=lab.PRODUCTS[special['products'][0]] if len(special['products'])==1 else '专项诊断'
                row=c.execute('SELECT html,pdf FROM reports WHERE project_id=? AND id=?',(sid,parts[4])).fetchone()
                if not row:
                    raise FileNotFoundError
                pdf=parts[-1]=='pdf'
                data=row[1] if pdf else row[0].encode('utf8')
                if not data:
                    raise FileNotFoundError
                h.send_response(200)
                h.send_header('Content-Type','application/pdf' if pdf else 'text/html; charset=utf-8')
                h.send_header('Content-Length',str(len(data)))
                h.send_header('Cache-Control','private, no-store')
                if pdf:
                    h.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(s['brand']+'-'+suffix+'.pdf',safe=''))
                h.end_headers()
                return h.wfile.write(data)
        raise FileNotFoundError
    except Conflict as e:
        h._json(409,dict(ok=False,error=str(e)))
    except FileNotFoundError:
        h._json(404,dict(ok=False,error='未找到项目或对应证据'))
    except (ValueError,TypeError,KeyError,IndexError) as e:
        h._json(400,dict(ok=False,error=str(e)[:150] if isinstance(e,ValueError) else '请核对参数和委托范围'))
    except Exception:
        G.log.exception('v3 http')
        h._json(500,dict(ok=False,error='未能保存研究，请刷新检查状态'))
