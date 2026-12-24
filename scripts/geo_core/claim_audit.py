"""Checks operate on the current manifest, never on other projects or editions."""
from collections import Counter
import re
from . import business_case as case, inquiry, book_graphics as graphics, publication

def ledger(s):
    codes=publication.codes(s)
    qmap={x['id']:x for x in s['manifests'][-1]['rows']}
    rows=[]
    for k,a in s['answers'].items():
        if k not in codes or a['kind']!='collect' or a['qid'] not in qmap:continue
        q=qmap[a['qid']]
        group='点名' if q.get('named') else '开放' if graphics.choice(q) else '其他'
        rows.append([codes[k],q['id'],group,case.short(q.get('intent'),65),int(s['brand'] in a['answer']),
                     a.get('label') if inquiry.valid(a) else '待核',q.get('factor') or ''])
    return sorted(rows)

def profile(rows):
    return dict(openHits=[x[0] for x in rows if x[2]=='开放' and x[4]],
                ordinaryHits=[x[0] for x in rows if x[2]=='开放' and x[4] and not x[6]],
                opened=sum(x[2]=='开放' for x in rows),named=dict(Counter(x[5] for x in rows if x[2]=='点名')),
                controls=len(set(x[6] for x in rows if x[6])),observations=len(rows))

def role_summary(p):
    items=['%d 份%s'%(n,'无法判定' if k=='待核' else '仅提及' if k=='提及' else k) for k,n in sorted(p['named'].items())]
    return '点名询问中，'+ '，'.join(items)+'。' if items else ''

def factline(p):
    return '开放选择的 %d 份首答中，%d 份写出了品牌全名。'%(p['opened'],len(p['openHits']))

def recall_caption(first):
    """Use the same records, name flag and valid role as the plotted bars."""
    parts=[]
    for named in (False,True):
        group=[r for r in first if bool(r['named'])==named]
        if not group:continue
        n=Counter(r['role'] for r in group)
        parts.append('%s的 %d 份首答中，%d 份写出全名，%d 份仅提及，%d 份列为候选，%d 份明确推荐。'%(
            '题面指名品牌' if named else '题面未指名品牌',len(group),sum(r['hit'] for r in group),
            n['提及'],n['候选'],n['明确推荐']))
    return ''.join(parts)

def risk(t,p):
    if p['controls'] and re.search(r'(?:缺少|没有|并无|尚未|未做|未设|未开展)[^，。]{0,9}(?:单变量|单条件|对照实验)',t):return '对照遗漏'
    if p['openHits'] and re.search(r'仅在.{0,28}(?:出现|提及|进入|入选)|只在.{0,24}(?:出现|列出|候选)|只有.{0,30}才|唯一(?:条件|入口|路径)|非.{1,8}不可|(?:开放|未点名|不点名)(?:选择|问|选购|组|题|首答|推荐|中|里|均|从|时|完全|全部|都|未出现过){0,8}(?:缺席|未见|未提及|没有出现|未出现)',t):return '排他判断'
    if p['named'] and not p['named'].get('候选') and re.search(r'(?<![未不])点名(?![^，。]{0,3}(?:地域|地区|产区|类别|品类))[^。；]{0,32}(?:列为候选|进入候选|列入候选|列作候选)',t):return '角色遗漏'
    if p['named'] and set(p['named'])-{'提及'} and re.search('点名[^。]{0,24}(?:仅被提及|只被提及|均为提及|都是提及|均只提及|全部提及)',t):return '角色遗漏'
    if re.search('(?:地址|资质|能力|认证|产地|来源|承诺|时效|品质|资格|许可|服务|履约).{0,5}(?:有证|属实|已经证实|已确认|已获证实|已核实)|(?:网页|原页|材料|官网).{0,5}(?:证实|确认了|已证明)',t) and not re.search('无法|未能|未获|尚未|不能|不足以|待核',t):return '依据不足'
    if re.search('(?:我们|我司|本店|本公司|品牌方|承诺|保证|可享|可免费|一律|答[：:])[^。]{0,26}(?:免费|赔付|保修|退换|承接|送达|可退|退款|保证|无条件|包换|全额|次|小时)',t) and not re.search('不能|不可|未核|尚未|不得|未见|不应|无法|不能说明|不代表',t):return '未核承诺'
    return ''

def confirm(out,s,book):
    p=profile(ledger(s)); flags=[]
    lines={'依据不足':'页面表述仍需与同一对象的原始凭证核对。','角色遗漏':role_summary(p),
           '排他判断':factline(p),'未核承诺':'对外表述应以对应的原件、适用条件和有效期为限。',
           '对照遗漏':'本轮设置了条件对照，复测结果仍受样本和检索波动限制。'}
    def clean(row,k,field):
        t=row.get(k)
        if not isinstance(t,str):return
        if k=='title':
            reason=risk(t,p)
            if not reason:return
            fallback={'角色遗漏':'点名后的回答角色有何不同','排他判断':'哪些问法出现了品牌全名','对照遗漏':'改变问法后还要复测什么',
                      '未核承诺':'哪些承诺还缺少原始依据','依据不足':'哪些说法仍需要查验原件'}
            target=fallback[reason]
            flags.append([field,k,reason])
        else:
            parts=[]
            for clause in re.findall('[^。！？]+[。！？]?|[。！？]',t):
                reason=risk(clause,p)
                if reason:
                    flags.append([field,k,reason])
                    clause=lines[reason]
                if clause and clause not in parts:parts.append(clause)
            target=''.join(parts)
        row[k]=target
    sections=out['sections']
    for idx,r in enumerate([out,out['synthesis']]+sections):
        for k in ('title','argument','rival','test','body','next','contrast','lead','basis','close','fieldTest'):clean(r,k,str(idx))
    for key,row in out.get('interpretations',{}).items():
        for k in row:clean(row,k,key)
    for i,a in enumerate(out.get('agenda',[])):
        if book=='strategy' and i>0:
            for field in ('action','decision'):clean(a,field,'agenda'+str(i))
    return dict(summary=p,corrected=flags)

def interviews(items,qmap,s):
    actions=set();decisions=set()
    for i,x in enumerate(items):
        q=qmap.get(x['question'],{})
        topic=case.short(q.get('intent'),18) or x['name']
        ask=x['action']
        if ask in actions or x['decision'] in decisions or '先用了什么说法去问' in ask:
            questions=[
                ('上次考虑“%s”时，您最先查了什么？当时还比较过哪些办法？','如果受访者当时并未查看这类信息，追问实际使用了什么判断依据。'),
                ('请回忆上次涉及“%s”的选择。从开始询问到定下来，中间发生了什么？哪一步影响最大？','若实际决定早于资料查询，就要核实当时是否已有固定选择。'),
                ('上次遇到“%s”这类需求时，您最后是怎么决定的？有没有当时看过的说明或记录？','若实际记录和回忆不同，先按时间顺序核对哪些信息在决定之前就能看到。')]
            a,d=questions[i%3]
            x.update(action=a%topic.replace(s['brand'],'这项服务'),decision=d)
        actions.add(x['action']);decisions.add(x['decision'])

def prompt(book):
    return """
allFirst 为全量首答清单，每行依次是证据号、原问题号、分组、主题、全名出现标志、判读角色和新增限制。不要把部分证据当成全部。用原问题号回查例外，存在例外就写出对应问法。严格区分未点名问法与另一道点名问法，标题不能把后者的结果写到前者。未经独立验证的材料只能用作线索。所有图解、标题、摘要都要核对反例。具体承诺和假设性服务政策连示范也不能编写。"""
