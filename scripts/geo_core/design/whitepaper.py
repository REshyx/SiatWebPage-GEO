"""White-paper figures. Only observed rows enter the scales or marks."""
import math
from collections import Counter
from statistics import median
from ..layout import folio as f
from ..layout.folio import L,R,SPAN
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
    from .industry_plate import variants
    choices=variants(art,d)
    from . import atelier
    if art.get('studyArt') or art.get('programVersion')==atelier.VERSION:
        art.update(edition=next(iter(choices)),candidates=choices)
        return
    art.update(edition=next(iter(choices)),candidates=choices,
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


def strip(b,d,y,rows,height=142):
    # Aligned small multiples. Beyond one legible mark per group, explicitly bin.
    key,event,unit=metric(d)
    groups=d['groups']
    step=max(1,math.ceil(len(groups)/42))
    bins=[groups[i:i+step] for i in range(0,len(groups),step)]
    left=L+79
    w=(R-left)/len(bins)
    top=nice(value(x,d['plan']) for x in d['first'])
    pitch=height/len(rows)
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
            extent=h*sum(value(x,d['plan']) for x in pool)/len(pool)/top
            x=left+w*(i+.5)
            on=any(row[key] for row in pool)
            b.rect(x-.47,origin-extent,.94,extent,mix(col,WHITE,.25) if on else RULE)
            marker(b,x,origin-extent,col if on else TEXT,3.4 if on else 2.75,j%3,on)
    last=-100
    for i,chunk in enumerate(bins):
        xx=left+i*w
        x=xx+w/2
        if x-last>=22:
            b.label(x,y+height-2,'%02d'%(i*step+1),9.1,TEXT,False,'center')
            last=x
        b.plot_links.append(((xx,y,xx+w,y+height+12),chunk[0][0]['qid']))
    b.label(L,y+height-2,'附录题序',9.1,TEXT)
    one='每列一题' if step==1 else '每列最多 %d 题，取均值，任一命中标实心'%step
    b.label(L,y+height+20,one+'，高度表示'+unit+'。实心表示有'+event+'，空心表示无，缺答留白。',9.45,TEXT)
    b.label(L,y+height+35,'平台名下为命中份数 / 首答数。点击图列可跳至附录'+('该组首题。' if step>1 else '对应原问。'),9.45,TEXT)
    if step==1:
        hits=[(i,j,t) for i,g in enumerate(groups) for j,(m,_) in enumerate(rows)
              for t in g if t['choice'] and t['name']==m and t['hit']]
        if not d['plan'] and len(hits)==1:
            i,j,t=hits[0]
            x=left+w*(i+.5)
            cy=y+(j+1)*pitch-10-(pitch-18)*t['length']/top
            b.arc(x,cy,5.5,.9,0,math.tau,d['secondary'])
            b.label(R,y+height+35,'开放选择中唯一全名匹配   '+t['code'],9,d['secondary'],True,'right')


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


def distribution(b,d,x,y,w,rows):
    values=[sorted(value(t,d['plan']) for t in items) for _,items in rows]
    top=nice(n for vals in values for n in vals)
    x0=x+29
    extent=w-41
    base=y+98
    for frac in (0,.5,1):
        xx=x0+frac*extent
        b.rect(xx,y+4,.55,94,GRID)
        b.label(xx,base+5,'%g'%(frac*top),8.3,TEXT,False,'center')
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
    offset=0
    for i,(name,_) in enumerate(rows):
        marker(b,x+offset+3,base+33,pen(d,i),2.5,i)
        b.label(x+offset+10,base+27,f.shorten(name,w/len(rows)-15,8.6),8.6,TEXT)
        offset+=w/len(rows)



def cover(b,d,art):
    from . import industry_plate
    industry_plate.cover(b,d,art)


def detail_page(b,d):
    b.section_start('逐题数据','引用能否定位到原答' if d['plan'] else '哪些回答写出了品牌全名')
    b.plot_links=[]
    b.plot_ops=b.operations
    rows=series(d)
    a=d['primary']
    _,event,unit=metric(d)
    groups=[(name,k,n) for name,k,n in category(d) if n]
    if 'chartShare' in d and len(groups)>=2:
        a1,a2=groups[0],groups[-1]
        prompt='图中%s首答有 %d/%d 份%s，%s为 %d/%d。'%(*a1,'带可定位引用' if d['plan'] else '写出品牌全名',*a2)
        prompt+=('先查影响选择的条件能否回到原文。多个域名也可能转载同一份资料。' if d['plan'] else '判断能否主动进入备选，先读未点名原答中的候选名单，再核对推荐理由。')
        b.para(prompt,11.5,18,after=6)
    else:b.para('封面每个节点对应附录中的原问。这里分平台列出首答，便于逐题核对。' if len(d['groups'])<=42 else '封面按附录题序分组。这里列出各平台的组内均值，附录可查每道原问。',11.5,20)
    y=b.figure('随答域名数与引用定位' if d['plan'] else '回答长度与品牌出现情况',
               '同一首答内按域名去重，引用定位依据平台接口返回的标记。' if d['plan'] else '按字符统计回答长度，包括标点和空格。仅匹配品牌全名。',202)
    strip(b,d,y,rows)
    width=226
    right=R-width
    h=b.y+22
    guide(b,L,h,width,'a','各类首答中有'+event+'的比例',a)
    guide(b,right,h,width,'b',unit+'的累积分布',a)
    groups_plot(b,d,L,h+38,width)
    distribution(b,d,right,h+38,width,rows)
    b.label(L,h+166,'分子为命中份数，分母为该类首答数。',8.9,TEXT)
    b.y=h+208
    b.note('图 (b) 的纵轴表示不超过横轴数值的首答占比，标记表示占比达到一半时的最小值。')
    b.note('可定位引用仅说明能在原答中找到引用位置。判断来源的真实性与独立性还需逐条核实。' if d['plan'] else
           '开放选择只计题面未点名品牌的选购类问法。出现全名只表示提及，是否推荐需结合原答判断。')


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
    if 'chartShare' in d and examples:
        i,u,z=examples[0]
        delta=abs(v(u)-v(z))
        lead=('第 %02d 题差距最大，%s 多出 %d %s。'%(i,(u if v(u)>v(z) else z)['name'],delta,'个域名' if plan else '个字符') if delta else '各题两平台的数值一致。')
        lead+=('对照两份原答指向的原文。若关键条款来自同一出处，增加域名并未带来独立佐证。' if plan else '对照同题的候选和筛选条件。篇幅差异若只来自背景介绍，就没有增加选择依据。')
        b.para(lead,11.25,17,after=0)
