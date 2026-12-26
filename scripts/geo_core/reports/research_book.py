"""An editor queries the stage before writing, with a separate trace per volume."""
import re
from ..capture import standard
from . import feature
from ..research.research_flow import VOLUMES
from ..research import research_agents as agents
from ..study import checked,dump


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


CHAPTER_MIN=330


def chapter_depth(row,where):
    lengths=[len(row[k].strip()) for k in ('body','contrast','next')]
    checked(min(lengths)>=65 and sum(lengths)>=CHAPTER_MIN,
            where+' 论述、对照和验证方案字数为 %d、%d、%d，单项至少 65，合计至少 %d'%(*lengths,CHAPTER_MIN))


def write(g,s,r,j,log,plan):
    data,seen,coverage=agents.pack(s,r,r['keys'],plan,j['book'])
    aim=agents.EDITORS[j['book']]
    cross=len(r['keys'])>1
    prompt=feature.longform()+'\n本次仅写《'+VOLUMES[j['book']]+'》。'+aim+agents.RULES+"""
你是内容主笔，按 editorial 指定的读者、主线、目录与逐章问题组织论证，依据取证结果重新检验假设。先提出一个值得决策的跨方向发现，把不同方向的观测连起来，说明另一种解释以及区分它们的最小试验。
按证据安排篇幅，每个方向至少一章，允许多个独立案例。每章约四百五十字。先用一句有主语的短句点出具体差异，再说明哪条原答支持它。用经营者会说的话，解释首次出现的专业术语，删去含义空泛的管理词。材料有限时写清能推翻判断的条件和验证方案，禁止凑字数或复述表格。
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
        if r.get('synthesis'):
            prompt+='把 crossReview 当待检验的跨方向判断。对照 evidence 找出相符和冲突的原答，选择本册读者最重要的一处差异，明确解释由此改变的业务选择。不可把不同题的材料拼成同题结论，未经本册核对的说法不得照抄。'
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
        data['editorial']=plan['editorial']
        target=max(len(r['keys']),min(12,cfg['pages']-5-len(r['keys'])))
        if s.get('decisionContexts'):target=min(target,max(len(r['keys']),len(s['decisionContexts'])+4))
        prompt+='本册优先围绕editorialQuestion。按篇幅预算建议写%d章，证据不足时每个方向只写一章，不重复。'%target
    if s.get('v6'):
        prompt+='先写清原答在选择上实际分歧在哪里。把原问中的限制、两份回答各自给的理由、以及这会改变读者哪一步决定连起来。若图上只有字数、出现位置或链接数，回到原句解释新增内容究竟有没有解决问题。各章给出不同的解释和反证，禁止把同一套核对流程换名重写。'
        prompt+='统一区分策略与洞察。所有正文段落必须使用中文逗号、句号和问号，短句之间完整断句。每小段均以句号或问号收尾。'
        if j['book']=='strategy':
            prompt+='每个标题聚焦具体业务决策，正文重点交代为什么这样分配资源、先服务哪类客户、先核对什么原件、如何用两版选择材料做单一条件对照。未确认业务渠道前先做现场测试，不得假设现有入口、系统或交易能力，不要全篇只讲核验风险。各章优先级要有区别。'
        else:
            prompt+='从找选择到验证再到下单，按客户决策的难点安排案例。每章最后围绕一句不同的访谈追问来验证需求，避免重复投放、停手、先核验等营销方案。'
    prompt+='每章 body、contrast、next 各约一百五十字，每段只回答一个问题。每章建议合计四百二十至五百二十字。避免从个别访谈推断群体选择。题面未写品牌就说“不点名”或“没有写品牌名”，避免“匿名问法”。把同一题原样再问与仅改变一个条件的对照分清。body 说观察，contrast 说相反证据和不能推出的结论，next 给一项能改变决定的验证。若直接比较两平台，refs 先放同题两份首答。'
    if j.get('readingMode'):
        prompt+='按单栏连续阅读写作。首句用自然短句回答标题中的问题。先说原问和原答的分歧，再以同一组原答解释图示差异。contrast 第一处承接具体证据，给出例外与适用条件。next 用一个可验证的动作收束。每条引文在当章 refs 内，不用跨题案例解释单题图。不要栏名、卡片、分镜、引语墙、口号或固定结构的排比。'
    if not r.get('repeat'):prompt+='本次没有同题复测，不能声称复测发现或跨次稳定。涉及复测的章节只能提出未来的验证设计。'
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
        chapter_depth(section,where)
        out['sections'].append(section)
    checked(set(r['keys'])=={v['key'] for v in out['sections']},'报告方向与研究不一致')
    if plan.get('editorial'):
        out['sections'].sort(key=lambda row:plan['editorial']['order'].index(row['key']))
    for field in ('title','body','contrast','next'):
        checked(len({row[field] for row in out['sections']})==len(sections),'章节内容重复')
    if s.get('v6'):
        for n,row in enumerate(out['sections'],1):
            row['sheetKey']='chapter%02d_%s'%(n,row['key'])
    cited={c for row in [syn]+out['sections'] for c in row['refs']}
    out['evidence']={c:agents.example(seen[c]) for c in sorted(cited)}
    if s.get('v6') and s.get('fieldChecks'):book_review.check_chapters(out)
    return out


def render(s,r,book,draft):
    from .report_pipeline import Engine
    return Engine.render(s,r,book,draft)
