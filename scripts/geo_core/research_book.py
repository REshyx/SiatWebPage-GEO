"""An editor queries the stage before writing, with a separate trace per volume."""
import re
from . import outputs,artdesk,fieldbook as fb,folio,highlights,study,standard,feature
from .research_flow import VOLUMES
from . import research_agents as agents
from .study import checked,now,dump


def paragraph(row,key,where,passages,n=450):
    """Inline evidence ids and model names must be present in this paragraph's sources."""
    text=row.get(key)
    if key in ('body','contrast','next') and isinstance(text,list) and all(isinstance(x,str) for x in text):
        text=''.join(x.strip() for x in text)
    field=where+' · '+key
    checked(isinstance(text,str) and text.strip(),field+' 缺少正文')
    checked(len(text.strip())<=n,field+' 超过 '+str(n)+' 字')
    refs=row.get('refs') or []
    checked(isinstance(refs,list) and all(isinstance(x,str) for x in refs),field+' 引用格式无效')
    material=' '.join(passages[c].get(k,'') or '' for c in refs if c in passages for k in ('question','quote'))
    def mask(m):
        val=m.group()
        code=val.strip('〔〕')
        if re.fullmatch(r'E\d+',code):
            return '证' if code in refs and code in passages else val
        return '型' if val in material and re.search(r'(?<![A-Za-z0-9])'+re.escape(val)+r'(?![A-Za-z0-9])',material) else val
    clean=re.sub(r'〔E\d+〕|(?<![A-Za-z0-9])[A-Za-z]{1,16}[- ]?[0-9]+[A-Za-z0-9]*(?![A-Za-z0-9])',mask,text)
    bad=re.search(r'https?://|\d+|[%％]|〔|〕|<|>',clean)
    checked(not bad,field+' 含无法核实的数值、编号或网址，请重新撰写该册')
    return ' '.join(text.split())


def citations(row,seen,where,joint=False):
    ids=row.get('refs')
    checked(isinstance(ids,list) and all(isinstance(x,str) for x in ids),where+' 引用应为原答编号列表')
    ids=list(dict.fromkeys(x.strip() for x in ids))
    checked(ids,where+' 缺少原答引用，请补充本章实际使用的证据编号')
    checked(len(ids)<=(12 if joint else 4),where+' 引用了 %d 份原答，最多 %d 份'%(len(ids),12 if joint else 4))
    checked(set(ids)<=seen.keys(),where+' 引用了本轮没有读到的原答')
    return ids


def write(g,s,r,j,log,plan):
    data,seen,coverage=agents.pack(s,r,r['keys'],plan,j['book'])
    aim=agents.EDITORS[j['book']]
    cross=len(r['keys'])>1
    prompt=feature.longform()+'\n本次仅写《'+VOLUMES[j['book']]+'》。'+aim+agents.RULES+"""
总编依据取证结果重新检验假设。先提出一个值得决策的跨方向发现，把不同方向的观测连起来，说明另一种解释以及区分它们的最小试验。
按证据安排篇幅，每个方向至少一章，允许多个独立案例。每章约六百字，至少三百六十字。材料有限时写清能推翻判断的条件和验证方案，禁止凑字数或复述表格。
完整六方向建议七至九章，最多十二章。逐章比较原问和原答中的具体条件。每章一到四个 evidence 编号，正文避免直接引用无法核对的原话。
只返回 {"title":"二十字内核心发现","lead":"约一百字的具体取舍","basis":"约一百五十字，重要结论与边界",
"synthesis":{"keys":["两个或更多所选方向键，单方向研究填一个"],"title":"新发现","argument":"约二百字，联系多项观察检验假设",
"rival":"约一百五十字，反证或共同原因","test":"约二百字，如何用真实业务数据判别两种解释","refs":["E01","E02"]},
"sections":[{"key":"所选方向键","title":"具体判断","body":["说明原问的具体限制和用户目标","比较原答给出的选择和例外","分析这个例子能说明什么"],"contrast":["哪些情境会得到另一种回答","平台检索和问题条件如何相互影响","什么反例会改变判断"],
"next":["说明负责人与验证步骤","给出一段可直接使用的具体示例","交代如何记录结果和何时停止"],"refs":["E01","E02"]}],"close":"约一百六十字，判断优先级与下一轮验证条件"}。
synthesis 使用至少两条不同证据（只有一条时除外），所有正文段落必须提供新信息。"""
    if s.get('v6'):
        from . import book_review
        from . import business_case as case
        prompt+=book_review.context(s,r,j['book'])+case.editorial(s,plan,j['book'])
        if j['book']=='strategy':
            prompt+='封面和开篇点名最先试验的品类或服务、一个真实决策问题和暂缓的投入。避免泛称补证、建立信任。区分访客、咨询、下单和履约。分析对照、具体替代选择、证据缺陷和可执行的触点改动。每章围绕一个经营决策，逐一写明负责岗位、真实交付凭据、可能替代方案、何时放弃投入。禁止用虚构问答举例，不能替企业说出尚未证实的承诺。结尾写如何跟踪从咨询到履约的变化。'
        else:
            prompt+='由原问中的具体限制切入。保留原问的生活情境。每章围绕不同的用户选择，呈现至少一组依据明确的对照。不可从模拟题推测心理、消费频率或需求规模。聚焦用户访谈和能推翻假设的回答。'
    allowed=dump(r['keys'])
    ids=sorted(seen)
    prompt=prompt.replace('["E01","E02"]',dump(ids[:2]))
    prompt+='仅允许引用这些原答 '+dump(ids)+'。每个 refs 是不重复的编号数组，禁止用题号或用顿号连接多项。综合分析 refs 最多十二项，各章节 refs 最多四项。'
    prompt=prompt.replace('["两个或更多所选方向键，单方向研究填一个"]',allowed).replace('"所选方向键"',dump(r['keys'][0]))
    prompt+='本次合法方向键为 '+allowed+'。synthesis.keys 原样填写这个数组。每个 sections 的 key 只能选一个数组成员，所有成员都必须至少有一章。不要填分册名、中文方向名或取证计划名。'
    if j.get('delivery'):
        cfg=j['delivery']
        data['editorialQuestion']=cfg['focus']
        target=max(len(r['keys']),min(12,cfg['pages']-5-len(r['keys'])))
        if s.get('decisionContexts'):target=min(target,max(len(r['keys']),len(s['decisionContexts'])+4))
        prompt+='本册优先围绕editorialQuestion。按篇幅预算建议写%d章，证据不足时每个方向只写一章，不重复。'%target
    if s.get('v6'):
        prompt+='统一区分策略与洞察。所有正文段落必须使用中文逗号、句号和问号，短句之间完整断句。每小段均以句号或问号收尾。'
        if j['book']=='strategy':
            prompt+='每个标题聚焦具体业务决策，正文重点交代为什么这样分配资源、先服务哪类客户、先核对什么原件、如何用两版选择材料做单一条件对照。未确认业务渠道前先做现场测试，不得假设现有入口、系统或交易能力，不要全篇只讲核验风险。各章优先级要有区别。'
        else:
            prompt+='从找选择到验证再到下单，按客户决策的难点安排案例。每章最后围绕一句不同的访谈追问来验证需求，避免重复投放、停手、先核验等营销方案。'
    prompt+='每章的 body、contrast、next 各为三个连贯的小段落，每个小段落约七十个汉字。每个字段至少一百五十个汉字，各章合计至少四百五十字。'
    if j.get('failures'):
        # Never trim references or invent a replacement to pass the gate.
        prompt+='上次编制未通过。重新组织各章，每章限定一组对照，refs 只给该组实际支持论述的二至四个不同编号。不得空缺，不复制章节外证据。'
    obj=agents.budgeted(g,j,log,prompt+dump(data)+standard.DENSITY+"""
最后检查每个字段。仅 refs 数组填写原答编号，其余文字用平台简称和问题情境指代。严禁在标题、摘要、章节中复制具体数字、型号、链接、序号、预算、尺寸或百分号，改用“预算内机型”等定性描述。不要把举例或用户要求当作实测。""",'editor',.25)
    coverage['inputAnalysis']=log['inputChars']
    out={k:paragraph(obj,k,'总览',{},36 if k=='title' else 450) for k in ('title','lead','basis','close')}
    x=checked(obj.get('synthesis'),'缺少总编复核')
    axes=x.get('keys')
    checked(isinstance(axes,list) and all(isinstance(a,str) for a in axes) and len(set(axes))>=1+int(cross)
            and set(axes)<=set(r['keys']),'总编未正确引用所选方向 '+allowed)
    syn=dict(keys=axes,title=paragraph(x,'title','综合',seen,42),refs=citations(x,seen,'综合分析',True),
             **{k:paragraph(x,k,'综合',seen) for k in ('argument','rival','test')})
    checked(len(syn['refs'])>=min(2,len(seen)) and sum(len(syn[k]) for k in ('argument','rival','test'))>=280,
            '综合分析缺少对照证据或论证不足')
    out.update(synthesis=syn,coverage=coverage,sections=[])
    sections=obj.get('sections')
    checked(isinstance(sections,list) and 1<=len(sections)<=12,'报告章节数量不符')
    for idx,row in enumerate(sections,1):
        where='第%d章'%idx
        checked(row.get('key') in r['keys'],where+' 未标明对应方向 '+allowed)
        section=dict(key=row['key'],title=paragraph(row,'title',where,seen,42),refs=citations(row,seen,where),
                     **{k:paragraph(row,k,where,seen) for k in ('body','contrast','next')})
        lengths=[len(section[k]) for k in ('body','contrast','next')]
        checked(min(lengths)>=65 and sum(lengths)>=360,where+' 论述、对照和验证方案字数为 %d、%d、%d，单项至少 65，合计至少 360'%tuple(lengths))
        out['sections'].append(section)
    checked(set(r['keys'])=={v['key'] for v in out['sections']},'报告方向与研究不一致')
    for field in ('title','body','contrast','next'):
        checked(len({row[field] for row in out['sections']})==len(sections),'章节内容重复')
    cited={c for row in [syn]+out['sections'] for c in row['refs']}
    out['evidence']={c:agents.example(seen[c]) for c in sorted(cited)}
    if s.get('v6') and s.get('fieldChecks'):book_review.check_chapters(out)
    return out


def design(g,s,r,j,text,log):
    articles={str(i):dict(goal=v['title'],title=v['title'],visualTerms=[x for x in re.findall(r'[\u4e00-\u9fff]{2,6}',v['title'])][:3]) for i,v in enumerate(text['sections'])}
    draft=dict(articles=articles,opening=dict(basis=text['basis'],decision=text['basis']))
    return artdesk.design(g,dict(s,standardDraft=draft),j,outputs.data(s) if s.get('v6') else standard.records(s),log)


def render(s,r,book,draft):
    if s.get('v6') and draft.get('art') and draft['text'].get('synthesis'):
        from . import studio_layout
        return studio_layout.render(s,r,book,draft)
    cfg=draft.get('delivery',{})
    text=draft['text']
    plan=book=='strategy'
    title=VOLUMES[book]
    stamp=now()
    day=stamp[:10].replace('-','.')
    b=folio.Book(s['brand'],title,text['title'],day,'GEO 研究    /    '+day,title)
    b.compact_contents=True
    findings={v['key']:v for v in r['findings']}
    evidence=dict(r['examples'],**text.get('evidence',{}))
    counts=dict(first=r['first'],repeat=r['repeat'],valid=r['valid'])
    data={}
    art=draft.get('art')
    flexible=bool(art and s.get('v6'))
    if flexible:
        qs=s['manifests'][-1]['rows']
        data=outputs.data(s)
        b.groups=outputs.groups(s,data)
        b.palette=art['palette']
    elif art:
        data=standard.records(s)
        qs=standard.plan(s)['rows']
        b.groups,_=artdesk.datasets(s,data,book)
        b.scenes=dict(cover=art)
        b.palette=art['palette']
    def section(row,i):
        f=findings[row['key']]
        def body(p):
            p(row['body'])
            if row['refs']:
                ex=evidence[row['refs'][0]]
                b.quote(ex['qid']+'    '+fb.safe(ex['question']))
                b.note(ex['code']+'    '+ex['model']+' · '+('首答' if ex['kind']=='collect' else '复测')+
                       '节选，未核实    '+fb.safe(ex['quote'][:100])+('…' if len(ex['quote'])>100 else ''))
            p(row['contrast'])
            b.sub('试点与验收' if plan else '下一轮如何验证')
            p(row['next'])
            b.note(f['summary']+'    依据    '+('、'.join(row['refs']) or '研究记录'))
        fb.fit(b,'%02d    %s'%(i,f['name']),row['title'],body)

    def measures(f):
        b.section_start(f['name'],f['title'])
        b.lead(f['summary'])
        rows=f['table']
        if flexible and f['key'] in ('behavior','special'):
            outputs.chart(b,s,f['key'],data,plan)
        elif art and f['key']=='evidence':
            highlights.confluence(b,data)
        elif art and f['key']=='behavior':
            highlights.atlas(b,qs,data,plan)
        elif art and f['key']=='special':
            highlights.paired(b,qs,data)
        elif f['key']=='recall' and rows and all(len(v)==6 and type(v[3])==type(v[5])==int for v in rows[1:]):
            vals=[(a+' · '+k,m,n) for a,k,_,n,_,m in rows[1:] if n]
            if vals:
                b.bars('明确推荐占可判定首答的比例',vals,'各平台分开计算。没有可判定首答的分组不绘制。',share=True)
        elif f['key']=='roles' and rows and all(len(v)==4 and type(v[1])==int for v in rows[1:]):
            b.bars('其他主体出现的原问覆盖',[(name,n,0) for name,n,_,_ in rows[1:7]],
                   '按涉及的未点名原问去重，展示研究表前六个对照主体。',spacing=20)
        elif f['key']=='strategy' and rows and all(len(v)==5 and all(type(n)==int for n in v[2:]) for v in rows[1:]):
            vals=[(t,wrong+miss+unknown,0) for t,_,wrong,miss,unknown in rows[1:9]]
            if any(n for _,n,_ in vals):
                b.bars('待查事项在各情境的分布',vals,'按研究优先级排列。有误、缺席、待核分别计，一份回答可能触发多项。',spacing=19)
        elif f['key']=='roles' and art and not rows:
            # Without peer labels, show the scope of the comparison, never a synthetic leaderboard.
            titles=list(dict.fromkeys(q['intent'] for q in qs))
            b.bars('各情境中可以检查替代选项的未点名问题',
                   [(t,sum(q['intent']==t and not q['named'] for q in qs),sum(q['intent']==t for q in qs))
                    for t in titles], '每个情境按原问计数，未点名不代表请求推荐。',share=True,spacing=21)
        if rows and len(rows)>1:
            widths={2:[60,40],3:[46,27,27],4:[37,21,21,21],5:[26,29,15,15,15],6:[24,19,14,16,13,14]}
            # Fit a contiguous table excerpt in the remaining space. Preserve all rows in the snapshot.
            width=widths.get(len(rows[0]),[100/len(rows[0])]*len(rows[0]))
            room=774-b.y-26-70
            take=0
            for row in rows[1:9]:
                height=max(1,max(len(folio.lines(v,w*folio.SPAN/100-13,9.8)) for v,w in zip(row,width)))*13+7
                if height>room:
                    break
                room-=height
                take+=1
            if take:
                b.table(rows[0],rows[1:1+take],width,size=9.8,lead=13,pad=3.5)
            if len(rows)>take+1:
                b.note(('按研究表顺序节选前 %d 行。'%take if take else '')+'完整表格见本次研究成果。')
        b.note(f.get('limit') or '仅限本次样本。')
        note=next((n for n in r.get('notes',[]) if n['key']==f['key']),None)
        if note:
            # The main chapter already interprets the result. Add the researcher's original notes only when they fit.
            for label,key in [('限制与反例','counter'),('研究判断','finding'),('建议验证','action')]:
                t=label+'    '+fb.safe(note[key])+'    '+'、'.join(note['refs'])
                if len(folio.lines(t,folio.SPAN,10.6))*17+10<=774-b.y:
                    b.para(t,10.6,17,after=10)
        else:
            for gap in r['gaps']:
                if gap['key']==f['key'] and len(folio.lines(gap['text'],folio.SPAN,11.4))*19+12<=774-b.y:
                    b.para(gap['text'],11.4,19)
    def compose():
        if flexible:
            outputs.front(b,art,data,b.groups)
        elif art:
            fb.cover(b,qs,data,standard.stats(data),plan)
        else:
            b.cover('本次研究覆盖 %d 份首答、%d 份复测。'%(r['first'],r['repeat'])+text['lead'])
        b.section_start('执行摘要' if plan else '核心发现',text['title'])
        b.lead(fb.safe(text['lead']))
        b.para(fb.safe(text['basis']))
        if cfg.get('focus'):
            b.note('本册问题    '+fb.safe(cfg['focus']))
        b.sub('本次研究范围')
        b.para('、'.join(v['name'] for v in r['findings'])+'。'+('研究问题为'+r['focus'] if r['focus'] else s['goal']))
        b.para('已采集 %d 份首答，可判定角色 %d 份。另有 %d 份复测，单独对照。'%(r['first'],r['valid'],r['repeat'])+
               '全名出现包括保留、否定与复述。原答与链接记录只表示接口返回情况，不能代替企业事实。')
        b.note('文中 E 编号对应原始记录。'+('封面题名可跳到原问清单。' if art else '')+'研究版本    '+r['id'][-8:])
        if flexible and 'evidence' in findings:
            outputs.audit(b,data)
        elif art and 'evidence' in findings:
            highlights.audit(b,data)
        elif 'behavior' in findings:
            b.bars('题单按主题覆盖的原问数',[(a,n,0) for a,n,_,_ in findings['behavior']['table'][1:9]],
                   '按题号去重，节选前八组。模拟题分布不能解释为市场份额。')
        if text.get('synthesis'):
            syn=text['synthesis']
            def joint(p):
                b.note('对照方向    '+'、'.join(findings[k]['name'] for k in syn['keys']))
                p(syn['argument'])
                b.sub('还有什么解释？')
                p(syn['rival'])
                b.sub('用什么结果检验？')
                p(syn['test'])
                b.note('对照原答    '+'、'.join(syn['refs']))
                cov=text['coverage']
                b.note('总编取证    检索范围 %d 份，读到 %d 份原答的节选，涉及 %d 道原问。'%(
                       cov['indexed'],cov['seen'],cov['questions']))
            fb.fit(b,'综合研判',syn['title'],joint)
        detailed=cfg.get('pages',999)>=5+len(text['sections'])+len(r['keys'])
        seen=set()
        for i,row in enumerate(text['sections'],1):
            section(row,i)
            if detailed and row['key'] not in seen:
                measures(findings[row['key']])
                seen.add(row['key'])
        for k in r['keys']:
            if detailed and k not in seen:
                measures(findings[k])
        b.section_start('复查计划','哪些结论还需要验证？')
        b.lead(fb.safe(text['close']))
        if flexible and 'evidence' in findings:
            key=max(data.values(),key=lambda x:x['refs'])['qid']
            samples=[x for x in data.values() if x['qid']==key]
            if len(samples)==3:
                b.note('附链接较多的一题    '+fb.safe(samples[0]['question']))
                highlights.answer_hosts(b,samples)
        elif art and 'evidence' in findings:
            q=max(qs,key=lambda q:sum(data[q['id']+c]['refs'] for c in 'ABC'))
            b.note('取首答链接总数最多的原问    '+q['id']+'    '+fb.safe(q['text']))
            highlights.answer_hosts(b,[data[q['id']+c] for c in 'ABC'])
        b.sub('未解决的问题')
        if not r['gaps']:
            b.para('所选方向未触发自动缺项检查。新发现仍需结合真实业务数据核对。')
        for gap in r['gaps']:
            b.para(findings[gap['key']]['name']+'    '+gap['text'],11.4,19)
        b.note('额外补问只作为定向观察，不计入首答、推荐率或可比复测。')
        if flexible:
            b.section_start('附录','原问与平台记录')
            b.cover_targets=[]
            targets={g['tracks'][0]['code']:i for i,g in enumerate(b.groups)}
            for item in sorted(data.values(),key=lambda x:int(x['code'][1:])):
                label=item['code']+'    '+study.short(item['model'])+'    '+item['protocol']+'    '+fb.safe(item['question'])
                detail=('点名' if item['named'] else '未点名')+' · '+item['topic']+' · '+str(item['refs'])+' 条链接 · '+('、'.join(list(item['hosts'])[:3]) or '未提供可核对域名')
                b.need(15*len(folio.lines(label,folio.SPAN,10.3))+(13*len(folio.lines(detail,folio.SPAN,9))+5 if detailed else 5))
                if item['code'] in targets:
                    y=226+102*targets[item['code']]
                    b.cover_targets.append(((folio.L,y-5,folio.R,y+17),len(b.pages)))
                b.para(label,10.3,15,after=0 if detailed else 5)
                if detailed:
                    b.para(detail,9,13,folio.GRAY,after=5)
        elif art:
            start=len(b.pages)
            fb.appendix(b,qs,data)
            b.cover_targets=[]
            for i,g in enumerate(b.groups):
                qid=data[g['tracks'][0]['code']]['qid']
                page=next((n for n,(_,ops) in enumerate(b.pages,1) if n>start and any(
                    op[0]=='text' and op[3].rstrip('*')==qid for op in ops)),start+1)
                x=folio.L+247*(i%2)
                y=570+23*(i//2)
                b.cover_targets.append(((x,y-3,x+223,y+17),page))
        return b
    html,pdf=folio.publish(compose)
    return dict(layout='research-v2',delivery=cfg,title=title,at=stamp,research=r,article=text,artwork=art,
                stats=counts,evidence=evidence,pages=len(b.pages),figures=b.fig),html,pdf
