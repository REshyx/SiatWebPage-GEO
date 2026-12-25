"""Project-local business interpretation and field tests. No vertical-specific branch or reference report."""
import re
from collections import Counter
from ..study import dump, digest
VERSION='6.4'
DISCOVER='''
在同一对象内填写 industry 数组。由材料判断交易单位、交付形态和作决定的人，选出二至四个不同决策，不要套行业模板。
每项结构 {"buyer":"作决定的人","occasion":"可观察的使用情境","unit":"一次选择中要比较的最小对象","criterion":"一个会令选择改变的条件","record":"要向企业索取的具体原件或现场凭据","alternative":"另一种做法","falsifier":"哪种真实行为会推翻判断","basis":"从产品或资料连续照录的依据片段"}。
每个值为不超过三十二字的短语。只给名称和品类时，只能把品类作为线索，其余均作待验证的研究假设，不预设场所、系统、流程或官方承诺。不要把愿景当成能力。不要含个人信息。'''
def short(t,n):
    if not isinstance(t,str):return ''
    t=t.strip(' ，。；\t\n')
    return t if 1<len(t)<=n and not re.search(r'(?:https?://|@|[{}<>\n]|\d{7}|待填写|字段名|以下简称)',t) else ''

def sector(obj,info):
    src=[str(info.get(k) or '') for k in ('products','material','matter','store')]
    entries=[]
    for row in (obj.get('industry') or [])[:5] if isinstance(obj.get('industry'),list) else []:
        if not isinstance(row,dict):continue
        item={k:short(row.get(k),44) for k in ('buyer','occasion','unit','criterion','record','alternative','falsifier')}
        if not all(item[k] for k in ('buyer','occasion','unit','criterion','record')):continue
        base=short(row.get('basis'),52)
        item['basis']=base if base and any(base in t for t in src) else ''
        if not any(a['criterion']==item['criterion'] for a in entries):entries.append(item)
    return entries[:4]

def sectors(s):
    if not s.get('decisionContexts'):return []
    expected=digest([s.get(k) for k in ('brand','products','sourceHash','region','brief')])
    return s['decisionContexts'] if s.get('contextProfile')==expected else []

def terms(t):
    t=re.sub(r'\W+','',str(t))
    return set(t[i:i+2] for i in range(len(t)-1))

def fit(q,row):
    units=terms(q)
    return sum(w*len(units&terms(row.get(key,''))) for key,w in
               (('criterion',3),('occasion',2),('unit',2),('buyer',1)))

def attach(s,qs):
    return [(r,max(qs,key=lambda q:fit(q['text'],r))) for r in sectors(s) if qs and any(fit(q['text'],r)>0 for q in qs)]

def context(s):
    return dict(hypotheses=sectors(s),scope='角色与决策路径均为研究假设。basis 是资料中的连续文字，不能证明经营结果。')

def matching(s,question):
    return max(sectors(s),key=lambda x:fit(question,x),default={})

def advise(s):
    return '按当前行业决策选关键原问和能改变结论的反例。核对交易单位、替代选项、限制、履约凭证。条件未获证实时只设计现场验证。'+dump(context(s))

PLAN='''
在首个 plans 元素内另加 choice 对象。根据观察先比较两个候选方向，主动寻找反证。形如 {"first":"原问题号","second":"另一原问题号","why":"为何这一项先做，另一项暂缓","change":"一项可逆的具体改动","risk":"最直接的履约风险","reject":"什么情况应改选另一项"}。用题号，不用回答编号。每项三十五字内。避免未证实的现有渠道。'''
def priority(raw,s):
    if not isinstance(raw,dict):return {}
    ids={q['id'] for q in s['manifests'][-1]['rows']}
    data={k:short(raw.get(k),70) for k in ('first','second','why','change','risk','reject')}
    if data['first'] not in ids or data['second'] not in ids or data['first']==data['second']:return {}
    return data

def editorial(s,plan,book):
    if not sectors(s):return ''
    return advise(s)+'\n初审的两项取舍如下，可根据证据推翻。'+dump(plan.get('choice',{}))+'''
每章独立解决一个选择难题，不能把同一组结论换标题重写。给出能取代当前选择的办法，说明换走的原因。场景、地域和服务能力要区分材料、自述、网页和模拟原答。不能把模型回答当作真实顾客经历。不要假设现有网站、交易系统、承诺、价格。写清用户在比较什么、可能改选什么、作决定所缺的直接证据。'''

GUIDE='''
对照行业研究假设和真实原问逐项反驳前稿。把抽象术语换成客户能复述的选择。第一项试点和开篇、结尾采用同一场景。别把竞争对手的证据归给研究对象。
每项 agenda 的 question 必须填对应的原问题号。访谈一律回忆上次行为，先开放追问，不给品牌提示，不假设有过负面经历。decision 写可以推翻解释的观察，不能写部门安排。
'''
EXPERIMENT='''
策略首项必须是一次小规模现场选择试验。企业尚未核实真实渠道与交易流程，禁止假定存在网页、下单入口和业务系统。只做两版材料的对照测试，核实原件后才能试用。只改变一个有决策价值的条件，次要投入分别说明暂缓理由。pilot.entry 为试验材料的名称，如用行业术语命名的对照说明。event 写受试者在试验中可以观察到的一项具体选择，用动宾短语。source 只写为这次试验新建的人工观察表名称。guard 写一项用户误解或履约风险，不能用系统性能。deliverable 写核对原件并向参与者询问选择的步骤，不得提供模拟商家答复。不得许诺服务、假定顾客已购买或填写占位语。不得追加第二个验收标准。每项内容都要具体到第一道原问。
另外输出 rationale 对象，必须写出面向决策人的成文内容。每项不超过七十字。reason 引用首项与次项的实际发现，说明谁先做以及为什么。defer 写出暂缓的具体方向与恢复条件。counter 给出一个可以观察到的反例。check 写明负责人与原始材料。四个值不得照抄本说明、字数或字段定义。'''

def placeholder(t):
    return isinstance(t,str) and bool(re.search(
        r'(?:[零一二三四五六七八九十百两0-9]+(?:个)?字(?:以?内|左右|以内)|只填(?:写)?原问题号|暂缓哪项开支|能推翻首选的另一种解释|试点前对照哪一条原始记录|结合首项与次项的证据说明先后|(?:请在此|此处填|待填[写入])|^用户误解或履约风险[。 ]*$)',t))

def safe_fields(obj):
    if isinstance(obj,dict):return all(safe_fields(v) for v in obj.values())
    if isinstance(obj,(tuple,list)):return all(safe_fields(v) for v in obj)
    return not placeholder(obj)

def rationale(reply):
    raw=reply.get('rationale') or {}
    if not isinstance(raw,dict):return {}
    return {k:short(raw.get(k),104) for k in ('reason','defer','counter','check') if not placeholder(raw.get(k))}

def decision_reasons(reply,agenda,s,questions):
    # Keep a rejected model template out of both the priority page and the closing memo.
    data=rationale(reply)
    first=agenda[0]
    next_name=agenda[1]['name'] if len(agenda)>1 else '其他试点'
    row=matching(s,questions[first['question']])
    doc=row.get('record') if fit(questions[first['question']],row)>0 else ''
    facts=[x for x in s['answers'].values() if x.get('kind')=='collect' and x['qid']==first['question']]
    defaults=dict(reason='“%s”对应的 %d 份首答中有 %d 份写出全名。先核实这道题的适用条件，现有样本不足以认定它比“%s”收益更高'%(first['name'],len(facts),sum(s['brand'] in x['answer'] for x in facts),next_name),
        defer='暂缓向“%s”扩大投入，待两项都有可核对的记录后，再按受影响人数与处理成本排序'%next_name,
        counter='若实际咨询更多涉及“%s”，且处理成本更低，应先试该项'%next_name,
        check='请%s调阅%s，核实当时答复与最终结果是否相符'%(first['owner'],doc or '与“'+first['name']+'”有关的匿名咨询记录'))
    return {k:data.get(k) or v for k,v in defaults.items()}

def trial(s,q,pilot,issues):
    """Insufficient operational evidence leads to a proposed observation, never an invented transaction."""
    row=matching(s,q)
    cue=row.get('criterion') if fit(q,row)>0 else ''
    if not cue:cue='原问中影响选择的条件'
    if pilot and len(sectors(s))>1:
        sample=pilot.get('deliverable','')
        own=fit(sample,row)
        if not own and max(fit(sample,r) for r in sectors(s))>=5:
            issues=issues+['示范转向另一项业务情境']
    if pilot and not safe_fields(pilot):issues=issues+['试验计划含未填写的说明']
    if issues or not pilot:
        record=row.get('record') if fit(q,row)>0 else ''
        pilot=dict(entry='现场选择说明',source='现场选择记录表',event='选出符合条件的方案并说明依据',
                   guard='参与者把未核实的条件理解为承诺',
                   deliverable='先查'+(record or '与原问相符的原始凭证')+'。核实后用同一批选项试问“针对'+cue+'，您会留下哪个选项？能指出支持这个判断的原文吗？”')
    pilot=dict(pilot)
    record=row.get('record') if fit(q,row)>0 else ''
    event='选定一个方案并指出支持选择的原文'
    guard=pilot['guard']
    pilot.update(event=event,deliverable='先查'+(record or '与该题对应的原始材料')+'。核实后让参与者独立选择，再问“您保留了哪个方案？哪一处说明影响了决定？如果都不选，还需要知道什么？”')
    pilot.update(mode='现场选择试验',remedy=issues,source='本次试验的匿名选择记录表',
      compare='先核实原件，再制作两版“'+pilot['entry']+'”。随机分组，每人只看一版，保持选项、价格和任务时间相同，试验组只增加一项说明。',
      metric='新建匿名选择记录表，以各组有效参与人数为分母，以完成“'+event+'”的去重人数为分子。无法指出依据和拒绝选择的人只计入分母。试验只能说明选择差异。',
      stop='若出现“'+guard+'”，立即撤回核查。仅当“'+event+'”的完成率比对照组提高且超过事先约定的最小幅度，风险未增加，才进入真实业务验证。样本不足时延长观察。')
    return pilot

def evidence_scope(s,claim,quote,body):
    brand=s['brand']
    # A matching string is not verification of the operation.
    if brand in claim and brand in quote:return '双边提到本品牌'
    if brand in quote:return '网页原句含品牌'
    if brand in body:return '原页含品牌'
    return '主体未锁定'


def evidence_summary(audit):
    rows=audit['rows']
    def norm(host):
        return re.sub('^(?:m|www)\\.', '',host.lower())
    sources={norm(x['domain']) for x in rows}
    direct=[x for x in rows if x.get('located')]
    both=[x for x in direct if x.get('scopeCheck')=='双边提到本品牌']
    return dict(hosts=len(sources),direct=len(direct),explicit=len(both),
                supported=sum(x['level']=='支持' for x in both),unclear=sum(x['level'] in ('冲突','待核','不能证明') for x in rows))

def field_notes(b,s,t,audit):
    """Only cite the actual frozen respondent group. The map is explicitly a hypothesis."""
    from ..layout.folio import L,R,SPAN,shorten,lines
    d=b.d
    rows=sectors(s)
    if not rows:return
    byid={g[0]['qid']:g for g in d['groups']}
    qs=[q for q in s['manifests'][-1]['rows'] if q['id'] in byid]
    best=[]
    for row in rows:
        found=sorted((q for q in qs if q['id'] not in [x[1]['id'] for x in best]),key=lambda q:-fit(q['text'],row))
        if found and fit(found[0]['text'],row)>0:best.append((row,found[0]))
    if not best:return
    b.section_start('决策场景' if d['plan'] else '选择情境','把哪些条件放进试验' if d['plan'] else '不同的人，凭什么做选择')
    b.para('以下是根据现有材料提出的访谈假设。原问来自本轮模拟，平台提及仅按回答是否写出全名统计。角色和选择动机仍需向真实参与者核实。',11.9,19.8,after=14)
    for i,(row,q) in enumerate(best[:3]):
        g=byid[q['id']]
        color=d['secondary'] if i==1 else d['primary']
        b.rect(L,b.y,SPAN,.65,d['line'])
        b.label(L,b.y+10,'%02d'%(i+1),17,color,True)
        headings=lines(row['buyer']+'  /  '+row['occasion'],SPAN-153,11.6,True)
        for ln,heading in enumerate(headings):
            b.label(L+38,b.y+12+ln*15,heading,11.6,d['ink'],True)
        b.label(R,b.y+14,'%d / %d  份写出全名'%(sum(x['hit'] for x in g),len(g)),10.3,color,True,'right')
        b.y+=36+15*(len(headings)-1)
        b.para('“'+q['text']+'”',11.4,17.4,color,True,4)
        unit=row['unit']+'。重点核对'+row['criterion']+'。'
        if row['alternative']:unit+='可一并比较'+row['alternative']+'。'
        b.para('选择对象为'+unit,11.1,17,after=3)
        b.para(('建议索取　' if d['plan'] else '验证材料　')+row['record']+'　　'+'  '.join(x['code'] for x in g),10.4,16,d['muted'],after=12)
    if len(best)<3 and best[0][0]['falsifier']:
        b.sub('什么结果会改变判断')
        b.para(best[0][0]['falsifier']+'。')
    b.note('表中材料为建议核查的凭据。此页不表示企业已经具备或提供这些材料。')

def evidence_page(b,s,audit):
    from ..layout.folio import L,R,SPAN,shorten
    if not sectors(s) or not audit['rows']:return
    d=b.d;z=evidence_summary(audit)
    rows=audit['rows']
    b.section_start('证据范围','网页中哪些话可以用来判断本品牌')
    b.para('能查到原页、页面提及同一对象、页面足以支持具体说法，是三个不同问题。以下按本轮两侧都有原句的对照记录统计。',12.3,21,d['ink'],True,14)
    for label,value in [('两侧原句均可查',len(rows)),('回答标注了引用位置',z['direct']),('两侧原句都含品牌全名',z['explicit']),('其中判为支持该句',z['supported'])]:
        b.label(L,b.y,label,11.3,d['ink'])
        b.rect(L+175,b.y+3,220,8,d['pale'])
        b.rect(L+175,b.y+3,220*value/len(rows),8,d['primary'])
        b.label(R,b.y,str(value)+' 组',11,d['secondary'],True,'right')
        b.y+=27
    b.note('从上到下逐层筛选。共有 %d 个来源主机名。相同说法可能被转载，不能按主机数推算独立证据。未出现全名的原句仍可能与品牌有关。'%z['hosts'])
    candidates=[x for x in rows if x.get('scopeCheck') in ('双边提到本品牌','网页原句含品牌','原页含品牌') and x['level']!='无关']
    chosen=[]
    for x in sorted(candidates,key=lambda x:(x.get('scopeCheck')!='双边提到本品牌',not x['located'],x['level']=='待核')):
        if any(x['domain']==q['domain'] or x['claim']==q['claim'] for q in chosen):continue
        chosen.append(x)
        if len(chosen)>=2:break
    for x in chosen:
        b.sub(x['code']+'　'+shorten(x['domain'],183,12,True)+'　'+x['level'])
        b.para('原页写道“'+x['quote']+'”',11.3,17.5,after=6)
        b.para(x['why'],11.2,17.6,d['muted'],False,9)
    if len(chosen)<2:
        row=sectors(s)[0]
        b.sub('下一份值得查的材料')
        b.para('围绕“'+row['criterion']+'”，向业务人员索取'+row['record']+'。先比对对象、时间和适用条件。查不到原件时，把这项留作询问，不作公开承诺。')
    b.note('网页仅能证明当时可读的表述。企业自述、真实履约和实际成交需要分别核实。')

def numeric_alignment(claim,quote):
    def units(t):
        return {(n,u.lower()) for n,u in re.findall(r'(\d+(?:\.\d+)?)\s*(%|％|[a-zA-Z]{1,5}\b|元|吨|毫升|升|克|千克|公斤|小时|分钟|天|月|年|公里|件|次|份|台|套|个)',t)}
    return units(claim)<=units(quote)
