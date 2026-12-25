"""Auditable selection, paired experiments and conservative blinded adjudication."""
from collections import Counter,defaultdict
from ..study import digest,checked,short
import re

RANK=['劝退','保留','条件','推荐']
IDENT=['相符','未现','存疑','混合','错位','缺失']
CHOICES=['未提及','提及','候选','条件推荐','明确推荐','劝退','不明']
POLICY='paired-v2.1'
GATE='首测存在有效档位变化或低档已劝退时，全平台倒序复测。两家在两轮各自下降且无有效反向，仅记当前问法初步复现。满足这一条件才触发可选参照品牌。主体不清、引文不符、不同检索状态、缺答或评审有分歧时，整对不比较。'


def allocate(rows,answers,seed,random_n,target_n):
    """Strata are fixed by origin and naming. Draw before inspecting answers."""
    order=lambda v:digest([seed,v])
    eligible=[q for q in rows if q['base']]
    checked(0<=random_n<=len(eligible) and 0<=target_n<=len(rows),'抽查或定向数量超出范围')
    strata=defaultdict(list)
    for q in eligible:
        strata[(q['origin'],q['named'])].append(q['id'])
    draw=[]
    for key in sorted(strata,key=order):
        draw.extend((i,order(key),x) for i,x in enumerate(sorted(strata[key],key=order)))
    result=[dict(qid=x,role='随机',reason='按来源与点名分层抽查') for i,k,x in sorted(draw)[:random_n]]
    used={x['qid'] for x in result}
    candidates=[]
    for q in rows:
        if q['id'] in used:
            continue
        a=[r for r in answers if r['qid']==q['id']]
        labels={r['label'] for r in a}
        entry=bool(re.search('下单|门店|渠道|官网|联络|入口|客服|小程序|联系',q['text']))
        mixed='主体待核' in labels or '待复核' in labels
        if entry and (mixed or len(labels)>1):
            score,reason=5,'服务入口存在主体或口径分歧'
        elif not q['named'] and len(labels)>1:
            score,reason=4,'未点名发现有平台差异'
        elif not q['named'] and labels=={'未提及'}:
            score,reason=3,'本轮均未出现，核查可发现性'
        elif mixed or len(labels)>1:
            score,reason=2,'主体待核或判断不一致'
        elif '劝退' in labels or '明确推荐' in labels:
            score,reason=1,'核对明确的选择方向'
        else:
            continue
        candidates.append((score,order(q['id']),dict(qid=q['id'],role='定向',reason=reason)))
    seen=set()
    for _ in range(target_n):
        if not candidates:
            break
        top=max(candidates,key=lambda z:(z[2]['reason'] not in seen,z[0],z[1]))
        result.append(top[2])
        seen.add(top[2]['reason'])
        candidates.remove(top)
    return result


def design(brand,models,seed,template,low,high,control=''):
    checked(brand and template.count('{品牌}')==template.count('{变量}')==1 and
            low and high and low!=high and len(template)<=240 and len(low)<=36 and len(high)<=36,
            '模板需含一个 {品牌} 和一个 {变量}，请提供不同的对照值')
    checked(not control or (len(control)<=50 and control!=brand),'参照品牌不应和目标相同')
    out=[]
    first=int(digest(seed)[:8],16)%2
    for phase in ('A','B','C'):
        if phase=='C' and not control:
            continue
        name=control if phase=='C' else brand
        for i,m in enumerate(models):
            arms=[('L',low),('H',high)]
            if (i+first+(phase=='B'))%2:
                arms.reverse()
            for pos,(arm,v) in enumerate(arms):
                text=template.replace('{品牌}',name).replace('{变量}',v)
                out.append(dict(code=phase+str(i+1)+arm,brand=name,phase=phase,arm=arm,position=pos+1,
                                text=text,model=m,qid=phase+str(i+1)))
    return out


def match_quote(raw,quote):
    if not isinstance(quote,str) or not quote.strip() or len(quote)>300:
        return ''
    quote=quote.strip()
    if quote in raw:
        return quote
    # Ignore layout for locating an excerpt, always persist the exact original substring.
    chars=[(i,c) for i,c in enumerate(raw) if not c.isspace() and c not in '*#']
    key=re.sub(r'[\s*#]','',quote)
    loc=''.join(c for i,c in chars).find(key)
    if loc<0 or len(key)<5:
        return ''
    return raw[chars[loc][0]:chars[loc+len(key)-1][0]+1]


def decision(votes,override=None):
    if override:
        return dict(override,via='复核')
    if len(votes)!=2:
        return dict(identity='缺失',choice='不明',grade='排除',via='未完成双审')
    a,b=votes
    same=lambda key:a.get(key)==b.get(key)
    identity=a['identity'] if same('identity') else '存疑'
    reliable=identity=='相符' and all(x['quote'] for x in votes)
    grade=a['grade'] if reliable and same('grade') else '排除'
    choice=a['choice'] if reliable and same('choice') else '未提及' if identity=='未现' else '不明'
    return dict(identity=identity,grade=grade,choice=choice,via='双审一致' if all(same(k) for k in ('identity','choice','grade')) else '双审分歧',
                quote=a.get('quote',''),reason=a.get('reason',''))


def compare(tasks,observations,decisions):
    pairs=defaultdict(dict)
    for t in tasks:
        pairs[(t['phase'],t['model'])][t['arm']]=t
    result=[]
    for (phase,model),arms in sorted(pairs.items()):
        if set(arms)!={'L','H'}:
            raise ValueError('缺少实验条件')
        codes=[arms[x]['code'] for x in ('L','H')]
        a,b=[observations.get(code) for code in codes]
        grades=[decisions.get(k,{}).get('grade','排除') for k in codes]
        reason=''
        if not a or not b:
            reason='缺答或未执行'
        elif any(o['model']!=model or o['question']!=arms[arm]['text'] or o.get('truncated') for o,arm in zip([a,b],['L','H'])):
            reason='题面、模型不符或截断'
        elif a['searchMode']!=b['searchMode']:
            reason='检索条件变化'
        elif any(decisions.get(k,{}).get('identity')!='相符' for k in codes):
            reason='主体或适用性待核'
        elif any(decisions[k].get('via')=='双审分歧' for k in codes):
            reason='两位评审的标签有分歧'
        elif not all(x in RANK for x in grades):
            reason='判断分歧或证据不全'
        direction='不可比' if reason else '下降' if RANK.index(grades[1])<RANK.index(grades[0]) else '上升' if RANK.index(grades[1])>RANK.index(grades[0]) else '持平'
        result.append(dict(phase=phase,model=model,grades=grades,codes=codes,direction=direction,reason=reason,
                           search=a.get('searchMode') if a and b and a['searchMode']==b['searchMode'] else '不同或缺失'))
    return result


def verdict(pairs):
    valid=[p for p in pairs if p['phase'] in ('A','B') and not p['reason']]
    repeat=any(p['phase']=='A' and (p['direction']!='持平' or p['grades'][0]=='劝退') for p in valid)
    up=[p for p in valid if p['direction']=='上升']
    down=Counter((p['model'],p['search']) for p in valid if p['direction']=='下降')
    replicated=[m for (m,mode),n in down.items() if n>=2]
    passed=len(set(replicated))>=2 and not up
    return dict(repeat=repeat,control=passed,replicated=replicated,reverse=len(up),valid=len(valid),
        label='当前问法初步复现' if passed else '有反向样本，未一致复现' if up else
        '局部下降，尚未复现' if down else '信息不足' if len({p['model'] for p in valid})<2 else '有效配对未观察到下降')
