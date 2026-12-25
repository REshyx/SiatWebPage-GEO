"""Checks operate on the current manifest, never on other projects or editions."""
from collections import Counter
import re
from . import business_case as case
from ..research import inquiry
from ..design import book_graphics as graphics
from . import publication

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
    return dict(unnamedPending=[x[0] for x in rows if x[2]!='点名' and x[4] and x[5]=='待核'],
                openPending=[x[0] for x in rows if x[2]=='开放' and x[4] and x[5]=='待核'],
                unnamedPicks=[x[0] for x in rows if x[2]!='点名' and x[5] in ('候选','明确推荐')],
                openPicks=[x[0] for x in rows if x[2]=='开放' and x[5] in ('候选','明确推荐')],
                unnamedRecommendations=[x[0] for x in rows if x[2]!='点名' and x[5]=='明确推荐'],
                openRecommendations=[x[0] for x in rows if x[2]=='开放' and x[5]=='明确推荐'],
                unnamedHits=[x[0] for x in rows if x[2]!='点名' and x[4]],
                unnamed=sum(x[2]!='点名' for x in rows),
                openHits=[x[0] for x in rows if x[2]=='开放' and x[4]],
                ordinaryHits=[x[0] for x in rows if x[2]=='开放' and x[4] and not x[6]],
                opened=sum(x[2]=='开放' for x in rows),named=dict(Counter(x[5] for x in rows if x[2]=='点名')),
                controls=len(set(x[6] for x in rows if x[6])),observations=len(rows))

def open_excerpts(s,d):
    # Include the exact surrounding passage even when no aligned quote was
    # selected by the writer. Numbers here are attributed, not verified facts.
    bycode={code:s['answers'][key] for key,code in publication.codes(s).items() if key in s['answers']}
    target=re.search(r'(\d{2,5})\s*(?:㎡|平方米|平米)',s.get('brief') or '')
    result=[]
    for row in d['first']:
        if not row['choice'] or not row['hit']:continue
        answer=bycode[row['code']]['answer']
        start=answer.find(s['brand'])
        if start<0:continue
        part=answer[start:].split('\n\n')[0]
        part=graphics.clean(re.sub(r'\s+',' ',part.replace('**',''))).strip()
        if not part or re.search(r'http|1[3-9]\d{9}|[\w.-]+@',part):continue
        snippet=part[:92]+('…' if len(part)>92 else '')
        note='此处只确认回答写出了品牌。是否符合本次条件，还要核对同一对象的原始凭据。'
        area=re.search(r'(\d{2,5})\s*(?:㎡|平方米|平米)',snippet[:38])
        if target and area and area[1]!=target[1] and d.get('propertyStudy'):
            note='原答写的是 %s㎡，项目简述关注约 %s㎡。尚不能确认是同一铺位，不能计作目标铺位入选。'%(area[1],target[1])
        result.append(dict(code=row['code'],name=row['name'],excerpt=snippet,note=note,unresolved=row['role']=='待核'))
    return sorted(result,key=lambda x:not x['unresolved'])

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
    # A pending judgment with a literal match is a counterexample to blanket
    # absence. It is not proof that this particular offer was recommended.
    if re.search(r'未点名|不点名|不带品牌|开放(?:选择|问法|提问)',t):
        open_only=bool(re.search('开放(?:选择|问法|提问)',t))
        matches=p['openHits'] if open_only else p.get('unnamedHits',p['openHits'])
        deny=r'(?:均未|全部未|都没|都未|从未|没有一家|无一|从不|没有任何|一律未|完全未)[^。；]{0,28}'
        prefix='open' if open_only else 'unnamed'
        if p.get(prefix+'Pending') and re.search(deny+r'(?:列为|入选|进入|候选)',t):
            return '待核候选'
        if (matches and re.search(deny+r'(?:出现|提及|写出|提到|找到)',t) or
            p.get(prefix+'Picks') and re.search(deny+r'(?:列为|入选|进入|候选)',t) or
            p.get(prefix+'Recommendations') and re.search(deny+'推荐',t)):
            return '排他判断' if open_only else '未点名反例'
    if re.search(r'只改(?:变)?一(?:个|项|处)条件的复测|复测[^。]{0,18}只改|只改[^。]{0,12}条件后复测|做一次复测，?只改',t):return '混淆复测'
    if p['controls'] and re.search(r'(?:缺少|没有|并无|尚未|未做|未设|未开展)[^，。]{0,9}(?:单变量|单条件|对照实验)',t):return '对照遗漏'
    if p['openHits'] and re.search(r'仅在.{0,28}(?:出现|提及|进入|入选)|只在.{0,24}(?:出现|列出|候选)|只有.{0,30}才|唯一(?:条件|入口|路径)|非.{1,8}不可|(?:开放|未点名|不点名)(?:选择|问|选购|组|题|首答|推荐|中|里|均|从|时|完全|全部|都|未出现过){0,8}(?:缺席|未见|未提及|没有出现|未出现)',t):return '排他判断'
    if p['named'] and not p['named'].get('候选') and re.search(r'(?<![未不])点名(?![^，。]{0,3}(?:地域|地区|产区|类别|品类))[^。；]{0,32}(?:列为候选|进入候选|列入候选|列作候选)',t):return '角色遗漏'
    if p['named'] and set(p['named'])-{'提及'} and re.search('点名[^。]{0,24}(?:仅被提及|只被提及|均为提及|都是提及|均只提及|全部提及)',t):return '角色遗漏'
    if re.search('(?:地址|资质|能力|认证|产地|来源|承诺|时效|品质|资格|许可|服务|履约).{0,5}(?:有证|属实|已经证实|已确认|已获证实|已核实)|(?:网页|原页|材料|官网).{0,5}(?:证实|确认了|已证明)',t) and not re.search('无法|未能|未获|尚未|不能|不足以|待核',t):return '依据不足'
    if re.search('(?:我们|我司|本店|本公司|品牌方|承诺|保证|可享|可免费|一律|答[：:])[^。]{0,26}(?:免费|赔付|保修|退换|承接|送达|可退|退款|保证|无条件|包换|全额|次|小时)',t) and not re.search('不能|不可|未核|尚未|不得|未见|不应|无法|不能说明|不代表',t):return '未核承诺'
    return ''

def confirm(out,s,book):
    p=profile(ledger(s)); flags=[]
    pending='、'.join(p['unnamedPending'][:3])
    lines={'待核候选':pending+' 写出了品牌全名，是否符合目标条件仍待核，无法断言所有未点名回答都排除了该品牌。','混淆复测':'先在相同设置下原样重问，记录回答波动。另设一组只改变一个条件的问法，比较两组差异。','未点名反例':'未点名的 %d 份首答中，%d 份写出品牌全名。还需逐条核对出现的对象和条件。'%(p['unnamed'],len(p['unnamedHits'])),
           '依据不足':'页面表述仍需与同一对象的原始凭证核对。','角色遗漏':role_summary(p),
           '排他判断':factline(p),'未核承诺':'对外表述应以对应的原件、适用条件和有效期为限。',
           '对照遗漏':'本轮设置了条件对照，复测结果仍受样本和检索波动限制。'}
    def clean(row,k,field):
        t=row.get(k)
        if not isinstance(t,str):return
        if k=='title':
            reason=risk(t,p)
            if not reason:return
            fallback={'待核候选':'未点名时的备选是否符合目标条件','混淆复测':'如何区分自然波动与条件差异','未点名反例':'未点名时，哪些回答出现了品牌','角色遗漏':'点名后的回答角色有何不同','排他判断':'哪些问法出现了品牌全名','对照遗漏':'改变问法后还要复测什么',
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
    # Do not repeat an identical long sentence in body, contrast and next.
    for idx,row in enumerate(sections):
        seen=set()
        for field in ('body','contrast','next'):
            text=row.get(field)
            if not isinstance(text,str):continue
            sentences=re.findall('[^。！？]+[。！？]?|[。！？]',text)
            kept=''.join(v for v in sentences if len(v)<14 or v not in seen)
            if kept!=text and len(kept)>=65:
                row[field]=kept
                flags.append([str(idx+2),field,'重复句'])
            seen.update(sentences)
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
            question=a%topic.replace(s['brand'],'这项服务')
            if topic in ('指定问题','指定','求推荐','其他','购买','比较','核实'):
                question=[
                    '回想上次寻找类似选项，您从哪里开始找？当时先看了哪些条件，最后留下了哪些备选？',
                    '您当时是怎么确认对方说的就是您要找的对象的？有没有需要再核对的地方？',
                    '您最后拿哪些选项做了比较？哪些符合当时的用途，哪些没有进入下一轮？'][i%3]
            x.update(action=question,decision=d)
        actions.add(x['action']);decisions.add(x['decision'])

def prompt(book):
    return """
allFirst 为全量首答清单，每行依次是证据号、原问题号、分组、主题、全名出现标志、判读角色和新增限制。不要把部分证据当成全部。用原问题号回查例外，存在例外就写出对应问法。严格区分未点名问法与另一道点名问法，标题不能把后者的结果写到前者。未经独立验证的材料只能用作线索。所有图解、标题、摘要都要核对反例。具体承诺和假设性服务政策连示范也不能编写。"""
