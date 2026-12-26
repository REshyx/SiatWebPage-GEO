"""Explicit budgets, versioned findings, selective reruns and evidence feedback."""
import os,re
from ..evidence import vl_search as vl
from . import inquiry as iq, research_agents as agents, cooperation as coop
from .. import study
from ..capture import standard
from ..layout import folio
from ..study import checked,digest,dump,now

from ..reports import report_pipeline as pipe
JOBS=vl.JOBS+('geoPlan','geoJudge','geoAnalyse','geoSynthesis','geoProbe')+pipe.JOBS
VOLUMES={'insight':'提问洞察报告','strategy':'GEO 总体策略报告'}
BATCH=6


def latest(s,rid):
    r=checked(next((r for r in s.get('researchRuns',[]) if r['id']==rid),None),'请先运行 GEO 研究')
    checked(r['seal']==digest({k:v for k,v in r.items() if k!='seal'}),'研究快照已变化')
    checked(iq.matcher(s)(r),'依据有变，请重新运行研究')
    return r


def archive(s,r):
    r['seal']=digest(r)
    s.setdefault('researchRuns',[]).append(r)


def full(s):
    if s.get('v6'):
        return any(a['kind']=='collect' for a in s['answers'].values())
    m=(s.get('manifests') or [{}])[-1]
    return bool(m.get('standard') and sum(a['kind']=='collect' for a in s['answers'].values())==120
                and sum(a['kind']=='repeat' for a in s['answers'].values())==24)


def change(w,s,b,c=None,snapshot=None):
    checked(b['action'] in ('geoRun','geoResume','geoProbe') and not b.get('books'),
            '研究只生成研究版本，请到交付中心编制报告')
    return schedule(w,s,b,c,snapshot)


def schedule(w,s,b,c=None,snapshot=None,*,volumes=None):
    # Only the delivery desk and the authorized standard study pass volumes.
    action=b['action']
    live=s['mode']=='live'
    retrieval=b.get('retrieval',vl.default(w.G,s))
    if action=='geoResume':
        retrieval=s.get('geoPending',{}).get(b.get('run'),{}).get('retrieval','off')
    checked(retrieval in ('off','dense','hybrid','rerank'),'检索模式无效')
    if action=='geoProbe':
        r=latest(s,b.get('run'))
        gap=b.get('gap')
        origin=b.get('origin','研究')
        checked(origin in ('研究','内容生产','交付中心'),'反馈来源无效')
        checked(live and type(gap)==int and -1<=gap<len(r['gaps']),'请选择当前证据缺口')
        text=b.get('text')
        checked(isinstance(text,str) and 4<=len(text.strip())<=200 and b.get('model') in s['models'],'核对补问和平台')
        checked(b.get('calls')==1 and len(s.get('geoExtras',[]))<40,'每次只补采一条，本委托最多四十条')
        return w.authorize(s,b,[w.make('geoProbe',text=text.strip(),model=b['model'],run=r['id'],gap=gap,origin=origin)])
    jobs=[]
    if action=='geoResume':
        run=b.get('run')
        p=checked(s.get('geoPending',{}).get(run),'没有待续研究')
        checked(not any(x.get('run')==run and x['kind']=='geoJudge' and x['state']!='done' for x in s['cells']),
                '仍有补标失败，请重新运行研究，仅补缺项')
        checked(iq.matcher(s)(p),'依据已变，请重新运行研究')
        jobs=research_jobs(w,run,p)
        books=[]
    elif action=='geoRun' and b.get('refreshKey'):
        checked(s.get('v6') and not volumes and not snapshot and not b.get('reference'),'单项刷新仅生成研究版本')
        r=latest(s,b.get('run'))
        run=w.uid('research')
        p=dict(keys=r['keys'],focus=r['focus'],retrieval='off',depth='deep',reportModel=pipe.FLASH,
               synthesize=True,plans={},finished={},snapshot=None,reference=None)
        coop.start(s,p,run)
        coop.refresh(s,p,r,b['refreshKey'])
        jobs=research_jobs(w,run,p)
        books=[]
    elif action=='deliveryBuild':
        r=latest(s,b.get('run'))
        run=r['id']
        books=volumes
    else:
        from . import brand_research, demand, recall, competition, source_study
        if str(b.get('reference','')).startswith('board-'):
            from . import blackboard
            ref=blackboard.reference(s,b['reference'],b.get('referenceGroup'))
        elif str(b.get('reference','')).startswith('source-'):
            ref=source_study.reference(s,b['reference'],b.get('referenceGroup'))
        elif str(b.get('reference','')).startswith('compete-'):
            ref=competition.reference(s,b['reference'],b.get('referenceGroup'))
        elif str(b.get('reference','')).startswith('recall-'):
            ref=recall.reference(s,b['reference'],b.get('referenceGroup'))
        elif str(b.get('reference','')).startswith('demand-'):
            ref=demand.reference(s,b['reference'],b.get('referenceGroup'))
        else:
            ref=brand_research.reference(s,b['reference']) if b.get('reference') else None
        keys=iq.select(b.get('keys'))
        focus=b.get('focus','')
        checked(isinstance(focus,str) and len(focus)<=300,'研究目标限三百字')
        mode=b.get('mode')
        checked(mode in ('local','analyse','review'),'请选择研究方式')
        run=w.uid('research')
        checked(any(a['kind']=='collect' for a in s['answers'].values()),'请先采集首答')
        if mode=='local':
            checked(not b.get('calls') and not b.get('books'),'本地统计不调用模型或成书')
            archive(s,project_reference(s,dict(iq.build(s,keys,run,focus),snapshot=snapshot),ref))
            return
        if mode=='review' and set(keys)&iq.ROLE_MODULES:
            ids=iq.pending(s)
            jobs.extend(w.make('geoJudge',ids=ids[i:i+BATCH],run=run,model=w.G.DEFAULT_PLATFORMS[0] if hasattr(w.G,'DEFAULT_PLATFORMS') else s['models'][0])
                        for i in range(0,len(ids),BATCH))
        p=dict(keys=keys,snapshot=snapshot,reference=ref,retrieval=retrieval,depth=b.get('depth','joint'),focus=focus,plans={},finished={})
        if s.get('v6') and b.get('workbenchStudy') and b.get('delivery') and not ref and not snapshot:
            from ..reports import assurance
            p['adopted']=assurance.prior(s)
        if s.get('v6'):
            p.update(depth='deep',synthesize=len(keys)>1,reportModel=pipe.FLASH)
            coop.start(s,p,run)
        elif volumes:p['reportModel']=pipe.preferred(w.G,s)
        jobs.extend(research_jobs(w,run,p))
        books=volumes or []
    if action=='geoResume' and s.get('v6'):p['reportModel']=pipe.FLASH
    if action in ('geoResume','geoRun') and p.get('reportModel'):
        for job in jobs:
            if job['kind'] in ('geoPlan','geoAnalyse','geoSynthesis'):
                job.update(model=p['reportModel'],reportMax=True)
    checked(live and isinstance(books,list) and all(isinstance(k,str) and k in VOLUMES for k in books)
            and len(books)==len(set(books)) and (books or jobs),'请选择要生成的报告')
    if books:
        checked(os.getenv('GEO_V3_REPORT','on')=='on' and folio.available(),'报告组件未就绪')
        checked(any(a['kind']=='collect' for a in s['answers'].values()) and b.get('delivery'),'请从交付中心按当前研究范围编制')
        for book in books:
            cfg=b['delivery']
            if b.get('workbenchStudy') and b.get('perBookShare') and len(books)>1:
                cfg=dict(cfg,chartShare=s.get('bookSettings',{}).get(book,{}).get('chartShare',25))
            jobs.extend(pipe.enqueue(w,s,run,book,cfg))
    if any(j['kind'] in ('geoVector','geoRerank') for j in jobs):
        checked(vl.default(w.G,s)!='off','百炼不可用，请检查配置或选择本地检索')
        if any(j['kind']=='geoVector' for j in jobs):
            jobs=vl.index_jobs(w,c,s)+jobs
    checked(type(b.get('calls'))==int and b['calls']==len(jobs),'本次需确认 %d 次模型调用，请刷新核对'%len(jobs))
    if jobs:
        w.authorize(s,b,jobs)
        grant=s['taskId']
        if action=='geoRun':
            pending=s.setdefault('geoPending',{})
            pending[run]=dict(p,at=now(),hash=None if any(x['kind']=='geoJudge' for x in jobs) else iq.fingerprint(s,p['keys']))
    else:
        grant=w.uid('layout')
        s.update(status='queued',taskId=grant)
    for book in books:
        s['cells'].append(w.make('geoPrint',run=run,book=book,grant=grant,role='engine',local=True,model=''))
        new={j['kind']:j['id'] for j in s['cells'] if j.get('grant')==grant and j.get('book')==book}
        for old in s['cells']:
            if (old.get('run')==run and old.get('book')==book and old['kind'] in new
                    and not old.get('coverDraft') and not old.get('replaced') and old['state'] in ('blocked','failed')):
                old['replaced']=new[old['kind']]


def blocked(s,j):
    k=j['kind']
    if k!='geoIndex' and j.get('grant') and any(x['kind']=='geoIndex' and x.get('grant')==j['grant']
                                                   and x['state']!='done' for x in s['cells']):
        return True
    if k in vl.JOBS:
        return vl.blocked(s,j)
    if k=='geoSynthesis':
        p=s.get('geoPending',{}).get(j['run'])
        return not p or set(p['finished'])!=set(p['keys'])
    if k in ('geoAnalyse','geoWrite') and j.get('retrieval','off')!='off':
        if not vl.plan_for(s,j).get('retrieval',{}).get('final'):
            return True
    if k in ('geoPlan','geoAnalyse'):
        p=s.get('geoPending',{}).get(j['run'])
        return (not p or any(x['kind']=='geoJudge' and x['run']==j['run'] and x['state']!='done' for x in s['cells'])
                or k=='geoAnalyse' and (j['slot'] not in p['plans'] or any(
                    d not in p['finished'] for d in p.get('team',{}).get('deps',{}).get(j['slot'],[]))))
    return pipe.blocked(s,j) if k in pipe.JOBS else False


def units(keys,depth):
    if depth=='contrast':
        return [part for part in ([k for k in keys if k in ('behavior','recall','special')],
                                  [k for k in keys if k not in ('behavior','recall','special')]) if part]
    checked(depth in ('joint','deep'),'请选择联合研判或分方向深研')
    return [keys] if depth=='joint' else [[k] for k in keys]


def research_jobs(w,run,p):
    jobs=[]
    for keys in units(p['keys'],p['depth']):
        slot=keys[0]
        if slot in p['finished']:
            continue
        mode=p.get('retrieval','off')
        if slot not in p['plans']:
            jobs.append(w.make('geoPlan',keys=keys,run=run,slot=slot))
        jobs.extend(vl.jobs(w,p['plans'].get(slot,{}),mode,run=run,slot=slot))
        jobs.append(w.make('geoAnalyse',keys=keys,run=run,slot=slot,retrieval=mode))
    if p.get('synthesize'):
        jobs.append(w.make('geoSynthesis',keys=p['keys'],run=run))
    return jobs


def deep_cost(n):
    return 2*n+int(n>1)


def book_cost(s,run,book,visual=False):
    return len(pipe.remaining(s.get('geoDrafts',{}).get(run+book,dict(readingMode=pipe.reading_mode(s))),visual))


def safe(text,n=450):
    checked(isinstance(text,str) and 1<=len(text.strip())<=n and not re.search(r'https?://|\d+|[%％]|〔|〕|<|>',text),'研判字段缺失、过长或含未核数值')
    return ' '.join(text.split())


def finish(s,j,p):
    r=project_reference(s,iq.build(s,p['keys'],j['run'],p['focus']),p.get('reference'))
    r.update(snapshot=p.get('snapshot'),reference=p.get('reference'),model=j['model'],depth=p['depth'],coverage=[],protocol=2)
    if p.get('synthesis'):r['synthesis']=p['synthesis']
    if p.get('team'):
        r['team']={k:v for k,v in p['team'].items() if k!='posts'}
        if p['team'].get('parent'):r['parent']=p['team']['parent']
    for keys in units(p['keys'],p['depth']):
        result=p['finished'][keys[0]]
        r['coverage'].append(result['coverage'])
        # A code may refer to different spans in separate directions.
        for code,x in result['examples'].items():
            if len(x['quote'])>len(r['examples'].get(code,{}).get('quote','')):r['examples'][code]=x
        for n in result['notes']:
            f=next(f for f in r['findings'] if f['key']==n['key'])
            f['refs']=list(dict.fromkeys(n['refs']+f['refs']))
            n['passages']={k:result['examples'][k]['quote'] for k in n['refs']}
            r['notes'].append(n)
    if 'adopted' in p:
        from ..reports import assurance
        from . import blackboard
        r.update(workbenchVersion=assurance.REV,adopted=p['adopted'])
        if 'blackboard' not in s:blackboard.setup(s)
    archive(s,r)
    if 'adopted' in p:
        assurance.register(s,r)
    for item in reversed(s.get('researchHistory',[])):
        if item.get('grant') and item['grant']==j.get('grant'):
            item['run']=r['id']
            if item['origin']=='交付中心':
                s.setdefault('deliveryOptions',{})['run']=r['id']
            break
    del s['geoPending'][j['run']]


def execute(g,s,j,log):
    k=j['kind']
    if k in pipe.JOBS:
        checked(os.getenv('GEO_V3_REPORT','on')=='on','报告已暂停')
    if k=='geoJudge':
        return iq.judge(g,s,j,log)
    if k in ('geoPlan','geoAnalyse','geoSynthesis'):
        if j.get('reportMax'):log.update(reportMax=True)
        p=s['geoPending'][j['run']]
        r=iq.build(s,j['keys'],j['run'],p['focus'])
        r['snapshot']=p.get('snapshot')
        project_reference(s,r,p.get('reference'))
        if 'adopted' in p:r['adopted']=p['adopted']
        checked(p['hash']==iq.fingerprint(s,p['keys']),'研究依据已变化，请重新核算')
        if k=='geoSynthesis':
            return agents.synthesize(g,s,r,j,p,log)
        if p.get('team'):coop.share(r,p,j)
        if k=='geoPlan':
            return agents.make_plan(g,s,r,j,log)
        return agents.analyse(g,s,r,j,p['plans'][j['slot']],log)
    r=latest(s,j['run'])
    if k=='geoProbe':
        a=study.answer(g,s,dict(j,kind='probe',qid=j['id']),log)
        a.update(source=r['id'],origin=j['origin'],gap=r['gaps'][j['gap']]['text'] if j['gap']>=0 else j['text'])
        return a
    return pipe.execute(g,s,r,j,log)


def merge(w,c,s,j,result):
    k=j['kind']
    if k=='geoJudge':
        for aid,fields in result.items():
            s['answers'][aid].update(fields)
        p=s['geoPending'][j['run']]
        p['hash']=iq.fingerprint(s,p['keys'])
    elif k=='geoProbe':
        s.setdefault('geoExtras',[]).append(result)
    elif k in ('geoPlan','geoAnalyse'):
        p=s['geoPending'][j['run']]
        p['plans' if k=='geoPlan' else 'finished'][j['slot']]=result
        if not p.get('synthesize') and len(p['finished'])==len(units(p['keys'],p['depth'])):
            finish(s,j,p)
    elif k=='geoSynthesis':
        p=s['geoPending'][j['run']]
        p['synthesis']=result
        finish(s,j,p)
    elif k!='geoPrint':
        pipe.accept(s,j,result)
    else:
        snap,html,pdf=result
        if snap.get('quality'):
            from ..reports import outputs
            outputs.valid(s,snap)
        rid=w.uid('report')
        j['reportId']=rid
        c.execute('INSERT INTO reports VALUES(?,?,?,?,?)',(rid,s['id'],dump(snap),html,pdf))
        if snap.get('quality'):
            from ..reports import assurance
            assurance.record(s,rid,snap)
        s.setdefault('readings',[]).insert(0,dict(id=rid,name=s['brand']+' · '+snap['title'],standard=snap['title'],
            research=j['run'],coverEdition=snap.get('quality',{}).get('chosen'),coverage=snap['article'].get('coverage'),pdf=True,at=snap['at'],note='GEO 研究 · %d 个方向 · %d 页 · %d 幅正文图'%(
            len(snap['research']['keys']),snap['pages'],snap['figures'])))
        if snap.get('pipeline'):
            s['readings'][0]['note']+=' · 四角色 · '+snap['pipeline']['state']
        colorway=(snap.get('artwork') or {}).get('colorway')
        compact=snap.get('pipeline',{}).get('readingMode')
        if compact:
            s['readings'][0]['note']+=' · 单栏研究版 · 数据封面'
        elif (snap.get('artwork') or {}).get('reportStyle')=='whitepaper':
            s['readings'][0]['note']+=' · 白底研究版 · 行业封面'
        artwork=snap.get('artwork') or {}
        if artwork.get('plates'):
            winner=artwork['plates'][artwork['edition']]
            s['readings'][0].update(book=j['book'],artSubjects=[winner['subject']])
            s['readings'][0]['note']+=(' · ' if compact else ' · AI 构图 · ')+winner['name']
            rating=snap.get('quality',{}).get('aesthetics',{}).get('cover')
            s['readings'][0]['industryMatch']=bool(rating and rating.get('identity',0)>=7 and rating.get('subjectFit','core')=='core')
            if not rating:
                s['readings'][0]['note']+=' · 未经视觉评分'
            elif compact and rating.get('identity',0)<7:
                s['readings'][0]['note']+=' · 图形与数据关系待核对'
            elif not compact and not s['readings'][0]['industryMatch']:
                s['readings'][0]['note']+=' · 行业关联待核对'
        balance=snap.get('quality',{}).get('balance')
        if balance and balance.get('embedded'):
            s['readings'][0]['note']+=' · 正文章节 %d 页，重点配图 %d 页（实际 %g%%，目标 %d%%）'%(balance['text'],balance['charts'],balance['actual'],balance['target'])
        elif balance:
            s['readings'][0]['note']+=' · 正文 %d 页，独立图解 %d 页（实际 %g%%，目标 %d%%）'%(balance['text'],balance['charts'],balance['actual'],balance['target'])
        if colorway:s['readings'][0]['note']+=' · '+colorway['name']
        if snap.get('reflowOf'):
            s['readings'][0]['name']+=' · 排版修订'
        if j.get('coverDraft') or not snap.get('reflowOf'):
            s.get('geoDrafts',{}).pop(pipe.key(j),None)


class _Preview:
    @staticmethod
    def make(kind,**kw):
        return dict(kind=kind,**kw)


def present(s,batches=0,visual=False):
    runs=s.pop('researchRuns',[])
    pending=s.pop('geoPending',{})
    matches=iq.matcher(s) if runs or pending else None
    resume=[]
    for run,p in pending.items():
        if (matches(p) and not any(x['kind']=='geoJudge' and x.get('run')==run and x['state']!='done' for x in s['cells'])):
            todo=research_jobs(_Preview,run,p)
            cost=len(todo)+(batches if any(j['kind']=='geoVector' for j in todo) else 0)
            resume.append(dict(run=run,keys=p['keys'],cost=cost,at=p['at'],focus=p['focus']))

    teams=[dict(id=id,cards=coop.dashboard(p,[j for j in s['cells'] if j.get('run')==id and j['state']=='running'])) for id,p in pending.items() if p.get('team') and matches(p)]
    s['inquiry']=dict(teams=teams,resume=resume,modules=iq.MODULES,judgeKeys=sorted(iq.ROLE_MODULES),pending=len(iq.pending(s)),batch=BATCH,illustrate=full(s),
        runs=[dict(id=r['id'],at=r['at'],team={k:v for k,v in r.get('team',{}).items() if k!='posts'} or None,synthesis=r.get('synthesis'),snapshot=r.get('snapshot'),reference=r.get('reference'),keys=r['keys'],model=r.get('model'),stale=not matches(r),
                   extra={v:{m:0 if s.get('geoDrafts',{}).get(r['id']+v,{}).get('text') else
                           len(vl.remaining(s.get('geoDrafts',{}).get(r['id']+v,{}).get('plan',{}),m))
                           for m in ('dense','hybrid','rerank')} for v in VOLUMES},
                   briefs={v:s.get('geoDrafts',{}).get(r['id']+v,{}).get('delivery') for v in VOLUMES},
                   costs={v:book_cost(s,r['id'],v,visual) for v in VOLUMES},coverage=r.get('coverage',[]),depth=r.get('depth'),
                   **{k:r[k] for k in ('focus','findings','gaps','notes','valid','first','repeat')}) for r in reversed(runs)])
    s.pop('geoDrafts',None)
    s['geoExtras']=[{k:x[k] for k in ('id','source','question','model','gap','at','origin')} for x in s.get('geoExtras',[])]

def project_reference(s,r,ref):
    from . import recall, competition, source_study
    if (ref or {}).get('id','').startswith('board-'):
        r['reference']=ref
        experiments=ref.get('experiments',[])
        f=next((x for x in r['findings'] if x['key']=='strategy'),None)
        if f and experiments:
            f.update(title='哪些优化试点值得优先验证？',
                     summary=ref['summary']+'。优先展示 %d 组，版本 '%len(experiments)+ref['id'][-6:],
                     table=[['场景','建议试点','验收','状态']]+[[x['title'],x['action'],x['accept'],'待复核' if x['needsReview'] else '待验证'] for x in experiments],
                     limit=ref['guidance'])
        return r
    if (ref or {}).get('id','').startswith('source-'):
        # Resolve only explicitly pinned inputs for the directions requested.
        upstream=ref['upstream']
        directions={x['key'] for x in r['findings']}
        if upstream['competition'] and 'roles' in directions:
            competition.apply_reference(r,competition.reference(s,upstream['competition']))
        if upstream['recall'] and 'recall' in directions:
            recall.apply_reference(s,r,recall.reference(s,upstream['recall']))
        r['reference']=ref
        return source_study.apply_reference(r,ref)
    if (ref or {}).get('id','').startswith('compete-'):
        r['reference']=ref
        return competition.apply_reference(r,ref)
    return recall.apply_reference(s,r,ref)
