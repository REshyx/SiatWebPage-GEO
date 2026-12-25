"""Field evidence, matched prompts and the operating test. Render only frozen records."""
from collections import defaultdict,Counter
import re
from . import folio as f
from ..evidence import source_audit
from .folio import L,R,SPAN
from ..design.book_graphics import dot

def paired(d):
    groups=defaultdict(list)
    for g in d['groups']:
        if g[0].get('pair'):groups[g[0]['pair']].append(g)
    pairs=[tuple(sorted(gs,key=lambda g:len(g[0]['q']))) for gs in groups.values()
           if len(gs)==2 and {x['model'] for x in gs[0]}=={x['model'] for x in gs[1]}]
    return pairs

def twins(a,z):
    by_model={v['model']:v for v in z}
    for x in a:
        y=by_model.get(x['model'])
        if y and not x.get('truncated') and not y.get('truncated') and all(x.get(key)==y.get(key)
                for key in ('alternate','provider','mode','protocol','searchMode')):
            yield x,y

def pair_page(b,s):
    d=b.d
    pairs=paired(d)
    if not pairs:return
    design=s['manifests'][-1].get('fieldDesign') or {}
    again={x['code']:y for x,y in d.get('literalPairs',d['pairs'])}
    counts=Counter()
    for a,z in pairs:
        for x,y in twins(a,z):
            rx,ry=again.get(x['code']),again.get(y['code'])
            delta=int(y['hit'])-int(x['hit'])
            counts['all']+=1
            counts['up']+=delta>0
            counts['down']+=delta<0
            if rx and ry:
                counts['tested']+=1
                counts['stable']+=bool(delta and int(ry['hit'])-int(rx['hit'])==delta)
    from ..workbench.commission import one_change
    bundled=any(not one_change(x[0]['factor']) for x,y in pairs)
    b.section_start('问法对照','加上限制后，品牌会出现吗' if bundled else '问法只加一个条件，品牌会出现吗')
    b.lead('剔除通道不同或截断的回答后，逐平台对照 %d 组首答。加条件后有 %d 组从未写出全名变为写出，%d 组反向变化。%d 组的两题都有可比复测，其中 %d 组在两轮中出现同方向变化。'%tuple(counts[k] for k in ('all','up','down','tested','stable')))
    n=len(pairs)
    ht=min(115,368/n)
    y=b.figure('同一平台的首答与复测','左点为首答，右点为复测。实心表示写出全名，空心表示未写出，短横表示无可比复测，“异”表示通道不同或原答不完整，整对不计。角色判读另计。',26+ht*n)
    for i,name in enumerate(d['platforms']):
        b.label(R-145+i*53,y,f.shorten(name,48,9.6),9.6,d['primary'],True)
    b.label(L,y,'条件与两道原问',10,d['muted'],True)
    for i,(aa,zz) in enumerate(pairs):
        line=y+25+i*ht
        b.rect(L,line-4,SPAN,.6,d['line'])
        b.label(L,line+3,'%02d    加入“%s”'%(i+1,aa[0]['factor'].strip(' ，,。；;、：:')),10.6,d['secondary'],True)
        comparable={x['model'] for x,_ in twins(aa,zz)}
        for j,g in enumerate((aa,zz)):
            yy=line+ht*(.29+.31*j)
            size=10.5
            while size>9.6 and f.measure(g[0]['q'],size)>SPAN-158:size-=.3
            wrapped=f.lines(g[0]['q'],SPAN-158,size)
            if len(wrapped)>1 and ht>=91:
                b.label(L,yy-4,wrapped[0],size,d['ink'])
                b.label(L,yy+8,f.shorten(''.join(wrapped[1:]),SPAN-158,size),size,d['ink'])
            else:b.label(L,yy,f.shorten(g[0]['q'],SPAN-158,size),size,d['ink'])
            for x in g:
                xx=R-137+53*d['platforms'].index(x['name'])
                if x['model'] not in comparable:
                    b.label(xx-3,yy,'异',9,d['muted'])
                    continue
                for pos,row in enumerate([x,again.get(x['code'])]):
                    cx=xx+pos*13
                    co=d['secondary' if j else 'primary']
                    if row is None:b.rect(cx-3,yy+6,6,.8,d['muted'])
                    elif row['hit']:dot(b,cx,yy+6,4,co)
                    else:b.arc(cx,yy+6,3.6,.8,0,6.284,co)
    if bundled:b.note('部分原问同时改变多项要求，只能对照完整场景，无法单独解释每个条件的影响。')
    if design and not bundled:
        b.note('有效题池 %d 道，按 %d 类主题、%d 个阶段与缺口选题，另纳入 %d 道对照及补缺题。模拟问法仅用于检验条件，不能推算搜索量或因果效应。'%tuple(design[k] for k in ('pool','topics','phases','extras')))

def checks(b,audit):
    if not audit['attempted']:return
    d=b.d
    rows=sorted(audit['rows'],key=lambda x:(x['level']=='无关',x.get('scopeCheck')=='主体未锁定',x['level']=='待核',not x.get('located'),
                                               x['level'] not in ('部分支持','冲突','不能证明')))
    useful=[x for x in rows if x['level']!='无关']
    shown=(useful or rows[:1])[:8]
    blocks=[shown[i:i+4] for i in range(0,len(shown),4)] or [[]]
    if len(shown)==5:blocks=[shown[:3],shown[3:]]
    if len(shown)==6:blocks=[shown[:3],shown[3:]]
    for page,items in enumerate(blocks):
        if page==0:b.section_start('原页核验','哪些说法能在网页上找到依据')
        else:b.page('原页核验 · 续')
        b.para('尝试读取 %d 页，读到正文 %d 页，两边均有可核原句 %d 组。%s'%(audit['attempted'],audit['read'],len(rows),
            '以下精选 %d 组。'%len(shown) if len(rows)>len(shown) else '以下按可核原句列示。'),12.6,21,d['ink'],True,8)
        b.note('点击域名打开随答原页。定位引用来自回答标注，检索候选仅供对照。支持程度由模型逐项判读，网页所述仍需核对时点、主体和适用范围。')
        if not items:
            b.para('本轮缺少可以逐字回查的双边引文。保留证据缺口，具体承诺应取得可核查材料后再使用。')
            continue
        def strings(item):
            def compact(t):return re.sub(r'\s+',' ',t.replace('**','')).strip().strip('|* ').replace(' | ','　')
            return [('答　“'+compact(item['claim'])+'”',d['ink']),('页　“'+compact(item['quote'])+'”',d['primary']),(compact(item['why']),d['muted'])]
        size=11.55
        def height(z):
            return sum(34+sum(4+1.58*z*len(f.lines(v,SPAN,z)) for v,_ in strings(x)) for x in items)
        while height(size)+b.y>768 and size>10.35:size-=.2
        gap=max(2,min(25,(770-b.y-height(size))/len(items)))
        for i,item in enumerate(items):
            group=strings(item)
            b.need(33+sum(4+1.58*size*len(f.lines(v,SPAN,size)) for v,_ in group))
            color=d['primary'] if item['level']=='支持' else d['secondary']
            b.rect(L,b.y,SPAN,.65,d['line'])
            b.rect(L,b.y,44,2,color)
            b.label(L,b.y+8,item['level'],11,color,True)
            b.label(L+82,b.y+9,item['code']+'   '+d['records'][item['code']]['name']+'   '+('定位引用' if item.get('located') else '检索候选'),10,d['muted'])
            b.label(R,b.y+8,f.shorten(item['domain'],195,10.4,True),10.4,d['primary'],True,'right')
            b.operations.append(('url',R-196,b.y+3,R,b.y+26,item['url']))
            b.y+=32
            for txt,c in group:b.para(txt,size,1.58*size,c,after=4)
            b.y+=gap

def pilot(b,t):
    d=b.d
    agenda=t.get('agenda') or []
    if not d['plan'] or not agenda:return
    by={g[0]['qid']:g for g in d['groups']}
    candidates=[x for x in agenda if x['question'] in by]
    if not candidates:return
    item=candidates[0]
    focus=by[item['question']]
    plan=t.get('pilot') or {}
    b.section_start('执行与验收','四周内验证一项改动是否值得保留')
    b.lead('首轮选题　“'+focus[0]['q']+'”')
    b.para('牵头岗位为'+item['owner']+'。'+plan.get('deliverable',item['action']),11.8,20,d['ink'],False,12)
    y=b.figure('试点前的同题首答','以这道原问为起点。可定位引用按原生链接的位置计数。模型复测与真实业务结果分别记录。',70)
    for i,(k,v) in enumerate([('写出全名',sum(x['hit'] for x in focus)),('有可定位引用',sum(x['bound'] for x in focus)),('明确推荐',sum(x['role']=='明确推荐' for x in focus))]):
        left=L+SPAN/3*i
        denom=sum(x['role']!='待核' for x in focus) if i==2 else len(focus)
        b.label(left,y+1,('%d / %d'%(v,denom) if denom else '待核'),21,d['primary'] if i!=1 else d['secondary'],True)
        b.label(left,y+39,k+(' · 可判定' if i==2 else ' · 首答'),10,d['muted'])
    b.sub('第一周核对原件，第二周只改一个条件' if plan.get('mode') else '第一周留底，第二周只改一处')
    b.para(plan.get('compare','保留当前版本，存档证据与变更时间。试验组仅变更一处说明，对照组沿用旧版。两组使用相同渠道与入口，随机等分符合条件的访问。'),11.6,19.6,after=11)
    b.sub('第三周复测，同时记录真实选择')
    b.para('在同一平台按原设置重问，登记推荐角色、引文和错配。'+plan.get('metric','业务单独统计两组进入下一步的独立访客数，占各组符合条件的独立访客数。剔除内部访问和重复触发。'),11.6,19.6,after=11)
    b.sub('第四周决定保留、延长或撤回')
    b.para(plan.get('stop','若试验组有效行动率没有改善，或错误承诺增加，恢复旧版。两组样本不足时延长观察。不要只凭模型提及率增加投入。'),11.6,19.6,after=10)
    b.note('以上为建议的试验安排，周期从批准试点后起算。业务基线和最低有效样本量需在上线前登记，流量不足时暂缓判断。')
