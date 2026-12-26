"""Publication contract. Research supplies a sealed run, never a report draft.
One editorial plan feeds two independent agents. The reviewer owns both passes.
"""
from ..agents import catalog, routes
from ..study import checked, digest, now

VERSION='report-4a-v1'
LAYOUT='report-4a'
FLASH='deepseek/deepseek-flash'
STEPS = catalog.REPORT_STEPS
ROLES = {role: routes.AGENTS['reports.' + role].name
         for role, _, _ in STEPS.values() if role != 'engine'}
JOBS=tuple(STEPS)
ITERATION=('geoRevise','geoCompare')


def preferred(g,s):
    if FLASH in s.get('models',[]):
        try:
            g.model_route(FLASH)
            return FLASH
        except (ValueError,AttributeError):
            pass
    return ''


def reading_mode(s):
    return bool(s.get('v6') and s.get('reportStyle','whitepaper')=='whitepaper')


def options(g,s):
    from ..design import visual_review
    flash=preferred(g,s)
    return dict(version=VERSION,readingMode=reading_mode(s),iterationCalls=len(ITERATION) if flash and not reading_mode(s) else 0,creative=flash,effort='max' if flash else '',
                vision=flash or (g.VISION_MODEL if visual_review.enabled(g) else ''))


def request(g,payload,log):
    """One Flash route for report text and proofs. Never persist reasoning_content."""
    route=g.model_route(FLASH)
    # The API bills actual use. Reasoning and the final response share this ceiling.
    phase=log.get('phase')
    ceiling=131072 if phase=='chapterReview' or log.get('role')=='design' else (
        98304 if log.get('role')=='content' else 65536)
    limit=max(payload['max_tokens'],ceiling)
    payload=dict(payload,model=route['model'],thinking={'type':'enabled'},
                 reasoning_effort='max',max_tokens=limit)
    payload.pop('temperature',None)
    log.update(thinking='enabled',effort='max',limit=limit)
    data=g.provider_post(route['base']+'/chat/completions',route['key'],payload,timeout=1200)
    finish=data['choices'][0].get('finish_reason')
    log.update(providerModel=data.get('model'),usage=data.get('usage'),finish=finish)
    checked(finish!='length','思考与正文合计超过本轮输出预算，请缩小编制范围')
    return data


def models(g,s,cfg):
    opts=options(g,s)
    creative=opts['creative'] or cfg['writer']
    return dict(editor=creative,content=cfg['writer'],design=creative,
                review=cfg['judge'],vision=opts['vision'],effort=opts['effort'])


def key(j):
    return j.get('coverDraft') or j['run']+j['book']


def remaining(d,vision):
    loop=bool(d.get('loop') or vision==FLASH) and not d.get('visualVerdict') and not d.get('readingMode')
    return [k for k,(_,field,_) in STEPS.items() if (k not in ITERATION or loop)
            if k!='geoPrint' and (k!='geoTaste' or vision) and not d.get(field)]


def enqueue(w,s,run,book,cfg):
    from ..evidence import vl_search as vl
    route=models(w.G,s,cfg)
    d=s.setdefault('geoDrafts',{}).setdefault(run+book,{})
    checked(not d or d.get('version')==VERSION,'请用新研究版本重新编制')
    if d and 'chartShare' not in d['delivery'] and cfg.get('chartShare')==25:
        cfg={k:v for k,v in cfg.items() if k!='chartShare'}
    checked(not d or d['delivery']==cfg,'该分册有未完成底稿，请恢复编制参数')
    if not d:
        d.update(version=VERSION,delivery=cfg,route=route,at=now(),trace={},readingMode=reading_mode(s))
    checked(d['route']==route,'编制期间模型配置已变，请重新核对')
    jobs=[]
    if not d.get('readingMode') and route['design']==route['vision']==FLASH and not d.get('visualVerdict'):d['loop']=True
    for k in remaining(d,route['vision']):
        role=STEPS[k][0]
        if k=='geoWrite':
            jobs.extend(vl.jobs(w,d.get('plan',{}),cfg['retrieval'],run=run,book=book))
        jobs.append(w.make(k,run=run,book=book,role=role,
                           model=route['vision' if k=='geoTaste' else role],
                           **({'retrieval':cfg['retrieval']} if k=='geoWrite' else {})))
    return jobs


def blocked(s,j):
    if not any(x['id']==j['run'] for x in s.get('researchRuns',[])):return True
    d=s.get('geoDrafts',{}).get(key(j),{})
    required=STEPS[j['kind']][2]
    if j['kind'] in ('geoTaste','geoPrint') and d.get('loop'):
        required+=('selection',)
    if j['kind']=='geoPrint' and (d.get('route',{}).get('vision') or any(x['kind']=='geoTaste' and x.get('grant')==j.get('grant') and x.get('book')==j['book'] for x in s.get('cells',[]))):
        required+=('visualVerdict',)
    return any(not d.get(field) for field in required)


def editorial(raw,keys,pages):
    checked(isinstance(raw,dict),'总编缺少编制方案')
    def line(x):
        checked(type(x) is str and 2<=len(x.strip())<=200,'总编须明确阅读目标、章节与设计任务')
        return x.strip()
    order=raw.get('order')
    checked(type(order) is list and all(type(k) is str for k in order)
            and sorted(order)==sorted(keys),'总编目录要完整覆盖所选研究方向')
    aims=raw.get('aims')
    checked(type(aims) is dict,'总编缺少各章问题')
    questions={k:line(aims.get(k)) for k in order}
    checked(len(set(questions.values()))==len(order),'每章须有独立的问题')
    return dict(pages=pages,order=order,aims=questions,
                thesis=line(raw.get('thesis')),visual=line(raw.get('visual')),
                reader=line(raw.get('reader')))


class Editor:
    @staticmethod
    def run(g,s,r,j,d,log):
        from ..research import research_agents
        return research_agents.make_plan(g,s,r,j,log,j['book'])


class Content:
    @staticmethod
    def run(g,s,r,j,d,log):
        from . import research_book
        return research_book.write(g,s,r,j,log,d['plan'])


class Design:
    @staticmethod
    def run(g,s,r,j,d,log):
        if j['kind'] in ITERATION:
            from ..design import design_loop
            return design_loop.run(g,s,r,j,d,log)
        from ..design import vector_plate
        brief=d['plan']['editorial']
        chapters={k:[brief['aims'][k],[]] for k in brief['order']}
        sibling='strategy' if j['book']=='insight' else 'insight'
        other=s.get('geoDrafts',{}).get(j['run']+sibling,{}).get('art',{})
        motifs=[p['subject'] for p in other.get('plates',{}).values()]
        if not motifs:
            motifs=next((v['artSubjects'] for v in s.get('readings',[]) if v.get('research')==j['run'] and
                         v.get('book')==sibling and v.get('artSubjects') and v.get('industryMatch')),[])
        if d.get('readingMode'):
            from ..design import study_art
            art=study_art.design(g,s,dict(j,editorial=brief),log)
        else:
            art=vector_plate.design(g,s,dict(j,editorial=brief,sibling=motifs),chapters,log)
        if j.get('coverDraft') and d.get('fixedCharts'):
            art.update(charts=d['fixedCharts'],chartSource='original')
        art['briefHash']=digest(brief)
        return art


class Review:
    @staticmethod
    def run(g,s,r,j,d,log):
        from . import book_review
        from ..design import visual_review
        if j['kind']=='geoProof':
            return book_review.review(g,s,r,dict(j,editorial=d['plan']['editorial'],chartArt=d['art']),d['text'],log)
        return visual_review.inspect(g,s,r,j,d,log)


class Engine:
    @staticmethod
    def render(s,r,book,d,preview=None):
        from ..layout import studio_layout
        from . import outputs
        checked(d.get('version')==VERSION and d['plan']['hash']==r['hash'],'编制方案与研究版本不符')
        checked(d['art'].get('plates') and d['art'].get('briefHash')==digest(d['plan']['editorial']),
                '设计稿与总编方案不符')
        checked(d['proof']['after']==digest(d['text']),'审校后正文发生变化')
        if preview is None and d.get('loop'):
            checked(d.get('selection',{}).get('selected')==d['art'].get('plateOrder'),'缺少校样取舍或图稿已变化')
        if preview is None and d['route']['vision']:
            checked(d.get('visualVerdict'),'缺少视觉审读记录')
        outputs.valid(s,r)
        snap,html,pdf=studio_layout.render(s,r,book,d,preview=preview)
        snap['layout']=LAYOUT
        quality=snap['quality']
        verdict=quality['aesthetics']
        passed=verdict['status']=='符合内部阈值'
        state='通过' if passed else '待复看'
        trace=d['trace']
        snap['pipeline']=dict(version=VERSION,book=book,models=d['route'],trace=trace,
            brief=d['plan']['editorial'],researchSeal=r['seal'],state=state,
            charts=quality['charts'],chartSource=d['art'].get('chartSource'),plan=d['plan'],issued=d['at'])
        quality['pipeline']=dict(version=VERSION,models=d['route'],state=state,
            thesis=d['plan']['editorial']['thesis'],charts=snap['pipeline']['charts'])
        if d.get('readingMode'):
            snap['pipeline']['readingMode']=True
            quality['pipeline']['readingMode']=True
        chosen=snap['artwork']['plates'][snap['artwork']['edition']]
        quality['pipeline']['concept']=chosen.get('rationale','')
        if d.get('selection'):
            snap['pipeline']['iteration']=d['selection']
            quality['pipeline']['iteration']=d['selection']['notes']
            quality['pipeline']['comparisonOrder']=d['selection']['order']
        if chosen.get('layers'):
            from ..design.generative import description
            quality['pipeline']['drawing']=description(chosen,snap['artwork'].get('coverMode'))
        if snap['artwork'].get('commission'):
            quality['pipeline']['commission']=snap['artwork']['commission']
        if d.get('sourceReport'):snap['reflowOf']=d['sourceReport']
        return snap,html,pdf


AGENTS={'editor':Editor,'content':Content,'design':Design,'review':Review}


def execute(g,s,r,j,log):
    d=s['geoDrafts'][key(j)]
    k=j['kind']
    role=STEPS[k][0]
    log.update(pipeline=VERSION,role=role,book=j['book'],researchSeal=r['seal'])
    if role=='engine':
        return Engine.render(s,r,j['book'],d)
    checked(j['model']==d['route']['vision' if k=='geoTaste' else role],'调用模型与编制方案不符')
    log['agent'] = routes.identity(routes.JOBS[k].role)
    return AGENTS[role].run(g,s,r,dict(j,delivery=d['delivery'],readingMode=bool(d.get('readingMode'))),d,log)


def accept(s,j,result):
    d=s['geoDrafts'][key(j)]
    k=j['kind']
    role,field,_=STEPS[k]
    if k=='geoProof':
        d.update(text=result['text'],proof=result['proof'])
    elif k=='geoCompare':
        d['art']=result['art']
        d[field]=result['audit']
    else:
        if k=='geoArt':
            from ..design import report_colors
            report_colors.install(s,result.pop('colorOptions',[]),j['model'])
        d[field]=result
    d['trace'][field]=dict(role=role,model=j['model'],job=j['id'],hash=digest(result))
    if j['model']==FLASH:
        d['trace'][field]['effort']='max'


def restore(snap):
    meta=snap.get('pipeline',{})
    checked(snap.get('layout')==LAYOUT and meta.get('version')==VERSION,'请用当前研究重新编制四角色版本')
    return dict(version=VERSION,readingMode=bool(meta.get('readingMode')),delivery=snap['delivery'],plan=meta['plan'],route=meta['models'],
                at=meta['issued'],trace=meta['trace'],selection=meta.get('iteration'),text=snap['article'],art=snap['artwork'],proof=snap['proof'])
