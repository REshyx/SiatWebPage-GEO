"""Stage-scoped blackboard. Publishing a pointer never modifies a research snapshot."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from . import brand_research as br, demand, recall, competition as co, source_study as src
from . import specialist as lab
from .. import study
from . import strategy
from ..reports import publication
from . import research_notes, inquiry
from ..study import checked, dump, digest, now

NAMES=dict(brand='品牌研究',behavior='提问洞察',recall='AI 召回',roles='竞争研究',
           evidence='信源研究',special='专项研究',strategy='优化策略',inquiry='研究组合')
SLOTS=dict(brand='brandStudies',behavior='demandRuns',recall='recallStudies',roles='competitions',
           evidence='sourceStudies',inquiry='researchRuns')
JOBS=('boardRead','strategyDesign')
ACTIONS=('boardDecide','boardPost','boardStudy','boardGate','strategyRun','strategyEdit','strategyAssign','strategyRecheck')
NATIVE=('brandStudy',)+demand.ACTIONS+recall.ACTIONS+co.ACTIONS+src.ACTIONS
KEYS=('study','demand','recall','compete','sourcesId','lab','run','boardId')


def setup(s):
    legacy='blackboard' not in s
    board=s.setdefault('blackboard',dict(versions={},heads={},locks={},posts=[],events=[],gates={},plans={}))
    sync(s,legacy)
    return board


def jobs(s,key):
    return [j for j in s['cells'] if any(j.get(k)==key for k in KEYS)]


def data(s,k,key):
    return checked(next((d for d in s[SLOTS[k]] if d['id']==key),None),'未找到研究依据')


def record_ref(k,d):
    if k=='behavior':
        return dict(brand=(d.get('reference') or {}).get('id'))
    if k=='inquiry':
        return dict(reference=(d.get('reference') or {}).get('id'))
    if k=='brand':
        return dict(inquiry=(d.get('prior') or {}).get('id'))
    web=d.get('web')
    return dict(brand=web.get('id') if isinstance(web,dict) else web,behavior=d.get('demand') or d.get('ref'),
                recall=d.get('recall'),roles=d.get('competition'))


def fact_map(s,k,d):
    """Human-readable, addressable units for comparisons. Source data stays in the original studies."""
    facts={}
    if k=='brand':
        p=br.profile(d)
        summary='网址 %d 个，已读 %d 页，正文命中 %d 页'%(p['urls'],p['read'],p['mentions'])
        facts['概览']=dump([p,br.findings(d),br.reference(s,d['id'])['proof'] if br.state(s,d)!='执行中' and
                              (br.origin(s,br.reader(s))==d['basis'] or br.preliminary(s,d)) else {}])
        for a in d['assets']:
            facts[a['code']]=a['url']+' '+a.get('page',{}).get('excerpt','')[:130]
    elif k=='behavior':
        groups,signals=demand.table(d)
        for g in groups:
            for q in g['ids']:
                facts[q]=' · '.join(str(g.get(z,'')) for z in ('business','audience','condition','level','priority'))+dump(
                    [(a['source'],a['groups'].get(g['id'],0),a['total']) for a in signals])
        for x in d['rows']:
            facts[x['id']]+=' · '+x['use']
        summary='%d 个业务组，%d 道原题，%d 条补题建议'%(len(groups),len(d['rows']),len(d['proposals']))
    elif k=='recall':
        for x in recall.records(s,d):
            facts[x['code']]=' · '.join([x['qid'],x['model'],x['scope'],x['group'],x['role'],x['risk'],x.get('quote') or ''])
        for gid,n in d['notes'].items():
            facts[gid]=dump(n)
        r=recall.stats([x for x in recall.records(s,d) if x['scope']=='开放选购'])
        summary='开放首答 %d 份，已判定 %d 份，明确推荐 %d 份'%(r['total'],r['valid'],r['recommended'])
    elif k=='roles':
        rows=co.project(d,s)
        for x in rows:
            if x['read']:
                facts[x['code']]=dump([[v['canonical'],v['role'],v['quote'],v['reason'],v.get('check')] for v in x['options']])
        top=co.stats([x for x in rows if x['scope']==co.OPPORTUNITY])
        summary='已判读 %d 份，开放题入选对象 %d 个'%(len(facts),len(top))
    elif k=='evidence':
        f=src.frame(s,d)
        pages,_=src.present(f,d)
        checks=src.entries(f,d)
        for x in f['rows']:
            layers=Counter(v['layer'] for v in x['links'])
            facts[x['code']]=dump(layers)+' · '+digest(sorted({(p['id'],p['layer'],pages[p['id']]['channel'],pages[p['id']]['family']) for p in x['links']}))[:12]
        for a in checks:
            facts[a['code']]+=' '+dump([a['subject'],a['page'],a['claim'],a['level'],a['quote'],a.get('adoption')])
        summary='%d 份首答，%d 个网址，%d 项复核'%(len(f['rows']),len(pages),len(checks))
    elif k=='special':
        summary=d['plan']['expected'][:150]
        facts={code:dump(x) for code,x in lab.judgments(d).items()}
        facts['实验']=dump([d['plan']['hypothesis'],d.get('analysis'),d.get('market'),d.get('checks')])[:1800]
    else:
        facts={x['key']:x['summary'] for x in d['findings']}
        summary=d['focus'] or '、'.join(x['name'] for x in d['findings'])
    return summary,facts


def sync(s,legacy=False):
    b=s['blackboard']
    versions=b['versions']
    pending=any(j['kind'] in ('geoPlan','geoAnalyse','geoSynthesis','geoJudge') and j['state'] in ('running','queued','unknown') for j in s['cells'])
    for k,slot in {**SLOTS,'special':'labs'}.items():
        for d in s.get(slot,[]):
            if k=='special':
                if not d.get('started'):
                    continue
                native=d['plan']['id']
                key='experiment-'+digest([native,lab.fingerprint(d)])[:24]
            else:
                key=native=d['id']
            if key in versions and versions[key]['state']!='执行中':
                continue
            tasks=jobs(s,native)
            active=any(j['state'] in ('queued','running','unknown') for j in tasks)
            if k=='special' and active:
                pending=True
                continue
            failed=any(j['state'] in ('failed','blocked','cancelled') for j in tasks)
            state='执行中' if active else '部分完成' if failed else '已完成'
            base=src.frame(s,d) if k=='evidence' else d
            refs={a:v for a,v in record_ref(k,base).items() if v}
            history=d.get('history') or [{}]
            parent=d.get('parent') or history[-1].get('parent') or b['heads'].get(k,'')
            meta=b['plans'].get(native,{})
            title,facts=('等待本轮结束',{}) if active else fact_map(s,k,d)
            versions[key]=dict(id=key,module=k,native=native,at=d.get('at') or d.get('started') or now(),
                state=state,summary=title,refs=refs,facts=facts,parent=meta.get('parent',parent),
                method=meta.get('method','历史版本' if legacy else '模块研究'),basis=base.get('basis') or d.get('hash') or base.get('plan',{}).get('baseHash'),
                withdrawn=bool(d.get('withdrawn')),legacy=legacy,jobIds=[j['id'] for j in tasks])
            if k in ('roles','evidence'):
                versions[key]['consumed']=[x['code'] for x in base['records' if k=='roles' else 'rows']]
            if legacy and not active and not d.get('withdrawn') and (not failed or k not in b['heads']):
                b['heads'][k]=key
            pending|=active
    for pos,v in enumerate(versions.values(),1):
        v.setdefault('serial',pos)
        if v['state']=='执行中' and 'job' in v:
            states=[j['state'] for j in s['cells'] if j['id'] in v['jobIds']]
            if any(x in ('running','queued','unknown') for x in states):
                pending=True
            elif any(x!='done' for x in states):
                v['state']='部分完成' if v['module']=='strategy' else '未完成'
            else:
                v['state']='已完成'
                if v['module']=='strategy' and any('refs' not in x for x in v['cards']):
                    v['state']='部分完成'
    b['pending']=pending


def raw_keys(s):
    return dict(brand=br.origin(s,br.reader(s)),behavior=demand.key(s),recall=recall.basis(s),roles=co.basis(s),
                evidence=src.basis(s),special=digest(s['answers']),inquiry=inquiry.fingerprint(s),
                plain=inquiry.fingerprint(s,['roles']) if s.get('v6') else None,
                strategy=digest([src.basis(s),demand.key(s)]))


def invalid(v,hashes):
    if v.get('withdrawn'):return True
    if v['module']=='inquiry' and v.get('facts') and 'special' not in v['facts'] and hashes.get('plain')==v.get('basis'):
        return False
    return v.get('basis') and hashes[v['module']]!=v['basis']


def changes(a,b):
    return sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))


def impact(b,v,card=None):
    result=[]
    for k,key in v['refs'].items():
        before=b['versions'].get(key)
        if not before:
            continue
        current=b['heads'].get(before['module'])
        if current and key!=current:
            units=changes(before['facts'],b['versions'][current]['facts'])
            if k=='recall' and v['module'] in ('roles','evidence'):
                # Those adapters only take first-answer rows, never the interpretive notes.
                units=[u for u in units if u.startswith('E') and u in v.get('consumed',[])]
            if card and k in card['deps']:
                used=set(card['deps'][k])|{'研判'}
                units=[u for u in units if u in used]
            if units:
                result.append(dict(module=k,old=key,new=current,n=len(units),units=units[:12]))
    return result


def pick(b,key):
    return checked(b['versions'].get(key),'请选择本批次已有版本')


def pins(s,refs):
    checked(isinstance(refs,dict) and all(isinstance(x,str) for x in refs.values()) and set(refs)<=set(NAMES),'引用清单无效')
    hashes=raw_keys(s)
    b=s['blackboard']
    out={}
    for k,key in refs.items():
        v=pick(b,key)
        checked(v['module']==k and v['state'] in ('已完成','部分完成') and not invalid(v,hashes)
                and not v.get('rejected'),'引用已失效，请核对 '+NAMES[k])
        if k in SLOTS:
            out[k]=data(s,k,v['native'])
    return out


def notes(b,refs,ids):
    checked(isinstance(ids,list) and len(ids)<=6,'最多选六条意见')
    out=[]
    for k,key in refs.items():
        v=pick(b,key)
        out.append(dict(module=NAMES[k],id=key,summary=v['summary'],review=v.get('review')))
    for key in ids:
        post=checked(next((x for x in b['posts'] if x['id']==key),None),'意见不存在')
        out.append(dict(post=key,kind=post['kind'],text=post['text']))
    return out


def new_version(w,s,k,action,parent,refs,goal):
    return dict(id=w.uid('board'),module=k,native='',state='已完成',parent=parent,refs=refs,at=now(),
                method=action,goal=goal,basis=raw_keys(s)[k],facts={},jobIds=[])


def schedule(w,s,b,v):
    checked(type(b.get('calls'))==int,'请提交请求上限')
    if b.get('calls')==0:
        return
    count=(len(v['cards'])+5)//6 if v['module']=='strategy' else 1
    checked(count<=b['calls']<=180,'按当前范围需要 %d 次判读，请缩小范围或调整授权上限'%count)
    checked(b.get('confirmed') is True and s['mode']=='live','请确认判读上限')
    model=b.get('model') or w.G.DEFAULT_PLATFORMS[0]
    checked(model in w.G.DEFAULT_PLATFORMS[:2],'请选择已接入的研究模型')
    tasks=[w.make('strategyDesign' if v['module']=='strategy' else 'boardRead',boardId=v['id'],model=model,offset=i*6) for i in range(count)]
    v.update(jobIds=[j['id'] for j in tasks],job=tasks[0]['id'],model=model,state='执行中')
    w.authorize(s,b,tasks)
    if b.get('hold'):
        s['status']='paused'


def summarize(v):
    cards=v['cards']
    v['facts']={x['key']:dump([x['baseline'],x['platforms'],x['checks'],*[x[f] for f in strategy.FIELDS]]) for x in cards}
    v['summary']='%d 份首答 · %d 组实验 · %d 组 Agent 研判'%(v['n'],len(cards),sum('refs' in x for x in cards))


def run_strategy(w,s,b,parent):
    board=s['blackboard']
    refresh=b.get('op')=='refresh'
    if refresh:
        checked(parent and parent['module']=='strategy','请选择策略基版')
        b=dict(b,refs=parent['refs'],scope=parent['scope'],goal=parent['goal'],posts=parent.get('posts',[]),model=parent.get('model'))
        checked(bool(b['calls'])==bool(parent.get('model')),'刷新须沿用原研究方法及预算')
    refs=b.get('refs',{})
    checked(isinstance(refs,dict) and 'strategy' not in refs and (not parent or parent['module']=='strategy'),'不能循环引用策略')
    inputs=pins(s,refs)
    scope=b.get('scope',{})
    checked(isinstance(scope,dict) and set(scope)<={'group','scene','model'} and all(isinstance(x,str) and len(x)<=100 for x in scope.values()),'范围无效')
    goal=br.line(b.get('goal') or '按证据和风险设计可验证行动',500)
    v=new_version(w,s,'strategy','单项刷新' if refresh else '实验设计' if not parent else '策略升级',b.get('version',''),refs,goal)
    v.update(strategy.project(s,inputs,scope),scope=scope,posts=b.get('posts',[]))
    v['notes']=notes(board,refs,v['posts'])
    summarize(v)
    board['versions'][v['id']]=v
    schedule(w,s,b,v)


def cross_read(w,s,b,p):
    board=s['blackboard']
    k=p['module']
    checked(k!='strategy' and p['state'] in ('已完成','部分完成') and not invalid(p,raw_keys(s)),'请先刷新模块依据')
    refresh=b.get('op')=='refresh'
    if refresh:
        checked(p.get('review') and p.get('model'),'原方法不可复用')
        b=dict(b,goal=p['goal'],posts=p['posts'],codes=p['codes'],refs=p['refs'],model=p['model'])
    refs=b.get('refs',{})
    checked(isinstance(refs,dict) and k not in refs,'基版已固定，不能重复选择')
    pins(s,refs)
    codes=b.get('codes',[])
    lookup=set(publication.codes(s).values())
    checked(isinstance(codes,list) and 1<=len(codes)<=10 and len(set(codes))==len(codes) and set(codes)<=lookup,'请选择 1 至 10 份原答')
    v=new_version(w,s,k,'单项刷新' if refresh else '交叉研判',p['id'],refs,br.line(b.get('goal'),500))
    v.update(codes=codes,posts=b.get('posts',[]),native=p['native'],consumed=p.get('consumed',[]),facts=dict(p['facts']),summary=p['summary'])
    v['notes']=notes(board,refs,v['posts'])
    for note in v['notes']:
        if note.get('id'):
            facts=pick(board,note['id'])['facts']
            note['evidence']={c:facts[c][:320] for c in codes if c in facts}
    checked(b.get('calls')==1,'请确认一次判读')
    board['versions'][v['id']]=v
    schedule(w,s,b,v)


def execute(g,s,j,log):
    board=s['blackboard']
    v=pick(board,j['boardId'])
    if j['kind']=='strategyDesign':
        return strategy.design(g,s,v,j,log)
    p=pick(board,v['parent'])
    evidence={}
    for aid,code in publication.codes(s).items():
        if code in v['codes']:
            x=s['answers'][aid]
            evidence[code]=dict(question=x['question'],answer=x['answer'][:5000],model=study.short(x['model']),
                                prior=p['facts'].get(code,'')[:360],truncated=len(x['answer'])>5000 or x.get('truncated'))
    prompt="""作为指定方向的独立研究员，先按题面和原答判断，再与引用的发现对照，明确分歧、截断或不足。不得把先前标注当事实。返回 {"finding":"本方向的发现","counter":"反例与限制","next":"验证办法","code":"原答编号","quote":"该原答连续原文，8到100字"}，每字段不超过300字。"""
    obj=study.ask(g,j['model'],prompt+dump(dict(module=NAMES[v['module']],brand=s['brand'],goal=v['goal'],evidence=evidence,
                    baseline=p['summary'],context=v['notes'])),1800,.12,log)
    result={k:br.line(obj.get(k),300) for k in ('finding','counter','next','code','quote')}
    checked(result['code'] in evidence and 8<=len(result['quote'])<=100 and result['quote'] in evidence[result['code']]['answer'],'原答摘录无法定位')
    return result


def merge(s,j,r):
    v=pick(s['blackboard'],j['boardId'])
    if j['kind']=='strategyDesign':
        for i,a in r.items():
            v['cards'][int(i)].update(a)
        summarize(v)
    else:
        v.update(review=r,summary=r['finding'])
        v['facts']['研判']=dump(r)


def recipe(s,v):
    k=v['module']
    if k=='strategy' or v.get('review'):
        return dict(calls=((len(v.get('cards') or [1])+5)//6 if v.get('model') else 0),info='沿用原模型、范围与版本引用，重新判读' if v.get('model') else '按原范围复算统计')
    if k=='special':
        return dict(calls=0,info='按原设计重新预演，执行仍需单独授权')
    if k not in SLOTS or k=='inquiry':
        return None
    d=data(s,k,v['native'])
    r=v['refs']
    config=dict(web=r.get('brand',''),demand=r.get('behavior',''),recall=r.get('recall',''),competition=r.get('roles',''))
    if k=='brand':
        return dict(action='brandStudy',queries=[x['query'] for x in d['searches']],pages=d['pages'],seeds=d['seeds'],
                    focus=d['focus'],ai=d['ai'],prior=r.get('inquiry',''),calls=len(d['searches'])+d['pages']+int(d['ai']),info='按原检索词、种子页和核验上限重新调查')
    if k=='behavior':
        if d['basis']==demand.key(s,d['records']):
            return dict(action='demandRefresh',version=d['id'],calls=0,info='保留分组，复算登记频次')
        return dict(action='demandStudy',reference=r.get('brand',''),goal=d['goal'],business=d['business'],
                    calls=2 if any(g.get('source')=='模型假设' for g in d['groups']) else 0,info='题库变化，按原目标重新分组')
    if k=='recall':
        fresh=recall.seed(s,config['demand'],config['web'])
        ai=bool(d['marks'] or d['notes'] or jobs(s,d['id']))
        return dict(action='recallStudy',calls=1+len(list(recall.chunks(s,fresh))) if ai else 0,
                    focus=d['focus'],info='全量重读原答、按组重判，旧版人工修订保留在原版' if ai else '复算原答统计',**config)
    if k=='roles':
        fresh=co.make(s,config['recall'],config['demand'],config['web'])
        return dict(action='competeStudy',calls=len(list(co.batches(s,fresh))) if d['labels'] else 0,info='重新提取竞争选项，既有人工修订保留在原版',**config)
    return dict(action='sourceStudy',calls=0,info='重新归并信源，同一证据复用原页与复核',**config)


def native_refresh(w,c,p,s,b,v):
    spec=checked(recipe(s,v),'请从原模块选择研究范围')
    checked(b.get('calls')==spec['calls'],'用量有变，请刷新')
    if v['module']=='special':
        l=lab.locate(s,v['native'])
        plan=l['plan']
        args={k:plan[k] for k in ('seed','expected','category','hypothesis','template','control','low','high')}
        focus=[x['qid'] for x in plan['selected'] if x['role']=='定向']
        return lab.change(w,c,s,dict(args,action='labPlan',random=len(plan['selected'])-len(focus),target=len(focus),focus=focus,pages=len(plan['pages'])))
    w.change(c,p,s,dict(spec,confirmed=b.get('confirmed')))
    k=v['module']
    d=s[SLOTS[k]][-1]
    if k=='evidence':
        old=data(s,k,v['native'])
        if d['frame']==old['frame']:
            for field in ('history','edits','cache','drafts'):
                d[field]=deepcopy(old[field])
    s['blackboard']['plans'][d['id']]=dict(parent=v['id'],method='单项刷新')


def edit_strategy(w,s,b,v):
    checked(v and v['module']=='strategy' and v['state'] in ('已完成','部分完成'),'策略尚未就绪')
    board=s['blackboard']
    i=b.get('index')
    checked(type(i)==int and 0<=i<len(v['cards']),'请选择实验')
    card=v['cards'][i]
    if b['action']=='strategyAssign':
        checked(board['heads'].get('strategy')==v['id'] and not invalid(v,raw_keys(s)) and not impact(board,v,card),'请先复核并采用有效版本')
        checked(not any(x.get('strategy')==v['id'] and x.get('experiment')==i for x in s.get('journal',[])),'已登记过这项行动')
        owner=br.line(b.get('owner'),80)
        code=card['examples'][0]
        aid=next(a for a,z in publication.codes(s).items() if z==code)
        text=' · '.join([card['title'],owner,card['action'],card['accept'],card['stop'],'策略 '+v['id'][-6:]])
        research_notes.record(s,dict(kind='action',date=b.get('date'),answer=aid,text=text[:1600]),{})
        s['journal'][-1].update(strategy=v['id'],experiment=i,owner=owner)
        return
    d=deepcopy(v)
    for field in ('job','rejected','legacy'):
        d.pop(field,None)
    d.update(id=w.uid('board'),parent=v['id'],at=now(),method='人工修订',reason=br.line(b.get('reason'),300),jobIds=[])
    checked(isinstance(b.get('fields'),dict),'请填写修订内容')
    for field in strategy.FIELDS:
        d['cards'][i][field]=br.line(b.get('fields',{}).get(field),300)
    d['cards'][i]['manual']=d['reason']
    summarize(d)
    board['versions'][d['id']]=d


def change(w,c,p,s,b):
    board=setup(s)
    a=b['action']
    v=pick(board,b['version']) if b.get('version') else None
    k=v['module'] if v else b.get('module')
    checked(k in NAMES and (not a.startswith('strategy') or k=='strategy'),'研究方向无效')
    if a=='boardGate':
        board['gates'][k]=b.get('hold') is True
        return
    if a=='boardPost':
        checked(b.get('kind') in ('研究请求','反例','分歧','人工决定','发现','回复') and b.get('target') in NAMES,'检查意见和接收方向')
        parent=b.get('parent','')
        if parent:
            checked(any(x['id']==parent for x in board['posts']),'未找到请求')
        code=b.get('code','')
        checked(not code or code in publication.codes(s).values(),'原答不存在')
        board['posts'].append(dict(id=w.uid('post'),at=now(),module=k,target=b['target'],kind=b['kind'],code=code,
                                   version=b.get('version',''),parent=parent,text=br.line(b.get('text'),600)))
        return
    if a=='strategyRun':
        return run_strategy(w,s,b,v)
    if a=='strategyRecheck':
        checked(v and v['module']=='strategy' and v['state']=='部分完成','请选择部分完成的策略')
        checked(not invalid(v,raw_keys(s)),'依据变化，请重新取证')
        d=deepcopy(v)
        n=0
        for j in jobs(s,v['id']):
            if j['kind']!='strategyDesign' or j['state']!='done':
                continue
            result=c.execute('SELECT detail FROM attempts WHERE project_id=? AND id=?',(s['id'],j['attempt'])).fetchone()
            if not result:
                continue
            try:
                text=json.loads(result[0])['raw']
                items=strategy.validate(v,j,json.loads(text[text.index('{'):text.rindex('}')+1]))
            except (ValueError,KeyError):
                continue
            for i,out in items.items():
                item=d['cards'][int(i)]
                if not item.get('refs') and not item.get('manual'):
                    item.update(out)
                    n+=1
        checked(n,'没有新增可验证的判读，原版已保留')
        d.pop('job',None)
        d.pop('rejected',None)
        d.update(id=w.uid('board'),parent=v['id'],at=now(),method='回包复核',reason='复用原回包并补齐 %d 项证据引用'%n)
        if all(x.get('refs') for x in d['cards']):
            d['state']='已完成'
        summarize(d)
        board['versions'][d['id']]=d
        return
    if a in ('strategyEdit','strategyAssign'):
        return edit_strategy(w,s,b,v)
    checked(v,'请选择版本')
    op=b.get('op')
    if a=='boardStudy':
        checked(op in ('refresh','upgrade'),'操作无效')
        if op=='refresh' and not v.get('review'):
            return native_refresh(w,c,p,s,b,v)
        return cross_read(w,s,b,v)
    checked(a=='boardDecide' and op in ('adopt','reject','lock','unlock','restore'),'版本操作无效')
    branch=v.get('inputs',{}).get('business')
    checked(not branch or branch==s.get('_business'),'请切回该版本的适用范围后再操作')
    current=board['heads'].get(k)
    if 'expectedHead' in b:
        checked((b['expectedHead'] or None)==current,'本范围采用版已更新，请比较后再确认')
    reason=br.line(b.get('reason'),300)
    if op in ('lock','unlock'):
        checked(current==v['id'],'只能锁定或解锁采用版')
        board['locks'][k]=op=='lock'
    elif op in ('reject','restore'):
        checked(current!=v['id'] and v['state']!='执行中','不能退回当前采用或执行中的版本')
        v['rejected']=op=='reject'
    else:
        checked(not board['locks'].get(k),'当前版本已锁定，请先解锁')
        pins(s,{k:v['id']})
        board['heads'][k]=v['id']
    board['events'].append(dict(module=k,business=s.get('_business'),version=v['id'],previous=current,op=op,reason=reason,actor=s.get('_actor'),at=now()))


def capture(s,b,start):
    """All original module commands keep their own validators and job accounting."""
    board=s['blackboard']
    todo=s['cells'][start:]
    if todo:
        k=next((name for name,types in [('brand',br.JOBS),('behavior',demand.JOBS),('recall',recall.JOBS),
                 ('roles',co.JOBS),('evidence',src.JOBS),('special',lab.TYPES),('strategy',('strategyDesign',)),
                 ('inquiry',('geoPlan','geoJudge','geoAnalyse','geoSynthesis'))] if todo[0]['kind'] in types),None)
        if todo[0].get('boardId'):
            k=pick(board,todo[0]['boardId'])['module']
        if board['gates'].get(k):
            s['status']='paused'
            for j in todo[1:]:
                j['checkpoint']=True
    sync(s)


def reference(s,key,focus=''):
    b=setup(s)
    v=pick(b,key)
    k=v['module']
    checked(b['heads'].get(k)==key and not invalid(v,raw_keys(s)),'请引用当前已采用的有效版本')
    upstream=dict(v['refs'])
    for direction,version in list(upstream.items()):
        item=b['versions'].get(version)
        if item and item['native']:
            upstream[direction]=item['native']
    cards=list(v.get('cards',[]))
    selected=None
    if focus:
        row=checked(next((card for i,card in enumerate(cards,1) if 'P'+str(i)==focus),None),'实验编号不存在')
        selected=dict(id=focus,business=row['title'],ids=list(dict.fromkeys(x['qid'] for x in row['samples'])))
        cards=[row]+[x for x in cards if x is not row]
    experiments=[{a:x[a] for a in ('title','baseline','examples',*strategy.FIELDS)} for x in cards[:6]]
    for item,card in zip(experiments,cards):
        item['examples']=card.get('refs') or card['examples']
        item['needsReview']=bool(impact(b,v,card))
    return dict(id=key,title=NAMES[k]+' · '+v['summary'][:64],at=v['at'],upstream=upstream,pinned=v['refs'],summary=v['summary'],
        review=v.get('review'),focusGroup=selected,experiments=experiments,experimentCount=len(cards),
        index=[x['title'] for x in cards[6:30]],
        guidance='实验及交叉判读仅作研究建议，未验证收益。按原答另行核查。')


def menu(s,items):
    b=s.get('blackboard')
    if not b:
        return items
    hashes=raw_keys(s) if any(key.startswith('board-') for key in b['heads'].values()) else {}
    for k,key in b['heads'].items():
        v=pick(b,key)
        if key.startswith('board-') and not invalid(v,hashes):
            items.insert(0,dict(id=key,title=NAMES[k]+' · '+v['summary'][:50],at=v['at'],
                                options=[['P'+str(i),x['title']+' · '+x['scene']] for i,x in enumerate(v.get('cards',[]),1)]))
    for x in items:
        if x['id'] in b['versions']:
            x['title']=('采用 · ' if x['id'] in b['heads'].values() else '留档 · ')+x['title']
    return [x for x in items if not b['versions'].get(x['id'],{}).get('rejected')]


def view(s,k,key='',compare=''):
    b=setup(s)
    hashes=raw_keys(s)
    checked(k in NAMES or k=='blackboard','未知研究模块')
    rows=[]
    for v in b['versions'].values():
        row={z:v.get(z) for z in ('id','native','module','state','method','summary','at','parent','rejected','refs','legacy','inputs')}
        row.update(stale=bool(invalid(v,hashes)),impact=impact(b,v))
        rows.append(row)
    rows.sort(key=lambda x:(x['at'],b['versions'][x['id']]['serial']),reverse=True)
    result=dict(names=NAMES,business=s.get('_business'),versions=rows,heads=b['heads'],locks=b['locks'],gates=b['gates'],posts=b['posts'],
                events=b['events'],decisions=br.latest(s))
    result['groups']={}
    for d in s.get('demandRuns',[]):
        result['groups'][d['id']]=[[g['id'],g['business']] for g in d['groups']]
    if k=='blackboard':
        return result
    keys=[r['id'] for r in rows if r['module']==k]
    if not keys:
        checked(not key,'没有该版本')
        return result
    key=key or keys[0]
    v=pick(b,key)
    checked(v['module']==k,'版本与方向不符')
    other=compare or (b['heads'].get(k) if b['heads'].get(k)!=key else v['parent'])
    base=b['versions'].get(other)
    checked(not compare or base and base['module']==k,'请选择同方向版本')
    before=base['facts'] if base else {}
    delta=changes(before,v['facts']) if base else []
    result.update(detail={z:t for z,t in v.items() if z!='facts'},compare=other,
        diffs=[dict(unit=t,before=before.get(t,''),after=v['facts'].get(t,'')) for t in delta],
        tasks=[{z:j.get(z) for z in ('kind','model','state','usage','error','codes','at','ended','offset')} for j in s['cells'] if j['id'] in v['jobIds']])
    result['units']=[dict(key=u,value=t) for u,t in v['facts'].items()] if k!='strategy' else []
    if v['state'] in ('已完成','部分完成'):
        try:
            result['recipe']=recipe(s,v)
        except ValueError as e:
            result['notice']=str(e)
    if 'cards' in v:
        result['detail']['cards']=[dict(card,impact=impact(b,v,card)) for card in v['cards']]
    return result
