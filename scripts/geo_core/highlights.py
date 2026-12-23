"""Evidence graphics for standard field studies. All counts use the frozen first answers."""
from itertools import combinations
from . import folio as f
from .study import short

L,R,W=f.L,f.R,f.SPAN
HUES=(f.FOREST,f.CLAY,f.PLUM)
LIGHT='EDEBE6'
INK=f.INK
GRAY=f.GRAY


def dot(b,x,y,r,color):
    b.arc(x,y,r,r,0,6.283185307179586,color)


def tracks(b,entries,n,title,caption):
    """Small multiples, each model has the same zero and denominator."""
    y=b.figure(title,caption,22+len(entries)*22)
    for i,model in enumerate(('DeepSeek','千问','豆包')):
        b.label(L+95+106*i,y,model,9.8,HUES[i],True)
    b.label(R,y,'合计',9.8,GRAY,True,'right')
    for j,(label,*values) in enumerate(entries):
        cy=y+27+j*22
        b.label(L,cy-6,f.shorten(label,89,10.3),10.3,INK)
        for i,v in enumerate(values[:3]):
            x=L+95+106*i
            b.rect(x,cy-3,71,7,LIGHT)
            b.rect(x,cy-3,71*v/n,7,HUES[i])
            b.label(x+89,cy-6,v,10,INK,True,'right')
        b.label(R,cy-7,'%s / %s'%(values[3],n*3),10.5,INK,True,'right')


def domains(b,info,nums):
    pairs=[('未点名选店','openHosts','open'),('点名提问','namedHosts','named')]
    if not any(info[k] for _,k,_ in pairs):
        b.note('两组都没有返回可统计的域名。')
        return
    y=b.figure('按提问方式分组，哪些域名随回答出现？',
        '每组最多列三个域名，线长为覆盖该组首答的比例。每个域名在同一份回答内只计一次。链接可能只是检索结果，不能证明页面被采用。',95)
    for i,(label,k,den) in enumerate(pairs):
        x=L+250*i
        n=nums[den][1]
        b.label(x,y,label+'    /    %d 份'%n,10.4,HUES[i],True)
        if not info[k]:
            b.label(x,y+26,'无域名记录',10,GRAY)
        for j,(host,v) in enumerate(info[k]):
            cy=y+31+j*24
            b.label(x,cy-6,f.shorten(host,119,9.6),9.6,INK)
            b.rect(x+125,cy,78,1,f.LINE)
            b.rect(x+125,cy,78*v/n,1.5,HUES[i])
            dot(b,x+125+78*v/n,cy+.5,3.5,HUES[i])
            b.label(x+229,cy-6,v,10,INK,True,'right')


def audit(b,data):
    y=b.figure('40 道题中，哪些首答有可核对的检索轨迹？',
               '按 S01 至 S40 由左向右排列，每十题一组。实色表示轨迹已确认，浅灰表示未确认。',90)
    for x,label in ((L,'模型'),(R-114,'已确认'),(R-56,'链接'),(R,'域名')):
        b.label(x,y,label,9.8,GRAY,True,'left' if x==L else 'right')
    for j,k in enumerate('ABC'):
        group=sorted([r for r in data.values() if r['code'].endswith(k)],key=lambda r:r['qid'])
        cy=y+30+j*23
        b.label(L,cy-6,k+'   '+short(group[0]['model']),10,INK,True)
        for i,a in enumerate(group):
            b.rect(L+77+i*5.48+i//10*5,cy-5,4.35,11,HUES[j] if a['trace'] else 'E3E0DA')
        for x,z in ((R-114,'%d / %d'%(sum(r['trace'] for r in group),len(group))),
                    (R-56,sum(r['refs'] for r in group)),(R,len(set(h for r in group for h in r['hosts'])))):
            b.label(x,cy-6,z,10,INK,True,'right')


def changes(data,code):
    a,r=data[code],data[code+'R']
    if not (a['trace'] and a['search']==r['search']):
        return None
    x,y=set(a['hosts']),set(r['hosts'])
    return len(x-y),len(x&y),len(y-x)


def paired(b,qs,data):
    # One unit per domain in the union. Missing traces are not zeroes.
    priority=[q for q in qs if q['priority']]
    series=[(k,[(q,changes(data,q['id']+k)) for q in priority]) for k in 'ABC']
    available=[(k,items) for k,items in series if any(v is not None for _,v in items)]
    if not available:
        b.note('两轮未取得足够的同方式检索轨迹，无法核对域名变化。')
        return
    note='每格一个域名。仅画两轮都有轨迹且检索方式相同的配对，未确认不计为零。'
    changed=[(q['id']+k,v) for k,items in available for q,v in items if v and (v[0] or v[2])]
    if changed:
        code,v=max(changed,key=lambda item:item[1][0]+item[1][2])
        note+='差异最大的一组为 %s，首答独有 %d 个，共有 %d 个，复测新增 %d 个。'%(code,v[0],v[1],v[2])
    y=b.figure('重复提问时，两次检索共用了多少域名？',note,239)
    colors=(f.CLAY,f.FOREST,f.PLUM)
    for j,t in enumerate(('仅首答','两次都有','仅复测')):
        b.rect(L+98*j,y+2,9,9,colors[j])
        b.label(L+98*j+15,y,t,9.5,INK)
    b.label(R,y,'右侧数字为共有数 / 两次并集',9.2,GRAY,False,'right')
    dx=(W-101)/len(available)
    unit=min(8.5,(dx-54)/max([1]+[sum(v) for _,pairs in available for q,v in pairs if v]))
    for i,(k,pairs) in enumerate(available):
        x=L+101+i*dx+6
        b.label(x,y+24,short(data[priority[0]['id']+k]['model']),10,INK,True)
        for j,(q,values) in enumerate(pairs):
            cy=y+53+j*23.7
            if not i:
                b.label(L,cy-6,q['id'],9.5,GRAY,True)
                b.label(L+30,cy-6,f.shorten(q['intent'],66,10),10,INK)
            if not values or not sum(values):
                b.label(x,cy-6,'未确认' if values is None else '均无域名',9.5,GRAY)
                continue
            off=0
            for v,color in zip(values,colors):
                for _ in range(v):
                    b.rect(x+off*unit,cy-5,unit*.83,10,color)
                    off+=1
            b.label(x+dx-14,cy-6,'%d / %d'%(values[1],sum(values)),9.4,INK,True,'right')


def answer_hosts(b,rows):
    # Identify links that share a host in the very same answer.
    hosts=[(r,sorted(r['hosts'].values(),reverse=True)) for r in rows]
    maxn=max(r['refs'] for r in rows)
    if not maxn or any(sum(group)!=r['refs'] for r,group in hosts):
        return
    y=b.figure('同一条回答里，有多少链接来自同一个域名？',
               '每格一条链接。同一行中连续同色格来自同一域名，不同行的颜色相互独立。链接数量无法证实时效。',76)
    step=min(17,235/maxn)
    for j,(a,nums) in enumerate(hosts):
        cy=y+11+j*25
        b.label(L,cy-6,short(a['model']),10,INK,True)
        count=0
        for i,v in enumerate(nums):
            for u in range(v):
                b.rect(L+78+count*step,cy-6,step*(.74 if u==v-1 else .94),12,HUES[i%3])
                count+=1
        b.label(R,cy-6,'%d 条链接    /    %d 个域名'%(a['refs'],len(nums)),10,INK,True,'right')


# Pick concepts only if both the section and this run's answers actually contain them.
LENSES=(
    ('取件码 短信','取件码和短信，回答中是否同时提到？','overlap'),
    ('水洗 湿洗 烘干','有多少份回答提及这些洗护工艺？','matrix'),
    ('价格 材质','每道比较题的三份首答里，有几份提到价格或材质？','split'),
    ('拍照 留证','拍照和留证在多少份回答中同时出现？','overlap'),
    ('加急 门槛','提到加急和门槛的回答，分别集中在哪些问题？','grid'),
    ('取送 赔付 面料','选店回答中，哪些条件更常被提到？','dots'),
    ('小程序 公众号 主体','查找入口时，哪些信息经常出现？','matrix'),
    ('取件码 订单 超时','柜点交接中，哪些环节被反复提及？','dots'),
    ('材质 加急 皮具','哪些问题会引出材质、加急或皮具？','grid'),
    ('加价 面料','加价与面料有多少次同时出现？','overlap')
)


def options(s,data,topic,article,plan):
    rows=[r for r in data.values() if r['topic']==topic and not r['repeat']]
    raw={r['code']:s['answers'][r['id']]['answer'] for r in rows}
    keys=('goal','why','example','move','check') if plan else ('title','body','lead','detail','end')
    prose=' '.join(article[k] for k in keys)
    candidates=[]
    for names,title,kind in LENSES:
        terms=names.split()
        if kind not in (('grid','dots') if plan else ('matrix','overlap','split')):
            continue
        sets=[{k for k,t in raw.items() if term in t} for term in terms]
        if min(map(len,sets))<2 or not (all(word in prose for word in terms[:2])
                or (kind in ('overlap','split') and any(prose.count(w)>=1 for w in terms) and min(map(len,sets))>=len(raw)/2)):
            continue
        weight=sum(3*(word in article[keys[0]])+min(4,prose.count(word)) for word in terms)
        if len(prose)>(475 if plan else 430):
            weight-=4
        if kind in ('grid','split') and len(rows)>24:
            continue
        if kind=='overlap' and not sets[0]&sets[1]:
            continue
        candidates.append((weight,dict(kind=kind,title=title,terms=terms,hits=sets,codes=sorted(raw))))
    if not candidates:
        # For topics outside the domain vocabulary, use terms proposed by the writer
        # only if present in the section and verifiable against the raw observations.
        words=list(dict.fromkeys(w for w in article.get('visualTerms',[]) if w in prose))
        hits=[{k for k,t in raw.items() if term in t} for term in words]
        usable=[(term,h) for term,h in zip(words,hits) if 1<len(h)<len(raw)]
        if len(usable)<2:
            return 0,None
        words,hits=zip(*usable[:3])
        return 4,dict(kind='dots' if plan else 'matrix',title='多少份回答提及'+ '、'.join(words)+'？',
                      terms=words,hits=hits,codes=sorted(raw))
    return max(candidates,key=lambda v:v[0])


def select(s,data,topics,articles,plan,fits):
    # Balance relevance and spacing. Do not require a graphic when the evidence is thin.
    entries=[options(s,data,t,articles[t],plan) for t in topics]
    eligible=[i for i,(score,g) in enumerate(entries) if g and fits(topics[i],g)]
    def rank(picks):
        gaps=[j-i for i,j in zip((-1,)+picks,picks+(len(topics),))]
        return (sum(entries[i][0] for i in picks)-7*sum((n-2)**2 for n in gaps)
                +5*len({entries[i][1]['kind'] for i in picks}))
    for count in range(min(len(eligible),4 if plan else 3),0,-1):
        choices=[p for p in combinations(eligible,count)
                 if len({entries[i][1]['title'] for i in p})==count]
        if choices:
            return {topics[i]:entries[i][1] for i in max(choices,key=rank)}
    return {}


def topic(b,g):
    if not g:
        return
    codes=g['codes']
    n=len(codes)
    sets=g['hits']
    terms=g['terms']
    title=g['title']
    kind=g['kind']
    base='本节 %d 份首答，按原文逐字匹配。'%n
    if kind=='matrix':
        entries=[[term,*[sum(c[-1]==k for c in hits) for k in 'ABC'],len(hits)] for term,hits in zip(terms,sets)]
        tracks(b,entries,n//3,title,base+'同一词每份计一次，提到某项不代表推荐。')
    elif kind=='overlap':
        a,z=sets
        segments=[('仅'+terms[0],len(a-z)),('同时出现',len(a&z)),('仅'+terms[1],len(z-a)),('均未出现',n-len(a|z))]
        y=b.figure(title,base+'提到“%s”的 %d 份中，%d 份也写到了“%s”。'%(terms[0],len(a),len(a&z),terms[1]),56)
        x=L
        for i,(name,v) in enumerate(segments):
            hue=(f.CLAY,f.FOREST,f.PLUM,'AFAAA1')[i]
            for _ in range(v):
                b.rect(x,y+3,W/n-2,17,hue)
                x+=W/n
            offset=L+i*W/4
            b.rect(offset,y+34,8,8,hue)
            b.label(offset+13,y+30,name+'  '+str(v)+' 份',10,INK,True)
    elif kind=='split':
        questions=sorted({k[:-1] for k in codes})
        y=b.figure(title,base+'每个实心点代表一份提到该词的回答，两个词可同时出现。',62)
        dx=(W-65)/len(questions)
        for i,q in enumerate(questions):
            x=L+65+(i+.5)*dx
            b.label(x,y,q,9.5,GRAY,True,'center')
            for j,hits in enumerate(sets):
                cy=y+27+j*21
                total=sum(q+letter in hits for letter in 'ABC')
                for k in range(3):
                    dot(b,x-12+k*12,cy,4.7,HUES[j] if k<total else LIGHT)
                if not i:
                    b.label(L,cy-6,terms[j]+'  '+str(len(hits)),10,INK,True)
    elif kind=='grid':
        questions=sorted({k[:-1] for k in codes})
        y=b.figure(title,base+'每题三格依次是 DeepSeek、千问、豆包。实色表示提到。',23+len(terms)*22)
        dx=(W-70)/len(questions)
        for i,q in enumerate(questions):
            x=L+70+(i+.5)*dx
            b.label(x,y,q,9.5,GRAY,True,'center')
            for j,hits in enumerate(sets):
                cy=y+26+j*22
                for k,letter in enumerate('ABC'):
                    b.rect(x-17+12*k,cy-5,10,11,HUES[k] if q+letter in hits else LIGHT)
                if not i:
                    b.label(L,cy-6,terms[j]+'   '+str(len(hits)),10,INK,True)
    else:
        y=b.figure(title,base+'每点一份，实色表示提到该词，词频不代表需求量。',len(terms)*22)
        for j,(term,hits) in enumerate(zip(terms,sets)):
            cy=y+9+j*22
            b.label(L,cy-6,term,10.4,INK,True)
            step=min(18,342/n)
            for k in range(n):
                dot(b,L+76+step*k,cy,min(5.5,step*.39),HUES[j] if k<len(hits) else LIGHT)
            b.label(R,cy-6,'%d / %d'%(len(hits),n),10.6,INK,True,'right')
