"""One project-scoped brief, with explicit authorizations for research and publication."""
from . import edition
from ..research import research_flow, research_tasks, specialist
from . import strategy_press
from ..study import checked

ACTIONS = ('deliverySave','deliveryBuild','deliveryResearch')


def settings(s,b):
    pages=b.get('pages')
    checked(type(pages) is int and 6<=pages<=60, '目标页数须为 6 至 60 的整数')
    kind=b.get('kind')
    checked(kind in ('strategy','edition','volumes','lab'), '请选择报告类型')
    focus=b.get('focus','')
    checked(isinstance(focus,str) and len(focus)<=500, '研究问题限 500 字')
    from .report_pipeline import FLASH
    flash=kind=='volumes' and FLASH in s['models']
    writer,judge=b.get('writer',FLASH if flash else None),b.get('judge',FLASH if flash else None)
    checked(writer in s['models'] and judge in s['models'] and
            (writer!=judge or len(s['models'])==1 or flash and writer==FLASH), '请为主笔和复核选择不同模型')
    method=b.get('retrieval','off')
    checked(method in ('off','rerank','dense','hybrid'), '检索方式无效')
    extra={}
    if kind=='volumes' and (s.get('v6') or 'chartShare' in b):
        target=b.get('chartShare',25)
        checked(type(target) is int and 0<=target<=50,'图解页目标须为 0 至 50 的整数百分比')
        extra['chartShare']=target
    return dict(**extra,kind=kind,pages=pages,level=0 if pages<=10 else 1 if pages<=23 else 2,
                focus=focus.strip(),writer=writer,judge=judge,retrieval=method)


def change(w,c,s,b):
    cfg=settings(s,b)
    options=b.get('options',{})
    checked(isinstance(options,dict),'编制选项格式有误')
    saved=s.setdefault('deliveryOptions',{})
    for key in ('run','lab','version','frame'):
        if key in options:
            checked(isinstance(options[key],str) and len(options[key])<=100,'无效的版本编号')
            saved[key]=options[key]
    for key in ('draftOnly','hold'):
        if key in options:
            saved[key]=options[key] is True
    if 'books' in options:
        books=options['books']
        checked(isinstance(books,list) and all(x in ('insight','strategy') for x in books),'分册选项无效')
        saved['books']=list(dict.fromkeys(books))
    s['delivery']=cfg
    if s.get('v6') and cfg['kind']=='volumes' and len(saved.get('books',[]))==1:
        from .report_pipeline import VERSION
        s.setdefault('bookSettings',{})[saved['books'][0]]=dict(cfg,policy=VERSION,run=saved.get('run',''))
    if b['action']=='deliverySave':
        return
    if b['action']=='deliveryResearch':
        return research_tasks.run(w,c,s,b,cfg['level'])
    checked(s['mode']=='live' and b.get('confirmed') is True and type(b.get('calls')) is int,
            '请确认本次编制上限')
    kind=cfg['kind']
    if s.get('v6'):checked(kind in ('volumes','lab'),'请用研究分册编制报告，或归档专项成果')
    args=dict(b,delivery=cfg,focus=cfg['focus'],retrieval=cfg['retrieval'])
    if kind=='strategy':
        checked(cfg['retrieval'] in ('off','rerank'), '总体策略支持本地检索或混合重排')
        return strategy_press.change(w,c,s,dict(args,action='strategyBook'))
    if kind=='edition':
        checked(len(cfg['focus'])<=240,'综合报告研究问题限 240 字')
        checked(not b.get('offline') or b['calls']==0, '数据草稿不需要授权调用')
        return edition.change(w,c,s,dict(args,action='edNew'))
    if kind=='lab':
        checked(b['calls']==0, '专项归档只使用已完成的结果')
        return specialist.change(w,c,s,dict(args,action='labPublish'))
    checked(b.get('books'), '请选择至少一册')
    if s.get('v6') and b.get('autoResearch') and not b.get('run'):
        from ..research import inquiry
        args.update(action='geoRun',mode='analyse',keys=list(inquiry.MODULES),depth='contrast' if b.get('crossCheck') else 'joint')
    return research_flow.schedule(w,s,args,c,volumes=b['books'])
