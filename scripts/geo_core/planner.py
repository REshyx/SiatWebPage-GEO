"""Model output can only propose a plan. Only a human command runs a priced step."""
from .study import checked, digest, now, dump
from . import evidence_scope as scope
import os,time
from . import collection, publication, briefing, commission

STEPS={
    'discover':('梳理业务','scope'), 'questions':('仿真、归纳与复核','pool'), 'manual':('登记指定问题','pool'),
    'simSave':('预演并保存仿真题单','pool'), 'start':('查看题单并采集','sample'),
    'review':('判读首答','answer'), 'countEvidence':('保存证据计数','answer'),
    'demandStudy':('提问洞察','behavior'), 'recallStudy':('召回研究','recall'),
    'sourceStudy':('信源研究','evidence'), 'snapshotCreate':('冻结监测快照','monitor'),
    'publishBooks':('编制研究分册','editions'), 'report':('生成本地数据报告','editions'), 'brandStudy':('品牌研究','brand'),
    'competeStudy':('竞争研究','roles'), 'strategyRun':('优化策略','strategy'),
    'researchTask':('组合研究','inquiry'), 'deliveryBuild':('首报写作与独立审读','editions'),
    'content':('保存待核图文草稿','library'),'special':('生成专项实验方案','special')}
INSTRUCTION="""
委托生成正式提问洞察、搜索洞察、GEO 总体策略报告或双册时，计划最后一步只用 publishBooks，books 指定 insight 或 strategy 或两者。已有完整采集直接使用这一项。无首答则先计划仿真、保存题单与单独确认采集。deliveryBuild 仅供明确要求的简短首报，report 仅供本地计数。
你可以读取已有证据、解释计数差异、提出可逐步确认的项目计划。明确要求做研究、出题、采集或报告时调用 plan_project。
复用已有材料与原答，围绕本次目标选择必要步骤。用户明确只读时不要提出写入，不访问外部网站，不执行任何操作。
指定问题按原文登记 manual。仿真使用 questions、simSave。只要看题时到题单即止。要采集才列 start。
判读、研究、创作、监测和编制可独立安排。重要决定和外部请求等用户在卡片确认。不要声称已启动、已采集或已签发。
"""
def tools():
    def tool(name,desc,fields,required):
        return dict(type='function',function=dict(name=name,description=desc,
            parameters=dict(type='object',properties=fields,required=required,additionalProperties=False)))
    return [tool('research_status','读取本项目任务和证据计数',{},[]),
            tool('plan_project','仅拟定步骤及预算，专业页和计划卡共用输入',
                dict(goal=dict(type='string'),books=dict(type='array',items=dict(type='string',enum=['insight','strategy'])),steps=dict(type='array',items=dict(type='string',enum=list(STEPS))),
                     use=dict(type='string',enum=['指定','求推荐','比较','核实','售后','操作','询价']),
                     texts=dict(type='array',items=dict(type='string'),description='用户指定的逐条原问'),
                     count=dict(type='integer',minimum=5,maximum=40,description='每家仿真题量')),
                ['goal','steps'])]


def inspect(s):
    return dict(brand=s['brand'],profile=s['profileRev'],status=s['status'],observations=len(s['answers']),
                counts=s.get('counts',[])[-4:],batches=len(s['manifests']),adopted=s.get('blackboard',{}).get('heads',{}),
                last=s.get('plans',[])[-1:])


def propose(w,p,args,chat,model,message,selection=''):
    actions=args['steps']
    goal=w.suite.line(args,'goal',400,True)
    checked(isinstance(actions,list) and 1<=len(actions)<=15 and all(x in STEPS for x in actions),'计划步骤无效')
    count=int(args.get('count',12))
    checked(5<=count<=40,'请核对题数')
    with w.lock,w.db(True) as c:
        s=w.get(c,p.name)
        scope.request(s,selection)
        books=briefing.requested(message) or args.get('books') or ['insight']
        if 'publishBooks' in actions:
            checked(isinstance(books,list) and 1<=len(books)<=2 and all(x in ('insight','strategy') for x in books)
                    and len(set(books))==len(books),'请指定待编制的分册')
            if not scope.current(s) and not any(a in actions for a in ('questions','start','manual','simSave')):
                if not s['manifests'] or s['manifests'][-1].get('started'):
                    actions=([] if s['pool'] else ['questions'])+['simSave','start']+actions
                else:
                    actions=['start']+actions
        texts=args.get('texts',[])
        if 'manual' in actions:
            checked(isinstance(texts,list) and 1<=len(texts)<=60 and all(isinstance(t,str) and t in message for t in texts),'指定原问必须逐字来自用户')
        plan=dict(id=w.uid('work'),chat=chat,at=now(),model=model,goal=goal,selection=selection,
                  steps=[dict(action=x,title=STEPS[x][0],page=STEPS[x][1],state='待确认') for x in actions],
                  texts=texts,use=args.get('use','指定'),count=count,index=0,state='待确认',history=[],profile=s['profileRev'])
        if 'publishBooks' in actions:
            steps=[r for r in plan['steps'] if r['action']!='publishBooks']
            for book in books:
                steps.append(dict(action='publishBooks',book=book,page='editions',state='待确认',
                                  title='生成'+briefing.flow.VOLUMES[book]))
            plan['steps']=steps
        if 'start' in actions and not set(actions[:actions.index('start')])&{'manual','simSave'}:
            if s['manifests'] and not s['manifests'][-1].get('started'):
                plan['manifest']=s['manifests'][-1]['id']
        s.setdefault('plans',[]).append(plan)
        s['rev']+=1
        w.save(c,s,'工作台拟定计划 · '+goal)
        return dict(project=s['id'],id=plan['id'],actions=actions,goal=goal,status='等待人工确认，未发出请求')


def payload(w,s,plan):
    if plan['index']>=len(plan['steps']):
        return None
    step=plan['steps'][plan['index']]
    a=step['action']
    args=dict(action=a,calls=0,selection=plan.get('selection',''))
    if plan.get('commission') and a in ('framePairs','checkPages','simSave'):return args
    if plan.get('commission') and a=='repeatSet':
        ids=commission.repeats(s,plan)
        return dict(args,ids=ids,previous={k:0 for k in ids},calls=len(ids),confirmed=True)
    if a=='manual':
        args.update(texts=plan['texts'],use=plan.get('use','指定'),models=s['models'])
    elif a=='discover':
        args.update(calls=1,web=False)
    elif a=='questions' and not s['raw']:
        args.update(calls=7,count=plan['count'],questionMode='research-v1')
    elif a=='simSave' and s['pool']:
        cfg=w.simulation.initial(s)
        _,m=w.simulation.prepare(w,s,dict(config=cfg))
        args.update(config=cfg,expected=m['simulationHash'])
    elif a=='start' and plan.get('manifest'):
        e=w.ps.collection_preview(s,collection.plan(s,plan['manifest']))
        args.update(manifest=e['manifest'],calls=e['calls'],seal=e['seal'],confirmed=True)
    elif a in ('demandStudy','recallStudy','sourceStudy','review','snapshotCreate','report','countEvidence',
              'brandStudy','competeStudy','researchTask','strategyRun','deliveryBuild','publishBooks','special','content'):
        selected=scope.define(s,dict(batches={plan['wave']:'primary'},originalProfile=True)) if plan.get('wave') else scope.current(s)
        ids=selected['groups']['primary'] if selected else []
        if not ids and a not in ('content','brandStudy'):
            return None
        args['evidenceSeal']=(selected or {}).get('id','')
        if a=='publishBooks':
            books=plan.get('commission',{}).get('books') or [step['book']]
            return briefing.brief(w,s,dict(plan,books=books),selected)
        if a=='researchTask':
            args.update(module='roles+evidence',mode='local',confirmed=True,focus=plan['goal'][:300])
        elif a=='strategyRun':
            args.update(module='strategy',refs={},goal=plan['goal'])
        elif a=='deliveryBuild':
            args.update(kind='edition',mode='first',topics=['query','find','identity'],calls=2,confirmed=True,
                        pages=9,writer=s['models'][0],judge=s['models'][1],retrieval='off',focus=plan['goal'][:240])
        elif a=='content':
            args.update(action='planCopy',title=plan['goal'][:75])
        elif a=='special':
            args.update(action='labPlan',category=s.get('products') or s['brand'],expected=plan['goal'],random=0,target=1,pages=0)
        if a=='countEvidence':
            args.update(ids=ids)
        elif a=='review':
            n=sum(not s['answers'][k]['reviewed'] and 'suggested' not in s['answers'][k] for k in ids)
            if not n:
                return None
            args.update(calls=(n+2)//3)
        elif a=='report':
            args.update(offline=True)
    else:
        return None
    return args


def find(s,key):
    return checked(next((x for x in s.get('plans',[]) if x['id']==key),None),'未找到本项目计划')


def products(s):
    """Authoritative IDs for professional-page handoffs."""
    take=lambda k:[x['id'] for x in s.get(k,[])]
    return dict(manual=[m['id'] for m in s['manifests'] if not m.get('started')],
        simSave=[m['id'] for m in s['manifests'] if m.get('simulation') and not m.get('started')],
        start=[m['id'] for m in s['manifests'] if w_complete(s,m)],report=take('reports'),
        publishBooks=take('readings'),deliveryBuild=[x['id'] for x in s.get('editions',[]) if x.get('review')]+take('reports'),
        countEvidence=take('counts'),brandStudy=take('brandStudies'),competeStudy=take('competitions'),
        recallStudy=take('recallStudies'),demandStudy=take('demandRuns'),sourceStudy=take('sourceStudies'),
        strategyRun=[k for k,v in s.get('blackboard',{}).get('versions',{}).items() if v['module']=='strategy' and v['state']=='已完成'],
        special=[x['plan']['id'] for x in s.get('labs',[])],researchTask=take('researchRuns'),
        snapshotCreate=[x['id'] for x in s.get('outputCatalog',[]) if x['kind']=='监测'],
        content=[x['id'] for x in s.get('outputCatalog',[]) if x['kind']=='作品'],
        questions=[str(s['working'])] if s['pool'] else [],discover=[str(s['profileRev'])] if s.get('lines') else [],
        review=[k for k,x in s['answers'].items() if x['reviewed'] or x.get('suggested')])


def w_complete(s,m):
    return m.get('started') and m['calls']==sum(a.get('batchId')==m['id'] and a['kind']=='collect' for a in s['answers'].values())


def sync(s):
    for plan in s.get('plans',[]):
        if plan['state']!='执行中':continue
        step=plan['steps'][plan['index']]
        jobs=[x for x in s['cells'] if x.get('grant') in step.get('grants',[step.get('grant')])]
        if any(x['state'] in ('running','queued','unknown') for x in jobs):continue
        if any(x['state'] in ('failed','blocked','cancelled') and not x.get('replaced') and not x.get('omittedBeforeSampling') for x in jobs):
            step['state']=plan['state']='需处理'
            if plan.pop('mandate',None) or plan.get('reportCap'):
                plan['warning']=next((x['error'] for x in jobs if x.get('error')),'本轮未完成')
            plan.pop('approval',None)
        else:
            step['outputs']=[x['id'] for x in jobs if x['state']=='done']
            if step['action']=='start':
                step['outputs']=[step['inputs']['manifest']]
                plan['wave']=step['inputs']['manifest']
                plan['selection']=''
            if step['action']=='publishBooks':
                step['outputs']=[x['reportId'] for x in jobs if x.get('reportId')]
                if len(step['outputs'])!=len(step['inputs']['books']):
                    step['state']=plan['state']='需处理'
                    plan.pop('approval',None)
                    continue
            if step['action']=='deliveryBuild':
                step['outputs']=list(dict.fromkeys(x['edition'] for x in jobs))
            finish(plan,step)


def finish(plan,step,state='完成'):
    step.update(state=state,ended=now())
    plan['index']+=1
    if plan['index']==len(plan['steps']):plan.pop('mandate',None)
    if not any(x['position']==plan['index'] for x in plan.get('approval',{}).get('rows',[])):plan.pop('approval',None)
    plan['state']=('已完成' if all(x['state']=='完成' for x in plan['steps']) else '结束 · 有跳过项') if plan['index']==len(plan['steps']) else '待确认'


def preview(w,s,plan):
    cfg=plan.get('commission')
    if cfg:
        if plan['index'] or not commission.matches(s,plan):return
        return dict(calls=cfg['cap'],models=cfg['models'],hash=digest([s['id'],plan['id'],cfg,plan['goal'],s['profileRev']]),action='commission')
    args=payload(w,s,plan)
    if not args:return
    reserve=3 if args.get('kind')=='volumes' and any(m.get('fieldDesign') for m in s['manifests']) else 0
    return dict(calls=args['calls']+reserve,reserve=reserve,publication=dict(books=args['books'],run=args['run'],pages=args['pages'],retrieval=args['retrieval']) if args.get('kind')=='volumes' else None,hash=digest([args,s['profileRev'],plan['index'],reserve]),
                manifest=args.get('manifest'),scope=args.get('evidenceSeal',''),action=args['action'],
                models=args.get('models') or [x for x in (args.get('writer'),args.get('judge')) if x])


AUTO={'review','countEvidence','brandStudy','demandStudy','recallStudy','competeStudy','sourceStudy',
      'researchTask','strategyRun','snapshotCreate','report','deliveryBuild'}


def series(w,s,plan):
    rows=[]
    for i in range(plan['index'],len(plan['steps'])):
        row=plan['steps'][i]
        if row['action'] not in AUTO:break
        data=preview(w,s,dict(plan,index=i))
        if not data:break
        rows.append(dict(position=i,title=row['title'],**data))
        if row['action'] in ('review','deliveryBuild'):break
    return rows


def choices(s,step):
    if step['action']=='publishBooks':
        title=briefing.flow.VOLUMES[step['book']].replace(' ','')
        return [x['id'] for x in s.get('readings',[]) if x.get('standard','').replace(' ','')==title]
    return products(s).get(step['action'],[])


def show(w,s):
    for plan in s.get('plans',[]):
        plan['used']=sum(bool(j.get('attempt'))+len(j.get('failures',[])) for j in s['cells'] if j.get('planId')==plan['id'] and not j.get('local'))
        if plan['index']>=len(plan['steps']):continue
        step=plan['steps'][plan['index']]
        plan['choices']=[] if plan.get('commission') else choices(s,step)
        if plan['state']=='执行中':
            running=[j for j in s['cells'] if j.get('grant') in step.get('grants',[]) and not j.get('replaced')]
            plan['progress']=dict(total=len(running),done=sum(j['state']=='done' for j in running))
        if plan['state']=='需处理' and plan.get('commission'):
            plan['preview']=commission.recovery(s,plan)
        if plan['state']!='待确认':continue
        try:
            local=dict(s)
            scope.request(local,plan['selection'])
            q=preview(w,local,plan)
            if q:
                plan['preview']=q
                plan['chain']=series(w,local,plan)
        except (KeyError,ValueError,TypeError) as error:
            plan['warning']=str(error)[:120]


def run(w,c,p,s,b,automatic=False):
    plan=find(s,b['plan'])
    i=plan['index']
    checked(i==b.get('position') and i<len(plan['steps']),'计划已变更')
    step=plan['steps'][i]
    op=b['action']
    if op=='runStep' and plan.get('commission') and plan['state']=='需处理':
        return commission.resume(w,c,p,s,plan,b)
    if op=='takeOver':
        plan.pop('mandate',None)
        if plan['state']=='执行中':
            w.change(c,p,s,dict(action='pause'))
        plan.pop('approval',None)
        plan.update(state='已接管')
    elif op=='continuePlan':
        checked(not plan.get('commission'),'自动报告接管后请使用专业页继续')
        checked(plan['state'] in ('已接管','需处理','待确认'),'请等待运行结束')
        w.guard_wave(s)
        reason=w.suite.line(b,'reason',300,True)
        plan.pop('approval',None)
        if b.get('skip') is True:
            finish(plan,step,'跳过')
        else:
            key=b.get('output')
            s['outputCatalog']=w.ps.outputs.list_for(w,c,p,s)
            checked(key in choices(s,step),'请关联对应的实际成果，或明确跳过')
            if step['action'] in ('manual','simSave'):plan['manifest']=key
            if step['action']=='start':plan.update(wave=key,selection='')
            step.update(outputs=[key])
            finish(plan,step)
        step.update(handoff=reason,actor=s['_actor'])
    else:
        checked(plan['state']=='待确认','此步骤已处理')
        scope.request(s,plan['selection'])
        args=payload(w,s,plan)
        if automatic:
            commission.guard(s,plan)
            checked(args and plan['mandate']['actor']==s['_actor'],'自动步骤缺少输入或授权')
        else:
            q=preview(w,s,plan)
            checked(q and args and b.get('confirmed') is True and b.get('hash')==q['hash'],'预算或输入变化，请重新确认')
            if plan.get('commission'):
                checked(i==0 and not b.get('chain'),'仅可确认全程预算')
                commission.approve(s,plan,s['_actor'])
            elif q.get('reserve'):
                plan.update(reportCap=q['calls'],until=time.time()+86400)
        if b.get('chain'):
            rows=series(w,s,plan)
            checked(rows and b['chain']==rows,'连续授权的动作或额度已变化')
            plan['approval']=dict(rows=rows,actor=s['_actor'],expires=time.time()+86400,cap=sum(x['calls'] for x in rows))
        before=len(s['grants'])
        old=len(s['cells'])
        s['_plan']=plan['id']
        if plan.get('wave') and args.get('evidenceSeal'):
            scope.select(c,s,dict(batches={plan['wave']:'primary'},originalProfile=True))
        if plan.get('commission') and step['action'] in ('framePairs','checkPages','simSave'):
            commission.custom(w,s,plan,step)
        else:
            w.ps.reduce(w,c,p,s,args)
        step.update(inputs=args,actor=s['_actor'],started=now())
        if step['action'] in ('manual','simSave'):
            plan['manifest']=s['manifests'][-1]['id']
        if len(s['grants'])>before:
            for job in s['cells'][old:]:
                job['planId']=plan['id']
                if step['action']=='repeatSet':job['batch']=0
            if plan.get('commission'):
                checked(commission.pending(s,plan)+len(plan.get('retries',[]))<=plan['commission']['cap'],'本步骤超出总授权')
            step.update(grant=s['taskId'],grants=[s['taskId']],state='执行中')
            plan['state']='执行中'
        else:
            s['outputCatalog']=w.ps.outputs.list_for(w,c,p,s)
            step['outputs']=[plan['manifest']] if step['action']=='simSave' else products(s).get(step['action'],[])[-1:]
            finish(plan,step)
    plan['history'].append(dict(actor=s['_actor'],at=now(),action=op,position=i))


def follow(w,p):
    """Resume only the exact operations authorized by the human. Stop at any changed input."""
    commission.advance(w,p)
    while True:
        with w.db() as c:
            s=w.get(c,p.name)
        if s['status'] in w.ACTIVE:return
        plan=next((x for x in s.get('plans',[]) if x.get('approval') and x['state']=='待确认'
                   and any(r['position']==x['index'] for r in x['approval']['rows'])),None)
        if not plan:return
        grant=plan['approval']
        row=next(r for r in grant['rows'] if r['position']==plan['index'])
        if grant['expires']<time.time():return
        try:
            w.ps.execute(w,p,dict(action='runStep',position=plan['index'],plan=plan['id'],rev=s['rev'],
                        confirmed=True,key=w.uid('auto'),hash=row['hash']),grant['actor'])
        except (ValueError,w.Conflict,KeyError):
            return

