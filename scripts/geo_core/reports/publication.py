"""Read-only report composition. Evidence and all numbers come from the stage snapshot."""
from collections import Counter,defaultdict
import re
from ..layout import papers
from ..study import SEARCH,ask,digest,dump,short,now,named

def codes(s):
    if '_codes' in s:
        return {k:s['_codes'][k] for k in s['answers']}
    # Append-only attempt IDs preserve report references after a follow-up or a retry.
    keys=[j['id'] for j in s['cells'] if j['id'] in s['answers']]
    keys.extend(sorted(set(s['answers'])-set(keys)))
    return {k:'E%02d'%(i+1) for i,k in enumerate(keys)}


def facts(s):
    rows=s['manifests'][-1]['rows'] if s['manifests'] else s['pool']
    targets={x['id']:x for x in rows}
    by_batch={(m['id'],q['id']):q for m in s['manifests'] for q in m['rows']} if s.get('v6') else {}
    groups=defaultdict(list)
    evidence={}
    identity=codes(s)
    for k,a in s['answers'].items():
        q=by_batch.get((a.get('batchId'),a['qid'])) or targets[a['qid']]
        if digest(a['answer'])!=a['sha'] or (a.get('quote') and a['quote'] not in a['answer']):
            raise ValueError('证据校验未通过')
        ref=identity[k]
        evidence[ref]=dict(id=k,qid=a['qid'],intent=q['intent'],model=short(a['model']),kind=a['kind'],
            label=a['label'] if a['reviewed'] else '待复核',quote=a['quote'][:160],literal=named(s,a['answer']),
            question=a['question'],search=a['searchMode'],other=a.get('other',[]),hash=a['sha'])
        if a['kind']!='collect':
            continue
        for group in (['回放'] if s['mode']=='replay' else (['基准'] if q['base'] else [])+(['诊断'] if q['diagnostic'] else [])):
            key=(group,q['origin'],'点名' if q['named'] else '未点名',a['mode'],a['searchMode'])
            if s.get('v6'):
                key+=(short(a['model'])+' / '+a.get('protocol','native'),)
            groups[key].append(ref)
    stats=[]
    for key,ids in sorted(groups.items()):
        items=[evidence[x] for x in ids]
        valid=[x for x in items if x['label'] not in ('主体待核','待复核')]
        stats.append(dict(key=key,ids=ids,n=len(items),q=len({a['question'] for a in items}),positions=len({a['qid'] for a in items}),valid=len(valid),
            literal=sum(x['literal'] for x in items),labels=dict(Counter(x['label'] for x in items))))
    return stats,dict(sorted(evidence.items()))


def clean(t,cap):
    text=str(t).strip()[:cap]
    if re.search(r'\d|[%％]|建议投放|市场份额|曝光率|真实搜索量|一定会|必然|导致|http|电话为',text):
        return ''
    return text


def compose(s,ai,cached=None):
    stats,ev=facts(s)
    m=s['manifests'][-1] if s['manifests'] else {}
    rows=m.get('rows',s['pool'])
    if s.get('v6'):
        # Retain both the candidate universe and the selected sample in a publication.
        src=s.get('_sourcePool',m.get('sourcePool',{}))
        s=dict(s,pool=src.get('pool',rows),raw=src.get('raw',[]),signals=src.get('signals',[]))
        m={k:v for k,v in m.items() if k!='sourcePool'}
    sampled=not s.get('v6') or bool(m.get('simulation'))
    sim=[q for q in s['pool'] if sampled and q['origin']=='模拟']
    dist=Counter(q['intent'] for q in sim)
    cover={e['intent'] for e in ev.values() if e['kind']=='collect'}
    questions={q['id']:q for q in rows}
    first=[a for a in ev.values() if a['kind']=='collect']
    raw=s['raw']
    date=now()[:10]
    signals=[x for r in s['signals'] for x in r['items']]
    titles=[]
    intro=''
    gap=''
    if ai or cached:
        g,log=ai or (None,None)
        valid={k:{field:r[field] for field in ('question','model','quote','label','other')} for k,r in ev.items()
               if r['kind']=='collect' and r['label']!='待复核'}
        for k,item in valid.items():
            item['opening']=s['answers'][ev[k]['id']]['answer'][:166]
            if item['label']=='主体待核':
                item.update(quote='主体尚未确认',opening='')
        prompt="""你在为客户写一份克制、具体的用户提问洞察。按实际材料决定发现顺序。从同题回答挑最有解释价值的对比，尽量覆盖未点名发现、点名核实、保障疑虑等实际存在的现象。严格区分提及、候选、明确推荐。聚焦客户如何被发现和怎样被理解，不能用常识补写事实。重点关注未点名时是否进入选择、同名异业混淆和业务选择条件。同一题中模型检索条件可能不同，只作案例并列。主体待核限描述混淆，严禁把同名评价归给客户。每个发现只描述引用证据，不能断言服务实际存在、推测原因、市场规模、总体倾向或提出投放及经营决策。禁用任何数字、编号和百分比，程序另附。输出 {"intro":"一句最重要的样本观察，四十字内","cards":[{"title":"具体的小标题","body":"八十字内的观察，直接比较同题模型说法","refs":["证据号"]}],"gap":"尚待验证的一项问题"}。选三组发现，每组引用同题的两至三条有效原答，尽可能使用不同问题，不得在正文和标题中写题号或证据编号。所有引用必须存在。"""
        result=cached or ask(g,s.get('writer') or s['models'][0],prompt+dump(dict(brand=s['brand'],intents=dist,answers=valid)),2600,.18,log)
        for card in result.get('cards',[]):
            refs=card.get('refs',[])
            title=clean(card.get('title',''),36)
            text=clean(card.get('body',''),124)
            if not isinstance(refs,list) or not all(isinstance(k,str) and k in valid for k in refs):
                continue
            pair_sizes=Counter(ev[k]['qid'] for k in refs)
            if title and text and 2<=len(refs)<=4 and len(set(refs))==len(refs) and min(pair_sizes.values())>=2:
                titles.append(dict(title=title,body=text,refs=refs))
        if titles:
            intro=clean(result.get('intro',''),80)
            gap=clean(result.get('gap',''),120).replace('尚待核实：','')
    snap=dict(at=date,brand=s['brand'],stage=s['id'],rev=s['rev'],hash=digest(s['answers']),manifest=m,stats=stats,
              evidence=ev,cards=titles,topics=dist,sourceHash=s['sourceHash'],version=s['version'],rawHash=digest(raw))
    if s.get('v6'):
        snap['project']=snap.pop('stage')
    pages=[]
    def page(section,title):
        pages.append([('kicker',section),('title',title)])
    def add(t,style='body'):
        pages[-1].append((style,str(t)))
    def bar(label,count,total):
        pages[-1].append(('bar',label+'    '+str(count)+' / '+str(total),count/max(total,1)))
    page('01    /    '+date+'     ·     '+('历史回放' if s['mode']=='replay' else '阶段诊断'),s['brand']+'  /  用户提问洞察')
    add(intro or '从问句到实际回答，分别观察品牌发现与点名核实。','intro')
    add('研究范围','head')
    if m:
        if sampled:
            add('模拟原问 %d 条，归并后 %d 题。公开联想 %d 条，核入题库 %d 条。'%(len(raw),len(sim),len(signals),sum(q['origin']=='联想' for q in s['pool'])))
        else:
            add('本次范围由多个批次组成，按批次内的原问分别记录。' if m.get('mixed') else '使用指定题单，单列观察，不外推到全部用户。')
        add('基准 %d 题  ·  诊断 %d 题  ·  重合 %d 题  ·  独立首答 %d / %d 份。'%(sum(r['base'] for r in rows),sum(r['diagnostic'] for r in rows),sum(r['base'] and r['diagnostic'] for r in rows),len(first),m['calls']))
        if m.get('filtered'):
            add('已按日期或平台筛选，以上分母仅指选中范围内已返回的位置。','note')
        add('首答涉及 %d 类意图。追问与复测另存，不计入首答。'%len(cover),'note')
    else:
        add('本次回放 %d 个历史问题、%d 份实际首答。旧版字面匹配单列，未复核项不用于推荐判断。'%(len(rows),len(first)))
    if not titles and first:
        add('同题对照','head')
        for q in [r for r in rows if not r.get('named')][:3]:
            sample=[(k,v) for k,v in ev.items() if v['qid']==q['id'] and v['kind']=='collect']
            if not sample:
                continue
            add(q['text'][:80],'quote')
            add('　 /　'.join(v['model']+' '+('字面出现' if v['literal'] else '未见名称') for k,v in sample))
            for k,v in sample:
                if v['other']:
                    add(k+' · '+v['model']+' 另提到 '+'、'.join(v['other'][:3]),'note')
        add('名称出现只说明回答中写到了它。操作问答和求推荐问题应分开理解，不能据此推算推荐率。','note')
        page('SAMPLE    /    GROUPS','不同条件下的首答表现')
    if titles:
        discovery=[r for r in stats if r['key'][0]=='基准' and r['key'][2]=='未点名']
        if discovery:
            add('未点名基准题中的品牌全名出现次数','head')
            for g0 in discovery[:3]:
                add(' · '.join([g0['key'][1]]+list(g0['key'][5:]))+' · '+SEARCH.get(g0['key'][4],'检索未确认')+
                    '　%d 题，%d / %d 答出现品牌全名'%(g0['q'],g0['literal'],g0['n']),'quote')
        add('值得注意的现象','head')
        for card in titles[:3]:
            add(card['title']+'　 /　'+' · '.join(card['refs']),'quote')
            add(card['body'])
        add('下文记录模型接口的实际说法。涉及企业、产品和服务的陈述均未独立验证，不能据此认定经营事实或市场表现。','note')
        page('SAMPLE    /    GROUPS','不同条件下的首答表现')
    else:
        if not first:
            add('分组观察','head')
    for ri,r in enumerate(stats):
        if ri and ri%7==0:
            page('01    /    SAMPLE','分组观察（续）')
        a,b,c,d,e,*cfg=r['key']
        label=r['labels']
        add(' · '.join([a,b,c]+cfg)+'　 %d 题 / %d 答　 %s'%(r['q'],r['n'],SEARCH.get(e,'检索未确认') if d=='native' else d+' / '+e),'quote')
        add('字面出现 %d/%d　可判 %d/%d　候选 %d　明确推荐 %d　劝退 %d　待核 %d'%(r['literal'],r['n'],r['valid'],r['n'],label.get('候选',0),label.get('明确推荐',0),label.get('劝退',0),r['n']-r['valid']))
    if m and sampled and not titles:
        add('本轮如何选题','head')
        add('候选池共 %d 题，排除 %d 题后，%d 题进入抽样。'%(len(s['pool']),len(m.get('excluded',[])),len(s['pool'])-len(m.get('excluded',[]))))
        if m.get('criteria'):
            add(m['criteria'][:170])
    add('可判分母排除主体待核和待复核。点名回答中的复述不代表主动推荐。重合题可以分组查看，独立首答只计一次。','note')
    add('样本来自模型接口，无法代表客户端的所有回答。模拟问句与联想均无法证明真实搜索量、消费者占比或真实投诉。','note')
    if sim:
        page('02    /    DEMAND','模拟需求集中在哪里')
        add('按主意图归类，每个语义单元计一次。每题没有预设的认知比例或固定阶段配额。')
        counts=Counter(short(x['model']) for x in raw)
        add('　 /　 '.join('%s  %s 条'%(k,v) for k,v in counts.items()),'quote')
        for label,n in dist.most_common(12):
            bar(label,n,len(sim))
        if len(dist)>12:
            add('另有 %d 类，合计 %d 题。'%(len(dist)-12,sum(x[1] for x in dist.most_common()[12:])),'note')
        add('典型原问','head')
        for k,_ in dist.most_common(3):
            t=next(q for q in sim if q['intent']==k)
            add(t['id']+'　'+t['text'][:88])
        add('未点名 %d / %d。模拟意图分布描述问句样本，不用于推断真实人群决策顺序。'%(sum(not q['named'] for q in sim),len(sim)),'note')
    if titles:
        page('03    /    FINDINGS','回到原问看回答差异')
        for card in titles[:3]:
            add(card['title'],'head')
            for qid in dict.fromkeys(ev[k]['qid'] for k in card['refs']):
                add(qid+'　'+questions[qid]['text'][:70],'quote')
                for ref in card['refs']:
                    r=ev[ref]
                    if r['qid']!=qid:
                        continue
                    txt=r['quote'].replace('**','').replace('###','').replace('\\n',' ')
                    if r['label']=='未提及':
                        txt='回答另有 '+'、'.join(r['other'][:3]) if r['other'] else '未见品牌全名'
                    if r['label']=='主体待核' :
                        txt='仅作身份核查'
                    add(ref+'　'+r['model']+' · '+r['label']+'　'+txt[:58]+('…' if len(txt)>58 else ''),'note')
    if m and first:
        page('04    /    DISCOVERY','从需求入口到品牌核实')
        byname={True:[],False:[]}
        for k,v in ev.items():
            if v['kind']=='collect':
                byname[questions[v['qid']]['named']].append(k)
        for flag in (False,True):
            entries=byname[flag]
            if not entries:
                continue
            add('点名后，回答能否指向同一主体' if flag else '未点名时，回答中出现了谁','head')
            if not flag:
                add('同批另列的名称均为原答中的字面出现，未核实其经营状况或推荐顺位。','note')
                for group in stats:
                    if group['key'][2]!='未点名':
                        continue
                    group_names=Counter(x for key in group['ids'] for x in set(ev[key]['other']))
                    add(' · '.join(group['key'][:2]+group['key'][5:])+' · '+SEARCH.get(group['key'][4],'检索未确认')+
                        '　目标字面出现 %d / %d'%(group['literal'],group['n']),'quote')
                    if group_names:
                        add('同批原答中另有 '+ '、'.join(x+'（'+str(n)+' 答）' for x,n in group_names.most_common(4))+'。')
            else:
                flagged=[k for k in entries if ev[k]['label'] in ('主体待核','待复核')]
                flagged.sort(key=lambda k:any(w in ev[k]['quote'] for w in ['投诉','纠纷','推诿','赔偿']))
                for key in flagged[:3]:
                    item=ev[key]
                    excerpt=(item['quote'] or s['answers'][item['id']]['answer'][:76]).replace('**','').replace('###','')
                    add(key+' · '+item['model']+' · '+item['question'][:52],'quote')
                    add('原答节选　'+excerpt[:90].strip(' ：:')+'…','body')
                if not flagged:
                    add('本轮没有标为主体待核的点名回答。仍须逐条核对实际经营主体与公开信息。')
                add('以上为接口回答样本。涉及名称相近、品类不符或信息不明的回答仅作核查线索。','note')
    byq=defaultdict(list)
    for k,x in ev.items():
        if x['kind']=='collect':
            byq[x['qid']].append(k)
    for i,item in enumerate(rows):
        if i%6==0:
            page('EVIDENCE    /    %02d'%(1+i//6),'首答核对表')
            add('按原问查看。编号可在研究工作台检索。未提及与请求失败分别记录。','note')
        q=item['id']
        add(q+'　'+item['text'][:102],'body')
        add('　 ·　'.join(k+' '+ev[k]['model']+' / '+ev[k]['label'] for k in byq[q]) or '暂无成功原答','quote')
        add(item['origin']+'　'+item['intent']+'　'+('点名' if item['named'] else '未点名')+'　'+('基准 ' if item.get('base') else '')+('诊断' if item.get('diagnostic') else ''),'note')
    page('SCOPE    /    LIMITS','需要继续核实的部分')
    if gap:
        add('待核问题　'+gap,'intro')
    missing=[k for k in dist if k not in cover]
    if missing:
        add('本轮尚未观察到首答的模拟意图包括 '+ '、'.join(missing[:10])+'。')
    if signals:
        add('独立公开信号','head')
        for r in s['signals']:
            add(r['channel']+' · '+('采集未成功' if r.get('error') else str(len(r['items']))+' 条联想')+'　'+'、'.join(r['items'][:3]),'quote')
        add('联想只记录采集当时出现的文本。出现官网、客服或投诉等词，无法证明官网或具体事件存在。','note')
    more=[(k,v) for k,v in ev.items() if v['kind']!='collect']
    if more:
        add('补充观察','head')
        for k,r in more[:3]:
            parent=ev[k]['id']
            prev=s['answers'][parent].get('parent')
            if prev and prev in s['answers']:
                add('上一问　'+s['answers'][prev]['question'][:80],'quote')
            add(k+'　'+('追问' if r['kind']=='follow' else '复测')+' · '+r['model']+'　'+r['question'][:96])
            add(r['label']+'　'+r['quote'][:90],'quote')
            if not r['quote'] and r['label']=='未提及':
                add('回答另有 '+ '、'.join(r['other'][:4])+'。' if r['other'] else '原答未出现目标全名。')
    add('怎样理解结果','head')
    if m and sampled:
        if titles:
            add('候选池共 %d 题，排除 %d 题后，%d 题进入抽样。'%(len(s['pool']),len(m.get('excluded',[])),len(s['pool'])-len(m.get('excluded',[]))))
            if m.get('criteria'):
                add(m['criteria'][:170],'note')
        if m.get('skillHash'):
            add('提问研究先推演需求并复核候选，模拟补题只用于诊断。诊断题结合锁定题、必测目标与覆盖权重选取。')
        if any(r['base'] for r in rows):
            add('基准题按来源和题面是否点名分层，在层内按需求簇规模的平方根分配并随机抽取。抽样种子 %s。'%m['seed'])
        add('诊断题用于观察特定情形，单列解读。')
    add('提及指原答涉及品牌。候选指列入可选名单。明确推荐需要有指向该品牌的正向选择建议。名称或业务可能混淆时单列待核。')
    add('搜索返回的页面、正文引用和支持某项主张的证据强度不同。当前结果未独立核实服务承诺、价格、点位或联系方式。','note')
    snap['pages']=pages
    from ..layout import folio
    if folio.available():
        from ..design import cover as data_cover
        design=data_cover.standard(s['brand'],((code,s['answers'][x['id']]) for code,x in ev.items()))
        if design:
            snap['cover']=design
        html,pdf=folio.publish(lambda:folio.standard_book(pages,s['brand'],date,'用户提问洞察',design))
        snap['layout']='reading-v1'
        return snap,html,pdf
    try:
        pdf=papers.pdf(pages,s['brand'],date)
    except (OSError,AttributeError):
        pdf=None
    return snap,papers.web(pages,s['brand']),pdf
