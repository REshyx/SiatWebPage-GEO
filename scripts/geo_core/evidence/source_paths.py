"""Read-only views of native tool steps and cached evidence, never a model attribution."""
import re
from collections import defaultdict
from ..research import brand_research as brand
from ..study import digest

ELIGIBLE = ('支持','部分支持')
ADOPTION = ('无法判断','可能采纳','未见对应')
# Keep decimal punctuation and signs. Do not turn 1.5 into 15 or merge rows of a table.
SKIP = re.compile(r'[\s*_#\u200b]')
GENERIC = re.compile(r'仅供参考|免责声明|以实际|如有疑问|版权所有|隐私政策|点击查看|请咨询|京ICP|ICP备案|https?://|温馨提示',re.I)


def normalize(s):
    return SKIP.sub('',s).lower()


def segments(text):
    for m in re.finditer(r'[^\r\n。！？；]{8,}',text):
        raw=m.group()
        if GENERIC.search(raw):
            continue
        offsets=[i for i,c in enumerate(raw) if not SKIP.match(c)]
        clean=''.join(raw[i] for i in offsets).lower()
        if len(clean)==len(offsets):
            yield clean,raw,offsets


def anchors(answer,question,names):
    # Reject echoes of the supplied question, subject names alone and repeated boilerplate.
    index=defaultdict(list)
    for clean,raw,offsets in segments(answer):
        for i in range(len(clean)-9):
            token=clean[i:i+10]
            if len(index[token])<3:
                index[token].append((clean,raw,offsets,i))
    omit=[normalize(t) for t in [question,*names] if t]
    return index,omit


def cuts_number(text,start,end):
    digits=r'[0-9.,，．]'
    return bool((start and text[start].isdigit() and re.match(digits,text[start-1])) or
                (end<len(text) and text[end-1].isdigit() and re.match(digits,text[end])))


def overlap(index,omit,page):
    best=9
    chosen=None
    for clean,raw,ix in segments(page):
        i=0
        while i<=len(clean)-10:
            step=1
            for text,answer,ax,j in index.get(clean[i:i+10],()):
                n=10
                while n<min(96,len(text)-j,len(clean)-i) and text[j+n]==clean[i+n]:
                    n+=1
                step=max(step,n-9)
                part=clean[i:i+n]
                if n<=best or cuts_number(text,j,j+n) or cuts_number(clean,i,i+n) or any(part in x for x in omit):
                    continue
                unique=part
                for x in omit:
                    unique=unique.replace(x,'')
                if len(set(unique))<5 or not re.search('[一-鿿a-z]',unique):
                    continue
                claim=answer[ax[j]:ax[j+n-1]+1]
                quote=raw[ix[i]:ix[i+n-1]+1]
                if len(claim)>260 or len(quote)>360:
                    continue
                best=n
                chosen=dict(claim=claim,quote=quote,size=n)
            i+=step
    return chosen


def trace(a):
    steps=[]
    for t in a.get('trace',[]):
        if not isinstance(t,dict):
            continue
        z=t.get('args') or {}
        qs=z.get('queries') or z.get('query') or []
        if isinstance(qs,str):
            qs=[qs]
        steps.append(dict(name=t.get('name',''),op=t.get('op','search'),status=t.get('status') or
                          ('完成' if t.get('ok') else '未知'),queries=[q for q in qs if isinstance(q,str) and q.strip()],
                          results=z.get('results') if type(z.get('results'))==int else None))
    return steps


def describe(a,x,pages,cache,target):
    steps=trace(a)
    terms=list(dict.fromkeys(q for t in steps for q in t['queries']))
    names=[target]+[p['canonical'] for p in x['peers']]
    labels=defaultdict(set)
    positions=defaultdict(list)
    for z in x['links']:
        labels[z['id']].add(z['layer'])
    signals={}
    for r in a.get('refs',[]):
        url=brand.link(r.get('url'))
        if not url:
            continue
        k='L'+digest(url)[:15]
        if k not in labels:
            continue
        for pair in r.get('retrieval',[]):
            if (isinstance(pair,(list,tuple)) and len(pair)==2 and all(type(z)==int and z>0 for z in pair)
                    and pair[0]<=len(steps) and pair not in positions[k]):
                positions[k].append(pair)
        # A title or snippet is usable for ordering reads only.
        brief=(r.get('title') or '')+' '+(r.get('snippet') or '')
        signals[k]=max(signals.get(k,0),sum(1 for t in names if t and t in brief))
    overlap_index=None
    matches=[]
    select=[]
    seen=0
    for k,ls in labels.items():
        if '检索候选' not in ls or '平台引用' in ls:
            continue
        row=cache.get(k,{})
        if row.get('text'):
            seen+=1
            if overlap_index is None:
                overlap_index=anchors(a['answer'],x['question'],names)
            hit=overlap(*overlap_index,row['text'])
            if hit:
                matches.append(dict(page=k,identity=company_name(hit['claim']),**hit))
        elif k not in cache:
            rank=min((n for _,n in positions.get(k,[])),default=9999)
            select.append((-signals.get(k,0),rank,k))
    # Avoid showing four mirrors of the same article as four independent leads.
    picks=[]
    hosts=set()
    for score,rank,k in sorted(select):
        host=pages[k]['host']
        if host in hosts:
            continue
        hosts.add(host)
        picks.append(dict(page=k,why='标题或摘要含研究对象' if score else
                          ('返回靠前 · 第 '+str(rank)+' 项' if rank!=9999 else '待查候选')))
        if len(picks)==4:
            break
    matches.sort(key=lambda m:-m['size'])
    return dict(steps=steps,terms=terms,provider=a.get('provider',''),effort=a.get('observation',{}).get('effort',''),
                mentions=any(target and target in q for q in terms),positions=dict(positions),
                matches=matches,read=seen,picks=picks)


def paths(s,rows,pages,cache):
    return {x['code']:describe(s['answers'][x['aid']],x,pages,cache,s['brand'])
            for x in rows if not x['truncated'] and x['aid'] in s['answers']}

def company_name(text):
    label=normalize(text).strip('“”‘’"《》。，、.,')
    return bool(re.fullmatch(r'[a-z0-9一-鿿()（）·]{2,48}(?:有限责任公司|有限公司|股份公司)',label))


def specific(anchor,claim,quote,question,subject):
    """Conservative threshold for suggestions. Humans can check paraphrases directly."""
    if not isinstance(anchor,str) or company_name(anchor) or not 4<=len(anchor)<=48 or anchor not in claim or anchor not in quote:
        return False
    a=normalize(anchor)
    residue=a.replace(normalize(subject),'')
    residue=re.sub('有限公司|股份公司|有限责任公司|品牌|集团|公司','',residue)
    return (len(residue)>=4 and len(set(residue))>=3 and residue not in normalize(question)
            and not GENERIC.search(a) and bool(re.search('[一-鿿a-z0-9]',residue)))
