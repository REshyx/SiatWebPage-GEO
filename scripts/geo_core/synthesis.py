"""Build finding-level evidence from one engagement. No requests or global counters."""
from collections import Counter, defaultdict
from . import specialist as lab, publication
from .study import digest, checked, short
from .insights import compact

TOPICS={'query':'提问与需求','find':'未点名发现','identity':'主体与业务','mind':'定位与认知',
        'market':'推荐与竞品','source':'主张与原页','repeat':'同题复测','pair':'单因素实验','path':'用户路径'}
MODES={'first':'用户提问洞察与初步发现','full':'综合诊断','brief':'发现简报'}
CHARTS={'bars':'分组条形','list':'数据清单','compare':'对照表'}
SEARCH={'native':'有检索轨迹','unconfirmed':'检索未确认','none':'无检索','tools':'工具检索'}
BOUND={
 'query':'模拟问句与公开联想分开观察。题库中的频次不能代表消费者需求占比。',
 'find':'只查未点名首答中的品牌全名。字面出现不代表推荐，未出现也不能推出市场表现。',
 'identity':'只描述回答指向的对象。跨行业或多主体的表述不能作为企业事实。',
 'mind':'企业自述与回答分开。否定和转述也会命中，缺少原词不能排除近义表达。',
 'market':'仅观察未点名题中的同行摘录。按回答和原名记录，提及、备选与推荐分开，不能推算市场份额。',
 'source':'抽取网页核对具体主张。返回文本包括加载页。缺少依据不能证明服务不存在。',
 'repeat':'只比较原题、同模型、同检索状态且角色可判的两次回答。定向样本不外推。',
 'pair':'同一模型内按冻结条件比较。档位持平可能受最低档限制，不能据此判定没有影响。',
 'path':'追问使用历史对话，单列为个案。模拟路径不能推断真实用户行为。'}


def select(s,b):
    mode=b.get('mode','full')
    checked(mode in MODES and s['mode']=='live','请使用在线委托')
    topics=b.get('topics')
    checked(isinstance(topics,list) and topics and len(set(topics))==len(topics) and set(topics)<=TOPICS.keys(),'请选择不重复的研究主题')
    if mode=='first':
        checked(set(topics)<={'query','find','identity','path'},'首报限提问、发现、主体和路径')
    focus=str(b.get('focus','')).strip()[:240]
    checked(mode!='brief' or focus,'请说明这份简报要回答的问题')
    primary=b.get('primary') or ''
    ids=b.get('batches',[])
    checked(isinstance(ids,list) and len(ids)==len(set(ids)) and len(ids)<=12,'批次重复或过多')
    if primary:
        checked(any(l['plan']['id']==primary and l.get('started') for l in s.get('labs',[])),'主专项不在本委托')
    checked(set(topics)<={'query','find','identity','path'} or primary,'请指定专项的判断口径')
    checked(not ids or primary,'请选择主专项')
    return dict(mode=mode,topics=topics,focus=focus,primary=primary,batches=ids)


def build(s,spec,series=''):
    topics=spec['topics']
    primary=spec['primary']
    root=lab.locate(s,primary) if primary else None
    batches=[root] if root else []
    for key in spec['batches']:
        if key==primary:
            continue
        t=lab.locate(s,key)
        checked(t.get('started') and t['plan']['base']==root['plan']['base'] and
                t['plan']['manifest']==root['plan']['manifest'],'不能跨委托或混用不同基线')
        checked(not t.get('parentLab') or t['parentLab']==primary,'补证所属口径不符')
        batches.append(t)
    for t in batches:
        checked(t['seal']==digest(t['plan']),'计划摘要不匹配')
    codes=publication.codes(s)
    base={codes[k]:a for k,a in s['answers'].items() if a['kind']=='collect'}
    checked(base and s['manifests'],'请先取得首答')
    plan=s['manifests'][-1]
    q={r['id']:r for r in plan['rows']}
    checked(not root or root['plan']['base']=={k:a['id'] for k,a in base.items()},'首答清单变化，请重新选择专项')
    decisions=lab.judgments(root) if root else {}
    # Later adjudications apply only to this report series. Preserve the underlying lab.
    for record in s.get('rulings',{}).get(series,[]):
        k=record['key']
        if record['lab']==primary and k in base and record['hash']==base[k]['sha'] and record['basis']==digest(decisions.get(k)):
            decisions[k]=record['value']
    ev={}
    charts={}
    def ref(k,a,quote='',label='',batch='首答'):
        checked(a['sha']==digest(a['answer']) and quote in a['answer'],'证据校验失败 '+k)
        item=dict(id=a['id'],model=a['model'],qid=a['qid'],question=a['question'],hash=a['sha'],at=a['at'],
                  batch=batch,search=a['searchMode'],label=label,quote=quote[:200],offset=a['answer'].find(quote) if quote else -1,
                  preview=compact(quote or a['answer'],112))
        checked(k not in ev or ev[k]['id']==a['id'],'证据编号冲突')
        ev[k]=item
        return k
    for k,a in sorted(base.items()):
        v=decisions.get(k,{})
        label=v.get('identity','')+' · '+v['choice'] if v else a['label']
        ref(k,a,v.get('quote','') if root else a.get('quote',''),label)
    def chart(key,title,rows,ids,examples,basis='',source=None):
        ids=list(dict.fromkeys(ids))
        checked(all(k in ev for k in ids),'证据编号不存在')
        for name,n,d in rows:
            checked(0<=n<=d,'统计口径异常')
        data=dict(key=key,topic=key.split('_')[0],title=title,rows=rows,ids=ids,examples=examples,
                  basis=basis,limit=BOUND[key.split('_')[0]],source=source or {})
        data['hash']=digest([data,[ev[k] for k in ids]])
        charts[key]=data
    if 'query' in topics:
        for i,origin in enumerate(sorted({x['origin'] for x in s['pool']})):
            group=[x for x in s['pool'] if x['origin']==origin]
            counts=Counter(x['intent'] for x in group)
            examples=[]
            for name,n in counts.most_common(5):
                x=next(a for a in group if a['intent']==name)
                examples.append([x['id'],x['text']])
            chart('query_'+str(i),origin+'问句的需求主题',[[name,n,len(group)] for name,n in counts.most_common(8)],[],examples,
                  '按归并后候选题计，展示主要意图。',dict(questions=group))
    if 'find' in topics:
        buckets=defaultdict(list)
        for k,a in sorted(base.items()):
            r=q[a['qid']]
            if not r['named']:
                for kind,field in [('基准','base'),('诊断','diagnostic')]:
                    if r[field]:
                        buckets[kind,r['origin'],a['searchMode']].append(k)
        ids=sum(buckets.values(),[])
        if ids:
            rows=[[' · '.join([u,o,SEARCH.get(m,m)]),sum(s['brand'] in base[k]['answer'] for k in ks),len(ks)]
                  for (u,o,m),ks in sorted(buckets.items())]
            examples=[]
            for qid in dict.fromkeys(base[k]['qid'] for k in ids):
                ks=list(dict.fromkeys(k for k in ids if base[k]['qid']==qid))
                examples.append([' '.join(ks),q[qid]['text']])
            chart('find','未点名时，品牌全名是否出现',rows,ids,examples,
                  '以每组首答为分母。重合题可分别进入不同组，不跨组合算。',dict(groups=[v for v in buckets.values()]))
    if 'identity' in topics:
        ids=sorted(base)
        labels={k:decisions[k]['identity'] if root else base[k]['label'] for k in ids}
        ordered=sorted(ids,key=lambda k:(labels[k] not in ('混合','错位','主体待核'),labels[k]!='存疑',k))
        examples=[]
        for k in ordered[:5]:
            a=base[k]['answer']
            flags=lab.identity_flags(a)
            pos=a.find('洗车')
            quote=a[max(0,pos-20):pos+40] if pos>=0 else flags[0] if flags else ev[k]['preview']
            examples.append([k,labels[k]+' · '+compact(quote,80)])
        chart('identity','首答的主体归属' if root else '首答的初审角色',
              [[t,n,len(ids)] for t,n in Counter(labels.values()).most_common()],ids,examples,
              '每份首答只计一次。'+('使用所选主专项复核结果。' if root else '仅用首期判断。'))
    if 'mind' in topics:
        eligible=sorted(k for k in base if decisions[k]['identity']=='相符')
        themes=root.get('analysis') or {}
        terms=root.get('terms',[])
        if eligible:
            bymode=defaultdict(list)
            for k in eligible:
                bymode[base[k]['searchMode']].append(k)
            for i,(m,ids) in enumerate(sorted(bymode.items())):
                rows=[[t,sum(t.casefold() in base[k]['answer'].casefold() for k in ids),len(ids)] for t in terms]
                if not rows:
                    rows=[['可归属到目标',len(ids),sum(a['searchMode']==m for a in base.values())]]
                examples=[['企业自述',compact(root['plan']['expected'],112)]]
                for theme in themes.get('themes',[]):
                    for v in theme['matches']+theme['limits']:
                        if v['code'] in ids and v['text'] in base[v['code']]['answer']:
                            examples.append([v['code'],compact(v['text'],90)])
                            break
                chart('mind_'+str(i),'定位用词 · '+SEARCH.get(m,m),rows,ids,examples[:6],
                      '核对可归属首答中的逐字出现。每词每答至多一次。' if terms else '未指定核对词，仅统计归属。')
    if 'market' in topics:
        peers=[x for x in root.get('market',[]) if not x.get('excluded') and x['code'] in base and not q[base[x['code']]['qid']]['named']]
        for i,mode in enumerate(sorted({x['search'] for x in peers})):
            group=[x for x in peers if x['search']==mode]
            group.sort(key=lambda x:(x['role'] not in ('明确推荐','条件推荐'),x['code']))
            for x in group:
                checked(x['quote'] in base[x['code']]['answer'] and x['name'] in x['quote'],'同业引文失配')
            chart('market_'+str(i),'其他商家的角色 · '+SEARCH.get(mode,mode),
                  [[r,n,len(group)] for r,n in Counter(x['role'] for x in group).most_common()],[x['code'] for x in group],
                  [[x['code'],x['name']+' · '+x['role']+' · '+compact(x['quote'],61)] for x in group[:5]],
                  '分母为抽取的同行记录数，同答不同商家分别列出。',dict(peers=group))
    if 'path' in topics:
        for k,a in s['answers'].items():
            if a['kind']=='follow' and a['parent'] in codes:
                start=codes[a['parent']]
                end=ref(codes[k],a,batch='路径')
                if start in ev:
                    chart('path_'+end,'一次自然追问',[],[start,end],[[z,ev[z]['question']+'　'+ev[z]['preview']] for z in (start,end)],'问题与答复节选')
    for index,t in enumerate(batches,1):
        prefix='L'+str(index)
        p=t['plan']
        stamp=t['started'][:16].replace('T',' ')+' UTC'
        view=lab.summary(s,t)
        d=view['results']
        def extra(k):
            v=d[k]
            return ref(prefix+'-'+k,t['obs'][k],v.get('quote',''),v['identity']+' · '+v['choice'],prefix)
        if 'repeat' in topics:
            matches=[]
            for x in view['matches']:
                key=x['code']
                if key not in t['obs']:
                    continue
                before=decisions[x['parent']]['choice']
                a,b=base[x['parent']],t['obs'][key]
                ok=(a['model']==b['model']==x['model'] and a['question']==b['question'] and
                    a['mode']==b['mode'] and a['searchMode']==b['searchMode'] and not a.get('truncated') and
                    not b.get('truncated') and '不明' not in [before,x['after']] and p['config']==dict(nativeThinking=False,allowUncited=True,lightQuery=True))
                matches.append(dict(x,code=extra(key),before=before,comparable=ok,
                                    direction='不可比' if not ok else '一致' if before==x['after'] else '变化'))
            if matches:
                rows=[]
                for role in sorted({x['role'] for x in matches}):
                    part=[x for x in matches if x['role']==role]
                    valid=[x for x in part if x['comparable']]
                    rows.append([role+' · 可比',len(valid),len(part)])
                    if valid:
                        rows.append([role+' · 可比中一致',sum(x['direction']=='一致' for x in valid),len(valid)])
                chart('repeat_'+prefix,prefix+' 同题复测',rows,[v for x in matches for v in (x['parent'],x['code'])],
                    [[x['parent']+' '+x['code'],short(x['model'])+'　'+x['before']+' → '+x['after']+' · '+x['direction']]
                     for x in sorted(matches,key=lambda x:x['direction']=='一致')[:6]],stamp+'　原计划 '+str(len(view['matches']))+' 组。',dict(matches=matches))
        if 'source' in topics and t.get('checks'):
            unique={}
            examples=[]
            urls=[]
            for r in p['pages']:
                k=r['key']
                v=t['checks'].get(k)
                if not v or r['url'] in unique:
                    continue
                a=base[v['code']]
                page=t['pages'][k]
                checked(v['quote'] in page.get('text','') and v['claim'] in a['answer'],'原页引文失配')
                unique[r['url']]=v
                urls.append(dict(key=prefix+'-'+k,at=page['at'],hash=page.get('hash'),url=r['url'],check=v))
            for x in sorted(urls,key=lambda x:x['check']['level'] not in ('支持','冲突')):
                v=x['check']
                examples.append([x['key']+' '+v['code'],v['level']+' · '+compact(v['claim'] or '主张未定位',42)+'　原页摘录　'+compact(v['quote'] or '无对应原文',50)])
            chart('source_'+prefix,prefix+' 主张与原页',[[k,n,len(unique)] for k,n in Counter(x['level'] for x in unique.values()).most_common()],
                  [x['code'] for x in unique.values()],examples[:5],stamp+'　计划 '+str(len(p['pages']))+' 个网址，每页核一项。',dict(urls=urls))
        if 'pair' in topics and p['template']:
            pairs=[x for x in view['pairs'] if x['phase']!='C' and any(k in t['obs'] for k in x['codes'])]
            if pairs:
                valid=[x for x in pairs if not x['reason']]
                rows=[['可比较的配对',len(valid),len(pairs)]]
                if valid:
                    rows+=[[r,sum(x['direction']==r for x in valid),len(valid)] for r in ['下降','持平','上升']]
                chart('pair_'+prefix,prefix+' 配对实验 · '+view['verdict']['label'],rows,
                      [extra(k) for x in pairs for k in x['codes'] if k in t['obs']],
                      [[' '.join(prefix+'-'+k for k in x['codes'] if k in t['obs']),short(x['model'])+'　'+x['direction']+' · '+(x['reason'] or ' → '.join(x['grades']))] for x in pairs],
                      '待检验假设　'+compact(p['hypothesis'],100),dict(pairs=pairs,verdict=view['verdict']))
    missing=set(topics)-{x['topic'] for x in charts.values()}
    checked(not missing,'缺少可用证据，请取消或补齐　'+'、'.join(TOPICS[k] for k in sorted(missing)))
    needed={k for c in charts.values() for k in c['ids']}
    evidence={k:ev[k] for k in sorted(needed)}
    checked(len(evidence)==len({a['id'] for a in evidence.values()}),'同一观测不可重复入册')
    return dict(charts=charts,evidence=evidence,brand=s['brand'],spec=spec,
                batches=[dict(id=t['plan']['id'],seal=t['seal'],at=t['started']) for t in batches],
                baseline=plan['hash'],models=plan['models'])
