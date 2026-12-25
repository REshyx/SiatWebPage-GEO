"""Evidence graphics for standard field studies. All counts use the frozen first answers."""
from itertools import combinations
from ..layout import folio as f
from ..study import short

L,R,W=f.L,f.R,f.SPAN
HUES=(f.FOREST,f.CLAY,f.PLUM)
LIGHT='EDEBE6'
INK=f.INK
GRAY=f.GRAY


def dot(b,x,y,r,color):
    b.arc(x,y,r,r,0,6.283185307179586,color)


def atlas(b,qs,data,plan):
    """Each mark remains a question, so rows retain model differences and denominators."""
    topics=list(dict.fromkeys(q['intent'] for q in qs))
    measure='附有链接' if plan else '写出全名'
    key='refs' if plan else 'hit'
    title='每个主题里，三家模型各有多少份首答'+measure+'？'
    peak=max(1,max(r['refs'] for r in data.values() if not r['repeat']))
    legend=('每列按题号升序，每柱一份首答。柱高表示链接数，最高为 %d 条。灰线表示零，右侧数字为附链接的首答份数。'%peak
            if plan else '每列按本主题题号升序排列，一点一题。深色表示写出全名。包含点名题，提及不等于推荐。')
    y=b.figure(title,legend,27+len(topics)*24)
    b.label(L,y,'主题',9.6,GRAY,True)
    for j,label in enumerate(('DeepSeek','千问','豆包')):
        b.label(L+163+93*j,y,label,10,HUES[j],True,'center')
    b.label(R,y,'合计',9.6,GRAY,True,'right')
    for i,t in enumerate(topics):
        group=sorted(q['id'] for q in qs if q['intent']==t)
        cy=y+32+i*24
        b.rect(L,cy-12,W,.5,f.LINE)
        b.label(L,cy-6,f.shorten(t,116,10),10,INK)
        total=0
        for j,k in enumerate('ABC'):
            values=[bool(data[q+k][key]) for q in group]
            total+=sum(values)
            x=L+127+93*j
            pitch=58/len(values)
            for a,yes in enumerate(values):
                cx=x+pitch*(a+.5)
                if plan:
                    h=data[group[a]+k]['refs']/peak*16
                    b.rect(cx-pitch*.36,cy+8-max(h,.8),pitch*.72,max(h,.8),HUES[j] if yes else 'B4BCBE')
                else:
                    dot(b,cx,cy,min(pitch*.38,4.3),HUES[j] if yes else 'DFE3E3')
            b.label(x+73,cy-6,sum(values),9.6,INK,True,'right')
        b.label(R,cy-6,'%d / %d'%(total,len(group)*3),10.2,INK,True,'right')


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
            b.rect(x,cy-.4,70,.8,f.LINE)
            for step in range(n):
                xx=x+70*(step+.5)/n
                r=min(4.5,27/n)
                dot(b,xx,cy,r,HUES[i] if step<v else 'E0E4E4')
            b.label(x+89,cy-6,v,10,INK,True,'right')
        b.label(R,cy-7,'%s / %s'%(values[3],n*3),10.5,INK,True,'right')


def confluence(b,data):
    """Two partitions of the same first answers. Band widths sum to both margins."""
    from ..capture.standard import choice
    from .surface import tint
    first=[a for a in data.values() if not a['repeat']]
    pairs=[[0]*3 for _ in range(3)]
    for a in first:
        i=0 if a['named'] else 1 if choice(a) else 2
        j=2 if not a['hit'] else 0 if a['refs'] else 1
        pairs[i][j]+=1
    both=sum(row[0] for row in pairs)
    cap='带宽表示首答份数。共 %d 份同时写出全名并附有链接，其中 %d 份来自未点名求推荐。链接是否支持具体说法仍需逐条核对。'%(both,pairs[1][0])
    y=b.figure('哪些回答既写出品牌全名，又附有链接？',cap,129)
    left,right=L+116,R-119
    unit=84/len(first)
    def nodes(x,names,counts,side):
        tops=[]
        top=y+4
        for i,(name,n) in enumerate(zip(names,counts)):
            tops.append(top)
            cy=top+n*unit/2
            b.rect(x-2,top,4,n*unit,HUES[i] if side<0 else INK)
            b.label(x+side*10,cy-6,name+'   '+str(n),9.8,INK,True,'right' if side<0 else 'left')
            top+=n*unit+18
        return tops
    start=nodes(left,['点名提问','未点名求推荐','其他未点名'],list(map(sum,pairs)),-1)
    end=nodes(right,['全名与链接','有全名无链接','未提及全名'],list(map(sum,zip(*pairs))),1)
    for i,row in enumerate(pairs):
        for j,n in enumerate(row):
            if not n:
                continue
            pts=[]
            for k in range(49):
                t=k/48
                v=t*t*(3-2*t)
                pts.append((left+2+(right-left-4)*t,start[i]*(1-v)+end[j]*v))
            h=n*unit
            b.polygon(pts+[(x,z+h) for x,z in reversed(pts)],tint((getattr(b,'palette',None) or HUES)[i],.55 if j!=2 else .33))
            start[i]+=h
            end[j]+=h


def domains(b,info,nums):
    pairs=[('未点名求推荐','openHosts','open'),('点名提问','namedHosts','named')]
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
               '每格一条链接。同一行中连续同色格来自同一域名，不同行的颜色相互独立。链接数量不代表事实准确。',76)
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
def options(s,data,topic,article,plan):
    rows=[r for r in data.values() if r['topic']==topic and not r['repeat']]
    raw={r['code']:s['answers'][r['id']]['answer'] for r in rows}
    keys=('goal','why','example','move','check') if plan else ('title','body','lead','detail','end')
    prose=' '.join(article[k] for k in keys)
    words=list(dict.fromkeys(w for w in article.get('visualTerms',[]) if w in prose and 2<=len(w)<=6))
    hits=[{k for k,t in raw.items() if term in t} for term in words]
    usable=[(term,h) for term,h in zip(words,hits) if 0<len(h)<len(raw)]
    if len(usable)<2:
        return 0,None
    terms,sets=zip(*usable[:3])
    n=len(raw)
    if len(set.union(*sets))<2:
        return 0,None
    # Pick a chart using the joint distribution and available space, never an industry dictionary.
    weight=sum(min(3,prose.count(w)) for w in terms)+len(set(map(len,sets)))
    matrix=n<=24 and all(len(w)<=4 for w in terms)
    if plan:
        if matrix and len(sets[0]^sets[1])>n/3:
            kind='grid'
        elif len(terms)==2 and sets[0]&sets[1] and matrix:
            kind='overlap'
        else:
            kind='matrix'
    elif len(terms)==2 and sets[0]&sets[1] and matrix:
        kind='overlap'
    elif matrix and len(terms)==2:
        kind='split'
    else:
        kind='matrix'
    title='、'.join(terms)+'分别出现在哪些首答里？'
    if plan and matrix and len(sets[0]&sets[1])>=max(2,n//3):
        kind='overlap'
        terms,sets=terms[:2],sets[:2]
    elif plan and len(set.union(*sets))<=max(4,n//4) and n<=18:
        # Preserve context for rare wording. A marginal bar would hide co-occurrence.
        title='、'.join(terms)+'最先出现在回答的什么位置？'
        marks={k:[raw[k].find(w)/len(raw[k]) for w in terms] for k in raw}
        return weight,dict(kind='position',title=title,terms=terms,hits=sets,codes=sorted(raw),offsets=marks)
    if kind=='overlap':
        title='和'.join(terms)+'在多少份首答中同时出现？'
    elif kind in ('matrix','dots'):
        title='多少份首答提到'+'、'.join(terms)+'？'
    return weight,dict(kind=kind,title=title,terms=terms,hits=sets,codes=sorted(raw))


def select(s,data,topics,articles,plan,fits,priorities=None):
    # Balance relevance and spacing. Do not require a graphic when the evidence is thin.
    entries=[]
    for t in topics:
        article=articles[t]
        terms=article.get('visualTerms',[])
        priority=(priorities or {}).get(t,[])
        ordered=list(dict.fromkeys([w for w in priority if w in terms]+terms))
        entries.append(options(s,data,t,dict(article,visualTerms=ordered),plan))
    eligible=[i for i,(score,g) in enumerate(entries) if g and fits(topics[i],g)]
    def rank(picks):
        gaps=[j-i for i,j in zip((-1,)+picks,picks+(len(topics),))]
        return (sum(entries[i][0] for i in picks)-7*sum((n-2)**2 for n in gaps)
                +5*len({entries[i][1]['kind'] for i in picks}))
    for count in range(min(len(eligible),round(len(topics)/2)),0,-1):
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
    if kind=='position':
        ids=sorted({code[:-1] for code in codes})
        y=b.figure(title,base+'每题三行依次为 DeepSeek、千问、豆包，横线从开头到结尾。圆点标记各词首次出现的位置。',88)
        dx=W/len(ids)
        for i,q in enumerate(ids):
            x=L+i*dx
            b.label(x+dx/2,y,q,9.6,GRAY,True,'center')
            for j,k in enumerate('ABC'):
                cy=y+23+13*j
                b.rect(x+6,cy,dx-12,.8,f.LINE)
                for a,v in enumerate(g['offsets'][q+k]):
                    if v>=0:
                        dot(b,x+6+(dx-12)*v,cy+(a-(len(terms)-1)/2)*3.7,2.5,HUES[a])
        for i,(term,hits) in enumerate(zip(terms,sets)):
            x=L+i*W/len(terms)
            dot(b,x+4,y+73,3.6,HUES[i])
            b.label(x+15,y+67,term+'   %d / %d'%(len(hits),n),10,INK,True)
    elif kind=='matrix':
        entries=[[term,*[sum(c[-1]==k for c in hits) for k in 'ABC'],len(hits)] for term,hits in zip(terms,sets)]
        tracks(b,entries,n//3,title,base+'每点一份，深色表示提到该词。各行分别计数，可能重合。')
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
        y=b.figure(title,base+'每个深色点代表一份提到该词的回答，两个词可同时出现。',62)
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
        y=b.figure(title,base+'每题从左至右为 DeepSeek、千问、豆包。深色表示提到，词后为合计。',23+len(terms)*22)
        dx=(W-70)/len(questions)
        for i,q in enumerate(questions):
            x=L+70+(i+.5)*dx
            b.label(x,y,q,9.5,GRAY,True,'center')
            for j,hits in enumerate(sets):
                cy=y+26+j*22
                for k,letter in enumerate('ABC'):
                    dot(b,x-12+12*k,cy,4.8,HUES[k] if q+letter in hits else 'E0E4E4')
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
