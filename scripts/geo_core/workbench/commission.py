"""Bounded, single or paired commissioning. Every step is recorded by the regular V6 worker."""
import math,os,re,time
from collections import Counter
from difflib import SequenceMatcher
from .. import study
from ..questions import question_skill as qs
from ..design import book_graphics as vg
from ..capture import collection
from ..study import checked,digest,dump
STEPS=[('discover','梳理业务与材料'),('questions','仿真、归纳与复核'),('framePairs','设计条件对照与补缺题'),
       ('simSave','按场景与缺口确定题量'),('start','跨平台采集首答'),('repeatSet','同题同平台复测'),
       ('review','判读首答与复测'),('checkPages','复核存疑角色并逐句核验公开原页'),('publishBooks','编制报告')]
JOBS=('fieldPairs','fieldPage','fieldAudit','fieldRole')
def size(s,book,message,paired=False):
    pages=re.search(r'(\d{1,2})\s*页',message)
    pages=max(6,min(60,int(pages[1]))) if pages else (25 if book=='strategy' else 22)
    m=len(s['models'])
    reach=sum(bool(s.get(k)) for k in ('products','region','store','competitors','matter'))
    richness=min(6,math.ceil(len(s.get('material') or '')/1200))
    # Structured briefs can be very compact after contact details and free text are stripped.
    fields={m.group(1) for m in re.finditer(r'(?m)^([a-z][a-z_]{2,})\s+\S',s.get('material') or '')}
    richness=max(richness,min(6,math.ceil(len(fields)/3)))
    weight=reach+richness+2*int(book=='strategy')+2*int(bool(re.search('深研|深度|全面|专题',message)))
    count=min(32,10+pages//3+weight)
    # The upper bound is a safety constraint. Actual n is selected AFTER classification.
    per=m+math.ceil(m/3)
    ceiling=min(360,int(os.getenv('GEO_V3_STAGE_CALLS','240')))
    pagesMax=min(24,10+pages//4+weight)
    from ..reports import report_pipeline as pipe
    proof_rounds=len(pipe.ITERATION)*(1+int(paired)) if pipe.FLASH in s['models'] else 0
    reserve=9+pagesMax+13+25+8+8*int(paired)+proof_rounds
    slots=min(180//m,(ceiling-reserve)//per,count*2+weight)
    checked(slots>=10,'当前项目执行上限无法容纳取证和复测，请改用分步计划')
    cap=min(ceiling,reserve+slots*per)
    return dict(cap=cap,slots=slots,pages=pages,count=count,maxPages=pagesMax,weight=weight,models=s['models'],
                profile=s['profileRev'],source=s.get('sourceHash',''),book=book,retries=8,nativeFallback=True)
def initial_document(w,p,s,message):
    # A proposal may name a single upload. Only the subsequent approval can save its text.
    if s['profileRev']!=1 or s.get('sourceCopies') or s.get('cells'):return None
    if not re.search(r'(?:根据|依据|参照|参考|结合|基于|使用|按|用)(?:已|我|刚|上传|提供|的|这份|项目|客户|所)*(?:PDF|文档|资料|材料|附件|文件|方案)',re.sub(r'\s+','',message),re.I):
        return None
    files=w.G.list_sources(p)
    if len(files)!=1 or files[0].get('status')!='ok':return None
    name=files[0]['name']
    if re.search('PDF',message,re.I) and not name.lower().endswith('.pdf'):return None
    try:return w.documents(p,dict(files=[name]))
    except ValueError:return None

def proposal(w,p,message,chat,model,book):
    from ..research.research_flow import VOLUMES
    books=book if isinstance(book,list) else [book]
    checked(1<=len(books)<=2 and len(set(books))==len(books) and set(books)<=set(VOLUMES),'核对报告类型')
    with w.lock,w.db(True) as c:
        s=w.get(c,p.name)
        if s['answers'] or s['manifests'] or s['raw'] or s['pool'] or s['status'] in w.ACTIVE:return
        doc=initial_document(w,p,s,message)
        cap=size(dict(s,**(doc or {})),'strategy' if 'strategy' in books else books[0],message,len(books)==2)
        if doc:
            cap['source']=s.get('sourceHash','')
            cap['attachment']=dict(name=doc['source'],chars=len(doc['sourceCopies'][0]['text']),sha=doc['sourceHash'])
        elif not s.get('sourceCopies') and w.G.list_sources(p):
            cap['unselected']=True
        cap.update(books=books,allowArkOmission=not bool(re.search('豆包|三家|三平台|全部平台|所有平台|全平台',message)))
        steps=[dict(action=k,title=name,page=page,state='待确认') for (k,name),page in
               zip(STEPS,('scope','pool','pool','pool','sample','sample','answer','evidence','editions'))]
        steps[-1].update(book=books[0],title='生成'+'和'.join(VOLUMES[k] for k in books))
        plan=dict(id=w.uid('work'),chat=chat,at=study.now(),model=model,goal=message,selection='',
                  steps=steps,texts=[],use='指定',count=cap['count'],index=0,state='待确认',history=[],
                  profile=s['profileRev'],commission=cap)
        s.setdefault('plans',[]).append(plan)
        s['rev']+=1
        w.save(c,s,'拟定报告研究预算')
        return dict(project=s['id'],id=plan['id'],goal=message,commission=True,status='待确认')
def matches(s,plan):
    cfg=plan['commission']
    return (cfg['profile']==s['profileRev'] and cfg['source']==s.get('sourceHash','') and cfg['models']==s['models']
            and [x['action'] for x in plan['steps']]==[k for k,_ in STEPS])
def guard(s,plan):
    checked(matches(s,plan),'档案或平台变化，原授权已停止')
    grant=plan.get('mandate')
    checked(grant and time.time()<grant['expires'] and grant['seal']==digest([s['id'],plan['id'],plan['goal'],plan['commission']]),
            '范围变化或授权已过期')
    checked(not s['manifests'] or all(m.get('commission')==plan['id'] for m in s['manifests']),'其他批次介入，停止自动编制')
    checked(not any(j.get('planId')!=plan['id'] for j in s['cells'][grant['start']:]),'其他研究任务介入，停止自动编制')

def one_change(factor):
    """Reject obvious bundled requirements even if inserted in a single span."""
    token=factor.strip(' ，,。？?!！')
    if not token or re.search(r'[、，,；;。]|而且|同时|并非|并且|并|且|又要|还要|还得|还需|以及|或者|或是|兼顾|外加|和|与|既.+又',token):return False
    axes=(r'预算|元|价格|便宜|收费|限价',r'今日|明天|当天|小时|天内|日内|加急|限时|次日',
          r'附近|周边|公里|产区|产地|区内|本地',r'开票|发票',r'免运|包邮',r'自提|上门|送货|配送|取送')
    return sum(bool(re.search(axis,token)) for axis in axes)<=1

def design(g,s,j,log):
    plan=j['brief']
    pool=[q for q in s['pool'] if q['id'] not in qs.excluded(s)]
    prompt="""你是抽样设计师。根据企业业务、报告目标和题池缺口，设计彼此独立的开放选择对照。返回 JSON
{"pairs":[{"topic":"具体场景","before":"用户问句的开头","factor":"只在第二题插入的一段限制","after":"同一个结尾"}],"gaps":[{"topic":"目标","text":"具体原问"}]}。
before+after 和 before+factor+after 必须都是语法通顺的自然第一问，均不出现目标品牌和竞品，不使用占位符，两问都要用户寻找可选品牌或商家。每组只改变一个条件，例如产区、送达期限、地理范围、预算或服务保障。至少第一组不加条件时只问大品类，加入条件后问更具体的选择。覆盖不同决策场景，差异与材料相关。生成七组备选短句。每组 factor 只能是一种约束，禁止使用并、且、与等连接多个要求，禁止同时改变地域与时间、价格与成分等不同维度。先给一组与研究对象最相关的地域或产区条件对照，如材料未说明地点则用消费者能表达的品类细分条件。不得暗示品牌具备未经核实的条件。gaps 用四到八题补足题池中缺少的决策、实际成交、横向比较和点名核对情境，避免无关科普，不杜撰事实，不泄露资料内容和个人信息。"""
    from ..reports import business_case
    if business_case.sectors(s):
        prompt+=business_case.advise(s)+'只用单一限制放在句中，不得在问号后追加限定语。每组对照要对应不同决策。'
    prompt+="""
每组用不同的自然口语问法。找本地服务或场地时，两问都要有合适的城市或商圈，不要无地域全国泛搜。限制词嵌在名词前或紧接动词，after 至少留下一个实词，不得仅剩问号，不在完整问句后堆定语。拼好后逐句检查语法。避免“有哪些可选商家或项目可以了解”“交易单位”等研究术语。若研究的是一个具体对象，首组用真实场景保留关键规格和用途，仅增减一个能影响选择的限制。
在顶层另给 anchors 数组，逐字摘取业务简述中区分本次具体对象和近似对象的二至四个短语，例如楼层、型号、规模或交付状态，不能摘出商家名、联系方式或内部信息。没有则给空数组。gaps 前两条务必分别从不知道品牌的人和已听说品牌的人出发。第一条在当地按核心条件找选择，第二条点名核实具体对象是否存在或可用，尽可能用上述短语原词。其余问题检查名称混淆、业务边界和证据缺口。不得把假设写成事实。"""
    obj=study.ask(g,j['model'],prompt+dump([s['brand'],s['brief'],plan,[r['text'][:75] for r in pool][:105]]),3200,.25,log)
    seen=set()
    def safe(q):
        return 8<=len(q)<=94 and not re.search(r'http|[<>@{}]|\d{8}|[\r\n]',q) and qs.norm(q) not in seen
    # Only use short, verbatim phrases from the approved business summary.
    tags=obj.get('anchors')
    anchors=list(dict.fromkeys(t.strip() for t in tags if isinstance(t,str) and 2<=len(t.strip())<=16
        and t.strip() in s['brief'] and not study.named(s,t) and not re.search(r'[<>@{}]|\d{7}|[，。；]',t)))[:4] if isinstance(tags,list) else []
    add=[]
    endings=set()
    for row in obj.get('pairs',[]):
        if not isinstance(row,dict):continue
        pre,factor,post=[str(row.get(x,'')).strip() for x in ['before','factor','after']]
        a,b=pre+post,pre+factor+post
        if not one_change(factor) or factor.strip('，,。 ') in a:continue
        if not (1<=len(factor)<=24 and safe(a) and safe(b) and qs.norm(a)!=qs.norm(b)):continue
        if study.named(s,a) or study.named(s,b) or not re.search('哪|推荐|有什|有没有|怎么选|谁家|有没|值得',a):continue
        if len(post)>10 and post in endings and len(add)>=4:continue
        endings.add(post)
        for q in (a,b):
            add.append(dict(text=q,intent=str(row.get('topic') or '场景对照')[:24],factor=factor,pair='C%d'%(1+len(add)//2)))
            seen.add(qs.norm(q))
        if len(add)>=10:break
    checked(len(add)>=4,'不足两组有效的单条件对照')
    for row in obj.get('gaps',[])[:8]:
        if not isinstance(row,dict):continue
        q=str(row.get('text') or '').strip()
        if safe(q):
            seen.add(qs.norm(q))
            add.append(dict(text=q,intent=str(row.get('topic') or '补缺')[:24]))
    if anchors:
        for item in add:
            item['anchors']=anchors
    return add

def sample(s,cfg,extra):
    valid=[q for q in s['pool'] if q['id'] not in qs.excluded(s)]
    checked(valid,'没有可用候选题')
    topics=len({q['intent'] for q in valid})
    phases=len({q.get('phase') for q in valid})
    openN=sum(vg.choice(q) for q in valid)
    dims=s.get('questionSkill',{}).get('scope',{}).get('dimensions',[])
    dim=min(8,sum(len(v) for v in dims.values()) if isinstance(dims,dict) else len(dims))
    from ..reports import business_case
    links=business_case.attach(s,valid)
    possible={q['id'] for _,q in links}
    richness=.6*len(possible)+math.sqrt(len(valid))+math.sqrt(topics)+math.sqrt(phases)+dim*.45
    # If a high-priority decision spans many distinct candidate questions, cover more than one example.
    goals=s.get('questionSkill',{}).get('review',{}).get('checks',[])
    allowed={q['id'] for q in valid}
    coverage=[(set(z.get('ids',[])) & allowed,int(z.get('weight',5))) for z in goals]
    breadth=sum(max(0,math.sqrt(len(ids))-2)*weight/10 for ids,weight in coverage)
    score=richness+cfg['pages']*.46+cfg['weight']*.64+1.5*int(cfg['book']=='strategy')+breadth
    target=math.ceil(score)
    slots=cfg['slots']
    fraction=.17+.05*int(cfg['book']=='strategy')+.04*int(openN<len(valid)*.25)
    n=min(target,int(slots/(1+fraction)))
    pairs=min(len([x for x in extra if x.get('pair')])//2,max(2,math.ceil(n/10)),n//3)
    checked(pairs>=2,'未获得有效对照')
    rows=[]
    seen=set()
    def take(q,why):
        norm=qs.norm(q['text'])
        if norm in seen:return
        seen.add(norm)
        rows.append(dict(q,base=False,diagnostic=True,prob=None,why=why))
    anchors=extra[0].get('anchors',[]) if extra else []
    def touches(q):
        return {t for t in anchors if t in q['text']}
    gapCount=0
    for idx,item in enumerate(extra):
        if item.get('pair') and idx>=2*pairs:continue
        named=study.named(s,item['text'])
        if not item.get('pair'):
            if len(rows)>=n or gapCount>=max(1,n//9):continue
            # A similar question in the candidate pool need not survive sampling.
            # Select its representative now, preserving the original ID and audit links.
            matches=[x for x in valid if bool(x['named'])==named and touches(item)<=touches(x)]
            if matches:
                similarity=lambda x:SequenceMatcher(None,item['text'],x['text']).ratio()
                closest=max(matches,key=similarity)
                if similarity(closest)>.76:
                    take(closest,'补缺题与题池近似，保留原题')
                    continue
            gapCount+=1
        rid='X%03d'%(idx+1)
        take(dict({k:v for k,v in item.items() if k!='anchors'},id=rid,origin='模拟',score=1,named=named,phase='发现' if item.get('pair') else '补缺',
                  task='求推荐' if item.get('pair') else '',members=[rid],supplement=True),
             '单条件对照' if item.get('pair') else '模型补缺')
    chosenExtra=2*pairs+gapCount
    # Protect a named verification and an open choice even if their general topic is covered.
    if anchors:
        for named in (True,False):
            options=[q for q in valid if bool(q['named'])==named and (named or vg.choice(q)) and touches(q)]
            if options and len(rows)<n:
                coveredTerms={t for q in rows if bool(q['named'])==named and (named or vg.choice(q)) for t in touches(q)}
                best=max(options,key=lambda q:(len(touches(q)-coveredTerms),len(touches(q))))
                if touches(best)-coveredTerms:take(best,'具体对象与关键条件核对')
    for _,q in links:
        if len(rows)<n:take(q,'行业选择条件与替代路径')
    priority=[x['id'] for x in s.get('questionSkill',{}).get('review',{}).get('priority',[])]
    while len(rows)<n:
        options=[q for q in valid if qs.norm(q['text']) not in seen]
        if not options:break
        freq=Counter(q['intent'] for q in rows)
        byPhase=Counter(q.get('phase') for q in rows)
        numOpen=sum(vg.choice(q) for q in rows)
        numNamed=sum(q['named'] for q in rows)
        covered={q['id'] for q in rows}
        def rank(q):
            gain=sum(weight/(1+len(ids & covered))**2 for ids,weight in coverage if q['id'] in ids)
            return (gain+4/(1+freq[q['intent']])+2/(1+byPhase[q.get('phase')])+min(4,q.get('score',0))*.35+
                    1.4*(q['id'] in priority)+5*(vg.choice(q) and numOpen<.36*n)+
                    4*(q['named'] and numNamed<.34*n)-2*max((SequenceMatcher(None,q['text'],r['text']).ratio()
                          for r in rows if q['intent']==r['intent']),default=0))
        take(max(options,key=rank),'分层覆盖及决策缺口')
    n=len(rows)
    checked(n>=max(6,2*pairs+2),'有效题池不足以覆盖正式研究')
    # Purposive samples have no population inclusion probability.
    r=min(n,slots-n,max(2*pairs,math.ceil(n*fraction)))
    return rows,dict(industryMatches=len(possible),pool=len(valid),topics=topics,phases=phases,dimensions=dim,openCandidates=openN,
                     estimate=round(score,2),target=target,goals=len(coverage),covered=sum(bool(ids & {q['id'] for q in rows}) for ids,_ in coverage),
                     verifiedTerms=[t for t in anchors if any(t in q['text'] for q in rows)],
                     missingTerms=[t for t in anchors if not any(t in q['text'] for q in rows)],
                     extras=chosenExtra,pairs=pairs,questions=n,repeat=r,slots=slots,goal=cfg['book'])

def active_models(plan):
    return [m for m in plan['commission']['models'] if m!=plan.get('omitted')]

def allow_partial_questions(s,job):
    # Keep the failed attempt. No changes to a frozen batch or to the account catalog.
    if not job.get('planId') or s['manifests'] or s['answers']:return False
    plan=next((p for p in s['plans'] if p['id']==job['planId']),None)
    if not plan or not plan.get('commission',{}).get('allowArkOmission') or not plan.get('mandate'):return False
    if plan['state']!='执行中' or plan['steps'][plan['index']]['action']!='questions':return False
    try:guard(s,plan)
    except ValueError:return False
    jobs=[j for j in s['cells'] if j.get('grant')==job['grant']]
    generators=[j for j in jobs if j['kind']=='generate']
    failed=[j for j in generators if j['state']!='done']
    if len(failed)!=1 or len(generators)!=3:return False
    j=failed[0]
    if not (j['model'].startswith('ark/') and j['state']=='failed' and 'HTTP 403' in j.get('error','')):return False
    remaining=[m for m in s['models'] if m!=j['model']]
    if len(remaining)!=2 or {m.split('/')[0] for m in remaining}!={'deepseek','qwen'}:return False
    if Counter(q['model'] for q in s['raw'])!=Counter({m:s['count'] for m in remaining}):return False
    plan['omitted']=j['model']
    plan['steps'][plan['index']]['handoff']='豆包出题返回 HTTP 403。本轮仅采用 DeepSeek 与千问，未采集豆包。'
    j['omittedBeforeSampling']=True
    for task in jobs:
        if task['state']=='queued' and task['kind']=='qAudit' and task['model']==j['model']:
            task['model']=remaining[1]
    return True

def freeze(w,s,plan):
    rows,stats=sample(s,plan['commission'],s['fieldPairs'][plan['id']])
    checked(sum(vg.choice(q) for q in rows)>=4 and any(q['named'] for q in rows),'缺少开放选择或点名核对原问')
    cfg=w.simulation.initial(s)
    cfg['models']=active_models(plan)
    if plan.get('omitted'):stats['omitted']=plan['omitted']
    cfg['criteria']='按业务场景、决策阶段、题池覆盖及报告深度分层选题，单条件对照单列'
    m=w.freeze_plan(s,cfg,rows,rows,sorted(qs.excluded(s)),cfg['seed'],
                    dict(commission=plan['id'],design='场景分层与单条件对照',fieldDesign=stats))
    m.pop('stage',None)
    m['poolHash']=digest(s['pool'])
    m.update(name='自适应取样 · '+str(len(rows))+' 题',purpose='initial',profileRev=s['profileRev'])
    s['manifests'].append(m)
    plan['design']=stats

def repeats(s,plan):
    m=collection.plan(s,plan['wave'])
    candidates=[x for x in s['answers'].values() if x['kind']=='collect' and x['batchId']==m['id']]
    target=m['fieldDesign']['repeat']
    def key(q):
        hits=sum(s['brand'] in x['answer'] for x in candidates if x['qid']==q['id'])
        return (bool(q.get('pair')),0<hits<len(m['models']),bool(q['named']),q.get('score',0))
    # Reassess the first wave before spending the repeat reserve. Preserve complete pairs.
    grouped={q['id']:[a for a in candidates if a['qid']==q['id']] for q in m['rows']}
    varying=[qid for qid,items in grouped.items() if len({s['brand'] in a['answer'] for a in items})>1]
    risk={q['id'] for q in m['rows'] if q.get('pair') or q['id'] in varying or
          any(a.get('truncated') for a in grouped[q['id']])}
    limit=min(m['fieldDesign'].get('slots',len(grouped)+target)-len(grouped),target)
    ranked=sorted(m['rows'],key=lambda q:(bool(q.get('pair')),q['id'] in risk,key(q)),reverse=True)
    rows=ranked[:limit]
    plan['postSample']=dict(platformDifferences=len(varying),missing=sum(len(m['models'])-len(x) for x in grouped.values()),
       reserved=target,selected=[q['id'] for q in rows],remainingRisk=sorted(risk-{q['id'] for q in rows}),
       reason='先完成单条件配对，再复查平台分歧和截断。未复测的差异只作为线索。')
    wanted={q['id'] for q in rows}
    return [a['id'] for a in candidates if a['qid'] in wanted]

def custom(w,s,plan,step):
    """Only reachable via sealed internal steps, never directly from a posted tool."""
    from ..evidence import source_audit as pages
    cfg=dict(plan['commission'],models=active_models(plan))
    op=step['action']
    if op=='simSave':
        freeze(w,s,plan)
        return
    if op=='framePairs':
        jobs=[w.make('fieldPairs',model=cfg['models'][0],brief=plan['goal'])]
    else:
        mid=plan['wave']
        n=min(cfg['maxPages'],max(6,math.ceil(plan['design']['questions']*.53)))
        items=pages.candidates(s,mid,n)
        first=[a for a in s['answers'].values() if a.get('batchId')==mid and a.get('suggested') and not a.get('reviewed')
               and not a.get('truncated') and s['brand'] in a['answer'] and a['label']=='待复核']
        first.sort(key=lambda a:(a['kind']!='collect',study.named(s,a['question'])))
        todo=[a['id'] for a in first[:48]]
        jobs=[w.make('fieldRole',ids=todo[i:i+8],model=cfg['models'][-1]) for i in range(0,len(todo),8)]
        # Keep space for the actual project index and the complete report chain after recoveries.
        if any(x.get('action')=='resumeCommission' for x in plan['history']):
            from ..evidence import vl_search
            from ..reports import report_pipeline as pipe
            rounds=pipe.options(w.G,s)['iterationCalls']*len(cfg.get('books') or [cfg['book']])
            reserve=max(33,len(vl_search.batches(vl_search.documents(s),{}))+24+rounds)
            allowance=cfg['cap']-pending(s,plan)-len(plan.get('retries',[]))-len(jobs)-1-reserve
            checked(not items or allowance>0,'原页核对和报告所需额度不足')
            items=items[:max(allowance,0)]
            plan['design']['publicationReserve']=reserve
        jobs.extend(w.make('fieldPage',item=x,mid=mid) for x in items)
        jobs.append(w.make('fieldAudit',mid=mid,model=cfg['models'][min(1,len(cfg['models'])-1)]))
        plan['design']['sourceRequests']=len(items)
    w.authorize(s,dict(action=op,calls=len(jobs)),jobs)

def execute(g,s,j,log):
    from ..evidence import source_audit as pages
    if j['kind']=='fieldPairs':return design(g,s,j,log)
    if j['kind']=='fieldRole':return pages.rescue(g,s,j,log)
    if j['kind']=='fieldPage':return pages.load_page(g,j,log)
    return pages.review(g,s,j,log)
def merge(s,j,result):
    if j['kind']=='fieldPairs':s.setdefault('fieldPairs',{})[j['planId']]=result
    elif j['kind']=='fieldRole':
        for k,patch in result.items():
            if not s['answers'][k].get('reviewed'):s['answers'][k].update(patch)
    elif j['kind']=='fieldPage':s.setdefault('fieldSources',{}).setdefault(j['mid'],[]).append(result)
    else:s.setdefault('fieldChecks',{})[j['mid']]=result

def approve(w,p,s,plan,actor):
    cfg=plan['commission']
    checked(matches(s,plan) and not (s['pool'] or s['answers'] or s['manifests'] or s['raw']),'已有任务或档案变化，请重新预演')
    if cfg.get('attachment'):
        pick=cfg['attachment']
        doc=initial_document(w,p,s,plan['goal'])
        checked(doc and doc['source']==pick['name'] and doc['sourceHash']==pick['sha'],'待选资料有变化，请重新提交报告要求')
        s.update(doc)
        s['profileRev']+=1
        plan['profile']=cfg['profile']=s['profileRev']
        cfg['source']=doc['sourceHash']
    plan['mandate']=dict(actor=actor,start=len(s['cells']),expires=time.time()+86400,
                         seal=digest([s['id'],plan['id'],plan['goal'],cfg]))
def pending(s,plan):
    return sum(not j.get('local') and (bool(j.get('attempt')) or j['state']=='queued')
               for j in s['cells'] if j.get('planId')==plan['id'])
def alternate_search(s,missing):
    """Offer a separately confirmed native route only for remaining provider 5xx failures."""
    return bool(missing) and all(j.get('kind')=='collect' and j.get('model','').startswith('ark/') and
        not j.get('alternate') and re.search(r'HTTP 5\d\d\b',j.get('error','')) and
        any(m['id']==j.get('manifest') and m.get('arkSearch')=='ai_search' for m in s['manifests'])
        for j in missing)


def recovery(s,plan):
    """Allow scoped continuation of an untouched discovery or the original observation grid."""
    if (plan['state']!='需处理' or s.get('status') in ('running','paused','queued') or
            not matches(s,plan) or s['plans'][-1]['id']!=plan['id'] or
            any(m.get('commission')!=plan['id'] for m in s['manifests'])):return
    step=plan['steps'][plan['index']]
    kind={'discover':'discover','start':'collect','repeatSet':'repeat','review':'review'}.get(step['action'])
    if kind=='discover':
        if plan['index'] or s['manifests'] or s['pool'] or s['answers'] or s['raw']:return
    elif not s['manifests']:return
    if not kind or step.get('state')!='需处理':return
    if any(j.get('planId')!=plan['id'] for j in s['cells']):return
    missing=[j for j in s['cells'] if j.get('grant') in step['grants'] and not j.get('replaced') and j['state']!='done']
    def transient(j):
        error=j.get('error','')
        if kind=='review' and error in ('ValueError 评审漏答，请重试','JSONDecodeError'):
            return bool(j.get('ids')) and all(k in s['answers'] and not s['answers'][k].get('reviewed') for k in j['ids'])
        return (kind=='discover' and error=='JSONDecodeError') or re.search(
            r'HTTP (?:5\d\d|429|408)\b|TimeoutError|timed out|ConnectionResetError',error)
    if not missing or any(j['kind']!=kind or j['state']!='failed' or not transient(j) for j in missing):return
    ids=[j['id'] for j in missing]
    left=plan['commission']['cap']-pending(s,plan)-len(plan.get('retries',[]))
    if len(ids)>left:return
    scope=[s['id'],plan['id'],plan['goal'],plan['commission'],plan['index'],ids,left,step['inputs']]
    return dict(action='recover',ids=ids,calls=left,missing=len(ids),models=plan['commission']['models'],
                hash=digest(scope),alternateHash=digest([scope,'web_search']) if alternate_search(s,missing) else '')

def resume(w,c,p,s,plan,b):
    w.guard_wave(s)
    q=recovery(s,plan)
    fallback=b.get('arkFallback') is True
    seal=q and q['alternateHash' if fallback else 'hash']
    checked(seal and b.get('hash')==seal and b.get('confirmed') is True and not b.get('chain'),'续跑范围或预算变化，请重新确认')
    plan['mandate']=dict(actor=s['_actor'],start=len(s['cells']),expires=time.time()+86400,
                         seal=digest([s['id'],plan['id'],plan['goal'],plan['commission']]))
    guard(s,plan)
    w.change(c,p,s,dict(action='retry',ids=q['ids'],calls=q['missing'],arkFallback=fallback))
    checked(plan['state']=='执行中' and plan['steps'][plan['index']]['grants'][-1]==s['taskId'],'补采未关联原步骤')
    plan.pop('warning',None)
    plan['history'].append(dict(action='resumeCommission',position=plan['index'],actor=s['_actor'],at=study.now(),
                                missing=q['missing'],remaining=q['calls'],alternate='web_search' if fallback else ''))

def retry(s,j):
    """Requeue one failed stage before consuming dependencies. Keep all attempts in the log."""
    if not j.get('planId') or j.get('local') or s.get('status') not in ('queued','running'):return
    plan=next((p for p in s.get('plans',[]) if p['id']==j['planId']),None)
    if not plan or plan['state']!='执行中':return
    cap=plan.get('commission',{}).get('cap') or plan.get('reportCap',0)
    if not cap or time.time()>=plan.get('mandate',{}).get('expires',plan.get('until',0)):return
    retries=plan.setdefault('retries',[])
    if len(retries)>=plan.get('commission',{}).get('retries',3) or len(j.get('failures',[]))>=2:return
    if pending(s,plan)+len(retries)>=cap:return
    if plan.get('commission') and not plan.get('mandate'):return
    if j['kind'] not in ('collect','repeat','review','generate','qScope','qAudit','qReview','classify','fieldAudit','fieldPairs','fieldRole',
                         'geoEditor','geoWrite','geoProof','geoArt','geoRevise','geoCompare','geoTaste','geoPlan','geoAnalyse','geoSynthesis','geoVector','geoRerank','discover','geoIndex'):return
    if re.search('HTTP (401|403)|授权|权限|篡改|依据已|暂停',j.get('error','')):return
    if (plan.get('commission',{}).get('nativeFallback') and j.get('failures') and
            alternate_search(s,[j]) and not any(x.get('pair') and x.get('id')==j.get('qid')
                for m in s['manifests'] for x in m['rows'])):
        j['alternate']='web_search'
    rec={k:j.pop(k,None) for k in ('attempt','ended','error','received','usage')}
    rec['at']=j.get('at')
    retries.append(dict(kind=j['kind'],attempt=rec['attempt'],error=rec['error']))
    j.setdefault('failures',[]).append(rec)
    j['state']='queued'
    for grant in s['grants']:
        if grant['id']==j['grant']:grant['spentRetries']=grant.get('spentRetries',0)+1

def advance(w,p):
    """Drive successive grants with one checked mandate. No network I/O inside the transaction."""
    while True:
        with w.lock,w.db(True) as c:
            s=w.get(c,p.name)
            if s['status'] in w.ACTIVE:return
            plan=next((x for x in s.get('plans',[]) if x.get('mandate') and x['state']=='待确认'),None)
            if not plan:return
            pid=plan['id']
            try:
                c.execute('SAVEPOINT commission_step')
                guard(s,plan)
                before=len(s['grants'])
                s['_actor']=plan['mandate']['actor']
                w.ps.planner.run(w,c,p,s,dict(action='runStep',confirmed=True,position=plan['index'],plan=pid),automatic=True)
                w.ps.capture(c,s,dict(action=plan['steps'][min(plan['index'],len(plan['steps'])-1)]['action']),before)
                s['rev']+=1
                w.save(c,s,'报告自动执行 · '+plan['steps'][plan['index'] if plan['state']=='执行中' else plan['index']-1]['title'])
                c.execute('RELEASE commission_step')
            except Exception as exc:
                c.execute('ROLLBACK TO commission_step')
                s=w.get(c,p.name)
                plan=w.ps.planner.find(s,pid)
                plan['state']='需处理'
                plan['warning']=str(exc)[:140] if isinstance(exc,ValueError) else '计划执行异常，请查看任务记录'
                plan.pop('mandate',None)
                s['rev']+=1
                w.save(c,s,'报告计划暂停 · '+plan['warning'])
                w.G.log.exception('commission %s',pid)
                return
        if s['status']=='queued':
            w.kick(p.name)
            return
