"""Select current evidence, proofread chapters against answers, and quantify the editorial brief."""
from collections import Counter, defaultdict
import re

from ..research import blackboard as bb
from ..capture import standard
from .. import study
from ..study import checked, dump, digest


def options(s):
    board=s.get('blackboard',{})
    versions=board.get('versions',{})
    if not versions:
        return [],{}
    hashes=bb.raw_keys(s)
    heads=board.get('heads',{})
    def eligible(k,key):
        v=versions.get(key)
        return bool(v and v['module']==k and v.get('state')=='已完成'
                    and not v.get('rejected') and not bb.invalid(v,hashes))
    active={k:key for k,key in heads.items() if k in ('brand','behavior','recall','roles','evidence')
            and eligible(k,key) and not bb.impact(board,versions[key])}
    menu=[]
    for key,v in versions.items():
        if not eligible('strategy',key) or not v.get('cards'):
            continue
        refs=v['refs']
        if not all(eligible(k,r) for k,r in refs.items()) or any(bb.impact(board,v,t) for t in v['cards']):
            continue
        menu.append(dict(id=key,summary=v['summary'],at=v['at'],head=heads.get('strategy')==key,
                         refs=len(refs),serial=v.get('serial',0)))
    menu.sort(key=lambda r:(r['head'],r['refs'],r['at'],r['serial']),reverse=True)
    return menu,active


def brief(d):
    scopes=defaultdict(list)
    questions=defaultdict(list)
    for r in d['rows']:
        if r['kind']=='collect':
            scopes[r['scope']].append(r)
            if r['scope']=='开放选购':
                questions[r['qid']].append(r)
    def counts(rows):
        return dict(首答=len(rows),全名=sum(x['full'] for x in rows),可判定=sum(x['valid'] for x in rows),
                    明确推荐=sum(x['valid'] and x['role']=='明确推荐' for x in rows))
    groups=defaultdict(list)
    for row in scopes['开放选购']:
        groups[row['group'] or row['topic']].append(row)
    return dict(范围={k:counts(v) for k,v in scopes.items()},
                开放业务组={k:dict(counts(v),题号=sorted({x['qid'] for x in v})) for k,v in groups.items()},
                开放题={k:dict(原问=v[0]['question'],判读=[[x['model'],x['code'],x['role']] for x in v]) for k,v in questions.items()})


def contrast(d):
    stats=brief(d)
    opened=stats['范围'].get('开放选购',{'首答':0})
    named=stats['范围'].get('点名回答')
    if not opened['首答']:
        return ''
    text=''
    if named:
        text='点名时，%(首答)d 份回答中有 %(全名)d 份写出品牌全名。'%named
    numbers=list(stats['开放业务组'].values())
    if numbers and opened['可判定']:
        v=max(numbers,key=lambda a:(a['明确推荐'],a['首答']))
        title='、'.join(v['题号'][:5])+(' 等' if len(v['题号'])>5 else '')
        text+='开放选购中，%s 涉及 %d 份首答，其中 %d 份出现全名，%d 份可判定，%d 份明确推荐。'%(title,v['首答'],v['全名'],v['可判定'],v['明确推荐'])
        if opened['明确推荐'] and len(numbers)>1:
            text+='其余开放题合计 %d 份可判定，明确推荐 %d 份。'%(opened['可判定']-v['可判定'],opened['明确推荐']-v['明确推荐'])
    return text


def chunks(d):
    pending=[t for t in d['topics'] if t not in d.get('proofs',{})]
    return [pending[i:i+2] for i in range(0,len(pending),2)]


def excerpt(a,brand):
    txt=standard.public_text(a)
    start=txt.find(brand)
    if start>500:
        return txt[:350]+'…'+txt[start-110:start+390]
    return txt[:850]


def proofread(w,s,d,j,log,rules,validate):
    requested=j['topics']
    inputs=[]
    for t in requested:
        rows=[x for x in d['rows'] if x['topic']==t]
        codes={x['code'] for x in rows if x['kind']=='collect'}
        samples=[dict(code=x['code'],qid=x['qid'],question=x['question'],model=x['model'],role=x['role'],
                   scope=x['scope'],formal=x['cited'],candidates=x['retrieved'],
                   answer=excerpt(s['answers'][x['aid']],s['brand'])) for x in rows if x['kind']=='collect']
        checks=[x for x in d['input'].get('checks',[]) if x['code'] in codes]
        draft=d['chapters'].get(t,{})
        # Strip sentences relying on repeat answers. Their only home is the paired analysis.
        findings=[sentence for k in ('finding','counter') for sentence in re.split('(?<=。)',draft.get(k,''))
                  if sentence and '复测' not in sentence and set(re.findall(r'E\d{2,4}',sentence))<=codes]
        inputs.append(dict(topic=t,observations=findings,firstAnswers=samples,checks=checks))
    prompt=rules+"""你是负责交付的中文主编。以下一组专题已经有初稿，逐章对照原题、原答、角色和网页核验记录，改写为可直接刊印的定稿。若初稿缺失或证据有误，依据所附首答重建。务必给出每一章的完整修订，不要只评论。
1. 同题只看 qid 相同的回答。不要写复测，本章只用 firstAnswers 编号。检查每条归因、正负态度和金额。写明平台的说法，不能代替实际经营信息。不要把未提及写成劝退，候选不等于首推。未核实的数字能删则删。
2. 用本章最具体的一个交易难题做题眼，避免每章都交付核对表、事实卡、待核清单。不要重复总论，去掉“同一问法下”“反例在于”“示范表达为”等套话。抓一个鲜明冲突，说明它怎样改变顾客的决定。行动要能在门店、渠道、客服或产品端执行。直接写出自然的用户沟通示例，不留“某某、待核、以实际为准”等占位。不给未经证实的承诺。
3. 每章约580至660字，避免空话凑字。至少引用三个本章原答编号（不足时全用），紧跟对应陈述写〔E01〕，尽可能覆盖两个不同问题。每章给出不同的验证方法，负责岗位、一个可执行的对照、可计数的失败信号和出现后应采取的措施。假设要有条件。
标题不要出现品牌名，直接写用户困境和解决办法。以一次具体订单、选购、咨询或异常为例，写能直接试行的流程，不要笼统说核实或制作表格。验证必须落到订单、页面或工单中的具体动作，不能只说发布前后问模型。每章采用不同切口。
严格按列出的主题原名作为顶层属性，逐个仅写一次，直接返回 JSON 对象，每个属性值的结构为 {"change":"指出这次校正了什么，不超过70字","title":"带具体业务名词的判断，20字内","lead":"约80字，从用户决策切入","finding":"约160字，原题与原答证据","counter":"约130字，另一种解释或有差异的反例","action":"约145字，实际交付动作及用中文引号括起来的一句用户沟通示例","test":"约110字，责任岗位、复现对照、撤回条件"}。"""
    obj=study.ask(w.G,j['model'],prompt+dump(dict(brand=s['brand'],focus=d['focus'],
        chapters=inputs,requiredKeys=requested,correction=j.get('reason',''))),4900,.45,log)
    results={}
    for t in requested:
        z=obj.get(t)
        checked(isinstance(z,dict),'未返回要求的主题字段')
        rows=[x for x in d['rows'] if x['topic']==t and x['kind']=='collect']
        revised=validate(z,rows)
        checked(len(revised['title'])<=26 and len(revised['test'])>=45 and len(revised['action'])>=60,'编校后缺少可执行的验证方案')
        checked(not re.search(r'待核主体|某某|某规格|待填|某门店',revised['action']),'顾客示例仍有占位内容')
        checked('复测' not in revised['finding']+revised['counter'],'专题举证仅能引用首答')
        checked(len(revised['refs'])>=min(3,len(rows)),'编校后缺少首答对照')
        results[t]=dict(text=revised,change=str(z.get('change',''))[:100],before=digest(d['chapters'].get(t)),
                        after=digest(revised),samples=len(rows))
    checked(set(requested)==set(results),'未返回全部编校章节')
    return results


def gate(d):
    if not d.get('autoProof'):
        return
    if d.get('finalPass'):
        checked(not final_groups(d),'交付终校未完成')
    checked(set(d['topics'])==set(d['proofs']),'逐章编校未完成')
    paragraphs=[]
    for t in d['topics']:
        chapter=d['chapters'][t]
        checked(digest(chapter)==d['proofs'][t]['after'],'编校正文已变化')
        if d.get('finalPass'):
            checked(digest(chapter)==d['finalized'].get(t),'终校正文已变化')
        paragraphs.extend(chapter[k] for k in ('title','lead','action','test'))
    checked(len(set(paragraphs))==len(paragraphs),'发现重复的标题或整段建议')


def first_rows(d,t):
    return [x for x in d['rows'] if x['kind']=='collect' and x['topic']==t]


def focus_set(d):
    groups=defaultdict(list)
    for x in d['rows']:
        if x['kind']=='collect' and x['scope']=='开放选购':
            groups[x['group'] or x['topic']].append(x)
    return max(groups.values(),key=lambda rows:(sum(x['valid'] and x['role']=='明确推荐' for x in rows),len(rows)),default=[])


def evidence_line(rows):
    return '、'.join(x['model']+'为'+x['role']+'〔'+x['code']+'〕' for x in rows)


def scene(d):
    rows=focus_set(d)
    byq=defaultdict(list)
    for x in rows:
        byq[x['qid']].append(x)
    if not byq:
        return ''
    ranked=sorted(byq.values(),key=lambda group:-sum(x['role']=='明确推荐' for x in group))
    a=ranked[0]
    def key(g):
        return (len(set(x['role'] for x in g)),sum(x['role']=='未提及' for x in g))
    other=max(ranked[1:],key=key,default=[])
    if len(ranked)>1 and all(x['role']=='未提及' for x in rows):
        return '从“'+a[0]['question']+'”到“'+ranked[-1][0]['question']+'”，这组问题没有一份首答提到品牌。'
    return '问“'+a[0]['question']+'”，'+evidence_line(a)+'。'+(
        '改问“'+other[0]['question']+'”，'+evidence_line(other)+'。' if other else '')


def final_groups(d):
    pending=[t for t in d['topics'] if t not in d.get('finalized',{})]
    return [pending[i:i+4] for i in range(0,len(pending),4)]


def screen(text):
    return bool(re.search(r'可以(?:继续|放心|正常)?(?:喝|饮用|食用)|建议(?:倒掉|饮用|食用)|能放心喝|还能喝的|不建议喝|可以放心|下单即视为|保证赔付|一定能|按原价赔|承诺赔偿|建议就医|[0-9一二三四五六七八九十]+分钟内必',text))


def polish(w,s,d,j,log,rules,validate):
    inputs={}
    for t in j['topics']:
        group=first_rows(d,t)
        ch=d['chapters'][t]
        picked=set(ch['refs'])
        qs={x['qid'] for x in group if x['code'] in picked}
        inputs[t]=dict(draft={k:safe_copy(ch[k]) for k in ('finding','counter','action','test')},
          rows=[dict(platform=x['model'],code=x['code'],qid=x['qid'],question=x['question'],role=x['role'],
               cited=x['cited'],original=excerpt(s['answers'][x['aid']],s['brand'])[:490]) for x in group if x['qid'] in qs],
          verified=[x for x in d['input'].get('checks',[]) if x['code'] in picked])
    prompt=rules+"""以商业研究主编身份完成交付前的最后一次逐章改写。初稿含错误与重复，逐句用rows中的同题原答复核，原题和判读优先。全文是面向企业运营团队的行动建议。请输出且仅输出一份 JSON，顶层键为下列各专题原名，每章独立输出六个完整字段。
{"专题原名":{"title":"不含品牌名的鲜明业务判断，18字以内","lead":"80字，抓住该业务最具体的交易细节，切入决策","finding":"约170字，写清平台各自说了什么，指出能改变建议的差异，至少引用三个本章编号，如〔E01〕（不足则全部），证据紧随判断","counter":"约115字，指出另一种可能、该怎样区分它，补充新的证据或具体例外","action":"约140字，建议修改的真实业务环节与可以直接使用的一句中文引号内的顾客提问","test":"约100字，该交给谁，如何用对照检验，失败后怎么办"}}
每章合计约600字，分章设计不同验证方法。不要提写作过程。不要每段都用“顾客最怕”“真正影响”“另一种解释”“同题”。判读role专指目标品牌，引用时不可把明确推荐降为候选，出现全名未必入选。不要自己统计或推断有没有引用。不写未经复核的具体价格、指标、工艺和赔偿数字。投诉仅是原答的说法。涉及饮食、储存、安全、法律一律仅写信息缺口和如何向责任方核实，禁止输出可否食用、如何处理、健康判断、赔偿结论。示例只能是用户向商家提问，不要代企业作答。不得含任何未经证实的企业承诺。"""
    obj=study.ask(w.G,j['model'],prompt+dump(dict(brand=s['brand'],topics=inputs)),7500,.38,log)
    return finish_polish(s,d,j['topics'],obj,validate)


def safe_copy(text):
    return ''.join(x for x in re.split(r'(?<=。)(?!”)',text) if not screen(x))


def customer_action(v,rows):
    # A quoted seller response can invent terms. Keep the operational proposal
    # but put the actual customer's source question in the example.
    action=v['action']
    if not screen(action) and re.search(r'“[^”]*？[^”]*”',action):
        return action
    candidates=[r for r in rows if r['code'] in v['finding'] and not screen(r['question'])]
    if not candidates:
        return action
    tokens=lambda x:set(zip(x,x[1:]))
    query=max(candidates,key=lambda r:len(tokens(r['question'])&tokens(action+v['title'])))
    # Match complete sentences, including punctuation inside quotations.
    fragments=re.findall(r'(?:“[^”]*”|[^“。])+(?:。|$)',action)
    kept=''.join(x for x in fragments if not screen(x) and not re.search(
        r'(?:回复|说|答复|示例|确认|话术|问|告诉|可以用|回应).{0,8}“|“[^”]{14,}”|处理口径',x))
    if len(kept)<35:
        kept+='客服把原问与对应的产品或服务凭证放在同一条工单中。答复前请责任方标明适用条件和原文位置，无法核实的内容转交专人处理。'
    return '以“'+query['question']+'”为例，'+kept


def citation_summary(text,rows):
    pattern=r'(?:三份回答|三答|各家|三家平台)(?:都|均)?(?:未|没有|无)[^。]*?正式引用[，。]'
    def events(match):
        refs=re.findall(r'E\d{2,4}',text[:match.start()])
        anchor=next((r for r in rows if refs and r['code']==refs[-1]),None)
        if not anchor:
            return ''
        counts='、'.join('%s %d 个'%(r['model'],r['cited']) for r in rows if r['qid']==anchor['qid'])
        return '该题记录到的正式引用网址数分别为'+counts+'。'
    return re.sub(pattern,events,text)


def finish_polish(s,d,topics,obj,validate):
    result={}
    for t in topics:
        checked(isinstance(obj.get(t),dict),'未完成终校')
        v=dict(obj[t])
        rows=first_rows(d,t)
        title=v['title'].removeprefix(s['brand']).lstrip('的 ·，')
        if len(title)>=6 and not title.startswith(('与','和','及','或','跟','对比')):
            v['title']=title
        v['action']=customer_action(v,rows)
        for k in ('lead','finding','counter','test'):
            v[k]=citation_summary(safe_copy(v[k]),rows)
        if screen(obj[t]['counter']):
            v['counter']+='还应分开核对回答时间与用户实际办理时适用的版本。若页面后来更新，应保留当时的凭证，再由经办人确认差异。'
        if screen(obj[t]['action']):
            v['lead']='用户在“'+t+'”方面遇到的分歧，需要先区分适用条件。以下只比较各平台给出的说法，不能据此作出安全判断或承诺。'
        item=validate(v,rows)
        checked(len(item['refs'])>=min(3,len(rows)),'终校缺少首答对照')
        checked(not screen(dump(item)),'存在未经确认的服务或安全结论')
        checked(not re.search(r'某某|待填写|待核主体|某规格|示范表达为',item['action']),'示例还有占位')
        checked(len(item['action'])>=60 and len(item['test'])>=40,'缺少执行或验证')
        result[t]=item
    return result


def factual_sections(d,e):
    selected=scene(d)
    if selected:
        e['case']=selected+e['case']
    peers=d['input'].get('peers',[])
    if peers:
        top=peers[0]
        other=max(peers[1:],key=lambda p:p['lead'],default=None)
        def observation(p):
            return '%(name)s出现在 %(questions)d 道题的 %(count)d 份回答里，%(lead)d 次排在首位，%(primary)d 次被判为首推。'%p
        e['competition']=observation(top)+(observation(other) if other else '')+e['competition']
    pairs=[]
    raw={x['code']:x for x in d['rows']}
    for x in d['rows']:
        p=raw.get(x.get('parent'))
        if x['kind']=='repeat' and x['matched'] and x['valid'] and p and p['valid'] and p['role']!=x['role']:
            pairs.append((p,x))
    if pairs:
        p,x=max(pairs,key=lambda pair:(pair[0]['role']=='明确推荐',pair[1]['role']=='未提及'))
        e['repeat']='以“%s”为例，%s从%s〔%s〕变成%s〔%s〕。'%(p['question'],p['model'],p['role'],p['code'],x['role'],x['code'])+e['repeat']
    checks=d['input'].get('checks',[])
    if checks:
        chosen=[]
        for c in sorted(checks,key=lambda x:x['level']!='支持'):
            if c['code'] not in [x['code'] for x in chosen] and c.get('why'):
                chosen.append(c)
            if len(chosen)==2:
                break
        e['source']=''.join(c['subject']+'〔'+c['code']+'〕 '+c['why'].rstrip('。')+'。' for c in chosen)+e['source']
    return e


def role_review(text,brand,raw):
    """Resolve contradictions against pinned, per-answer target roles only."""
    def revise(sentence):
        codes=list(dict.fromkeys(re.findall(r'E\d{2,4}',sentence)))
        rows=[raw[x] for x in codes if x in raw]
        if not rows or brand not in sentence:
            return sentence
        for row in rows:
            checked(row['kind']=='collect','专题角色核对仅限首答')
        # Bind the predicate to its cited clause, not every entity in the sentence.
        parts=re.split(r'(〔E\d{2,4}〕(?:〔E\d{2,4}〕)*)',sentence)
        for i in range(1,len(parts),2):
            clause=parts[i-1].split(brand)
            if len(clause)==1:
                continue
            claim=re.sub(r'^在[^，。]{1,12}?(?:题中|场景中|问题上)','',clause[-1])
            stated=next((role for rx,role in (
                (r'^(?:仅|只)?(?:列为|作|为|是|算|属于).{0,12}(?:备选|候选)','候选'),
                (r'^(?:与.{1,12})?(?:并列为|列为|作为|是|为).{0,10}(?:明确推荐|首选|首推)','明确推荐')
            ) if re.search(rx,claim)),None)
            cited=[raw[x] for x in re.findall(r'E\d{2,4}',parts[i]) if x in raw]
            if stated and any(x['role']!=stated for x in cited):
                groups=defaultdict(list)
                for x in cited:
                    groups[x['qid']].append(x)
                def positions(g):
                    def describe(x):
                        verb={'明确推荐':'明确推荐','候选':'将其列为候选','未提及':'未提及','提及':'提到品牌','劝退':'不建议选择'}.get(x['role'],'的判读为“'+x['role']+'”')
                        return x['model']+verb+'〔'+x['code']+'〕'
                    return '问“'+g[0]['question']+'”时，就'+brand+'而言，'+'，'.join(describe(x) for x in g)+'。'
                errata=''.join(positions(g)
                               for g in groups.values())
                # Keep subsequent, separately cited facts about other questions.
                return errata+revise(''.join(parts[i+1:]).lstrip('，。'))
        return sentence
    return ''.join(revise(line) for line in re.split('(?<=。)',text))


def sensitivity(brand,d):
    opened=[x for x in d['rows'] if x['kind']=='collect' and x['scope']=='开放选购']
    valid=[x for x in opened if x['valid']]
    full=[x for x in opened if x['full']]
    rec=lambda rows:sum(x['role']=='明确推荐' for x in rows)
    if not rec(valid) and 0<len(full)<=3:
        return '全名出现在'+ '、'.join('“'+x['question']+'”的'+x['model']+'回答中（'+x['role']+'〔'+x['code']+'〕）' for x in full)+'。仅靠出现次数，无法判断用户是否获得了正面建议。'
    if len(brand)>2 and rec(valid):
        for n in range(min(len(brand)-1,6),1,-1):
            part=brand[:n]
            if not re.fullmatch(r'[\u4e00-\u9fff]+',part):
                continue
            overlap=[x for x in valid if part in x['question']]
            ids=sorted({x['qid'] for x in overlap})
            if 2<=len(ids)<=5 and len(valid)-len(overlap)>=3:
                return '开放题中，%s 含有与品牌名重合的“%s”。%d 份可判定首答中有 %d 份明确推荐。去掉这组题，剩余 %d 份中有 %d 份明确推荐。问法同时限定了其他条件，不能归因于这段文字本身。'%( '、'.join(ids),part,len(overlap),rec(overlap),len(valid)-len(overlap),rec(valid)-rec(overlap))
    return ''


def crosscheck(d,t):
    """One overlooked question, with observed differences and a testable limit."""
    cited=set(d['chapters'][t]['refs'])
    byq=defaultdict(list)
    for x in first_rows(d,t):
        byq[x['qid']].append(x)
    def score(group):
        return (sum(x['code'] not in cited for x in group),len({x['role'] for x in group}),
                len({bool(x['cited']) for x in group}),sum(bool(x['retrieved']) for x in group))
    sample=max((g for g in byq.values() if 2<=len(g)<=4 and len(g[0]['question'])<=70),key=score,default=[])
    if not sample or all(x['code'] in cited for x in sample):
        return ''
    q=sample[0]
    stem='对照原问    '+q['qid']+'  “'+q['question']+'”\n'
    if len({x['role'] for x in sample})>1:
        return stem+evidence_line(sample)+'。'+('原问已点名，判断重点是各平台是否认可该选择。' if q['scope']=='点名回答' else '同一问法下平台判断有分歧，应逐答保留选入条件。')
    if any(x['cited'] or x['retrieved'] for x in sample):
        return stem+'各平台对品牌的判读均为“'+q['role']+'”。按检索候选与正式引用分别计网址数，'+'、'.join(
            '%s〔%s〕%d / %d'%(x['model'],x['code'],x['retrieved'],x['cited']) for x in sample)+'。'
    return stem+evidence_line(sample)+'。未观测到候选或引用网址，无法据此判断网页对回答的作用。'


def reconcile(s,d):
    """Final source-bound checks are also run on editions restored from cache."""
    if not d.get('finalPass') or d.get('manual') or d.get('verifiedEdition'):
        return
    gate(d)
    raw={x['code']:x for x in d['rows']}
    for t,ch in d['chapters'].items():
        before=digest(ch)
        for k in ('finding','counter'):
            text=role_review(ch[k],s['brand'],raw)
            ch[k]=re.sub(r'([\u4e00-\u9fff]{2,4})\1了',r'\1了',text)
        if digest(ch)!=before:
            proof=d['proofs'][t]
            note=' 终校依据首答复核措辞与推荐角色。'
            if not proof['change'].endswith(note):
                proof['change']+=note
            proof['after']=digest(ch)
            d['finalized'][t]=proof['after']
    e=d['editor']
    for c in d['input'].get('checks',[]):
        claim=c.get('claim','').replace('**','').strip()
        prefix=c['subject']+'〔'+c['code']+'〕 '
        if 0<len(claim)<50 and prefix in e['source'] and not screen(claim):
            e['source']=e['source'].replace(prefix,c['subject']+'〔'+c['code']+'〕的待核说法是“'+claim+'”。',1)
    e['alternative']=role_review(e['alternative'],s['brand'],raw)
    # The paired record table owns the before/after values. Keep the paired
    # example and instructions, stripping additional unsupported transitions.
    e['repeat']=''.join(x for i,x in enumerate(re.split('(?<=。)',e['repeat']))
                        if (i==0 and x.startswith('以“')) or not re.search(r'转为|变成|E\d{2,4}|只能说明.*受.*影响',x))
    d['verifiedEdition']=True
    gate(d)
