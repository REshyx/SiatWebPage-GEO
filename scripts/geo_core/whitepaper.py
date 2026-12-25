"""White-paper figures. Only observed rows enter the scales or marks."""
import math
from collections import Counter
from statistics import median
from . import folio as f
from .folio import L,R,SPAN
from .book_graphics import mix,dot
from .brand_cover import line
from .report_colors import readable

INK='172834'
TEXT='475C68'
GRID='D6E0E5'
RULE='A6B7C0'
WHITE='FFFFFF'


def prepare(art,d):
    colors=art['palette']
    a,b=(readable(c,WHITE,5) for c in colors[:2])
    d.update(primary=a,secondary=b,ink=INK,muted=TEXT,line=GRID,pale='F6F9FB',whitepaper=True)
    art.update(edition='distribution',candidates=dict(distribution=10,interval=8,profile=7),
               paper='light',coverBackground=WHITE,
               coverColors=dict(paper=WHITE,field=a,accent=b,aux=colors[2],ink=INK,dark=False))


def segment(b,x,y,X,Y,c=RULE,w=.6):
    line(b,(x,y),(X,Y),w,c)


def marker(b,x,y,c,r=2.6,shape=0,solid=True):
    if shape==0:
        b.arc(x,y,r,r if solid else .85,0,math.tau,c)
    else:
        for size,color in ((r,c),(r-1,WHITE)):
            if shape==1:b.polygon([(x,y-size*1.22),(x+size*1.22,y),(x,y+size*1.22),(x-size*1.22,y)],color)
            else:b.rect(x-size,y-size,2*size,2*size,color)
            if solid:break


def guide(b,x,y,width,number,title,c):
    b.label(x,y,'('+number+')',10.6,c,True)
    b.label(x+22,y,f.shorten(title,width-23,11.4,True),11.4,INK,True)
    b.rect(x,y+20,width,.52,GRID)


def pen(d,i):
    return [d['primary'],d['secondary'],d['fourth']][i%3]


def metric(d):
    return ('bound','可定位引用','域名数') if d['plan'] else ('hit','品牌全名','回答字数')


def value(x,plan):
    return len(x['hosts']) if plan else x['length']


def nice(values):
    top=max([1]+list(values))
    unit=10**math.floor(math.log10(top))
    return next(math.ceil(unit*n) for n in (1,1.2,1.5,2,2.5,3,4,5,6,8,10) if n*unit>=top)


def series(d):
    return [(m,[x for x in d['first'] if x['name']==m]) for m in d['platforms']]


def insignia(b,art,d):
    # Small, unfilled axonometric locator. It is neither a surveyed floor plan nor data.
    meta=art.get('identity') or {}
    if not meta.get('level'):return
    a=d['primary']
    x,y=R-56,91
    n=min(3,meta['level'])
    for k in range(n-1,-1,-1):
        c=a if not k else RULE
        def p(u,v):return x+u*51-v*46,y+18*u+16*v+17*k
        for t in (.25,.5,.75):
            segment(b,*p(t,0),*p(t,1),GRID,.45)
            segment(b,*p(0,t),*p(1,t),GRID,.45)
        pts=[p(u,v) for u,v in ((0,0),(1,0),(1,1),(0,1),(0,0))]
        for s,e in zip(pts,pts[1:]):line(b,s,e,1.05 if not k else .57,c)
        if k:
            for pt in pts[1:4]:b.rect(pt[0],pt[1]-17,.5,17,GRID)
    b.label(x+46,y-12,'%dF'%meta['level'],9.2,a,True,'right')
    segment(b,x+29,y-6,x+14,y+5,a,.7)
    b.label(x+2,166,'楼层示意',8.1,TEXT,False,'center')


def strip(b,d,y,rows):
    # Aligned small multiples. Beyond one legible mark per group, explicitly bin.
    key,event,unit=metric(d)
    groups=d['groups']
    step=max(1,math.ceil(len(groups)/42))
    bins=[groups[i:i+step] for i in range(0,len(groups),step)]
    left=L+79
    w=(R-left)/len(bins)
    top=nice(value(x,d['plan']) for x in d['first'])
    pitch=142/len(rows)
    for j,(model,items) in enumerate(rows):
        origin=y+(j+1)*pitch-10
        h=pitch-18
        col=pen(d,j)
        b.label(L,origin-h/2-12,f.shorten(model,56,9.3,True),9.3,col,True)
        b.label(L,origin-h/2+3,'%d / %d'%(sum(x[key] for x in items),len(items)),9,TEXT)
        for frac in (0,.5,1):
            at=origin-h*frac
            b.rect(left,at,R-left,.48,GRID if frac else RULE)
            if frac!=.5:b.label(left-6,at-5,str(int(frac*top)),8,TEXT,False,'right')
        for i,chunk in enumerate(bins):
            pool=[x for group in chunk for x in group if x['name']==model]
            if not pool:continue
            height=h*sum(value(x,d['plan']) for x in pool)/len(pool)/top
            x=left+w*(i+.5)
            on=any(row[key] for row in pool)
            b.rect(x-.47,origin-height,.94,height,mix(col,WHITE,.25) if on else RULE)
            marker(b,x,origin-height,col if on else TEXT,2.7 if on else 2.1,j%3,on)
    last=-100
    for i,chunk in enumerate(bins):
        xx=left+i*w
        x=xx+w/2
        if x-last>=22:
            b.label(x,y+140,'%02d'%(i*step+1),8.3,TEXT,False,'center')
            last=x
        b.map_links.append(((xx,y,xx+w,y+154),chunk[0][0]['qid']))
    b.label(L,y+140,'附录题序',8.4,TEXT)
    one='每列一题' if step==1 else '每列最多 %d 题，取均值，任一命中标实心'%step
    b.label(L,y+162,one+'，高度表示'+unit+'。实心表示有'+event+'，空心表示无，缺答留白。',9.1,TEXT)
    b.label(L,y+177,'平台名下为命中份数 / 首答数。点击图列可跳至附录'+('该组首题。' if step>1 else '对应原问。'),9.1,TEXT)
    if step==1:
        hits=[(i,j,t) for i,g in enumerate(groups) for j,(m,_) in enumerate(rows)
              for t in g if t['choice'] and t['name']==m and t['hit']]
        if not d['plan'] and len(hits)==1:
            i,j,t=hits[0]
            x=left+w*(i+.5)
            cy=y+(j+1)*pitch-10-(pitch-18)*t['length']/top
            b.arc(x,cy,5.5,.9,0,math.tau,d['secondary'])
            b.label(R,y+177,'开放选择中唯一全名匹配   '+t['code'],9,d['secondary'],True,'right')


def category(d):
    key=metric(d)[0]
    for name,fn in [('开放选择',lambda x:x['choice'] and not x['named']),
                    ('其他未点名',lambda x:not x['named'] and not x['choice']),
                    ('点名询问',lambda x:x['named'])]:
        pool=[x for x in d['first'] if fn(x)]
        yield name,sum(x[key] for x in pool),len(pool)


def groups_plot(b,d,x,y,w):
    start=x+62
    size=w-117
    for frac in (0,.5,1):
        at=start+frac*size
        b.rect(at,y+19,.55,94,GRID)
        b.label(at,y,'%d%%'%(frac*100),8.4,TEXT,False,'center')
    for i,(name,k,n) in enumerate(category(d)):
        h=y+31+35*i
        b.label(x,h-6,name,9.5,INK)
        b.rect(start,h,size,.6,GRID)
        if n:
            b.rect(start,h-.48,size*k/n,1.2,d['primary'])
            marker(b,start+size*k/n,h,d['primary'],3.25)
        b.label(x+w,h-6,'%d / %d'%(k,n) if n else '—',9.4,INK,True,'right')


def distribution(b,d,x,y,w,rows,variant):
    values=[sorted(value(t,d['plan']) for t in items) for _,items in rows]
    top=nice(n for vals in values for n in vals)
    x0=x+29
    extent=w-41
    base=y+98
    for frac in (0,.5,1):
        xx=x0+frac*extent
        b.rect(xx,y+4,.55,94,GRID)
        b.label(xx,base+5,'%g'%(frac*top),8.3,TEXT,False,'center')
    if variant=='distribution':
        for frac in (0,.5,1):
            yy=base-94*frac
            b.label(x0-6,yy-5,'%d%%'%(100*frac),8.1,TEXT,False,'right')
            b.rect(x0,yy,extent,.52,GRID)
        for i,vals in enumerate(values):
            c=pen(d,i)
            prev=x0
            yy=base
            count=0
            for v,n in sorted(Counter(vals).items()):
                xx=x0+extent*v/top
                count+=n
                hh=base-94*count/len(vals)
                b.rect(prev,yy-.56,xx-prev+.55,1.12,c)
                b.rect(xx-.56,hh,1.12,yy-hh+.55,c)
                prev,yy=xx,hh
            b.rect(prev,yy-.56,x0+extent-prev,1.12,c)
            half=vals[math.ceil(len(vals)/2)-1]
            marker(b,x0+extent*half/top,base-94*sum(v<=half for v in vals)/len(vals),c,2.9,i)
    else:
        for i,vals in enumerate(values):
            cy=y+4+94*(i+.5)/len(values)
            c=pen(d,i)
            marker(b,x+12,cy,c,3,i)
            def at(v):return x0+extent*v/top
            if variant=='interval':
                segment(b,at(vals[0]),cy,at(vals[-1]),cy,c,1)
                for v in (vals[0],vals[-1]):b.rect(at(v)-.4,cy-4,.8,8,c)
                lo,hi=vals[(len(vals)-1)//4],vals[(len(vals)-1)*3//4]
                b.rect(at(lo),cy-1.6,at(hi)-at(lo),3.2,c)
            else:
                for v in vals:b.rect(at(v),cy-6,.65,12,c)
            marker(b,at(median(vals)),cy,c,3.4,i)
    offset=0
    for i,(name,_) in enumerate(rows):
        marker(b,x+offset+3,base+33,pen(d,i),2.5,i)
        b.label(x+offset+10,base+27,f.shorten(name,w/len(rows)-15,8.6),8.6,TEXT)
        offset+=w/len(rows)



def cover(b,d,art):
    b.page('')
    b.map_links=[]
    rows=series(d)
    a=d['primary']
    meta=art.get('identity') or {}
    _,event,unit=metric(d)
    variant=art['edition']
    b.label(L,37,'GEO    /    生成式搜索研究白皮书',10,a,True)
    b.label(R,37,('策略分册' if d['plan'] else '洞察分册')+'     ·     '+b.date,9.5,TEXT,False,'right')
    b.rect(L,57,SPAN,.85,INK)
    title=b.brand+'　'+b.title
    room=SPAN-(122 if meta.get('level') else 0)
    fs=26
    while fs>18 and f.measure(title,fs,True)>room:fs-=.5
    if f.measure(title,fs,True)>room:
        b.label(L,71,f.shorten(b.brand,room,12.2,True),12.2,a,True)
        b.label(L,93,b.title,20,INK,True)
    else:b.label(L,80,title,fs,INK,True)
    detail=[meta.get('region') or d.get('region'),('%d 楼'%meta['level']) if meta.get('level') else '',
            ('约 '+meta['area']+'㎡') if meta.get('area') else '',
            '桌球棋牌选址' if meta.get('cue') and meta.get('chess') else '商业选址' if meta else '']
    context='   /   '.join(t for t in detail if t)
    if context:b.label(L,128,f.shorten(context,room,10.8),10.8,TEXT)
    b.label(L,152 if context else 138,'%d 道原问     ·     %d 份首答     ·     %d 个平台'%(len(d['groups']),len(d['first']),len(rows)),10.3,a,True)
    insignia(b,art,d)
    b.rect(L,190,SPAN,.55,RULE)
    for i,head in enumerate(f.lines(b.subtitle,SPAN,14.2,True)[:2]):
        b.label(L,201+20*i,head,14.2,INK,True)
    guide(b,L,250,SPAN,'a','逐题比较'+('随答域名数与引用定位' if d['plan'] else '回答长度与品牌出现情况'),a)
    strip(b,d,280,rows)
    width=226
    right=R-width
    guide(b,L,503,width,'b','各类首答中有'+event+'的比例',a)
    name={'profile':'逐条分布','interval':'分位区间','distribution':'累积分布'}[variant]
    guide(b,right,503,width,'c',unit+'的'+name,a)
    groups_plot(b,d,L,540,width)
    distribution(b,d,right,540,width,rows,variant)
    b.label(L,666,'分子为命中份数，分母为该类首答数。',8.9,TEXT)
    caption={'distribution':'纵轴为不超过横轴数值的首答占比，标记为达到半数时的最小值。',
             'interval':'细线表示范围，粗线表示中间一半，标记表示中位数。',
             'profile':'短线代表各份首答，重合值叠放，标记表示中位数。'}[variant]
    b.rect(L,702,SPAN,.55,RULE)
    b.label(L,719,'图 (c)',9.3,a,True)
    b.label(L,737,'口径',9.3,a,True)
    b.label(L+40,719,caption,9.3,TEXT)
    note='同一首答内的域名去重。引用定位取决于接口返回的标记，不能据此判断来源真伪。' if d['plan'] else '按文字匹配品牌全名。名称出现不等于推荐，开放选择仅含未在题面点名的选购类问法。'
    b.label(L+40,737,note,9.3,TEXT)
    b.rect(L,778,SPAN,.85,INK)
    b.label(L,791,'按本次样本统计，未计入复测。',9,TEXT)
    b.label(R,791,'GEO   /   '+('02' if d['plan'] else '01'),9,a,True,'right')
    b.page('阅读目录')


def paired(d):
    if len(d['platforms'])<2:return []
    platforms=d['platforms'][:2]
    pairs=[]
    for i,group in enumerate(d['groups']):
        buckets=[[x for x in group if x['name']==m] for m in platforms]
        if all(len(bucket)==1 for bucket in buckets):
            pairs.append((i+1,buckets[0][0],buckets[1][0]))
    return pairs


def pair_page(b,d):
    """Shared scales, counts and marginal ticks, followed by traceable high-gap examples."""
    pairs=paired(d)
    if len(pairs)<4:return
    plan=d['plan']
    a,c=d['primary'],d['secondary']
    xname,yname=d['platforms'][:2]
    unit=metric(d)[2]
    def v(row):return value(row,plan)
    scale=nice(v(x) for _,u,z in pairs for x in (u,z))
    high=sum(v(u)<v(z) for _,u,z in pairs)
    low=sum(v(u)>v(z) for _,u,z in pairs)
    same=len(pairs)-high-low
    b.section_start('同题对照','同一原问，两平台的'+unit+'相差多少')
    b.para('取 '+xname+' 与 '+yname+' 各有一份首答的 %d 道原问。'%len(pairs)+
           ('每份回答按随答链接的域名去重，统计来源覆盖范围。' if plan else '按原始回答的字符数比较篇幅，包括标点和空格。'),11.7,19,after=11)
    logscale=plan and scale>=30
    axes='两轴均按 log(1+x) 缩放，刻度标原值。' if logscale else '两轴同尺度。'
    y=b.figure('两平台的'+unit+'对照',axes+'边缘短线标出观测值。重合点的面积随题数增加。',295)
    x0=L+32
    edge=225
    base=y+251
    def px(n):return edge*math.log1p(n)/math.log1p(scale) if logscale else edge*n/scale
    b.label(x0,y,yname,9.4,INK,True)
    ticks=[scale*frac for frac in (0,.25,.5,.75,1)]
    if logscale:
        ticks=[n for n in (0,1,3,10,30,100,300,1000,3000) if n<scale and px(scale)-px(n)>24]+[scale]
    for tick in ticks:
        delta=px(tick)
        lab='%g'%tick
        b.rect(x0,base-delta,edge,.45,GRID)
        b.rect(x0+delta,base-edge,.45,edge,GRID)
        b.label(x0-7,base-delta-5,lab,8.5,TEXT,False,'right')
        b.label(x0+delta,base+7,lab,8.5,TEXT,False,'center')
    b.label(x0+edge,base+24,xname,9.4,INK,True,'right')
    for i in range(0,edge,8):segment(b,x0+i,base-i,x0+i+4,base-i-4,RULE,.75)
    coords=Counter((v(u),v(z)) for _,u,z in pairs)
    for (u,z),n in sorted(coords.items(),key=lambda it:-it[1]):
        x,yy=x0+px(u),base-px(z)
        b.rect(x-.35,base-edge-9,.7,5,TEXT)
        b.rect(x0+edge+4,yy-.35,5,.7,TEXT)
        color=c if u<z else a if u>z else TEXT
        dot(b,x,yy,2.85*math.sqrt(n),color)
    examples=sorted(pairs,key=lambda item:-abs(v(item[1])-v(item[2])))[:3]
    # Use the question numbers in the list below. Never hide a point to fit a label.
    occupied=[]
    positions=[(x0+px(u),base-px(z),2.85*math.sqrt(n)) for (u,z),n in coords.items()]
    for i,u,z in examples:
        x,yy=x0+px(v(u)),base-px(v(z))
        radius=2.85*math.sqrt(coords[v(u),v(z)])
        for dx,dy in [(19,-12),(19,12),(-19,-12),(-19,12),(29,0),(-29,0),(23,-24),(-23,24),(23,24),(-23,-24),(40,0),(-40,0),(42,9),(-42,-9)]:
            mx,my=x+dx,yy+dy
            if not (x0+10<mx<x0+edge-10 and base-edge+7<my<base-7):continue
            if abs((mx-x0)-(base-my))<11:continue
            if any(abs(xx-mx)<8+r and abs(ty-my)<5+r for xx,ty,r in positions+occupied):continue
            vx=dx-math.copysign(6,dx)
            length=math.hypot(vx,dy)
            if any(0<(xx-x)*vx+(ty-yy)*dy<length**2 and
                   abs((xx-x)*dy-(ty-yy)*vx)<(r+1.3)*length for xx,ty,r in positions):continue
            t=(radius+1)/length
            segment(b,x+vx*t,yy+dy*t,x+vx,my,RULE,.65)
            b.label(mx,my-5,'%02d'%i,8.5,INK,True,'center')
            occupied.append((mx,my,9))
            break
    start=L+288
    b.label(start,y+18,'等值线两侧的题数',11,INK,True)
    for i,(name,count,color) in enumerate([(yname+' 较多',high,c),(xname+' 较多',low,a),('两者相等',same,TEXT)]):
        h=y+52+i*26
        marker(b,start+3,h+6,color,2.9)
        b.label(start+15,h,f.shorten(name,129,10.3),10.3,INK)
        b.label(R,h,str(count),11,INK,True,'right')
    b.rect(start,y+138,R-start,.65,GRID)
    b.label(start,y+155,unit+'中位数',11,INK,True)
    for i,(name,vals) in enumerate([(xname,[v(u) for _,u,z in pairs]),(yname,[v(z) for _,u,z in pairs])]):
        h=y+185+27*i
        b.label(start,h,f.shorten(name,120,10.3),10.3,INK)
        b.label(R,h,'%g'%median(vals),11,INK,True,'right')
    for j,t in enumerate(f.lines('模型返回的链接数量受接口影响，多域名不代表多份独立证据。' if plan else '回答较长不代表更准确，也不能据此推断品牌更受推荐。',R-start,9.4)):
        b.label(start,y+245+j*15,t,9.4,TEXT)
    b.sub('按原值差距列出前三道原问')
    for i,u,z in examples:
        b.rect(L,b.y-3,SPAN,.5,GRID)
        b.label(L,b.y+2,'%02d'%i,10,a,True)
        b.label(L+26,b.y+2,f.shorten(u['q'],SPAN-28,10.3,True),10.3,INK,True)
        desc='     /     '.join(x['code']+'  '+x['name']+'  '+str(v(x))+(' 个域名' if plan else ' 字符') for x in (u,z))
        b.label(L+26,b.y+21,f.shorten(desc,SPAN-28,9.4),9.4,TEXT)
        b.y+=45
