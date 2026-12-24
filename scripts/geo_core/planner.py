"""Model output can only propose a plan. Only a human command runs a priced step."""
from .study import checked, digest, now, dump
from . import evidence_scope as scope

STEPS={
    'discover':('梳理业务','scope'), 'questions':('仿真、归纳与复核','pool'), 'manual':('登记指定问题','pool'),
    'simSave':('预演并保存仿真题单','pool'), 'start':('查看题单并采集','sample'),
    'review':('判读首答','answer'), 'countEvidence':('保存证据计数','answer'),
    'demandStudy':('提问洞察','behavior'), 'recallStudy':('召回研究','recall'),
    'sourceStudy':('信源研究','evidence'), 'snapshotCreate':('冻结监测快照','monitor'),
    'report':('编制提问洞察首报','editions'), 'brandStudy':('品牌研究','brand'),
    'competeStudy':('竞争研究','roles'), 'strategyRun':('优化策略','strategy'),
    'researchTask':('组合研究','inquiry'), 'deliveryBuild':('编制与审读','editions'),
    'content':('创作与核验','library'),'special':('专项研究','special')}
INSTRUCTION="""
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
                dict(goal=dict(type='string'),steps=dict(type='array',items=dict(type='string',enum=list(STEPS))),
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
        texts=args.get('texts',[])
        if 'manual' in actions:
            checked(isinstance(texts,list) and 1<=len(texts)<=60 and all(isinstance(t,str) and t in message for t in texts),'指定原问必须逐字来自用户')
        plan=dict(id=w.uid('work'),chat=chat,at=now(),model=model,goal=goal,selection=selection,
                  steps=[dict(action=x,title=STEPS[x][0],page=STEPS[x][1],state='待确认') for x in actions],
                  texts=texts,count=count,index=0,state='待确认',history=[],profile=s['profileRev'])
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
    if a=='manual':
        args.update(texts=plan['texts'],models=s['models'])
    elif a=='discover':
        args.update(calls=1,web=False)
    elif a=='questions' and not s['raw']:
        args.update(calls=7,count=plan['count'],questionMode='research-v1')
    elif a=='simSave' and s['pool']:
        cfg=w.simulation.initial(s)
        _,m=w.simulation.prepare(w,s,dict(config=cfg))
        args.update(config=cfg,expected=m['simulationHash'])
    elif a=='start' and s['manifests'] and not s['manifests'][-1].get('started'):
        e=w.ps.collection_preview(s,s['manifests'][-1])
        args.update(manifest=e['manifest'],calls=e['calls'],seal=e['seal'],confirmed=True)
    elif a in ('demandStudy','recallStudy','sourceStudy','review','snapshotCreate','report','countEvidence') and s['answers']:
        selected=scope.current(s)
        ids=selected['groups']['primary']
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


def sync(s):
    for plan in s.get('plans',[]):
        if plan['state']!='执行中':
            continue
        step=plan['steps'][plan['index']]
        jobs=[x for x in s['cells'] if x.get('grant')==step.get('grant')]
        if any(x['state'] in ('running','queued','unknown') for x in jobs):
            continue
        if any(x['state'] in ('failed','blocked','cancelled') and not x.get('replaced') for x in jobs):
            step['state']=plan['state']='需处理'
        else:
            finish(plan,step)


def finish(plan,step):
    step.update(state='完成',ended=now())
    plan['index']+=1
    plan['state']='已完成' if plan['index']==len(plan['steps']) else '待确认'


def show(w,s):
    for plan in s.get('plans',[]):
        if plan['state']!='待确认':
            continue
        try:
            local=dict(s)
            scope.request(local,plan['selection'])
            args=payload(w,local,plan)
            if args:
                plan['preview']=dict(calls=args['calls'],hash=digest([args,s['profileRev'],plan['index']]))
        except (KeyError,ValueError,TypeError):
            continue


def run(w,c,p,s,b):
    plan=find(s,b['plan'])
    checked(plan['index']==b.get('position') and plan['state']!='已完成','计划已变更')
    step=plan['steps'][plan['index']]
    if b['action']=='takeOver':
        if plan['state']=='执行中':
            w.change(c,p,s,dict(action='pause'))
        plan.update(state='已接管')
    elif b['action']=='continuePlan':
        checked(plan['state'] in ('已接管','需处理','待确认'),'请等待运行结束')
        w.guard_wave(s)
        checked(w.suite.line(b,'reason',200,True),'请说明专业页的调整')
        step.update(handoff=b['reason'])
        finish(plan,step)
    else:
        checked(plan['state']=='待确认','此步骤已处理')
        scope.request(s,plan['selection'])
        args=payload(w,s,plan)
        checked(args and b.get('confirmed') is True and b.get('hash')==digest([args,s['profileRev'],plan['index']]),'预算或输入变化，请重新确认')
        before=len(s['grants'])
        w.ps.reduce(w,c,p,s,args)
        step.update(inputs=args,actor=s['_actor'],started=now())
        if len(s['grants'])>before:
            step.update(grant=s['taskId'],state='执行中')
            plan['state']='执行中'
        else:
            finish(plan,step)
    plan['history'].append(dict(actor=s['_actor'],at=now(),action=b['action'],position=b['position']))
