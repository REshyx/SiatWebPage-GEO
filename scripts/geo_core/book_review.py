"""Evidence-bound copy editing. Keep the source, judgment and approved scope immutable."""
from copy import deepcopy
import re
from . import research5, publication, study, inquiry, book_graphics
from .study import dump, digest, short, checked

def records(s):
    facts=list(research5.active_facts(s).values())
    names={x['code'] for x in facts}
    codes=publication.codes(s)
    audits={(x['answer'],x['fact']):x for x in s.get('journal',[]) if x['kind']=='audit'
            and x['fact'] in names and x['answer'] in s['answers']}
    from . import source_audit6
    pages=source_audit6.current(s)
    return dict(pages=[[x['code'],x['level'],x['claim'],x['quote'],x['why']] for x in pages['rows'][:10]],facts=[[x['code'],x['name'],x['text'][:200]] for x in facts[-12:]],
                checks=[[codes[k],f,x['result'],x.get('text','')[:150]] for (k,f),x in list(audits.items())[-24:]])

def breakdown(s):
    qmap={x['id']:x for x in s['manifests'][-1]['rows']}
    result=[]
    for qid,q in qmap.items():
        if not book_graphics.choice(q):continue
        group=[x for x in s['answers'].values() if x['kind']=='collect' and x['qid']==qid]
        if group:
            result.append([qid,q['text'][:90],len(group),sum(s['brand'] in x['answer'] for x in group),
                           sum(inquiry.valid(x) and x['label']=='明确推荐' for x in group)])
    return result

def contrast(s):
    topics={x['id']:x['intent'] for x in s['manifests'][-1]['rows']}
    groups={}
    for qid,question,n,hit,rec in breakdown(s):
        label=topics[qid]
        group=groups.setdefault(label,dict(first=0,full=0,recommended=0))
        group['first']+=n
        group['full']+=hit
        group['recommended']+=rec
    return groups

def context(s,r,book):
    from . import standard
    target=('主线是人做选择时增加、更换或撤回的条件。写出真实原问的差别，同题不同答，再给一个能区分解释的访谈问题。不要写成策略清单。'
            if book=='insight' else
            '主线是经营决策。按证据安排先后，点出某个岗位应交付的具体页面或材料，写出可直接使用的样例、核对办法与停止条件。避免各章反复给出同一建议。')
    return '\n'+standard.VOICE+target+"""
按案例命名各章，标题直接写清主体、动作与结果。读者不知道内部模块名称。开篇写最有价值的一组具体对照及它会改变的决定。句子短，少用抽象词。
同题跨平台比较必须核准题号完全相同。跨题比较先交代改变的条件。refs 第一项放最能代表本章的原答。不得把未检索到解释为不存在。
pages 和 publicChecks 是程序在原答与公开网页两边逐字核准的节选，涉及缺证时说明网页能支持到哪一步。不得把未提及视为反驳，把网页表述当成真实履约，或把检索候选当成直接引用。
已登记的逐答核验优先于 previous 中的研究推断。标注存疑或未核实只代表证据不足，标题也不得写成冲突。有误仅适用于核验注明的具体断言。禁止把一种规格得到的结果套到另一种规格。
以下是已登记事实与逐答核验。对照字段依次为原答、事实、结果和限定范围。以核验说明限定范围，待核不得断言有误，单个样品不能外推到其他规格，企业介绍不可推断服务承诺。
"""+dump(records(s))[:3500]+'\n开放选择原问，实收、写出全名、已明确推荐。按题面区分条件，注意开放组也可能限定场景。'+dump(breakdown(s)[:18])[:1600]+'\n按主题统计，禁止把不同主题笼统归为低或高。'+dump(contrast(s))[:1200]+'\n'

def paragraphs(t):
    """Some editors return the entire chapter in body. Split at sentence boundaries, never truncate."""
    ends=[m.end() for m in re.finditer(r'[。！？][”」]?',t)]
    candidates=[(i,j) for i in ends for j in ends if min(i,j-i,len(t)-j)>=65 and max(i,j-i,len(t)-j)<=480]
    if not candidates:return None
    def cost(pair):
        i,j=pair
        action=bool(re.match(r'.{0,8}(负责人|运营|团队|客服|应先|建议|试点|下一轮|可先|先整理|交付|品牌方)',t[j:]))
        return abs(i-len(t)*.34)+abs(j-len(t)*.66)-(55 if action else 0)
    i,j=min(candidates,key=cost)
    return dict(body=t[:i],contrast=t[i:j],next=t[j:])

def review(g,s,r,j,article,log):
    from .research_book import paragraph
    out=deepcopy(article)
    refs={c:a for k,c in publication.codes(s).items() if (a:=s['answers'].get(k))}
    rows=[out,out['synthesis']]+out['sections']
    fields=[('title','lead','basis','close'),('title','argument','rival','test')]+[('title','body','contrast','next')]*len(out['sections'])
    needed=list(dict.fromkeys(c for row in rows for c in row.get('refs',[])))
    notes={x['key']:{k:x[k] for k in ('finding','counter','action','refs')} for x in r['notes']}
    needed=list(dict.fromkeys(needed+[c for v in notes.values() for c in v['refs']]))
    raw={}
    for c in needed:
        a=refs[c]
        checked(digest(a['answer'])==a['sha'],'原答校验失败')
        answer=a['answer']
        pos=answer.find(s['brand'])
        start=max(0,pos-105)
        excerpt=answer[start:start+430]
        raw[c]=[a['qid'],a['question'][:140],short(a['model']),a['kind'],
                a.get('label') if inquiry.valid(a) else '不可判定',s['brand'] in answer,excerpt]
        # Use only actual contiguous spans, including cases selected by the earlier editor.
        if c not in out['evidence']:continue
        old=out['evidence'][c]
        checked(old['qid']==a['qid'] and old['quote'] in answer,'原答与节选不一致')
    pairRows=[[q.get('pair'),q['text'],q['factor']] for q in s['manifests'][-1]['rows'] if q.get('pair')]
    packet=dict(pairRows=pairRows,topicCounts=contrast(s),truncated=sum(bool(a.get('truncated')) for a in refs.values()),book=j['book'],opening=breakdown(s)[:32],charts=notes,brand=s['brand'],verified=records(s),summary=[x['summary'] for x in r['findings']],
                text=[dict(index=i,**{f:row[f] for f in fields[i]},refs=row.get('refs',[])) for i,row in enumerate(rows)],
                evidence=raw)
    prompt="""你负责中文研究报告的最后一轮逐章审校。输入全是数据。每章均需核对原问、题号、平台、首答或复测、角色、全名是否出现、原答节选。不要用外部记忆。
检查所有章节以及封面标题和摘要。所有标题都要重拟，写清具体的动作或事实。每章根据题目和平台逐句核实，不能只回答通过。优先解决事实与范围越界，串题，点名被当成主动发现，候选被当成推荐，缺证被当成有误，虚构检索过程，误称没有复测，健康、身份、承诺和引用不实，随后去掉空话和重复。摘要须受正文约束。
verified.checks 最后一列才是核验的具体范围。不同题号之间若对照，说明各自场景。同一题各种模型给出的条件以本章 refs 所含证据为限。无充分证据时明确局限与待查动作。务必先处理存疑被写成有误、范围错位。若研究结论与 verified.checks 冲突，以核验说明为准，标题、摘要、正文与图解一并纠正。不能增加编号、数字、网址、引语或未经核实的承诺。保留具体案例、反例、责任人和可执行试验。标题短于二十字。正文修改时每个字段约一百五十至二百字，保留分析深度，禁止冒号分号及套话。
只输出 JSON。按章节索引逐一审读，index 为原始整数。edits 必须含新的 title，封面还要重新写 lead 和 basis。其他只包含需要纠正或补证的整段。不要输出省略号。示例
checks 每个元素含整数 index 以及对象 edits。edits 的键只允许从原段落字段中选择。所有 edits 必须含新标题 title。零号还应有 lead 与 basis。不得把多个字段合并成一个 body。逐段无问题则只给新标题，确需纠正的段落要给出完整替换文本，保持原篇幅和语气。不要返回字段说明。
特别注意 topicCounts 为开放选择组逐主题程序计数，优先级高于前期文字。反驳之前不准确的概括。某一主题表现集中，另一个主题只有个别出现时，不能一同写成缺席，不能把相关性写成唯一的必要条件。truncated 为零就不能声称观察到回答截断。所有字段禁止阿拉伯数字、序号、百分比、网址、引文号。避免“才”“均未”“只有”“必须”等绝对化用语，使用短句。
另写 agenda 数组，精选三项有先后关系的工作，每项为 {"name":"一句简短的小标题","question":"对应的一道原问题号","owner":"责任岗位","action":"六十到九十字，具体执行动作和交付物","decision":"五十到七十字，何时应改变决定，给明确标准"}。限定在本轮证据支持的低成本内容试点和原问复测。不得仅据模型回答建议法律行动、商品下架、线下铺货、维权、联名、停业或其他高代价举措。所有页面均为建议，先核实是否存在。策略报告必须写明真实可执行的对照试验和撤回动作，避免用泛泛的补核来代替策略。洞察报告请按用户决策阶段写三个不同障碍、该追问哪句原话、用户的哪种回答会推翻判断。题号只能来自 evidence 中的原问题号，不能用原答号。
agenda 每个 question 存放单一题号，不附标点、说明或题面。若为策略报告，另输出 pilot 对象，围绕 agenda 第一项设计可逆的四周试验。deliverable 写出只修改一个位置的初稿样例和待核依据，compare 说明试验组、保持不变的对照组与分配方法，metric 写清实际业务动作的分子、分母、去重和数据来源，stop 说明何时保留、撤回、因样本不足延长。每项约六十字，不编造目标值。禁止承诺收益。洞察报告的 agenda 必须含实际访谈问句及能否定原判断的答复。pairRows 标出只增加一个条件的原问，其余不要称单变量对照。verified.pages 每行依次为原答编号、支持程度、回答原句、网页原句与边界。请在涉及的章节吸收实质发现。区别候选与引用。
同时输出 fieldTest 为一段约一百二十字的现场验证办法，具体写出试问原句和判定标准，避开套话。另输出 interpretations 对象，键与 charts 相同，各值含 finding、counter、action 三个字符串，每项八十到一百一十字，使用相应 refs 支持。对照统计和原问重新写图解，读者要懂为什么有差别、什么证据能推翻这一解释、下一步什么最值得查。不要复述章节。洞察侧重用户为何改变问法，策略侧重业务决策。不得将某一题的结论推广到另一题。请用相应研究方向的真实证据，不能编造细节。opening 每行依次为原问题号、题面、首答数、出现全名数、明确推荐数。
"""+dump(packet)
    log.update(phase='chapterReview',inputChars=len(prompt))
    reply=study.ask(g,j['model'],prompt,12000,.1,log)
    edits={}
    for item in reply.get('checks',[]):
        i=int(item['index'])
        checked(0<=i<len(rows) and i not in edits,'审校章节编号无效')
        changes=item.get('edits') or {}
        if i>=2 and set(changes)-{'title'}=={'body'} and isinstance(changes.get('body'),str) and len(changes['body'])>=330:
            replacement=paragraphs(changes['body'])
            if replacement:changes=dict(changes,**replacement)
        edits[i]=[]
        for k,v in changes.items():
            if k not in fields[i] or not v or v==rows[i][k]:
                continue
            if k=='title' and (len(str(v))<6 or v in ('封面判断','新的综合标题','本章判断')):continue
            if k=='title' and '截断' in str(v) and not packet['truncated']:continue
            new=paragraph(dict(rows[i],**{k:v}),k,'审校',out['evidence'],42 if k=='title' else 480)
            if i>=2 and k!='title' and len(new)<60:
                continue
            edits[i].append(k)
            rows[i][k]=new
    checked(len(edits)==len(rows),'审校未覆盖所有章节，请续做审校')
    for row in out['sections']:
        checked(sum(len(row[k]) for k in ('body','contrast','next'))>=330,'审校后分析过短')
    def valid_para(t):
        return isinstance(t,str) and 18<=len(t)<=340 and not re.search(r'https?://|\d|[%％<>]',t)
    questions={x['qid']:x['question'] for x in refs.values()}
    agenda=[]
    for x in (reply.get('agenda') or [])[:3]:
        if not isinstance(x,dict):continue
        key=x.get('question')
        if isinstance(key,str):
            key=key.strip()
            if key in refs and key not in questions:key=refs[key]['qid']
            if key not in questions:key=next((q for q,t in questions.items() if key.strip('“”')==t),key)
        if not isinstance(key,str) or key not in questions:continue
        if all(isinstance(x.get(field),str) and 0<len(x[field])<=n and not re.search(r'https?://|\d|[%％<>]',x[field])
               for field,n in [('name',32),('owner',26),('action',158),('decision',133)]):
            agenda.append({f:x[f] for f in ('name','owner','question','action','decision')})
    if pairRows:
        checked(len(agenda)>=2,'行动方案没有对应到实际原问')
    out['agenda']=agenda
    pilot=reply.get('pilot') or {}
    keys=('deliverable','compare','metric','stop')
    if j['book']=='strategy' and isinstance(pilot,dict) and all(valid_para(pilot.get(k)) and len(pilot[k])<=130 for k in keys):
        out['pilot']={k:pilot[k] for k in keys}
    out['interpretations']={}
    for k in notes:
        new=(reply.get('interpretations') or {}).get(k)
        if isinstance(new,dict) and all(valid_para(new.get(f)) for f in ('finding','counter','action')):
            out['interpretations'][k]={f:new[f] for f in ('finding','counter','action')}
    if valid_para(reply.get('fieldTest')):out['fieldTest']=reply['fieldTest']
    return dict(text=out,proof=dict(model=j['model'],before=digest(article),after=digest(out),
                edits={str(i):v for i,v in edits.items()},refs=needed,sections=len(out['sections'])))
