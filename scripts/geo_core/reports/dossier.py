"""Compose one or several phase-two briefs. No requests or model-written totals."""
from collections import Counter,defaultdict
from ..layout import papers
from ..study import checked,digest,short,now,SEARCH
from ..research.specialist import PRODUCTS,indexed,summary,fingerprint
from ..research.insights import compact,groups,checksum


def search(v):
    return SEARCH.get(v,'检索未确认')


def compose(s,l,products):
    date=now()[:10]
    p=l['plan']
    raw=indexed(s,l)
    name=s['brand']
    title=PRODUCTS[products[0]] if len(products)==1 else 'AI 认知与选择专项诊断'
    views=summary(s,l)
    d=views['results']
    stats=groups(s,l,d,raw)
    if 'mind' in products:
        checked(l.get('analysis') and l['analysis']['hash']==checksum(l),'请先按当前复核结果运行认知对照')
    if 'pair' in products:
        checked(p['template'],'本次没有配对计划，请取消实验章节')
    for k,a in raw.items():
        checked(digest(a['answer'])==a['sha'],'回答摘要失配')
        for v in list(l['votes'].get(k,{}).values())+[d[k]]:
            for field in ['quote','feature','risk']:
                checked(not v.get(field) or v[field] in a['answer'],'原文定位不一致')
    for k,v in l['checks'].items():
        checked(v['claim'] in raw[v['code']]['answer'] and v['quote'] in l['pages'][k].get('text',''),'引用摘录不一致')
    matches=views['matches']
    valid=[x for x in matches if x['comparable']]
    pairs=[r for r in views['pairs'] if r['phase']!='C']
    ok=[r for r in pairs if not r['reason']]
    trend=Counter(x['direction'] for x in ok)
    paths=l.get('paths',{})
    levels=Counter(x['level'] for x in l['checks'].values())
    readable=sum(bool(x.get('text')) for x in l['pages'].values())
    unknown=[k for k in p['base'] if d[k]['identity'] not in ('未现','相符')]
    judged=sum(len(l['votes'].get(k,{}))==2 for k in raw if not k.startswith('F'))
    outputs=[]
    def page(t,kicker):
        outputs.append([('kicker','%02d    /    %s'%(len(outputs)+1,kicker)),('title',t)])
    def add(text,style='body'):
        outputs[-1].append((style,text))
    def bar(text,x,n):
        outputs[-1].append(('bar','%s    %d / %d'%(text,x,n),x/max(1,n)))
    def line(k,cap=72):
        note=d[k]
        return k+'　'+short(raw[k]['model'])+'　'+compact(note.get('quote') or note.get('reason') or '缺少可用引文',cap)

    page(name+'  /  '+title,'GEO RESEARCH     ·     '+date)
    add('　 /　'.join(PRODUCTS[x] for x in products),'intro')
    add('本次研究范围','head')
    add('沿用首期 %d 份独立回答。新增复测 %d 答、配对实验 %d 答、追问 %d 答。各用途独立统计。'%(
        len(p['base']),sum(k.startswith('R') for k in raw),sum(k[0] in 'ABC' for k in raw),sum(k.startswith('F') for k in raw)))
    add('每份首答、复测及实验答交给另外两家模型独立评审，隐藏回答平台和企业期望。完成双审 %d 答。出现分歧时保留原始判断，另记工作台复核。'%judged,'note')
    add('主要观察','head')
    if 'find' in products:
        for r in stats:
            if '未点名' in r['name']:
                add(r['name']+'　目标全名出现 %d / %d 答。'%(r['present'],r['total']),'quote')
        if valid:
            add('复测按原模型核对。%d 组中 %d 组可比，其中 %d 组选择角色相同。'%(len(matches),len(valid),sum(x['direction']=='一致' for x in valid)))
        elif matches:
            add('本次复测没有可比样本，无法判断推荐是否稳定。请先核对主体、选择角色和检索条件，再决定是否重测。','intro')
        else:
            add('尚无同题复测记录，暂不能判断结果能否重现。','note')
    if 'mind' in products:
        add('首期 %d 答中有 %d 答主体尚未确认，包含同名、品类转向和证据不足。'%(len(p['base']),len(unknown)))
        add(compact(l['analysis']['themes'][0]['observation'],94),'quote')
        absent=[r['term'] for r in views['terms'] if r['hits'] and not any(x['ids'] for x in r['hits'])]
        if absent:
            add('在主体相符的 %d 份首答中未逐字出现 %s。近义表达需回到原答核实。'%(len(l['analysis']['eligible']),'、'.join('“'+x+'”' for x in absent[:4])))
    if 'market' in products:
        peers=[r for r in l.get('market',[]) if not r.get('excluded')]
        choices=[r for r in peers if r['role']=='明确推荐']
        add('未点名题摘取 %d 条同业记录，其中 %d 条构成明确推荐。该数按回答和商家计次。'%(len(peers),len(choices)))
        if choices:
            add(choices[0]['code']+'　'+compact(choices[0]['quote'],80),'quote')
    if 'source' in products:
        add('抽查 %d 个关联网址，%d 个返回文本（含登录或加载提示）。%d 项核验中有 %d 项获原页直接支持。'%(len(p['pages']),readable,len(l['checks']),levels['支持']))
        supported=[x for x in l['checks'].values() if x['level']=='支持']
        if supported:
            add('获原页支持的说法　'+supported[0]['code']+'　'+compact(supported[0]['claim'],60),'quote')
    if 'pair' in products:
        add('配对实验　'+views['verdict']['label'],'head')
        add('待验证假设　'+compact(p['hypothesis'],92)+'　严格可比 %d / %d 对，下降 %d 对，持平 %d 对，上升 %d 对。'%(len(ok),len(pairs),trend['下降'],trend['持平'],trend['上升']))
    add('这些结果描述指定时间、题面和模型接口下的回答。无法据此判断真实销量、客户转化、市场份额或商家履约情况。','note')

    if 'find' in products:
        page('从首答到复测，哪些结果重现了','DISCOVERY')
        add('在已冻结的题单中，先按来源和点名条件做随机抽查，再依据首期疑点定向复测。首答已知，抽查用于复查记录，不能代表前瞻性随机试验。','note')
        for role in ['随机','定向']:
            sub=[v for v in matches if v['role']==role]
            if not sub:
                continue
            n=sum(x['comparable'] for x in sub)
            add('%s复测　%d / %d 组可比，%d 组一致'%(role,n,len(sub),sum(x['direction']=='一致' for x in sub)),'head')
            for sel in [v for v in p['selected'] if v['role']==role]:
                q=sel['qid']
                part=[v for v in sub if v['qid']==q]
                add(q+'　'+compact(raw[part[0]['parent']]['question'],55),'quote')
                add('　 /　'.join(short(v['model'])+' '+v['before']+' → '+v['after']+'（'+v['direction']+'）' for v in part))
                add(sel['reason']+'　·　'+'　'.join(v['parent']+' → '+v['code'] for v in part),'note')
        add('可比要求为原句、同一模型、实际检索状态一致、两侧选择角色可判。未确认检索的记录只在相同状态内比较。两次一致仅作短期观察。','note')
        if paths:
            page('用户会继续问，还是就此停下','FOLLOW-UP')
            add('以下是模拟用户的选择及其理由。即使模拟用户认为问题已解决，回答中的说法仍需独立核实。','note')
            for path in paths.values():
                root=path['root']
                add(root+'　'+short(raw[root]['model']),'head')
                add(compact(raw[root]['question'],100),'quote')
                add(compact(raw[root]['answer'],128))
                for i,step in enumerate(path['decisions']):
                    add(step['action']+'　'+step['why'],'note')
                    if i<len(path['steps']):
                        code=path['steps'][i]
                        add(code+'　'+compact(step['text'],95),'quote')
                        add(compact(raw[code]['answer'],128))
                add('结束状态　'+path.get('closed','待续')+'。路径案例单列，不回填首答。','note')

    if 'mind' in products:
        a=l['analysis']
        if views['terms']:
            page('期望中的说法，回答里出现了吗','WORDING')
            add('核对依据　'+compact(p['expected'],125),'quote')
            add('仅看主体相符的首答。每个词在同一回答中最多计一次，点名与否、否定、转述和风险提示都可能影响计数。出现不等于认同，未逐字出现也无法排除近义表达。','note')
            if not a['eligible']:
                add('没有可归属到目标的首答，不能判断用词是否出现。')
            for mode in sorted({hit['mode'] for e in views['terms'] for hit in e['hits']}):
                add(search(mode),'head')
                for entry in views['terms']:
                    hit=next(x for x in entry['hits'] if x['mode']==mode)
                    ids=hit['ids']
                    refs=' '.join(ids[:7])+(' 等' if len(ids)>7 else '')
                    bar(entry['term']+'　'+refs,len(ids),hit['total'])
        for i,t in enumerate(a['themes']):
            if i%3==0:
                page('企业期望与实际呈现','PERCEPTION')
                add('先独立提取印象，再用能归属到目标的 %d 份首答对照企业自述。摘录只代表对应回答。'%len(a['eligible']),'note')
            add(t['dimension'],'head')
            add('期望摘录　'+compact(t['expected'],68),'quote')
            add(compact(t['observation'],96))
            shown=set()
            for field,label in [('matches','呼应'),('limits','边界')]:
                for item in [x for x in t[field] if (x['code'],x['text']) not in shown][:2]:
                    shown.add((item['code'],item['text']))
                    k=item['code']
                    checked(item['text'] in raw[k]['answer'] and d[k]['identity']=='相符','对照证据已变化')
                    add(label+'　'+k+'　'+short(raw[k]['model'])+'　'+compact(item['text'],52),'note')
        page('哪些说法还不能归给目标品牌','IDENTITY')
        add('主体归属与选择建议各自独立。只要可能混用其他企业、地区或行业信息，就先保留疑点。')
        for key,n in Counter(d[k]['identity'] for k in p['base']).most_common():
            bar(key,n,len(p['base']))
        add('需要留意的回答','head')
        for k in sorted(unknown,key=lambda k:(d[k]['identity'] not in ('混合','错位'),'洗车' not in raw[k]['answer'],k))[:4]:
            excerpt=d[k].get('quote','')
            if '洗车' in raw[k]['answer']:
                i=raw[k]['answer'].find('洗车')
                excerpt=raw[k]['answer'][max(0,i-28):i+34]
            add(k+'　'+short(raw[k]['model'])+'　'+d[k]['identity']+' · '+compact(raw[k]['question'],45),'quote')
            add('原答节选　'+compact(excerpt or '证据不足，未采用',72),'note')
        add('同名主体的争议与评价仅用于判断回答是否存在混淆。这里没有把个别投诉认定为目标品牌的经营事实。','note')

    if 'market' in products:
        checked('market' in l or not any('未点名' in g['name'] for g in stats),'请先在认知页提取同业，或取消推荐章节')
        page('提及、候选与真正的选择建议','RECOMMENDATION')
        add('按题目用途、来源、是否点名、实际检索轨迹分组。未解决的主体或推荐判断分歧计为不明，各组分别统计。','note')
        for g in stats:
            add(g['name'],'quote')
            add('%d 题　可判 %d / %d 答　'%(g['q'],g['valid'],g['total'])+'　'.join(k+' '+str(v) for k,v in g['choices'].items()))
            add('　'.join(g['ids']),'note')
        page('未点名时，哪些其他商家被列出','ALTERNATIVES')
        add('只收录可在原答定位的名称和角色。近似名称不跨主体合并。每答仅摘取部分有辨识度的同行，频次不可解释为经营排名。','note')
        rivals=[r for r in l.get('market',[]) if not r.get('excluded')]
        add('摘取 %d 条商家记录，排除 %d 条不适用记录。先展示明确建议，再按出现次数展示其他商家。'%(len(l.get('market',[])),len(l.get('market',[]))-len(rivals)),'note')
        for mode in ['native','unconfirmed','none','tools']:
            block=[r for r in rivals if r['search']==mode]
            den=len({k for g in stats if '未点名' in g['name'] for k in g['ids'] if raw[k]['searchMode']==mode})
            if not block:
                continue
            add(search(mode)+'　涉及未点名首答 '+str(den)+' 份','head')
            cnt=Counter(x['name'] for x in block)
            advice={r['name'] for r in block if r['role'] in ('明确推荐','条件推荐','劝退')}
            for entity,n in sorted(cnt.items(),key=lambda t:(t[0] not in advice,-t[1]))[:5]:
                hits=[x for x in block if x['name']==entity]
                checked(all(x['quote'] in raw[x['code']]['answer'] for x in hits),'商家证据失配')
                add(compact(entity,24)+'　'+str(n)+' 答　'+'　'.join(x['code']+' '+x['role'] for x in hits),'quote')
                add(compact(hits[0]['quote'],74),'note')
        if not rivals:
            add('暂无可核对的同行摘录。')

    if 'source' in products:
        page('关联网址能支持哪些主张','EVIDENCE')
        add('选取涉及品牌且兼顾不同域名的网页。每个网址先核查一个回答中的一项具体说法，未绑定位置的链接只作线索。')
        bar('返回页面文本（含登录或加载提示）',readable,len(p['pages']))
        for k in ['支持','冲突','不足','不相关']:
            bar(k,levels[k],len(l['checks']))
        add('原页核验记录','head')
        for r in p['pages']:
            k=r['key']
            z=l['pages'].get(k,{})
            x=l['checks'].get(k,{})
            add(k+'   '+r['domain']+'　'+z.get('status','未读取')+'　'+x.get('level','未研判')+'　'+x.get('code',r['links'][0]['code']),'note')
        add('读取受限或网页缺少对应表述，都不能证明服务不存在。页面被多个回答引用时仅按一个网址处理。','note')
        shown=sorted(l['checks'],key=lambda k:(l['checks'][k]['level'] not in ('支持','冲突'),k))
        for i,k in enumerate(shown):
            if i%5==0:
                page('从回答到网页原文','CLAIM CHECK')
            x=l['checks'][k]
            domain=next(y['domain'] for y in p['pages'] if y['key']==k)
            add(k+'　'+domain+'　'+x['level']+' · '+x['identity'],'head')
            add('回答 '+x['code']+'　'+compact(x['claim'] or '未定位到对应主张',64))
            add('原页　'+compact(x['quote'] or '没有可用的连续摘录',66),'quote')
            add(x['via']+'　'+compact(x['note'],76),'note')

    if 'pair' in products:
        page('改变单一条件后，选择建议如何变化','PAIRED TEST')
        add('待验证假设　'+compact(p['hypothesis'],108),'intro')
        add(p['template'].replace('{品牌}',name).replace('{变量}','〔'+p['low']+' / '+p['high']+'〕'))
        add('A 为首次，B 为倒序复测，C 为参照品牌。单个模型每轮独立作答。由弱到强分为劝退、保留、条件可选和推荐。','note')
        for x in views['pairs']:
            add(x['phase']+'　'+short(x['model'])+'　'+x['direction']+'　'+x['grades'][0]+' → '+x['grades'][1],'quote')
            add('　'.join(x['codes'])+'　'+(x['reason'] or search(x['search'])),'note')
        add('结果边界','head')
        add(p['gate'],'note')
        if len({x['model'] for x in ok})<2:
            add('可比较结果未覆盖两家模型，不足以判断该条件是否影响选择。','quote')
        add('　'.join(phase+' 轮'+('已触发' if z['run'] else '未触发') for phase,z in l['gates'].items())+'。档位持平可能受最低档限制，无法据此判定因素没有影响。')
        for phase in ('A','B','C'):
            units=[x for x in views['pairs'] if x['phase']==phase and any(k in raw for k in x['codes'])]
            if not units:
                continue
            page(phase+' 轮  /  两种条件下的原话','COUNTEREVIDENCE')
            for x in units:
                add(short(x['model'])+'　'+x['direction'],'head')
                for k,v in zip(x['codes'],[p['low'],p['high']]):
                    add(v+'　'+(line(k,92) if k in raw else '无有效回答'))
                    if k in raw:
                        add(d[k]['via']+'　'+d[k]['identity']+'　'+search(raw[k]['searchMode']),'note')
                if x['reason']:
                    add(x['reason'],'quote')
    snap=dict(market=l.get('market',[]),analysis=l.get('analysis'),paths=paths,audit=l['audit'],votes=l['votes'],
              evidence={k:dict(id=a['id'],hash=a['sha'],model=a['model'],decision=d[k]) for k,a in raw.items()},
              stats=stats,summary=views,plan=p,products=products,checks=l['checks'],pages=outputs,fingerprint=fingerprint(l))
    from ..layout import folio
    if folio.available():
        from ..design import cover as data_cover
        design=data_cover.standard(name,((code,raw[code]) for code in p['base']))
        if design:
            snap['cover']=design
        html,pdf=folio.publish(lambda:folio.standard_book(outputs,name,date,title,design))
        snap['layout']='reading-v1'
        return snap,html,pdf
    try:
        pdf=papers.pdf(outputs,name,date,'专项研究')
    except (OSError,AttributeError):
        pdf=None
    return snap,papers.web(outputs,name).replace('用户提问洞察','专项研究'),pdf
