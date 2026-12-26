"""Strategy-only pages. The common appendix is the primary data, never reused prose."""
from . import folio as f
from ..reports import business_case as case
from .folio import L,R,SPAN

def table(b,heads,rows,widths):
    d=b.d
    for i,values in enumerate([heads]+rows):
        cells=[f.lines(t,width-16,11,i==0 or j==0) for j,(t,width) in enumerate(zip(values,widths))]
        ht=max(len(z) for z in cells)*17+19
        b.need(ht)
        y=b.y
        if d.get('whitepaper') and not d.get('readingMode'):
            b.rect(L,y,SPAN,1 if not i else .48,d['ink'] if not i else d['line'])
            if i==len(rows):b.rect(L,y+ht,SPAN,.75,d['ink'])
        elif not i or i%2:b.rect(L,y,SPAN,ht,d['primary'] if not i else d['pale'])
        x=L
        for j,(lines,w) in enumerate(zip(cells,widths)):
            for k,v in enumerate(lines):
                b.label(x+8,y+8+k*17,v,11,'FFFFFF' if not i and (not d.get('whitepaper') or d.get('readingMode')) else d['ink'] if j else d['primary'],i==0 or j==0)
            x+=w
        b.y+=ht
    b.y+=14

def priorities(b,s,t):
    d=b.d
    by={g[0]['qid']:g for g in d['groups']}
    items=[x for x in t.get('agenda',[]) if x['question'] in by]
    if not items:return
    b.section_start('投入次序','哪项先试，哪项先查原件')
    b.lead('先试“'+items[0]['name']+'”。'+(t.get('rationale',{}).get('reason') or '核实材料能否改变选择，再决定是否追加投入。').rstrip('。')+'。')
    rows=[]
    for i,x in enumerate(items):
        g=by[x['question']]
        focus=case.matching(s,g[0]['q'])
        doc=focus.get('record') if case.fit(g[0]['q'],focus) else ''
        rows.append((x['name'],str(sum(v['hit'] for v in g))+' / '+str(len(g)),str(sum(v['bound'] for v in g))+' / '+str(len(g)),doc or '由'+x['owner']+'回查该问题对应的原始记录'))
    table(b,('候选项目','提及全名','定位引用','需调阅的材料'),rows,[140,76,76,SPAN-292])
    b.note('每项只取前页所列原问。两列均以该题实收首答为分母，引用可以指向其他主体。调阅清单是建议，不表示材料已经备齐。')
    b.sub('为何暂缓其他投入')
    b.para((t.get('rationale',{}).get('defer') or '先核实负责人与材料。没有可复核的交付凭据之前，不扩大宣传范围。').rstrip('。')+'。')
    b.sub('什么情况会改变排序')
    b.para((t.get('rationale',{}).get('counter') or t['synthesis']['rival']).rstrip('。')+'。')
    b.note('原答索引　'+'　 /　'.join(' '.join(r['code'] for r in by[x['question']])for x in items))

def dossier(b,s,t,audit):
    d=b.d
    codes={r['code'] for r in d['first'] if any(x['question']==r['qid']for x in t.get('agenda',[]))}
    rows=[x for x in audit['rows'] if x['level']!='无关']
    rows.sort(key=lambda x:(x['code'] not in codes,not x.get('located'),x['level']=='待核'))
    if not rows:
        b.need(104)
        b.sub('对外表述的证据边界')
        b.para('本轮没有可用来逐句核对上述说法的原网页记录。回答附带的链接只作查找线索。请按表中顺序向负责人索取原件，确认主体、日期和适用范围后再对外使用。',11.4,18.4)
        return
    p=case.evidence_summary(audit)
    b.section_start('对外表述','哪些依据能用于当前决策')
    b.lead('本轮有 %d 组可逐句比对，其中 %d 组在回答里标出了引用位置。进一步要求两侧写出品牌全名且支持该句后，剩余 %d 组。'%(len(audit['rows']),p['direct'],p['supported']))
    for x in rows[:3]:
        y=b.y
        ok=x.get('located') and x.get('scopeCheck')=='双边提到本品牌' and x['level']=='支持'
        b.rect(L,y,SPAN,.7,d['line'])
        b.label(L,y+10,('核对时效' if ok else '暂缓引用')+'    /    '+x['code']+'   '+x['level'],11.5,d['primary'] if ok else d['secondary'],True)
        b.label(R,y+10,f.shorten(x['domain'],178,10.6),10.6,d['primary'],False,'right')
        b.operations.append(('url',R-180,y+6,R,y+28,x['url']))
        b.y+=36
        b.para('待核说法　'+x['claim'].replace('**',''),11.4,18.4,after=5)
        b.para('原页摘录　'+x['quote'].replace('**',''),11.4,18.4,d['muted'],after=5)
        b.para(x['why'].rstrip('。')+'。',11.4,18.4,after=14)
    b.note('优先展示与候选项目有关的原答。点击域名回查原文。零条支持只说明本次记录不足，任何收费、履约和售后表述须另查原件。')

def acceptance(b,s,t):
    if not t.get('agenda'):return
    first=t['agenda'][0]
    group=next((g for g in b.d['groups'] if g[0]['qid']==first['question']),None)
    if not group:return
    q=group[0]['q']
    ctx=case.matching(s,q)
    doc=ctx.get('record') if case.fit(q,ctx) else None
    b.section_start('经营验收','从试验选择追到实际履约')
    b.lead('由'+first['owner']+'负责“'+first['name']+'”。正式试行前，先找一条经授权且已匿名的真实咨询，按时间核对咨询原话、当时答复和最终结果。')
    b.sub('先查验'+(doc if doc and len(doc)<=21 else '首项业务的原始凭据'))
    b.para('以“'+q+'”为对照，标出实际咨询中出现的限制。'+('需查看'+doc+'。' if doc and len(doc)>21 else '')+'如无法取得记录，保留现场选择试验，暂不判断成交效果。',11.5,19,after=11)
    table(b,('经营问题','按同一渠道和观察期复算','采取的动作'),[
        ('继续咨询','主动要求进一步办理的人数，除以收到完整说明的去重咨询人数。','只增加页面查看时，回查条件是否说清。'),
        ('实际成交','有完成交易凭据的去重人数，除以同组有效咨询人数。','记录未成交者改选的办法与原因，单列同期促销。'),
        ('履约偏差','承诺与实际结果不符的笔数，除以能够核对双方记录的笔数。','发现关键条件不符，暂停相关表述，逐笔追查。'),
        ('撤回或返工','取消或需重新处理的交易笔数，除以同组可追踪的交易笔数。','核对发生日期与责任边界，无法归因时延长观察。')],[94,212,SPAN-306])
    b.note('以上为拟议的记录方式。先确定可追踪的环节，缺少凭据和分母时留空并报告缺失数。模型复测、选择试验和真实经营分开记录，不合并为总分。')

def investment_lens(d,k):
    """A recommendation on each graph must refer to an actual decision under consideration."""
    actions=d.get('investmentAgenda')
    if not actions or k not in ('recall','special','roles'):return
    groups={g[0]['qid']:g for g in d['groups']}
    choices=[(a,groups[a['question']]) for a in actions if a.get('question') in groups]
    if not choices:return
    if k=='recall':
        item,g=choices[0]
        n=sum(x['role']=='明确推荐' for x in g)
        base=sum(x['role']!='待核' for x in g)
        return ('试点前要核对哪些推荐理由','“%s”对应的原问%s。%d 份首答中能判断角色的有 %d 份，其中明确推荐 %d 份。'%(item['name'],'已指名品牌' if g[0]['named'] else '未指名品牌',len(g),base,n),
           '请%s回查该题回答里出现的适用条件，能回到原件的理由才进入试验材料。'%item['owner'],
           '题面指名品牌时，出现名称不足以说明自然入选。验证新增曝光要另看未点名问题。',g)
    if k=='special':
        paired={x['code']:y for x,y in d['pairs']}
        item,g=min(choices,key=lambda row:sum(x['code'] in paired for x in row[1]))
        tested=[x for x in g if x['code'] in paired]
        changed=sum(x['role']!=paired[x['code']]['role'] for x in tested)
        return ('追加投入前，先复查哪道原问','“%s”有 %d 份首答，其中 %d 份有可比复测，角色变化 %d 份。下图同时列出其他原问的变动。'%(item['name'],len(g),len(tested),changed),
           '请%s优先补齐这道题的同条件复测，检索通道与首次不同的结果另列。'%item['owner'] if len(tested)<len(g) else '请%s核对同题两次所引来源，查明条件、对象和期限是否一致。'%item['owner'],
           '若更换来源后关键说法也改变，先暂停引用该说法，取得原件后再判断投入。',g)
    item,g=next(((a,g) for a,g in choices if not g[0]['named']),choices[0])
    n=sum(x['hit'] for x in g)
    return ('备选材料要与谁比较','“%s”对应的 %d 份首答中，写出全名的有 %d 份。下图列出全批样本中可回查的位置，试点应另按原问比对。'%(item['name'],len(g),n),
        '请%s记录同一道原问中最先出现的替代办法，比较两种办法各自需要的凭据。'%item['owner'],
        '若用户在看到品牌之前就已改选，先核对决定发生在哪一步，再决定是否投入名称展示。',g)

def controls(b,t):
    d=b.d
    from .field_layout import paired,twins as same_route
    groups=paired(d)
    if not groups:return
    b.section_start('投入假设','限制条件改变后，是否值得追加投入')
    b.lead('先检查同一平台的回答是否改变，再决定要不要把这项条件放进真实选择测试。方向相反的回答要保留，不能用平均差抵消。')
    rows=[]
    for a,c in groups:
        twins=list(same_route(a,c))
        plus=sum(y['hit'] and not x['hit'] for x,y in twins)
        minus=sum(x['hit'] and not y['hit'] for x,y in twins)
        rows.append((c[0]['factor'].strip(' ，,。；;、：:'),str(len(twins)),str(plus),str(minus),'核查相反结果' if plus and minus else '先查遗漏原因' if minus else '验证新增提及' if plus else '另查实际取舍'))
    table(b,('加入的条件','配对','新增','消失','下一步'),rows,[172,54,54,54,SPAN-334])
    b.note('只比较同平台同通道且完整的首答。新增和消失只统计写出品牌全名的变化。未出现变化的条件仍可能影响真实购买，不能仅据此否定。')
    b.sub('优先验证的分歧')
    b.para(t['synthesis']['argument'],11.8,19.8,after=8)
    # Keep evidence identifiers with the paragraph they support.
    test=t['synthesis']['test']
    refs='原答对照　'+'　'.join(t['synthesis']['refs'])
    count=len(f.lines(test,SPAN,11.6))
    space=31+5+16*len(f.lines(refs,SPAN,9.65))
    leading=19.3 if b.y+space+count*19.3<=774 else 18.3
    b.need(space+count*leading)
    b.sub('怎样推翻这项判断')
    b.para(test,11.6,leading,after=5)
    b.note(refs)
