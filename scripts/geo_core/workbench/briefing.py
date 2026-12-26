"""Resolve an explicit publication brief. No model may spend the user's budget."""
import re
from ..evidence import evidence_scope as scope
from ..research import inquiry, research_flow as flow
from ..evidence import vl_search as vl
from ..study import checked, digest

def requested(message):
    text=re.sub(r'\s+','',message)
    # Questions embedded in the research objective are not questions about operating the UI.
    trigger=re.search('生成|重做|重出|制作|编制|编写|产出|出具|写一|写两|做一|做两|出双册',text)
    if trigger and not re.search(r'怎么|如何|能否|可否|为什么|是否|[?？]',text[:trigger.start()]):
        text=re.sub(r'((?:报告|双册|两册)》?[，,。].*)',lambda m:re.sub('怎么|如何|为什么|能否|可否','',m[0]),text)
    if not re.search('生成|重做|重出|出一|出两|制作|编制|编写|产出|给我出|帮我出|出具|写一|写两|做一|做两|做份|出份|只出|出双册',text):
        return []
    if re.search('怎么|如何|为什么|能否|可否|先别|暂不|不要生成|不生成|只读|先看|不执行|先等|先确认|只要计划|首报|草稿|本地报|不调用|只分析|不出|不要出|不要做|不需要|只看|取消|不用|不做|专项报告|专题报告|不含|除了|不包括|不写|不要.*(策略|洞察)|示例|模板|排版修订|先采集|先出题|重新采集|补采|新采|重采|重新研究|[?？]',text):
        return []
    if not re.search('报告|双册|两册|两份|PDF|pdf',text):
        return []
    both=bool(re.search('双册|两册|提问报告(?:和|与|及|、)洞察报告',text))
    return [k for k,pattern in [('insight','提问洞察|搜索洞察|用户洞察|问句洞察|问题洞察'),('strategy','策略|战略报告')]
            if both or re.search(pattern,text)]

def direct(w,p,message,chat,model,selection):
    books=requested(message)
    if not books or len(message)>400:
        return
    with w.db() as c:
        s=w.get(c,p.name)
        scope.request(s,selection)
        new=not scope.current(s)
    from . import planner
    if new:
        if selection or re.search(r'不(?!带品牌|带项目名|点名|提品牌|同|确定)|禁止|仅用|只用|已有|限额|预算|只基于|指定|优先确认|先审|分步|[0-9一二三四五六七八九十百]+\s*(?:道|条|题|次|个问题|个平台)',message):
            return
        return planner.commission.proposal(w,p,message,chat,model,books)
    return planner.propose(w,p,dict(goal=message,steps=['publishBooks'],books=books),chat,model,message,selection)

def brief(w,s,plan,selected):
    # Do not contaminate the workbench view with the projected evidence rows.
    local=dict(s)
    if plan.get('wave'):
        local.update(activeScope=selected['id'],selections=[selected])
    scope.focus(local)
    checked(local.get('_scope',{}).get('id')==selected['id'],'请重新选择研究范围')
    from ..reports import assurance
    run=assurance.choose(local)
    split=bool(not run and local.get('fieldChecks') and (plan.get('commission') or {}).get('cap',0)>=100)
    with w.db() as c:
        idx=vl.status(c,w.G,local) if vl.default(w.G,local)=='rerank' else {}
    mode='off' if idx.get('warning') or re.search('本地检索|不重排',plan['goal']) else idx.get('default','off')
    if plan.get('commission'):
        from .commission import active_models
        models=active_models(plan)
    else:models=s['models']
    books=plan['books']
    rid=run['id'] if run else ''
    units=2 if split else 1
    jobs=0 if run else 2*units
    from ..reports import report_pipeline as pipe
    opts=pipe.options(w.G,local)
    flash=opts['creative']
    if flash:mode='off'
    extra=0 if run or mode=='off' else 2*units
    visual=bool(local.get('v6') and opts['vision'])
    for key in books:
        d=local.get('geoDrafts',{}).get(rid+key,{})
        jobs+=flow.book_cost(local,rid,key,opts['vision'] if visual else False)
        if not d.get('text'):
            extra+=len(vl.remaining(d.get('plan',{}),mode))
    price=jobs+extra+(idx.get('batches',0) if extra else 0)
    pages=re.search(r'(\d{1,2})\s*页',plan['goal'])
    target=re.search(r'图解页(?:占比|目标)?\s*(\d+)\s*[%％]',plan['goal'])
    share=int(target[1]) if target else s.get('bookSettings',{}).get(books[0],{}).get('chartShare',25)
    return dict(chartShare=share,perBookShare=not target,action='deliveryBuild',kind='volumes',books=books,autoResearch=not bool(run),run=rid,visualReview=visual,workbenchStudy=True,crossCheck=split,
                focus=plan['goal'][:300],pages=max(6,min(60,int(pages[1]))) if pages else (plan.get('commission') or {}).get('pages',22),
                confirmed=True,writer=flash or models[0],judge=flash or models[min(1,len(models)-1)],retrieval=mode,
                evidenceSeal=selected['id'],basis=inquiry.fingerprint(local),calls=price,
                selection=plan.get('selection',''),options=dict(books=books,run=rid))
