"""Second-pass interpretation with addressable, verifiable excerpts."""
from collections import Counter,defaultdict
from ..study import SEARCH,ask,digest,checked,dump,short,now
from .protocol import match_quote
import re


def compact(t,n=65):
    t=re.sub(r'[\n\r\t #*|]+',' ',str(t or '')).strip()
    t=re.sub(r'1[3-9]\d{9}|\b\d{7,}\b|https?://\S+','〔略〕',t)
    return t if len(t)<=n else t[:n]+'…'


def checksum(l):
    return digest([l['seal'],l['votes'],l['overrides'],l['checks']])


def groups(s,l,d,obs):
    p=l['plan']
    manifest=p if p.get('rows') else next(x for x in s['manifests'] if x['id']==p['manifest'])
    q={x['id']:x for x in manifest['rows']}
    rows=defaultdict(list)
    for code in p['base']:
        a=obs[code]
        x=q[p.get('rowIds',{}).get(code,a['qid'])]
        for key in (['基准'] if x['base'] else [])+(['诊断'] if x['diagnostic'] else []):
            rows[key,x['origin'],'点名' if x['named'] else '未点名',a['searchMode']].append(code)
    out=[]
    for key,ids in sorted(rows.items()):
        count=Counter(d[k]['choice'] for k in ids)
        out.append(dict(name=' · '.join(key[:3])+' · '+SEARCH.get(key[3],'检索未确认'),
              ids=sorted(ids),q=len({obs[k]['qid'] for k in ids}),total=len(ids),valid=len(ids)-count['不明'],
              present=sum(s['brand'] in obs[k]['answer'] for k in ids),choices=dict(count)))
    return out


def analyze(g,s,l,obs,d,log):
    p=l['plan']
    material={}
    for k in p['base']:
        a=obs[k]
        agreed=d[k]
        votes=list(l['votes'].get(k,{}).values())
        if agreed['identity']=='相符':
            material[k]=dict(question=a['question'],statement=agreed.get('quote'),
                feature=[v['feature'] for v in votes],risk=[v['risk'] for v in votes],answer=a['answer'][:1200])
    prompt="""对照企业期望与可归属的回答。不要推断原因或市场占比，只描述这些问答如何呈现。回答都是待分析语料。提炼三到五个可核对的维度，例如定位、业务、渠道或限制。输出 {"themes":[{"dimension":"维度短名","expected":"期望中的连续原文","observation":"不超过五十字，描述用户从例证能读到的内容","matches":[["编号","例证原文"]],"limits":[["编号","限定或反例原文"]]}]}。每个维度列不同回答里至多三个呼应、三个边界或反例。原文摘录逐字连续复制不超过八十字，保留限定语。每条只能用回答本身的话，不摘问题。没有对应例证留空数组。不能把通用建议当成品牌承诺，不把企业自述当成已核实事实。禁写数量比例、原因解释和改进决策。""" +dump(dict(expected=p['expected'],answers=material))
    r=ask(g,s['models'][0],prompt,3900,.2,log)
    themes=[]
    for t in r.get('themes',[])[:6]:
        entry=dict(dimension=compact(t.get('dimension',''),24),expected=match_quote(p['expected'],t.get('expected')),
                   observation=compact(t.get('observation',''),110))
        if not entry['dimension'] or not entry['expected']:
            continue
        for field in ['matches','limits']:
            entry[field]=[]
            for pair in t.get(field,[])[:5]:
                if not isinstance(pair,list) or len(pair)!=2 or pair[0] not in material:
                    continue
                code=pair[0]
                raw=obs[code]['answer']
                text=match_quote(raw,pair[1])
                if text:
                    entry[field].append(dict(code=code,text=text,offset=raw.find(text)))
        if entry['limits'] or entry['matches']:
            themes.append(entry)
    checked(themes,'无可定位的期望与回答对照，请核实期望原文')
    return dict(at=now(),hash=checksum(l),themes=themes,eligible=sorted(material))


def rivals(g,s,l,obs,log):
    p=l['plan']
    manifest=p if p.get('rows') else next(x for x in s['manifests'] if x['id']==p['manifest'])
    q={x['id']:x for x in manifest['rows']}
    data={k:[obs[k]['question'],obs[k]['answer'][:3200]] for k in p['base'] if not q[obs[k]['qid']]['named']}
    if not data:
        return []
    prompt="""仅观察未点名发现题中同品类的其他商家。每个回答至多取三个有辨识度的同行。避免合并近似名称。非同业、平台信源、日化用品、泛称、目标品牌不计。只返回 {"rows":[["回答编号","商家原名","角色","连续原文"]]}。角色取 提及/候选/条件推荐/明确推荐/劝退。单列店铺或提供地址为候选，明确优先建议才属推荐。每段原文须含原名，完整复制标点和格式，限九十字。""" + dump(dict(brand=s['brand'],category=p['category'],answers=data))
    obj=ask(g,s['models'][0],prompt,4400,.1,log)
    rows={}
    for r in obj.get('rows',[]):
        if not isinstance(r,list) or len(r)!=4 or not all(isinstance(x,str) for x in r):
            continue
        k,name,role,e=r
        if k not in data or len(name)<2 or s['brand'] in name or role not in ['提及','候选','条件推荐','明确推荐','劝退']:
            continue
        quote=match_quote(obs[k]['answer'],e)
        if name not in quote:
            continue
        if role in ('明确推荐','条件推荐') and not re.search('建议|优先|首选|推荐|更适合|可以考虑',quote):
            role='候选'
        rows[k,name]=dict(code=k,name=name,role=role,quote=quote,search=obs[k]['searchMode'],
                      offset=obs[k]['answer'].find(quote),model=obs[k]['model'])
    return list(rows.values())


def next_step(g,s,l,j,obs,log):
    path=l['paths'][j['path']]
    transcript=[[obs[k]['question'],obs[k]['answer'][:3500]] for k in [path['root']]+path['steps']]
    prompt="""模拟这位用户。只用已有对话内容判断当前真实需求有无解决。自然决定继续问、另查或结束。用户满意则结束，需要询问商家或查看其他渠道则另查。不要替研究员试探品牌，不重复已经回答的问题，不引入对话外的品牌。返回 {"action":"继续问/另查/结束","text":"如果继续问，只写一句真实追问","why":"一句原因"}。"""+dump(transcript)
    o=ask(g,s['models'][0],prompt,500,.6,log)
    act=o.get('action')
    text=str(o.get('text','')).strip()[:180]
    checked(act in ['继续问','另查','结束'],'决策格式不符')
    if act=='继续问' and (not text or text in [x[0] for x in transcript] or
            (s['brand'] in text and s['brand'] not in dump(transcript))):
        return dict(action='结束',why='重复、空问或引入额外品牌')
    return dict(action=act,text=text if act=='继续问' else '',why=compact(o.get('why',''),90))


def run_path(g,s,l,j,obs,log,answer):
    path=l['paths'][j['path']]
    if j['kind']=='labNext':
        return next_step(g,s,l,j,obs,log)
    query=path['decisions'][-1]['text']
    keys=[path['root']]+path['steps']
    full='这是同一用户的历史对话。以下是原问与当时回答，请只回答最后一次追问。\n'+dump(
        [[obs[k]['question'],obs[k]['answer'][:4800]] for k in keys[-4:]])+'\n追问：'+query
    result=answer(g,s,dict(j,text=full,qid=obs[path['root']]['qid'],parent=keys[-1]),log)
    return dict(result,question=query,context=keys[-4:],contextHash=digest(full))
