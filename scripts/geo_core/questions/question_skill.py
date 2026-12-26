"""Opt-in pre-collection question research. No answer, search or report calls."""
from ..paths import SKILLS
from ..agents import catalog
import re
from .. import study as f

MODE = 'research-v1'
OLD = 'natural-v1'
EXTRA = 3
STEPS = tuple(row[0] for row in catalog.QUESTION_STEPS.values())
SOURCE = SKILLS / catalog.QUESTION_SKILL / 'SKILL.md'


def mode(b):
    value = b.get('questionMode', OLD)
    f.checked(value in (OLD,MODE),'未知出题方式')
    return value


def begin(s):
    text = SOURCE.read_text(encoding='utf8')
    parts = re.split(r'^## (\w+)\s*$',text,flags=re.M)
    prompts = dict(zip(parts[1::2],parts[2::2]))
    f.checked(tuple(prompts)==STEPS and all(v.strip() for v in prompts.values()),'提问研究指令不完整')
    s.update(version=MODE,questionSkill=dict(version=MODE,hash=f.digest(text),prompts=prompts))


def ask(g,s,j,log,step,data,schema,limit,temp):
    skill=s['questionSkill']
    log.update(skill=MODE,step=step,skillHash=skill['hash'])
    prompt=skill['prompts'][step].strip()+'\n输出约定\n'+schema+'\n输入材料\n'+f.dump(data)
    return f.ask(g,j['model'],prompt,limit,temp,log)


def string(obj,key,limit=300,required=True):
    value=obj.get(key,'')
    f.checked(isinstance(value,str) and (value.strip() or not required),key+' 缺失或格式无效')
    return value.strip()[:limit]


def items(obj,key,limit):
    seq=obj.get(key)
    f.checked(isinstance(seq,list) and len(seq)<=limit and all(isinstance(v,dict) for v in seq),key+' 不是有效数组')
    return seq


def refs(obj,key,allowed):
    a=obj.get(key)
    f.checked(isinstance(a,list) and all(isinstance(i,str) and i in allowed for i in a),key+' 含未知题号')
    return list(dict.fromkeys(a))


def matches(x,allowed,valid):
    # Evidence links are advisory. Drop invented links with a visible warning.
    ids=x.get('ids')
    f.checked(isinstance(ids,list) and all(isinstance(i,str) for i in ids),'观察目标题号格式无效')
    clean=list(dict.fromkeys(i for i in ids if i in valid))
    missing=sum(i not in allowed for i in ids)
    why=string(x,'why')
    if missing:
        why='已忽略 %d 个无法匹配的题号，请核实依据。'%missing+why
    row=dict(target=string(x,'target',90),ids=clean,why=why)
    if type(x.get('weight')) is int and 1<=x['weight']<=10:
        row['weight']=x['weight']
    return row


def generate(g,s,j,log):
    n=s['count']
    keys=['Q%02d'%(i+1) for i in range(n)]
    data=dict(brand=s['brand'],brief=s['questionSkill']['scope']['brief'])
    schema='只返回一个合法 JSON 对象，恰好 %d 对键值，英文双引号。逐个填写下列全部键，每个值仅为一道自然问句字符串，不能跳号。'%n+f.dump(dict.fromkeys(keys,'首问'))
    obj=ask(g,s,j,log,'generate',data,schema,4200,.94)
    log['received']=len(obj)
    f.checked(set(obj)==set(keys) and all(isinstance(t,str) and 1<=len(t.strip())<=300 for t in obj.values()),'首问题号、数量或长度不符')
    return [obj[k].strip() for k in keys]


def run(g,s,j,log):
    q=s['questionSkill']
    kind=j['kind']
    if kind=='generate':
        return generate(g,s,j,log)
    if kind=='classify':
        log.update(skill=MODE,step='classify',skillHash=q['hash'])
        return f.classify(g,s,log)
    context={k:s.get(k) for k in ('brand','goal','exclude','region','store','matter','counter','aliases')}
    if s.get('simFocus'):
        context['focus']=s['simFocus']
    if j.get('mission'):
        context.update(focus=s['mission']['focus'])
    if kind=='qScope':
        from ..reports import business_case
        if business_case.sectors(s):context.update(business_case.context(s))
        obj=ask(g,s,j,log,'scope',dict(context,brief=s['brief']),
                '{"brief":"给出题者的独立业务简述，300字内。区分整体与具体对象，保留原简述中影响选择的地域、位置、规格和交付条件，标清待核信息","hypothesis":"客群、触发、条件组合和关联假设，300字内","test":"可观察的判断及反例","unknown":"证据不足处","plan":[{"target":"研究判断","weight":5,"why":"投入依据"}],"dimensions":{"people":["客群"],"triggers":["触发情境"],"criteria":["选择条件"]}}。每个维度列出至多五条短语，逐字摘自 hypothesis。plan 按研究目标建议 1 至 8 项观察任务与相对优先级（1 到 10 整数），勿估计人群比例。',2200,.3)
        result={k:string(obj,k,800) for k in ('brief','hypothesis','test','unknown')}
        if isinstance(obj.get('plan'),list):
            result['plan']=[dict(target=x['target'][:90],weight=x['weight'],why=x['why'][:200])
                for x in obj['plan'][:8] if isinstance(x,dict) and isinstance(x.get('target'),str)
                and isinstance(x.get('why'),str) and type(x.get('weight')) is int and 1<=x['weight']<=10]
        dims=obj.get('dimensions')
        if isinstance(dims,dict):
            excerpts={}
            for key in ('people','triggers','criteria'):
                values=dims.get(key)
                if isinstance(values,list):
                    excerpts[key]=list(dict.fromkeys(x.strip() for x in values if isinstance(x,str)
                                        and 0<len(x.strip())<=36 and x.strip() in result['hypothesis']))[:5]
            if any(excerpts.values()):
                result['dimensions']=excerpts
        return result
    pool={x['id']:x for x in s['pool']}
    context.update(scope=q['scope'],questions={i:[x['text'],x['intent']] for i,x in pool.items()})
    if s.get('simFocus'):
        context['focus']=s['simFocus']
    if kind=='qAudit':
        obj=ask(g,s,j,log,'audit',context,
          '{"summary":"整体审查及反例","checks":[{"target":"观察目标","ids":["合格原题号"],"why":"理由或缺口"}],"reject":["建议排除的题号"],"add":[{"text":"建议补题","intent":"主意图","why":"未覆盖的需要"}]}。checks 1至8项，add最多4条。只使用 questions 中的原题编号，区分 D、Q、B 并保留前导零，逐个列出，严禁编号区间。不得引用补题编号。没有就给空数组，不输出占位值。',4200,.25)
        checks=[matches(x,pool,pool) for x in items(obj,'checks',8)]
        f.checked(checks,'无审查目标')
        additions=[]
        seen={norm(x['text']) for x in pool.values()}
        for x in items(obj,'add',4):
            txt=string(x,'text')
            if not norm(txt) or norm(txt) in seen:
                continue
            seen.add(norm(txt))
            additions.append(dict(id='R%02d'%(len(additions)+1),text=txt,intent=string(x,'intent',22),why=string(x,'why',100)))
        return dict(summary=string(obj,'summary',600),checks=checks,reject=refs(obj,'reject',pool),add=additions)
    audit=q['audit']
    suggested={x['id']:x for x in audit['add']}
    allowed=set(pool)|set(suggested)
    context.update(audit=audit)
    rules='keep 只能从以下补题编号逐字选取：'+f.dump(sorted(suggested))+'。不采纳或无补题时 keep 必须是 []。reject 只列原题对象，不能填 R 题。所有编号保留前导零，不要数字、分隔说明或编号范围。priority 和 checks 只能引用未剔除原题与 keep 中的编号。'
    obj=ask(g,s,j,log,'review',context,
       rules+'{"strategy":"取舍策略","limit":"证据或覆盖限制","keep":["采纳的R题号"],"reject":[{"id":"明确剔除的原题号","why":"该题全局无效的具体依据"}],"priority":[{"id":"题号","why":"新增的观察价值"}],"checks":[{"target":"观察目标","ids":["真正合格的题号"],"why":"核对依据或缺口和研究优先级理由","weight":5}]}。priority按优先顺序列代表和备选，最多12题。checks 1至8项。每项目标给出 1 至 10 的整数 weight，按委托重点和实际候选修正 plan 的研究优先级，不能当作用户占比。没有对应题号时用空数组。',4600,.15)
    keep=refs(obj,'keep',suggested)
    reasons={}
    for row in items(obj,'reject',len(pool)):
        i=string(row,'id')
        f.checked(i in pool,'剔除题号无效')
        reasons[i]=string(row,'why',150)
    reject=list(reasons)
    valid=(set(pool)-set(reject))|set(keep)
    priority=[]
    # The model may rank more alternatives than requested. Retain the leading valid choices in order.
    for row in items(obj,'priority',max(12,len(allowed)))[:12]:
        i=string(row,'id')
        f.checked(i in allowed,'诊断建议题号无效')
        if i in valid and not any(v['id']==i for v in priority):
            priority.append(dict(id=i,why=string(row,'why',100)))
    checks=[matches(x,allowed,valid) for x in items(obj,'checks',8)]
    f.checked(checks,'未给出覆盖复核')
    return dict(strategy=string(obj,'strategy',500),limit=string(obj,'limit',500),keep=keep,reject=reject,reasons=reasons,
                priority=priority,checks=checks)


def norm(t):
    return re.sub(r'[\s？?，,。！!]','',t)


def merge(s,k,result):
    q=s['questionSkill']
    q[{'qScope':'scope','qAudit':'audit','qReview':'review'}[k]]=result
    if k!='qReview':
        return
    for x in q['audit']['add']:
        if x['id'] in result['keep']:
            s['pool'].append(dict(x,named=f.named(s,x['text']),origin='模拟补题',phase='补缺',
                                  score=1,members=[x['id']],supplement=True))


def excluded(s):
    return set(s.get('questionSkill',{}).get('review',{}).get('reject',[]))|{x['id'] for x in s['pool'] if x['score']==0}


def select(s,pool,n,d,seed,spread=False,fill=False):
    review=f.checked(s['questionSkill'].get('review'),'提问复核未完成，请先补齐任务')
    primary=[x for x in pool if not x.get('supplement')]
    f.checked(n<=len(primary),'可抽基准题不足，补题仅用于诊断')
    f.checked(0<=d<=len(pool),'请检查诊断题数')
    chosen={x['id']:x for x in f.sample(primary,n,0,seed)}
    by={x['id']:x for x in pool}
    ranking={x['id']:x['why'] for x in review['priority'] if x['id'] in by}
    if spread and not fill:
        # Preserve model order within each pass. Only use model-defined targets.
        first={}
        seen=set()
        for i,why in ranking.items():
            targets={c['target'] for c in review['checks'] if i in c['ids']}
            if targets-seen:
                first[i]=why
                seen.update(targets)
        ranking={**first,**ranking}
    for x in f.sample(pool,1,d,seed):
        if x['diagnostic']:
            ranking.setdefault(x['id'],x['why'])
    if fill:
        for x in pool:
            ranking.setdefault(x['id'],x['why'])
        coverage={i:{c['target'] for c in review['checks'] if i in c['ids']} for i in by}
        seen=set().union(*(coverage[i] for i in chosen))
        remaining=[i for i in ranking if i not in chosen]
        f.checked(d<=len(remaining),'补缺模式要求基准题与诊断题不重复，请减少题数')
        for _ in range(d):
            i=max(remaining,key=lambda k:len(coverage[k]-seen))
            remaining.remove(i)
            extra=sorted(coverage[i]-seen)
            seen.update(extra)
            why=('补足 '+'、'.join(extra)+' · ' if extra else '顺位补足 · ')+ranking[i]
            chosen[i]=dict(by[i],base=False,prob=None,diagnostic=True,why=why)
        return list(chosen.values())
    for i,why in list(ranking.items())[:d]:
        chosen.setdefault(i,dict(by[i],base=False,prob=None)).update(diagnostic=True,why=why)
    return list(chosen.values())


def coverage(s,pool,rows):
    available={x['id'] for x in pool}
    chosen={x['id'] for x in rows}
    return [dict(target=c['target'],candidates=[i for i in c['ids'] if i in available],
                 selected=[i for i in c['ids'] if i in chosen]) for c in s['questionSkill']['review']['checks']]
