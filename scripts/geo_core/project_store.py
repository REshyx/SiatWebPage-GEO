"""Project data, immutable evidence and revisioned work. No external calls."""
import json
import os
import re
import sqlite3
import time
import uuid
from copy import deepcopy
from .evidence import evidence_scope as scope
from .reports import outputs
from .workbench import planner
from .capture import positions, collection
from .study import checked, digest, dump, now, named, plan_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, created TEXT, rev INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS components(
 project_id TEXT, field TEXT, data TEXT NOT NULL, PRIMARY KEY(project_id,field));
CREATE TABLE IF NOT EXISTS jobs(
 project_id TEXT, id TEXT, task TEXT, state TEXT, position INTEGER, body TEXT,
 PRIMARY KEY(project_id,id));
CREATE TABLE IF NOT EXISTS observations(
 project_id TEXT,id TEXT,batch_id TEXT,question_id TEXT,kind TEXT,parent TEXT,model TEXT,
 at TEXT,body TEXT NOT NULL,PRIMARY KEY(project_id,id));
CREATE INDEX IF NOT EXISTS batch_lookup ON observations(project_id,batch_id,kind);
CREATE TABLE IF NOT EXISTS revisions(
 project_id TEXT,kind TEXT,object_id TEXT,version INTEGER,at TEXT,actor TEXT,seal TEXT,body TEXT,
 PRIMARY KEY(project_id,kind,object_id,version));
CREATE TABLE IF NOT EXISTS batches(
 project_id TEXT,id TEXT,started TEXT,name TEXT,seal TEXT,body TEXT,PRIMARY KEY(project_id,id));
CREATE TABLE IF NOT EXISTS tasks(
 project_id TEXT,id TEXT,action TEXT,actor TEXT,created TEXT,cap INTEGER,selection TEXT,body TEXT,
 PRIMARY KEY(project_id,id));
CREATE TABLE IF NOT EXISTS selections(
 project_id TEXT,id TEXT,created TEXT,body TEXT,PRIMARY KEY(project_id,id));
CREATE TABLE IF NOT EXISTS approvals(
 project_id TEXT,seal TEXT,reply TEXT,PRIMARY KEY(project_id,seal));
CREATE TABLE IF NOT EXISTS events(n INTEGER PRIMARY KEY,project_id TEXT,at TEXT,data TEXT);
CREATE INDEX IF NOT EXISTS project_events ON events(project_id,n);
CREATE TABLE IF NOT EXISTS commands(project TEXT,key TEXT,hash TEXT,response TEXT,PRIMARY KEY(project,key));
CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,project_id TEXT,snapshot TEXT,html TEXT,pdf BLOB);
CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY,project_id TEXT,detail TEXT);
CREATE TABLE IF NOT EXISTS method_reads(project_id TEXT,at TEXT,queryhash TEXT,hits TEXT);
"""
MARKS = {'label','quote','other','reviewed','suggested','reason','previous','next',
         'action','offset','judgedAt','judge','geo','override'}
PROFILE = ('brand','aliases','counter','goal','region','exclude','matter','store','products','competitors','brief','sourceHash','sourceCopies')
TRANSIENT = {'activeScope','id','project','engagement','cells','answers','rev','status'}
BUDGET = 180


def new_id(prefix):
    return prefix+'-'+uuid.uuid4().hex


def init(w,g):
    with w.db() as c:
        c.executescript(SCHEMA+w.monitor.SCHEMA+w.vl.SCHEMA)
        ids=[x[0] for x in c.execute('SELECT id FROM projects WHERE status IN ("running","queued")')]
    for pid in ids:
        with w.db(True) as c:
            s=load(c,pid)
            unknown=False
            for j in s['cells']:
                if j['state']=='running':
                    j['state']='unknown'
                    unknown=True
            s.update(status='unknown' if unknown else 'queued',rev=s['rev']+1)
            save(c,s,'服务恢复，结果未知的请求已挂起' if unknown else '继续未发出的任务')
        if not unknown:
            w.kick(pid)


def create(w,p,name):
    pid=p.name
    s=w.new(p,pid,dict(brand=name))
    s['engagement']=pid
    s.update(v6=True,id=pid,project=pid,displayName=name,version='research-v1',brief=name,rev=1,
             taskName='',collections=[],working=1,activeScope=[],profileRev=1)
    with w.db(True) as c:
        c.execute('INSERT INTO projects VALUES(?,?,?,?,?)',(pid,name,now(),1,'ready'))
        save(c,s,'新建项目')
    return pid


def delete_project(c, pid, name, active):
    """The caller attaches the V6 database as research in the ACL transaction."""
    row = c.execute('SELECT name,status FROM research.projects WHERE id=?', (pid,)).fetchone()
    if not row:
        raise FileNotFoundError
    if row[0] != name:
        raise ValueError('项目名称已变化，请刷新后重试')
    if row[1] in active:
        raise ValueError('研究任务尚未结束，请先处理任务再删除项目')
    for table in ('components', 'jobs', 'observations', 'revisions', 'batches', 'tasks',
                  'selections', 'approvals', 'events', 'reports', 'attempts', 'method_reads',
                  'geo_frames', 'geo_frame_reviews', 'geo_frame_cache', 'geo_vectors'):
        c.execute(f'DELETE FROM research.{table} WHERE project_id=?', (pid,))
    c.execute('DELETE FROM research.commands WHERE project=?', (pid,))
    c.execute('DELETE FROM research.projects WHERE id=?', (pid,))


def load(c,pid,project=None):
    if not pid or (project and pid!=project):
        raise FileNotFoundError
    row=c.execute('SELECT rev,status,name FROM projects WHERE id=?',(pid,)).fetchone()
    if not row:
        raise FileNotFoundError
    s={field:json.loads(data) for field,data in c.execute('SELECT field,data FROM components WHERE project_id=?',(pid,))}
    s.update(id=pid,project=pid,rev=row[0],status=row[1],displayName=row[2],engagement=pid)
    s['activeScope']=s.get('executionScope','')
    s['cells']=[json.loads(body) for body, in c.execute('SELECT body FROM jobs WHERE project_id=? ORDER BY position',(pid,))]
    s['answers']={aid:json.loads(body) for aid,body in c.execute('SELECT id,body FROM observations WHERE project_id=? ORDER BY rowid',(pid,))}
    s['_annotationIndex']={}
    s['_annotations']={}
    s['_profiles']={version:json.loads(body) for version,body in c.execute(
        "SELECT version,body FROM revisions WHERE project_id=? AND kind='profile'",(pid,))}
    for k,n,v in c.execute("""SELECT object_id,version,body FROM revisions WHERE project_id=? AND kind='judgment'
                            AND version=(SELECT max(r.version) FROM revisions r WHERE r.project_id=revisions.project_id
                            AND r.kind='judgment' AND r.object_id=revisions.object_id)""",(pid,)):
        s['answers'][k].update(json.loads(v))
        s['_annotationIndex'][k]=n
        s['_annotations'][k+'/'+str(n)]=json.loads(v)
    if any(x.get('annotations') for x in s.get('selections',[])):
        for k,n,v in c.execute("SELECT object_id,version,body FROM revisions WHERE project_id=? AND kind='judgment'",(pid,)):
            s['_annotations'][k+'/'+str(n)]=json.loads(v)
    positions.annotate(s)
    return s


def revision(c,pid,kind,oid,obj,actor=''):
    seal=digest(obj)
    prev=c.execute('SELECT version,seal FROM revisions WHERE project_id=? AND kind=? AND object_id=? ORDER BY version DESC LIMIT 1',
                   (pid,kind,oid)).fetchone()
    if prev and prev[1]==seal:
        return prev[0]
    n=prev[0]+1 if prev else 1
    c.execute('INSERT INTO revisions VALUES(?,?,?,?,?,?,?,?)',(pid,kind,oid,n,now(),actor,seal,dump(obj)))
    return n


def save(c,s,msg):
    pid=s['project']
    planner.sync(s)
    for item in s.get("plans",[]):
        revision(c,pid,"plan",item["id"],item,s.get("_actor","system"))
    outputs.register(c,s)
    scope.register(s)
    scope.restore(s)
    if s.get('status') not in ('queued','running','paused','unknown'):
        s.pop('executionScope',None)
    actor=s.pop('_actor','system')
    c.execute('UPDATE projects SET rev=?,status=? WHERE id=?',(s['rev'],s['status'],pid))
    if msg:
        c.execute('INSERT INTO events(project_id,at,data) VALUES(?,?,?)',(pid,now(),msg))
    profile={k:s.get(k,[] if k in ('aliases','sourceCopies') else '') for k in PROFILE}
    profile['profileRev']=s['profileRev']
    c.execute('INSERT OR IGNORE INTO revisions VALUES(?,?,?,?,?,?,?,?)',
              (pid,'profile',pid,s['profileRev'],now(),actor,digest(profile),dump(profile)))
    if s['pool'] and (not s.get('questionSkill') or s['questionSkill'].get('review')):
        revision(c,pid,'pool',str(s['working']),{k:s.get(k) for k in ('raw','pool','questionSkill','profileRev')},actor)
    for i,j in enumerate(s['cells']):
        c.execute("""INSERT INTO jobs VALUES(?,?,?,?,?,?) ON CONFLICT(project_id,id) DO UPDATE SET
                     state=excluded.state,position=excluded.position,body=excluded.body
                     WHERE jobs.body<>excluded.body OR jobs.position<>excluded.position""",
                  (pid,j['id'],j.get('grant'),j['state'],i,dump(j)))
    stored={x[0] for x in c.execute('SELECT id FROM observations WHERE project_id=?',(pid,))}
    for k,a in s['answers'].items():
        if k not in stored:
            checked(a['id']==k and digest(a['answer'])==a['sha'],'原答摘要不一致')
            body={f:v for f,v in a.items() if f not in MARKS}
            c.execute('INSERT INTO observations VALUES(?,?,?,?,?,?,?,?,?)',
                      (pid,k,a.get('batchId'),a['qid'],a['kind'],a.get('parent'),a['model'],a['at'],dump(body)))
        revision(c,pid,'judgment',k,{f:v for f,v in a.items() if f in MARKS},actor)
    for m in s['manifests']:
        m.setdefault('profileRev',s['profileRev'])
        if not m.get('started') and m.get('simulation') and m.get('poolRevision')==s.get('working') and 'sourcePool' not in m:
            m['sourcePool']={k:deepcopy(s[k]) for k in ('pool','raw','signals')}
        if 'started' in m:
            c.execute('INSERT OR IGNORE INTO batches VALUES(?,?,?,?,?,?)',
                      (pid,m['id'],m['started'],m.get('name',''),m['hash'],dump(m)))
    for k,v in s.items():
        if k not in TRANSIENT and not k.startswith('_'):
            c.execute("""INSERT INTO components VALUES(?,?,?) ON CONFLICT(project_id,field)
                         DO UPDATE SET data=excluded.data WHERE components.data<>excluded.data""",(pid,k,dump(v)))
    for k, in c.execute('SELECT field FROM components WHERE project_id=?',(pid,)).fetchall():
        if k not in s:
            c.execute('DELETE FROM components WHERE project_id=? AND field=?',(pid,k))


def summary(c,pid):
    fields={k:json.loads(v) for k,v in c.execute("SELECT field,data FROM components WHERE project_id=? AND field IN ('brand','goal')",(pid,))}
    for key,table in [('answers','observations'),('reports','reports'),('batches','batches')]:
        fields[key]=c.execute('SELECT COUNT(*) FROM '+table+' WHERE project_id=?',(pid,)).fetchone()[0]
    return fields


def question(s,text,origin='顾问指定',intent='指定问题'):
    checked(isinstance(text,str) and 4<=len(text.strip())<=240,'原问限 4 至 240 字')
    text=text.strip()
    key='M'+digest([text,origin])[:12]
    return dict(id=key,text=text,origin=origin,intent=intent,named=named(s,text),members=[key],
                phase='指定',base=False,diagnostic=True,prob=None,why='人工指定',score=1)


def manual(w,s,b):
    texts=b.get('texts')
    checked(isinstance(texts,list) and 1<=len(texts)<=60,'请指定 1–60 道问题')
    origin=b.get('origin','顾问指定')
    checked(origin in ('顾问指定','用户提供','真实采集'),'来源无效')
    rows=[question(s,x,origin) for x in texts]
    task=b.get('use','指定')
    checked(task in ('指定','求推荐','比较','核实','售后','操作','询价'),'原问用途无效')
    for row in rows:
        row['task']=task
        if task!='指定':
            row['intent']=task
    checked(len(set(x['text'] for x in rows))==len(rows),'原问有重复')
    return freeze(w,s,b,rows,'指定题')


def freeze(w,s,b,rows,design):
    models=b.get('models') or []
    checked(isinstance(models,list) and models and len(set(models))==len(models)
            and set(models)<=set(s['models']),'至少选一个可用平台')
    m=w.freeze_plan(s,b,deepcopy(rows),rows,[],b.get('seed',0),dict(design=design))
    m.pop('stage',None)
    m.update(**collection.options(w,b),name=str(b.get('name') or design)[:70],purpose=b.get('purpose','initial'))
    checked(m['purpose'] in ('initial','supplement','resample'),'采集用途无效')
    return m


def plan_spec(m):
    return {k:m.get(k) for k in ('rows','models','arkSearch','qwenSearch','mode','purpose','design','name','matrix','profileRev','taskGroup','taskDate','seed','repeatRows','originManifest','simulationHash')}


def collection_preview(s,m):
    checked(not m.get('started') and m['hash']==plan_hash(m),'请使用尚未执行的有效题单')
    jobs=[(r['id'],model) for r in m['rows'] for model in m.get('matrix',{}).get(r['id'],m['models'])]
    checked(0<len(jobs)<=BUDGET,'本次请求超出限制')
    return dict(manifest=m['id'],calls=len(jobs),scope=m['scope'],positions=jobs,
                profile=s['profileRev'],seal=digest([s['project'],m['id'],s['profileRev'],plan_spec(m),jobs]))


def start(w,s,b):
    m=collection.plan(s,b.get('manifest'))
    x=collection_preview(s,m)
    checked(x['manifest']==b.get('manifest') and x['seal']==b.get('seal') and x['calls']==b.get('calls')
            and b.get('confirmed') is True,'题单或授权有变化，请重新预演')
    rows={r['id']:r for r in m['rows']}
    jobs=[]
    for i,ids in enumerate(m['batches']):
        for q in ids:
            for model in m.get('matrix',{}).get(q,m['models']):
                jobs.append(w.make('collect',model=model,qid=q,text=rows[q]['text'],batch=i,manifest=m['id']))
    checked([(x['qid'],x['model']) for x in jobs]==x['positions'],'执行清单不一致')
    m['started']=now()
    w.authorize(s,b,jobs)


def command(w,c,p,s,b):
    a=b['action']
    if a in ('deliveryReflow','deliveryRedesign'):
        from .research import research_flow
        from .reports import report_pipeline as pipe
        key=b.get('id')
        source=s.get('outputRefs',{}).get(key,{})
        redesign=a=='deliveryRedesign'
        checked(source.get('scope') and b.get('confirmed') is True and b.get('calls')==(2+pipe.options(w.G,s)['iterationCalls'] if redesign else 0),'请确认按原版依据另存')
        row=checked(c.execute('SELECT snapshot FROM reports WHERE id=? AND project_id=?',(key,s['id'])).fetchone(),'找不到报告')
        snap=json.loads(row[0])
        draft=pipe.restore(snap)
        checked(source['scope']==s.get('_scope',{}).get('id'),'未找到分册对应的原始范围')
        outputs.valid(s,snap)
        run=research_flow.latest(s,snap['research']['id'])
        checked(run['seal']==snap['research']['seal'],'研究底稿已变化')
        book=snap['pipeline']['book']
        draft['sourceReport']=key
        draft['at']=now()
        draft['readingMode']=pipe.reading_mode(s) or bool(not redesign and draft['art'].get('studyArt'))
        if draft['readingMode']:
            draft.pop('selection',None)
            draft['trace']=dict(draft['trace'])
            for field in ('revision','selection','visualVerdict'):
                draft['trace'].pop(field,None)
            if not draft['art'].get('studyArt'):
                draft['trace'].pop('art',None)
        if redesign:
            vision=pipe.options(w.G,s)['vision']
            checked(s.get('mode')=='live' and vision,'请启用在线设计和视觉评审')
            token=w.uid('redesign')
            args=dict(run=run['id'],book=book,coverDraft=token)
            writer=cover_model(w.G,s)
            checked(writer and writer==b.get('model'),'设计模型发生变化，请刷新后重试')
            previous=snap.get('quality',{}).get('aesthetics',{}).get('cover') or {}
            feedback=dict(subject=draft['art'].get('motif'),reading=previous.get('reason','')[:160]) if previous and draft['art'].get('plates') else None
            draft['route'].update(design=writer,vision=vision)
            draft.pop('selection',None)
            for field in ('art','revision','selection','visualVerdict'):draft['trace'].pop(field,None)
            jobs=[w.make('geoArt',role='design',model=writer,previousDesign=feedback,**args)]
            if not draft['readingMode'] and vision==pipe.FLASH and writer==pipe.FLASH:
                draft['loop']=True
                jobs.extend(w.make(k,role='design',model=writer,**args) for k in pipe.ITERATION)
            jobs.append(w.make('geoTaste',role='review',model=vision,**args))
            w.authorize(s,b,jobs)
            draft['fixedCharts']=draft.pop('art')['charts']
            s.setdefault('geoDrafts',{})[token]=dict(draft,sourceReport=key)
            s['cells'].append(w.make('geoPrint',grant=s['taskId'],local=True,model='',**args))
            return True
        if draft['readingMode'] and 'chartShare' in b:
            share=b['chartShare']
            checked(type(share) is int and 0<=share<=50,'重点配图目标范围为 0 至 50')
            draft['delivery']=dict(draft['delivery'],chartShare=share)
        draft['reusePlate']=True
        draft['visualVerdict']=dict(state='reflow',scores={})
        draft['trace'].pop('visualVerdict',None)
        result=pipe.Engine.render(s,run,book,draft)
        result[0]['reflowOf']=key
        research_flow.merge(w,c,s,dict(kind='geoPrint',run=run['id'],book=book),result)
    elif a=='recheckOutput':
        changes=outputs.affected(dict(s,outputCatalog=outputs.list_for(w,c,p,s)))
        item=checked(next((x for x in changes if x['id']==b.get('id') and x['seal']==b.get('seal')),None),'依据有变化，请重新核对')
        checked(not item.get('blocked'),'依据失效，需移除或更换依据并生成新版')
        s.setdefault('rechecks',[]).append(dict(item,at=now(),actor=s['_actor'],reason=w.suite.line(b,'reason',400,True)))
    elif a in ('runStep','takeOver','continuePlan'):
        planner.run(w,c,p,s,b)
    elif a in ('requestGap','refreshGap','resolveGap'):
        outputs.feedback(w,c,p,s,b)
    elif a=='planCopy':
        checked(s.get('_plan'),'请从已确认的计划卡发起')
        codes=w.ps.scope.publication.codes(s)
        refs=list(codes.values())[:6]
        questions=list(dict.fromkeys(r['question'] for r in s['answers'].values()))[:5]
        prompt=b['title']+'\n\n'+'\n'.join('• '+q for q in questions)
        w.content.mutate(w.G,p,s,dict(action='save',kind='copy',title=b['title'],prompt=prompt,refs=refs,
                         note='选题草稿，发布前核验企业事实与适用范围。'))
    elif a=='selectEvidence':
        scope.select(c,s,b)
    elif a=='reportStyle':
        checked(b.get('style') in ('whitepaper','brand'),'未知报告样式')
        s['reportStyle']=b['style']
    elif a=='chooseColors':
        from .design import report_colors
        report_colors.choose(s,b)
    elif a=='recommendColors':
        checked(b.get('calls')==1 and s['mode']=='live','请确认一次模型推荐')
        w.authorize(s,b,[w.make('recommendColors')])
    elif a=='profile':
        from .design import report_colors
        def context():
            return [s.get(k) or '' for k in ('brand','products','brief','matter','goal','region','store','sourceHash')]
        before=context()
        checked(b.get('profileRev')==s['profileRev'],'品牌资料已更新')
        s.update(w.documents(p,b))
        for k in ('brand','goal','region','exclude','brief','store','matter','counter','products','competitors'):
            s[k]=w.suite.line(b,k,50 if k=='brand' else 800,k=='brand')
        s['brief']=s['brief'] or s['brand']
        s['aliases']=list(dict.fromkeys(x.strip() for x in re.split('[、，,]',w.suite.line(b,'aliases',300)) if x.strip()))
        s['profileRev']+=1
        if before!=context():report_colors.changed(s)
        if b.get('recommendColors') is True:
            checked(b.get('calls')==1 and s['mode']=='live','请确认一次模型推荐')
            w.authorize(s,b,[w.make('recommendColors')])
    elif a=='manual':
        m=manual(w,s,b)
        s['manifests'].append(m)
    elif a=='matrix':
        s['manifests'].append(collection.clone(w,s,b))
    elif a=='frameSample':
        s['manifests'].append(collection.sample(w,c,s,b))
    elif a=='savePreset':
        title=w.suite.line(b,'name',70,True)
        checked(b.get('models') and set(b['models'])<=set(s['models']),'请选择平台')
        checked(all(type(b.get(x))==int and 0<=b[x]<=180 for x in ('base','diagnostic','repeat')),'请核对预设题数')
        s.setdefault('presets6',{})[title]={k:b[k] for k in ('base','diagnostic','repeat','models','qwenSearch','arkSearch')}
    elif a=='repeatSet':
        collection.repeat(w,s,b)
    elif a=='start':
        w.guard_wave(s)
        start(w,s,b)
    elif a=='countEvidence':
        ids=b.get('ids')
        checked(isinstance(ids,list) and ids and len(ids)==len(set(ids)) and set(ids)<=set(s['answers']),'选择项目内的原答')
        o=dict(id=new_id('count'),at=now(),ids=ids,first=sum(s['answers'][k]['kind']=='collect' for k in ids),
               cited=sum(bool(s['answers'][k]['refs']) for k in ids),hash=digest([s['answers'][k]['sha'] for k in ids]))
        s.setdefault('counts',[]).append(o)
        revision(c,s['project'],'count',o['id'],o,s.get('_actor',''))
    else:
        return False
    return True


def preview(w,s,b):
    if b['action']=='manual':
        m=manual(w,s,b)
        return dict(ok=True,calls=m['calls'],scope=m['scope'],plan=plan_spec(m),seal=digest(plan_spec(m)))
    if b['action']=='start':
        return dict(ok=True,**collection_preview(s,collection.plan(s,b.get('manifest'))))
    raise ValueError('未知预演动作')


def capture(c,s,b,begin):
    for grant in s['grants'][begin:]:
        grant['actor']=s.get('_actor','system')
        grant['scope']=s.get('brand','')
        if s.get('_scope'):
            checked(s.get('activeScope')==s['_scope']['id'],'未冻结本次样本')
            grant['selection']=s['executionScope']=s['_scope']['id']
            grant['evidence']=s['_scope']['groups']['primary']
        c.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)',
                  (s['project'],grant['id'],b['action'],grant['actor'],grant['at'],grant['cap'],
                   dump(s.get('_scope',{}).get('groups',{})),dump(grant)))


def cover_model(g,s):
    from .reports import report_pipeline as pipe
    opts=pipe.options(g,s)
    if s.get('mode')!='live' or not opts['vision']:return ''
    return opts['creative'] or (s.get('delivery') or {}).get('writer') or s['models'][0]


def present(s):
    for gap in s.get('requests',[]):
        for hit in gap.get('hits',[]):
            hit['seal']=digest(hit)
    sel=scope.current(s)
    if sel:
        s['evidenceScope']=dict(sel,counts=scope.counts(s,sel),changes=scope.changes(s,sel))
        s['comparison']=positions.compare(s,[k for k in sel['groups']['primary'] if s['answers'][k]['kind']=='collect'],
                                               sel['groups']['control']) if sel['groups']['control'] else []
    s['historyInputs']=[dict(id=v['id'],module=v['module'],at=v['at'],summary=v['summary'],**v.get('inputs',{}))
                        for v in s.get('blackboard',{}).get('versions',{}).values()]
    s['estimates']={m['id']:collection_preview(s,m) for m in s['manifests'] if not m.get('started')}
    if s.get('manifests') and not s['manifests'][-1].get('started'):
        s['estimate']=collection_preview(s,s['manifests'][-1])
    s['batches']=[dict(id=m['id'],at=m['started'],name=m.get('name') or m.get('design') or '问题仿真',
                       count=len(m['rows']),calls=m['calls'],purpose=m.get('purpose','initial')) for m in s['manifests'] if m.get('started')]



def reduce(w,c,p,s,b):
    a=b['action']
    checked(isinstance(a,str) and not a.startswith(('standard','mission')) and
            a not in ('create','geoReport','labPublish','strategyBook','edNew','edit','documents','collect')
            and not (a=='geoRun' and b.get('books')),'请使用项目工作区的对应入口')
    track=a in ('deliveryResearch','researchTask','geoRun','geoResume')+w.board.ACTIONS+w.board.NATIVE or (a.startswith('lab') and a!='label')
    if scope.scoped(a):
        sel=scope.current(s)
        if not sel and s['answers'] and a in ('report','review','snapshotCreate','deliveryBuild','demandStudy','competeStudy','recallStudy','sourceStudy','researchTask','geoRun'):
            raise ValueError('当前只有补采或不完整批次，请明确选择主样本并核对缺位')
        if sel and not s.get('activeScope'):
            scope.select(c,s,sel)
        scope.focus(s)
        if sel and a=='review':
            checked(not set(scope.changes(s,sel)['marks']).intersection(s['answers']),'已有新判读，请另存最新范围')
        if a in ('deliveryBuild','pressPublish','edPublish','report','labPublish'):
            outputs.valid(s,b)
    if track:
        w.board.setup(s)
    begin=len(s['cells'])
    if a not in ('pause','resume','cancel','resolve','prioritize','countEvidence','manual','simPreview','takeOver'):
        w.guard_wave(s)
    if a=='suite':
        checked(b.get('op') not in ('swap','restore','batch','fork'),'请在事实采集页面新建题单')
    if a=='questions':
        b=dict(b,questionMode='research-v1')
    if command(w,c,p,s,b):
        pass
    elif a in w.simulation.ACTIONS:
        s=w.simulation.change(w,p,s,b)
        if a=='simPreview':
            return s
    elif a=='demandHandoff':
        s=w.demand.handoff(w,c,p,s,b)
    elif a=='suite':
        s=w.suite.change(w,c,p,s,b)
    else:
        w.change(c,p,s,b)
    checked(s['id']==p.name,'请在本项目中创建新版本')
    if track:
        w.board.capture(s,b,begin)
    return s


def execute(w,p,b,actor):
    pid=w.marker(p)
    if not pid:
        raise FileNotFoundError
    key=checked(b.get('key'),'缺少请求键')
    checked(isinstance(key,str) and len(key)<=150,'请求键无效')
    fingerprint=digest([actor,b])
    approval=digest([pid,actor,b.get('seal'),b.get('calls'),b.get('manifest')]) if b.get('action')=='start' and b.get('confirmed') is True else ''
    with w.lock,w.db(True) as c:
        old=c.execute('SELECT hash,response FROM commands WHERE project=? AND key=?',(pid,key)).fetchone()
        if old:
            if old[0]!=fingerprint:
                raise w.Conflict('同一请求键的内容或操作人发生变化')
            return json.loads(old[1])
        if approval:
            old=c.execute('SELECT reply FROM approvals WHERE project_id=? AND seal=?',(pid,approval)).fetchone()
            if old:
                return json.loads(old[0])
        s=load(c,pid)
        if b.get('rev')!=s['rev'] and b['action'] not in ('profile','start','countEvidence','matrix','framePreview','frameSample','manual'):
            raise w.Conflict('项目已更新，请刷新后核对差异')
        if b['action'] in ('manual','matrix','frameSample') and b.get('profileRev',s['profileRev'])!=s['profileRev']:
            raise w.Conflict('品牌资料有更新，请核对')
        if scope.scoped(b['action']):
            selected=b.get('selection')
            if b['action'] in ('deliveryReflow','deliveryRedesign'):
                selected=checked(s.get('outputRefs',{}).get(b.get('id'),{}).get('scope'),'未找到分册依据')
            scope.request(s,selected)
        s['_actor']=actor
        n=len(s['grants'])
        if b['action']=='framePreview':
            return dict(ok=True,frame=collection.frame(w,c,s,b))
        before=len(s['manifests'])
        s=reduce(w,c,p,s,b)
        if b['action']=='simPreview':
            return s
        capture(c,s,b,n)
        s['rev']+=1
        w.save(c,s,'操作 · '+b['action']+' · '+actor)
        result=dict(ok=True,project=pid,rev=s['rev'],taskId=s['taskId'] if len(s['grants'])>n else None)
        if len(s['manifests'])>before:
            result['manifest']=s['manifests'][-1]['id']
        if b['action']=='selectEvidence':
            result['selection']=s['activeScope']
        c.execute('INSERT INTO commands VALUES(?,?,?,?)',(pid,key,fingerprint,dump(result)))
        if approval:
            c.execute('INSERT INTO approvals VALUES(?,?,?)',(pid,approval,dump(result)))
    if s['status']=='queued':
        w.kick(pid)
    elif b.get('chain'):
        planner.follow(w,p)
    return result
