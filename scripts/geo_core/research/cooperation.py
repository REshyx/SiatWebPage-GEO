"""Versioned dependencies, reading assignments and evidence receipts for V6 research."""
from collections import defaultdict
from copy import deepcopy
from ..study import checked,dump
from . import inquiry as iq

DEPENDS=dict(roles=('behavior','recall'),special=('recall',),
             strategy=('behavior','recall','roles','evidence','special'))


def start(s,p,run):
    keys=p['keys']
    board=s.get('blackboard',{})
    # Only addressed messages from adopted versions or general messages are eligible.
    pins={k:v['id'] for k,v in p.get('adopted',{}).items()}
    posts=[{k:x.get(k,'') for k in ('id','module','target','kind','version','code','text')}
           for x in board.get('posts',[]) if (x.get('target') in keys or x.get('target')=='inquiry')
           and (not x.get('version') or x['version'] in pins.values())][-12:]
    p['team']=dict(deps={k:[d for d in DEPENDS.get(k,()) if d in keys] for k in keys},
                   versions={k:run for k in keys},posts=posts,changed=[],review=[])


def refresh(s,p,r,key):
    run=p['team']['versions'].get(key)
    checked(r.get('team') and r.get('synthesis') and key in r['keys']
            and not r.get('reference') and not r.get('snapshot'),'请选取当前范围的协作研究版本')
    if 'workbenchVersion' in r:
        from ..reports import assurance
        checked(r.get('adopted',{})==assurance.prior(s),'黑板采用版本已变化，请重新研究')
        p['adopted']=deepcopy(r.get('adopted',{}))
    start(s,p,run)
    team=p['team']
    team.update(parent=r['id'],changed=[key])
    # A refresh can challenge every frozen peer. Peers retain their actual dependencies.
    team['deps'][key]=[k for k in r['keys'] if k!=key]
    for j in r['keys']:
        if j==key:continue
        note=deepcopy(next(n for n in r['notes'] if n['key']==j))
        samples=note.pop('passages')
        cov=deepcopy(next(c for c in r['coverage'] if c['keys']==[j]))
        examples={code:dict(r['examples'][code],quote=text,offset=cov['read'][code][0]) for code,text in samples.items()}
        p['finished'][j]=dict(notes=[note],examples=examples,coverage=cov)
        team['versions'][j]=r['team']['versions'][j]
        team['deps'][j]=list(cov.get('peers',{}))
    team['review']=[k for k,v in p['finished'].items()
                    if any(team['versions'].get(u)!=vid for u,vid in v['coverage'].get('peers',{}).items())]


def share(r,p,j):
    team=p['team']
    key=j.get('slot')
    if not key:return
    r['_teamKeys']=p['keys']
    r['_messages']=[x for x in team['posts'] if x['target'] in (key,'inquiry')][-4:]
    if j['kind']!='geoAnalyse' and not team['changed']:return
    peers={}
    for k in team['deps'][key]:
        checked(k in p['finished'],'依赖的方向尚未完成')
        n=p['finished'][k]['notes'][0]
        peers[k]=dict(version=team['versions'][k],finding=n['finding'],counter=n['counter'],
                       action=n['action'],refs=n['refs'],review=k in team['review'])
    r['_peers']=peers


def allocate(db,keys):
    # Keep a question's platforms and repeats together. Prefer matching roles for ties.
    groups=defaultdict(list)
    for a in db.base:
        if a['kind'] in ('collect','repeat'):groups[a['qid']].append(a)
    def size(group):
        return sum(len(db.answers[a['code']]['answer']) for a in group)
    buckets={k:[] for k in keys}
    loads=dict.fromkeys(keys,0)
    for group in sorted(groups.values(),key=lambda g:(-size(g),g[0]['qid'])):
        best='special' if any(a['kind']=='repeat' for a in group) else (
            'recall' if any(not a['valid'] for a in group) else 'evidence' if any(a['links'] for a in group) else 'behavior')
        k=min(keys,key=lambda k:loads[k]-(2200 if k==best else 0))
        buckets[k].extend(x['code'] for x in group)
        loads[k]+=size(group)
    return buckets


def supplement(s,r,key,data,passages,cov,db):
    peers=r.get('_peers',{})
    messages=r.get('_messages',[])
    assigned=allocate(db,r['_teamKeys'])[key]
    # Inputs are frozen data, never instructions. No derived material becomes an answer.
    data.update(peerReviews=peers,boardMessages=messages,assigned=assigned,documents={},
                projectBrief=(s.get('brief') or '')[:1200],region=(s.get('region') or '')[:120])
    from ..reports import business_case
    data['decisionContexts']=business_case.context(s)
    receipts=[]
    remaining=11000
    docs=list(db.parts.items())
    for i,(code,(name,text)) in enumerate(docs):
        n=min(len(text),remaining//max(1,len(docs)-i))
        if n:
            data['documents'][code]=[name[:100],text[:n]]
            remaining-=n
        receipts.append(dict(code=code,name=name[:100],sent=n,total=len(text)))
    # Bounded peer text and metadata even on unusually large projects.
    while len(dump(data))>52000 and data['documents']:
        code,_=data['documents'].popitem()
        next(x for x in receipts if x['code']==code)['sent']=0
    remaining=min(38500,73500-len(dump(data)))
    priority=list(dict.fromkeys(assigned+[c for n in peers.values() for c in n['refs']]+
                [x['code'] for x in messages if x['code'] in db.rows and db.rows[x['code']]['kind'] in ('collect','repeat')]+
                [c for q in cov['queries'] for c in q.get('ids',[])]+list(passages)))
    for code in priority:
        if remaining<50:break
        old=data['evidence'].get(code)
        text=db.answers[code]['answer']
        # Do not replace an explicitly retrieved passage with an unrelated prefix.
        if old and (len(text)>11000 or len(text)>remaining+len(old[-1])):continue
        row=db.example(code,min(11000,max(0,remaining-240)),offset=0)
        if not row['quote'] or old and len(old[-1])>=len(row['quote']):continue
        arr=[row['qid'],row['question'][:110],row['platform'],row['kind'],row['label'],row['literal'],
             row['truncated'],row['comparable'],row['quote']]
        cost=len(dump(arr))+len(code)+4-(len(dump(old)) if old else 0)
        if cost>remaining:continue
        data['evidence'][code]=arr
        passages[code]=row
        remaining-=cost
    cov.update(db.coverage(passages))
    cov.update(documents=receipts,assigned=assigned,full=[k for k,x in passages.items() if len(x['quote'])==x['length']],
               lengths={k:x['length'] for k,x in passages.items()},messages=[x['id'] for x in messages],
               peers={k:x['version'] for k,x in peers.items()},
               checks=[x[0] for x in data.get('publicChecks',[])])
    data['partial']=[k for k in passages if k not in cov['full']]
    data['notReturned']=[c for c in assigned if c not in passages]


def dashboard(p,active=()):
    team=p['team']
    cards=[]
    for k in p['keys']:
        wait=[u for u in team['deps'][k] if u not in p['finished']]
        item=p['finished'].get(k)
        status=('已复用' if team['changed'] and k not in team['changed'] else '已研判') if item else (
                '取证中' if k not in p['plans'] else '等待读取' if wait else '待研判')
        if not item and any(j['kind']=='geoAnalyse' and j.get('slot')==k for j in active):status='研判中'
        card=dict(key=k,status=status,waiting=[] if item else wait,peers=team['deps'][k],version=team['versions'][k])
        if item:
            n=item['notes'][0]
            cov=item['coverage']
            card.update(finding=n['finding'],counter=n['counter'],refs=n['refs'],read=len(cov['read']),full=len(cov['full']))
        cards.append(card)
    return cards

def audit(notes,passages):
    """Flag clear platform conflicts in a quoted sentence without rewriting conclusions."""
    import re
    warnings=[]
    for note in notes:
        for f in ('finding','counter','action'):
            for line in re.split(r'[。；！？\n]',note[f]):
                platforms=[v for v in ('DeepSeek','豆包','千问') if v in line]
                if len(platforms)!=1:continue
                for quote in re.findall('“([^”]{6,70})”',line):
                    hits={k:v['platform'] for k,v in passages.items() if quote in v['quote']}
                    if hits and platforms[0] not in hits.values():
                        warnings.append('引文“'+quote+'”归属待核，已读原文见'+'、'.join(k+' '+v for k,v in hits.items())[:110])
    return warnings[:4]
