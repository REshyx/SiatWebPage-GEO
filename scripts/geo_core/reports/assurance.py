"""Scoped editorial evidence, gap triage and regression records for the workbench."""
from collections import Counter
from ..study import checked, digest, now
from ..research import inquiry
from ..evidence import source_audit

REV='6.1.1'

def status(s):
    from ..design import book_graphics as charts
    from ..research import research_notes
    sel=s.get('_scope',{})
    qs={q['id']:q for q in (s.get('manifests') or [{'rows':[]}])[-1]['rows']}
    answers=s.get('answers',{})
    first=[a for a in answers.values() if a['kind']=='collect']
    opened=[a for a in first if a['qid'] in qs and charts.choice(qs[a['qid']])]
    def summary(rows):
        valid=[a for a in rows if inquiry.valid(a)]
        return dict(first=len(rows),named=sum(s['brand'] in a['answer'] for a in rows),
                    judged=len(valid),recommended=sum(a['label']=='明确推荐' for a in valid))
    platforms=sel.get('platforms') or s.get('models',[])
    by={m:summary([a for a in opened if a['model']==m]) for m in platforms}
    trials=[a for a in answers.values() if a['kind']=='repeat' and a.get('parent') in answers]
    comparable=sum(research_notes.comparable(answers[a['parent']],a) for a in trials)
    web=source_audit.current(s) if s.get('fieldChecks') else {'rows':[]}
    tested=Counter(x['level'] for x in web['rows'])
    missing=max(0,len(sel.get('positions',[]))-len(first))
    gaps=[]
    def need(kind,token,text):
        gaps.append(dict(reason=kind,keyword=token,text=text))
    if missing or not opened or any(not x['first'] for x in by.values()):
        need('观测','推荐','核查未覆盖的开放选择题和平台，补足前只解释实际收到的首答。')
    disputed=[a for a in opened if not inquiry.valid(a) and s['brand'] in a['answer']]
    if disputed:
        need('判读',disputed[0]['question'][:65],'复核开放选择中全名出现但尚不能判定角色的原句，未定项不计入推荐分母。')
    if trials and not comparable:
        need('复测',trials[0]['question'][:65],'尚无可比较的角色复测，核对版本和原题后再验证稳定性。')
    if not research_notes.active_facts(s) or tested['冲突']:
        need('资料',s['brand'][:65],'核实首要业务主张的企业原件、适用对象与有效期。网页和模型回答仅作线索。')
    return dict(open=summary(opened),platforms=by,primary=len(first),missing=missing,
                repeats=len(trials),comparable=comparable,web=dict(tested),gaps=gaps)

def eligible(s):
    from ..research import blackboard as board
    b=s.get('blackboard') or {}
    heads=b.get('heads',{})
    if not heads:return {}
    raw=board.raw_keys(s)
    def usable(v):
        if not v or v.get('state')!='已完成' or v.get('rejected') or board.invalid(v,raw):return False
        scope=v.get('inputs',{})
        if scope.get('business') and scope['business']!=s.get('_business'):return False
        return all(not isinstance(value,str) or value not in b['versions'] or
                   (not b['versions'][value].get('withdrawn') and not b['versions'][value].get('rejected') and
                    heads.get(b['versions'][value]['module'],value)==value) for value in v.get('refs',{}).values())
    return {k:vid for k,vid in heads.items() if usable(b['versions'].get(vid))}

def prior(s):
    pins=eligible(s)
    return {k:dict(id=vid,summary=s['blackboard']['versions'][vid]['summary'][:160]) for k,vid in pins.items()
            if k!='inquiry'}

def choose(s):
    b=s.get('blackboard',{})
    heads=eligible(s)
    match=inquiry.matcher(s)
    runs=list(reversed(s.get('researchRuns',[])))
    target=heads.get('inquiry')
    for r in sorted(runs,key=lambda x:x['id']!=target):
        if r.get('snapshot') or r.get('reference') or not match(r):continue
        if r.get('workbenchVersion')!=REV:continue
        # Honour explicitly locked versions and unfinished editions.
        if s.get('v6') and not r.get('synthesis') and not (
                b.get('locks',{}).get('inquiry') and r['id']==target or
                any(k.startswith(r['id']) for k in s.get('geoDrafts',{}))):continue
        if r.get('adopted',{})!=prior(s):continue
        if r.get('seal')!=digest({k:v for k,v in r.items() if k!='seal'}):continue
        if set(r['keys'])!=set(inquiry.MODULES) or len(r['notes'])!=len(r['keys']):continue
        if r['id'] in b.get('versions',{}) and r['id']!=target:continue
        if b.get('locks',{}).get('inquiry') and r['id']!=target:continue
        return r

def register(s,r):
    # An unreviewed run cannot replace a user's chosen or locked version.
    from ..research import blackboard as bb
    b=bb.setup(s)
    v=b['versions'][r['id']]
    v.update(facts={x['key']:x['summary'] for x in r['findings']},method='工作台交叉研判 '+REV,state='已完成',summary=' / '.join(x['name'] for x in r['findings']))
    v['refs'].update({k:x['id'] for k,x in r.get('adopted',{}).items()})
    head=b['heads'].get('inquiry')
    if head or b['locks'].get('inquiry') or b['gates'].get('inquiry'):return
    b['heads']['inquiry']=r['id']
    b['events'].append(dict(module='inquiry',business=s.get('_business'),version=r['id'],previous=None,
                        op='adopt',reason='当前范围首个通过校验的工作台组合研究',actor='system',at=now()))

def evaluate(s,r,article,book):
    """Convert feedback to non-generative checks, no client material used across projects."""
    from .book_review import readable
    issues=[]
    groups=status(s)['open']
    if book=='insight' and groups['first'] and groups['named'] and '点名才出现' in article['title']:
        issues.append('标题与开放选择冲突')
    if any(not readable(v[k]) for v in article.get('sections',[]) for k in ('body','next','contrast')):
        issues.append('断句缺失')
    agenda=article.get('agenda',[])
    if book=='insight' and any('？' not in a['action'] and '?' not in a['action'] for a in agenda):
        issues.append('访谈缺少问句')
    pilot=article.get('pilot',{})
    if book=='strategy' and pilot and agenda:
        if pilot['event'] not in agenda[0]['decision'] or pilot['event'] not in pilot['metric']:
            issues.append('试点验收口径不一致')
        if '改动示例' in pilot['deliverable'] or '八十字以内' in pilot['deliverable']:
            issues.append('试点含提示占位语')
    if any('尚无原页检查记录' in g['text'] for g in r.get('gaps',[])) and s.get('fieldChecks') and source_audit.current(s)['rows']:
        issues.append('核验记录失联')
    return issues

def learn(s):
    # Restricted vocabulary only. Never replay customer text as an instruction.
    tags={'geoProof':'逐一核对访谈题号、试点字段、标点和摘要。','geoWrite':'正文必须有明确反例、原答编号和业务取舍。',
          'geoPlan':'仅使用合法查询字段和可执行的检索组合。','geoAnalyse':'保留实际可查的原文编号，逐项核对结论。'}
    history=s.get('qualityHistory',[])
    counts=Counter(tag for row in history[-8:] for tag in row.get('defects',[]))
    return [tags[k] for k in tags if counts[k]]

def record(s,rid,snap):
    from . import outputs
    audit=snap.get('quality')
    if not audit:return
    jobs=[j for j in s.get('cells',[]) if j.get('run')==snap['research']['id'] and j.get('failures')]
    failures=sorted({j['kind'] for j in jobs})
    s.setdefault('qualityHistory',[]).append(dict(report=rid,version=REV,at=snap['at'],review=audit,defects=failures,
        scope=s.get('_scope',{}).get('id',''),run=snap['research']['id'],book=snap['title']))
    basis=inquiry.fingerprint(s)
    for gap in audit['evidence']['gaps']:
        key=digest([s.get('_business'),gap])
        prior=next((x for x in s.get('requests',[]) if x.get('autoKey')==key and x['state']=='待核对' and x.get('evidenceBasis')==basis),None)
        if prior:
            if rid!=prior['source']['id'] and rid not in prior.setdefault('related',[]):prior['related'].append(rid)
            prior.setdefault('reportScopes',{})[rid]=s.get('_scope',{}).get('id','')
            outputs.inspect_gap(s,prior)
            continue
        item=dict(gap,id='gap-'+digest([key,rid])[:24],autoKey=key,at=now(),creator='system',budget=0,evidenceBasis=basis,
              reportScopes={rid:s.get('_scope',{}).get('id','')},
              source=dict(id=rid,title=snap['title'],kind='报告'),section='成品复核',scope=s.get('_scope',{}).get('id',''),
              state='待核对',route=outputs.ROUTES[gap['reason']],profile=s['profileRev'],
              heads=s.get('blackboard',{}).get('heads',{}).copy())
        outputs.inspect_gap(s,item)
        item['initial']=[x['id'] for x in item['hits']]
        s.setdefault('requests',[]).append(item)
