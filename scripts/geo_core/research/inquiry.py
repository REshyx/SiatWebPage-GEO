"""Composable stage research. Only measured rows and versioned evidence enter a finding."""
from collections import Counter,defaultdict
import re
from .. import study
from . import research_notes, specialist
from ..reports import publication
from ..study import digest, checked, short, now, dump

MODULES={
    'behavior':('提问洞察','混合','业务场景、服务对象、决策问题与用户记录覆盖'),
    'recall':('AI 召回','混合','按平台、点名条件和角色计算，分离未判定项'),
    'roles':('竞争研究','混合','同题候选、别名归并与品牌事实冲突'),
    'evidence':('信源研究','程序','链接层级、域名、原页检查与事实核对'),
    'special':('稳定性与专项实验','程序','同条件复测和单变量改写分别统计'),
    'strategy':('优化策略','混合','把证据缺口转成动作、反例和复测条件'),
}
ROLE_MODULES={'recall','roles','special','strategy'}
VERSION=1


def select(keys):
    checked(isinstance(keys,list) and keys and all(isinstance(k,str) and k in MODULES for k in keys)
            and len(keys)==len(set(keys)),'请选择有效且不重复的研究方向')
    return [k for k in MODULES if k in keys]


def research_basis(s):
    # Never change the scope seal used by the authorization layer. Ignore only its display alias.
    sel=s.get('_scope')
    fields={k:s.get(k) for k in ('brand','goal','brief','aliases','region','pool','answers','manifests','signals','sourceHash','geoExtras')}
    if s.get('decisionContexts'):
        from ..reports import business_case
        fields['decisionContexts']=business_case.sectors(s)
    if s.get('v6') and sel:
        identity={k:sel.get(k) for k in ('profile','businessKey','batches','groups','positions','annotations','protocols','since','until')}
        identity['platforms']=sorted(sel.get('platforms',[]))
        fields['manifests']=[dict(m,id=digest(identity)) if m.get('id')==sel['id'] else m for m in fields['manifests']]
    if s.get('v6') and s.get('fieldChecks'):
        from ..evidence.source_audit import current as audited
        rows=audited(s)['rows']
        if rows:fields['checks']=rows
    return fields


def fingerprint(s,keys=None):
    labs=s.get('labs',[])+s.get('supplements',[])
    if s.get('v6') and keys and 'special' not in keys:
        labs=[]
    # Exclude UI state, dispatch logs, report ids and derived research itself.
    return digest([VERSION,research_basis(s),
        [x for x in s.get('journal',[]) if x['kind'] in ('fact','audit','link','signal','metric','publish')],
        [x for x in s.get('ledger',[]) if x['op'] in ('entity','page','online','evidence')],
        [specialist.fingerprint(l) for l in labs]])


def matcher(s):
    # Compute at most two signatures even when browsing a long research history.
    current=fingerprint(s)
    plain=fingerprint(s,['roles']) if s.get('v6') and (s.get('labs') or s.get('supplements')) else current
    return lambda r:r.get('hash')==current or (r.get('keys') and 'special' not in r['keys'] and r.get('hash')==plain)


def valid(a):
    return a.get('reviewed') and a.get('label') in study.LABELS[:5] and not a.get('truncated')


def pending(s):
    return sorted(k for k,a in s['answers'].items() if a['kind'] in ('collect','repeat') and
                  not a.get('reviewed') and not a.get('truncated') and not a.get('suggested')
                  and a.get('reason')!='工作台复核')


def judge(g,s,job,log):
    ids=job['ids']
    checked(set(ids)<=set(pending(s)),'标注范围已变化')
    out=study.review(g,s,ids,log)
    for k,v in out.items():
        v['judgedAt']=now()
        v['judge']=job['model']
        # Negative recommendations contain the word 推荐 too.
        if v['label']=='明确推荐' and re.search('不推荐|不建议|别选|慎选|不要选',v['quote']):
            v.update(label='待复核',reviewed=False)
    return out


def build(s,keys,run_id,focus=''):
    keys=select(keys)
    answers=s['answers']
    codes=publication.codes(s)
    qs={q['id']:q for q in (s.get('manifests') or [{'rows':s['pool']}])[-1]['rows']}
    first=sorted((a for a in answers.values() if a['kind']=='collect'),key=lambda a:(a['qid'],a['model']))
    checked(first,'需要至少一份首答')
    for a in answers.values():
        checked(a['sha']==digest(a['answer']) and (not a.get('quote') or a['quote'] in a['answer']),'原答摘要或引文已变化')
    def named(a):
        return qs[a['qid']]['named']
    def code(a):
        return codes[a['id']]
    def hit(a):
        return study.named(s,a['answer'])
    def groups(rows,fn):
        result=defaultdict(list)
        for a in rows:
            result[fn(a)].append(a)
        return result
    def grounded(r):
        return r.get('depth')=='cited' and r.get('via')!='text' and r.get('start',-1)>=0
    def sample(a):
        text=study_excerpt(a,s)
        return dict(id=a['id'],code=code(a),qid=a['qid'],question=a['question'],model=short(a['model']),
                    kind=a['kind'],label=a['label'] if valid(a) else '不可判定',literal=hit(a),
                    quote=text,sha=a['sha'],links=len(a['refs']))
    scope=groups(first,lambda a:a['qid'])
    topics=groups(first,lambda a:qs[a['qid']]['intent'])
    judged=[a for a in first if valid(a)]
    repeats=[a for a in answers.values() if a['kind']=='repeat']
    uncovered=[a for a in first if not valid(a)]
    open_rows=[a for a in first if not named(a)]
    from ..design.book_graphics import choice as opportunity
    choice=[a for a in open_rows if (opportunity(qs[a['qid']]) if s.get('v6') else qs[a['qid']].get('task') in ('求推荐','选店'))]
    facts=research_notes.active_facts(s)
    current={v['code'] for v in facts.values()}
    journal=s.get('journal',[])
    audits={(x['answer'],x['fact']):x for x in journal if x['kind']=='audit' and x['fact'] in current and x['answer'] in answers and answers[x['answer']]['kind']=='collect'}
    conflicts=[answers[k] for (k,_),x in audits.items() if x['result']=='有误']
    findings=[]
    gaps=[]
    def add(k,title,summary,rows,table=None,limit=''):
        if k not in keys:
            return
        ids=list(dict.fromkeys(code(a) for a in rows))
        findings.append(dict(key=k,name=MODULES[k][0],title=title,summary=summary,refs=ids,
                             table=table or [],limit=limit))
    def gap(k,text,target,rows=()):
        if k in keys:
            gaps.append(dict(key=k,text=text,target=target,refs=list(dict.fromkeys(code(a) for a in rows))[:6]))
    if 'behavior' in keys:
        signals=[x for x in journal if x['kind']=='signal']
        counts=Counter(x['qid'] for x in signals if x['qid'] in scope)
        real=set(counts)
        evidence=('关联用户记录 %d 条，其中 %d 道原问有多条记录。'%(sum(counts.values()),sum(n>1 for n in counts.values()))
                  if counts else '缺少对应用户记录，问题常见程度未知。')
        tab=[]
        for t,rows in topics.items():
            ids={a['qid'] for a in rows}
            tab.append([t,len(ids),sum(not qs[q]['named'] for q in ids),len(ids&real)])
        tasks=Counter(qs[q].get('task') or qs[q].get('phase','待核') for q in scope)
        add('behavior','哪些业务问题有用户记录支持？',
            '覆盖 %d 道原问、%d 个主题，有用户记录的原问 %d 道。'%(len(scope),len(topics),len(real))+evidence+
            '任务分布为'+'、'.join('%s %d 道'%p for p in tasks.most_common(8))+'。',
            first, [['主题','原问','未点名','有记录']]+tab,'原问按题号去重，记录条数不等于独立用户数。模拟题量、业务优先级均不能代表市场搜索量。')
        if not real:
            gap('behavior','缺少对应原问的用户记录，可补客服原话、来源和优先级。','behavior',first)
    if 'recall' in keys:
        tab=[]
        for (model,n),rows in sorted(groups(first,lambda a:(a['model'],named(a))).items()):
            ready=[a for a in rows if valid(a)]
            tab.append([short(model),'点名' if n else '未点名',len(rows),len(ready),
                        sum(a['label']!='未提及' for a in ready) if ready else '—',
                        sum(a['label']=='明确推荐' for a in ready) if ready else '—'])
        add('recall','点名与未点名时，品牌承担什么角色？',
            ('可判定首答 %d / %d，提及 %d 份，明确推荐 %d 份。'%(len(judged),len(first),
             sum(a['label']!='未提及' for a in judged),sum(a['label']=='明确推荐' for a in judged))
             if judged else '目前没有可判定的首答，提及率和推荐率均未知。')+
            ('未点名的开放选择组中，%d / %d 份写出全名。'%(sum(s['brand'] in a['answer'] for a in choice),len(choice)) if choice else ''),
            sorted(first,key=lambda a:(named(a),not valid(a),not hit(a))),[['模型','条件','首答','可判定','提及','推荐']]+tab,
            '提及与推荐只看可判定首答。待复核、主体待核与截断均排除。分母为零时没有率值。')
        if uncovered:
            gap('recall','有 %d 份首答不可判定，先检查原文、主体和连续引文。'%len(uncovered),'answer',uncovered)
        if not open_rows:
            gap('recall','缺少未点名首答。补问可用于探索，正式基线需要另建批次。','sample',first)
    if 'roles' in keys:
        aliases={}
        for row in s.get('ledger',[]):
            if row['op']=='entity':
                aliases[row['name']]=[v.strip() for v in re.split(r'[,，、;；\n]',row.get('aliases','')) if v.strip()]
        canonical={v:n for n,names in aliases.items() for v in names}
        peers=defaultdict(list)
        for a in open_rows:
            for name in set(canonical.get(w,w) for w in a.get('other',[]) if w and w in a['answer']):
                if name not in [s['brand'],*s.get('aliases',[])]:
                    peers[name].append(a)
        top=sorted(peers.items(),key=lambda t:(-len(t[1]),t[0]))[:10]
        table=[['对照主体','涉及原问','首答','目标缺席']]+[[n,len({a['qid'] for a in rows}),len(rows),
            sum(valid(a) and a['label']=='未提及' for a in rows)] for n,rows in top]
        add('roles','替代选项出现在哪里？','未点名首答 %d 份，提取到 %d 个其他主体。已有事实核对 %d 项，标为有误 %d 项。'%(
            len(open_rows),len(peers),len(audits),len(conflicts)),conflicts+[a for n,rows in top for a in rows]+open_rows,table if top else [],
            '同一答内同一主体只计一次。仅记录原文出现，不代表推荐或份额。目标缺席限已判未提及。')
        if not top:
            gap('roles','未取得可对照的其他主体，先核对未点名选购题中的候选。','roles',open_rows)
        if conflicts:
            gap('roles','存在与已登记事实不符的说法，需回到对应回答逐条核实。','roles',conflicts)
    if 'evidence' in keys:
        refs=[(a,r) for a in first for r in a['refs'] if r.get('url','').startswith(('http://','https://'))]
        domains=defaultdict(set)
        for a,r in refs:
            if r.get('domain'):
                domains[r['domain']].add(code(a))
        pages=[x for x in s.get('ledger',[]) if x['op']=='page']
        manual=len(pages)
        from ..evidence.source_audit import current as audited
        checks=audited(s)['rows'] if s.get('v6') and s.get('fieldChecks') else []
        pages=pages+[dict(url=x['url'],match=x['level'],needle=x['claim'],excerpt=x['quote'],ref=x['code'],origin='自动核验') for x in checks]
        indexed=[a for a,r in refs if grounded(r)]
        add('evidence','随答链接能追溯到哪里？',
            '首答附带 %d 条地址记录，去重 %d 条，%d 条有正式引用位置。人工登记 %d 项，自动核对原文 %d 组，其中支持原句 %d 组。当前企业事实 %d 项。'%(
             len(refs),len({r['url'] for _,r in refs}),len(indexed),manual,len(checks),sum(x['level']=='支持' for x in checks),len(current)),
            indexed+[a for a,r in refs]+first,[['域名','覆盖首答','可定位首答']]+[[d,len(xs),len({code(a) for a,r in refs if r.get('domain')==d and grounded(r)})]
             for d,xs in sorted(domains.items(),key=lambda p:(-len(p[1]),p[0]))[:10]] if domains else [],
            '检索候选、模型自述和可定位引用分开计数。页面出现同一词不证明支持原答。')
        if not current or not audits:
            gap('evidence','缺少当前事实与首答的逐项核对。请登记依据后核对品牌说法。','facts' if not current else 'roles',first)
        if not pages:
            gap('evidence','尚无原页检查记录。可选取链接单独核验，不自动访问网页。','evidence',indexed or first)
    if 'special' in keys:
        pairs=[(answers[a['parent']],a) for a in repeats if a.get('parent') in answers and research_notes.comparable(answers[a['parent']],a)]
        changed=[(a,b) for a,b in pairs if a['label']!=b['label']]
        trials=[]
        for l in s.get('labs',[])+s.get('supplements',[]):
            r=specialist.summary(s,l)
            trials.append([str(l['plan'].get('hypothesis') or '专项')[:42],len(r['pairs']),
                           sum(not p.get('reason') for p in r['pairs']), '基线已变' if r['baseChanged'] else r['verdict']['label']])
        add('special','回答变化是否超出同题波动？','同题复测 %d 份，其中可比 %d 对，角色改变 %d 对。另有 %d 个专项，分开解释。'%(
            len(repeats),len(pairs),len(changed),len(trials)),[a for pair in changed+pairs for a in pair]+repeats,
            [['实验','配对','可比','结论']]+trials if trials else [['原题','模型','首答','复测']]+[[a['qid'],short(a['model']),a['label'],b['label']] for a,b in pairs],
            '只比较题目、模型、通道和检索状态一致且均可判定的配对。一次复测不证明长期趋势。')
        if not trials:
            gap('special','没有单变量改写实验，不能归因为某个问法。可另行选择对照条件。','special',choice or first)
        if len(pairs)<len(repeats) or not repeats:
            gap('special','缺少复测或存在不可比配对，请核对通道、截断和标签。','compare',repeats or first)
    if 'strategy' in keys:
        candidates=[]
        for t,rows in topics.items():
            missing=[a for a in rows if not named(a) and valid(a) and a['label']=='未提及']
            wrong=[a for a in rows if a in conflicts]
            unknown=[a for a in rows if not valid(a)]
            action='核对错误说法' if wrong else '复查开放选择' if missing else '核实角色' if unknown else '核对支持依据'
            candidates.append(((len(wrong),len(missing),len(unknown)),[t,action,len(wrong),len(missing),len(unknown)],wrong+missing+unknown+rows))
        candidates.sort(key=lambda x:x[0],reverse=True)
        add('strategy','先处理哪项可验证的缺口？','优先检查“%s”，建议先%s。复测沿用原问与模型，分开检查角色、证据和实际业务结果。'%(
            candidates[0][1][0],candidates[0][1][1]),[a for _,_,rows in candidates for a in rows],
            [['主题','建议','有误','未提及','待核']]+[v for _,v,_ in candidates],
            '按有误首答、未点名且未提及、不可判定的份数依次排序。用于安排核验，不能预测收益。')
        if not facts:
            gap('strategy','缺少品牌核验事实，策略仅供试验，不可作为对外承诺。','facts',first)
    for row in findings:
        if len(row['table'])>41:
            row['limit']+=' 表格只展示前四十行。'
            row['table']=row['table'][:41]
    selected={r for f in findings for r in f['refs']}
    examples={code(a):sample(a) for a in answers.values() if code(a) in selected}
    context={}
    if 'behavior' in keys:
        context['signals']=[dict(qid=x['qid'],source=x['source'],text=x['text'][:200],priority=x['priority'])
                            for x in signals if x['qid'] in scope][-12:]
    if {'evidence','strategy','roles'}&set(keys):
        context['facts']=[{k:str(x[k])[:240] for k in ('code','name','text','source','start','end','region') if k in x}
                          for x in facts.values()][-16:]
        context['checks']=[dict(ref=code(answers[k]),fact=v,result=x['result'],text=x['text'][:150])
                           for (k,v),x in audits.items()][-16:]
    if 'evidence' in keys:
        context['pages']=[{k:str(x[k])[:150] for k in ('url','match','needle','excerpt','ref','origin') if k in x} for x in pages]
        context['links']=[dict(ref=code(answers[x['answer']]),url=x['url'][:180],text=x.get('claim',x.get('text',''))[:120])
                          for x in journal+s.get('ledger',[]) if (x.get('op')=='evidence' or x.get('kind')=='link')
                          and x.get('answer') in answers][-12:]
    if 'strategy' in keys:
        context['metrics']=[{k:x[k] for k in ('publication','date','views','clicks','leads')}
                            for x in journal if x['kind']=='metric'][-10:]
    return dict(context=context,id=run_id,at=now(),version=VERSION,keys=keys,focus=focus,hash=fingerprint(s,keys),findings=findings,
                gaps=gaps,examples=examples,notes=[],first=len(first),repeat=len(repeats),valid=len(judged),
                extras=[dict(id=x['id'],question=x['question'],model=short(x['model']),quote=x['answer'][:420],
                        source=x['source'],origin=x['origin'],gap=x['gap'],truncated=x['truncated'],sha=x['sha']) for x in s.get('geoExtras',[])[-8:]])


def study_excerpt(a,s):
    if a.get('quote'):
        return a['quote'][:220]
    t=a['answer']
    start=max(0,t.casefold().find(s['brand'].casefold())-60)
    return t[start:start+220]


def current(s):
    runs=s.get('researchRuns',[])
    if not runs:
        return []
    valid=matcher(s)
    for i,r in reversed(list(enumerate(runs,1))):
        if valid(r) and r.get('seal')==digest({k:v for k,v in r.items() if k!='seal'}):
            notes={x['key']:x for x in r['notes']}
            return [dict(code='G'+str(i*10+n),name=x['name'],run=r['id'],
                         text=(x['summary']+notes.get(x['key'],{}).get('finding','')+' '+x['limit'])[:600])
                    for n,x in enumerate(r['findings'],1)]
    return []
