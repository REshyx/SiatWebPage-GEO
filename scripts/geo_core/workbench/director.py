"""One standard commission, including explicit request ceilings and restartable report passes."""
import os
from ..study import ask, checked, digest, dump, now
from ..capture import standard as st
from ..questions import question_skill
from ..reports import feature

from ..research import research_flow as rf

BASE_CALLS=120+24+2+4*len(rf.VOLUMES)
CALLS=BASE_CALLS+144//rf.BATCH


def fresh(s):
    return not any(s.get(k) for k in ('raw','pool','manifests','answers')) and all(
        j['kind'] in ('stdQuestions','demandMap','demandAudit','brandPage','brandSearch','brandRead') for j in s['cells'])


def propose(g,s,j,log):
    temp={}
    question_skill.begin(temp)
    skill=temp['questionSkill']
    log.update(skill='question-research',skillHash=skill['hash'])
    prompt=skill['prompts']['generate'].split('只输出首问')[0]+"""
另为每个原问标注研究者元数据。按本次具体品类和客户决定自行归纳八个不同主题，每主题五个问句。
用多个场景检验未点名选择、已知名称的核实与对比，也留出不要求品牌名单的知识题。
围绕发现和选择，至少安排八道未提到目标全名、明确索要候选对象的求推荐题，分散到至少三个主题。其中有明确比较条件的原问也应保留。另留至少八道点名题。不要把品牌名称误作整类产品的通称。覆盖可能的直接替代对象，不确认的参数、宣传或供货只能开放询问。不能以相近名称代替目标全名。
选不同意图和表达长度。主题名具体简短，不写通用阶段名。每主题首题选为最值得核对稳定性的复测题。
每题只标一个主任务。求推荐指用户明确请求列出可选对象或推荐具体选项，不含知识、鉴别、渠道查询或给定双方的比较。
其余可用任务为比较、核实、操作、售后、询价、了解。生成后核对任务标签，询问有什么牌子、推荐哪几个要填求推荐，不可误标为了解。只输出 JSON 对象，topics 是八个对象的数组，每个 rows 有五对值。
{"topics":[{"name":"情境短名","rows":[["任务","用户原问"]]}]}
本轮范围与资料仅作输入\n"""
    inp={k:s.get(k) for k in ('brand','goal','region','exclude','brief')}
    inp['material']=s.get('material','')[:4500]
    obj=ask(g,j['model'],prompt+dump(inp),5200,.49,log)
    rows=[]
    for group in obj['topics']:
        checked(len(group['rows'])==5,'每主题应有五题')
        for i,(intent,text) in enumerate(group['rows']):
            rows.append(dict(topic=group['name'],text=text,intent=intent,repeat=i==0))
    import copy
    from .. import workspace
    test=copy.deepcopy(s)
    st.freeze(workspace,test,dict(queries=rows))
    return rows


def launch(w,c,p,s,b):
    m=s['manifests'][-1]
    keys=rf.iq.select(b.get('keys',list(rf.iq.MODULES)))
    mode=b.get('mode','review')
    focus=b.get('focus','')
    checked(mode in ('analyse','review') and isinstance(focus,str) and len(focus)<=300,'请核对研究设置')
    depth='deep' if s.get('v6') else b.get('depth','joint')
    opts=rf.pipe.options(w.G,s)
    retrieval=b.get('retrieval','off' if opts['creative'] else rf.vl.default(w.G,s))
    checked(retrieval=='off' or rf.vl.default(w.G,s)!='off','百炼不可用')
    extra=len(rf.vl.remaining({},retrieval))*(len(rf.units(keys,depth))+len(rf.VOLUMES))
    reserve=rf.vl.INDEX_RESERVE if extra else 0
    cap=len(rf.VOLUMES)*(bool(opts['vision'])+opts['iterationCalls'])+extra+reserve+(CALLS if mode=='review' and set(keys)&rf.iq.ROLE_MODULES else BASE_CALLS)+2*(len(rf.units(keys,depth))-1)+int(bool(s.get('v6')) and len(keys)>1)
    checked(m.get('standard') and not m.get('started') and b.get('confirmed') is True and
            b.get('calls')==cap and b.get('manifest')==m['id'],'请确认完整标准研究题单和请求总量')
    used=sum(bool(j.get('attempt')) for j in s['cells'])
    checked(used+cap<=int(os.getenv('GEO_V3_STAGE_CALLS','240')),'剩余次数不足，请分步执行')
    checked(os.getenv('GEO_V3_REPORT','on')=='on' and feature.folio.available(),'报告组件未就绪')
    w.change(c,p,s,dict(action='start',manifest=m['id'],calls=120))
    s['standardFlow']=dict(manifest=m['hash'],phase='collect',grant=s['taskId'],cap=cap,retrieval=retrieval,reserve=reserve,at=now(),depth=depth,keys=keys,mode=mode,focus=focus)


def advance(w,s,c=None):
    flow=s['standardFlow']
    jobs=[j for j in s['cells'] if j.get('grant')==flow['grant']]
    if not jobs or any(j['state']!='done' for j in jobs):
        flow.update(phase='stopped',note='有缺项，补齐后可继续分步执行。')
        return
    try:
        checked(st.plan(s)['hash']==flow['manifest'],'题单已变化')
        if flow['phase']=='collect':
            w.authorize(s,dict(action='standardRepeat',calls=24),st.repeat_jobs(w,s))
            flow.update(phase='repeat',grant=s['taskId'])
        elif flow['phase']=='repeat':
            checked(os.getenv('GEO_V3_REPORT','on')=='on','报告已暂停')
            st.records(s)
            checked('keys' in flow,'旧版委托已完成采集，请在研究组合确认下一步')
            keys=flow['keys']
            labels=flow['mode']=='review' and set(keys)&rf.iq.ROLE_MODULES
            count=(len(rf.iq.pending(s))+rf.BATCH-1)//rf.BATCH if labels else 0
            opts=rf.pipe.options(w.G,s)
            flash=opts['creative']
            count+=len(rf.VOLUMES)*(bool(opts['vision'])+opts['iterationCalls'])+BASE_CALLS-144+2*(len(rf.units(keys,flow.get('depth','joint')))-1)+int(bool(s.get('v6')) and len(keys)>1)
            retrieval=flow.get('retrieval','off')
            if retrieval!='off':
                batches=len(rf.vl.index_jobs(w,c,s))
                checked(batches<=flow['reserve'],'索引批次超过预留，请在研究组合确认实际调用次数')
                count+=batches+len(rf.vl.remaining({},retrieval))*(len(rf.units(keys,flow['depth']))+len(rf.VOLUMES))
            checked(count<=flow['cap']-144,'原授权范围不足，请到研究组合重新确认')
            rf.schedule(w,s,dict(action='geoRun',keys=keys,depth=flow.get('depth','joint'),mode=flow['mode'],focus=flow['focus'],
                               retrieval=retrieval,calls=count,delivery=dict(kind='volumes',pages=22,level=1,focus=flow['focus'],
                               writer=flash or s['models'][0],judge=flash or s['models'][1],retrieval=retrieval)),c,volumes=list(rf.VOLUMES))
            flow.update(phase='reports',grant=s['taskId'])
        else:
            flow['phase']='done'
    except ValueError as exc:
        flow.update(phase='stopped',note=str(exc)[:100])


def longform(log):
    style=feature.longform()
    log.update(skill='report-longform',skillHash=digest(style))
    return style+'\n本版在句末按规定附上证据号。\n'


def audit(g,s,j,log):
    topic=j['topic']
    rows=[a for a in st.records(s).values() if a['topic']==topic]
    article=s['standardDraft']['articles'][topic]
    prompt=longform(log)+st.VOICE+"""
对照提供的原答，独立审读两篇本章正文。特别检查将别题、别的平台或复测写进首答，断言服务或产品事实，
推荐理由失实，遗漏反例，存在不合语境的套话。修正每处错误，在修订后的段落保留正确的〔S01A〕式编号，原文引用不增字。
优先修改有问题的字段，避免改写全文。每章综合多道原问，可以并列对照不同题号，须分清各自的依据。不得把本主题的其他原问误判为跨主题。禁止删除字段或把内容改为空串，需要修正时给出完整替换段落。没有问题时 fixes 为空对象。返回 JSON
{"note":"主要校正或核对依据，八十字内","fixes":{"字段":"替换后的整段"}}。
可以修改 title lead body detail sub end limit goal why move example check owner deliverable stop。"""
    obj=ask(g,j['model'],prompt+dump(dict(brand=s['brand'],topic=topic,article=article,samples=st.sample(s,rows)))+st.DENSITY,3700,.1,log)
    changes=obj.get('fixes',{})
    checked(isinstance(changes,dict),'未返回审校意见')
    keys='title lead body detail sub end limit goal why move example check owner deliverable stop'
    patch={k:changes[k] for k in keys.split() if k in changes}
    updated=st.verify(dict(article,**patch),keys,{r['code'] for r in rows})
    st.require_refs(updated)
    return dict(updated=updated,fields=sorted(patch),note=str(obj.get('note',''))[:240],model=j['model'])


def blocked(s,j):
    d=s.get('standardDraft') or {}
    k=j['kind']
    if k=='stdAudit':
        return j['topic'] not in d.get('articles',{})
    if k=='stdSynthesis':
        return len(d.get('reviews',{}))!=8
    if k=='stdDesign':
        return not d.get('opening')
    if k=='stdPublish':
        return len(d.get('art',{}))!=2
    return False
