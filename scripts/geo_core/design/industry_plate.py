"""Single industry illustration with observation marks for white-paper covers."""
from math import cos,sin,tau,hypot,ceil
from ..layout import folio as f
from . import marks
from ..layout.folio import L,R,SPAN
from .book_graphics import mix,dot,wave
from .brand_cover import line
from .whitepaper import WHITE,INK,TEXT,GRID,RULE,metric,value,marker

CX,CY=f.W/2,383


def variants(art,d):
    if art.get('plates'):return {k:9-.1*i for i,k in enumerate(art.get('plateOrder') or art['plates'])}
    if art.get('projection')=='orbit':
        modes=['coil','iris','spindle']
    else:modes=['strata','current','ridge']
    return dict(zip(modes,(10,8,7)))


def observations(d):
    """One mark per question, or consecutive bin. Denominator is observed first answers."""
    groups=d['groups']
    step=ceil(len(groups)/42)
    key=metric(d)[0]
    bins=[]
    for i in range(0,len(groups),step):
        rows=[x for g in groups[i:i+step] for x in g]
        bins.append((rows[0]['qid'],sum(value(x,d['plan']) for x in rows)/len(rows),sum(x[key] for x in rows)))
    return step,bins


def stroke(b,points,width,color,closed=False):
    # One thin vector ribbon for the whole path to keep both HTML and PDF small.
    edge=[]
    for i,(x,y) in enumerate(points):
        a=points[i-1] if i or closed else points[i]
        z=points[(i+1)%len(points)] if i+1<len(points) or closed else points[i]
        dx,dy=z[0]-a[0],z[1]-a[1]
        t=width/max(.001,hypot(dx,dy))
        edge.append((x+t*dy,y-t*dx))
    if closed:
        points=points+[points[0]]
        edge.append(edge[0])
    b.polygon(points+edge[::-1],color)


def shell(b,d,art,ring):
    a,c=d['primary'],d['secondary']
    style=art['edition']
    fun=[marks.expression(art.get(key) or default) for key,default in
         [('profile','cos(1080*z+90*u)'),('grain','sin(1800*z+30*u)')]]
    midlines=[]
    for j in range(45):
        u=j/44
        col=mix(a,c,u)
        pts=[]
        for k in range(144):
            t=k/144
            v,g=wave(fun,t,u)
            if ring:
                th=t*tau
                r=42+56*u+sin(th/2)**2*(v*12+4*g)
                if style=='iris':r+=9*cos(5*th-6*u)
                if style=='spindle':
                    pts.append((CX+67*(u-.5)+cos(th)*(36+16*v),CY+sin(th)*(92+25*g)))
                else:pts.append((CX+r*cos(th),CY+r*sin(th)))
            else:
                band=j//15
                col=[a,c,d.get('third',a)][band]
                q=j%15
                bend=14*sin(t*tau+u*5) if style=='current' else 0
                yy=CY+(band-1)*87+3.5*(q-7)+v*31+g*11+bend
                if style=='ridge':yy=CY+210*(u-.5)+v*44+g*12
                pts.append((L+23+k*(SPAN-46)/143,yy))
        if not ring and j%15==7:midlines.append(pts)
        stroke(b,pts,1.15 if j%15==7 else .54,mix(WHITE,col,.87 if j%15==7 else .25+.28*(j%5)/4),ring)
    return midlines


def medallion(b,d,art):
    a,c=d['primary'],d['secondary']
    def p(r,t):return CX+r*sin(t),CY-r*cos(t)
    for r in [62,98,118,128,133,165,176]:
        b.arc(CX,CY,r,.48,0,tau,mix(WHITE,a,.18))
    for k in range(120):
        th=k*tau/120
        line(b,p(176,th),p(182 if k%5==0 else 178,th),.69 if k%5==0 else .4,RULE)
    for k in range(4):
        th=k*tau/4
        line(b,p(0,th),p(187,th),.45,GRID)
        for i in range(7):
            angle=th+.052*i-tau/4
            b.arc(CX,CY,111+i*1.56,.54,angle,angle+.81,mix(WHITE,a if k%2 else c,.35))
    shell(b,d,art,True)
    _,bins=observations(d)
    maximum=max(1,max(v for _,v,_ in bins))
    pitch=tau/len(bins)
    for i,(qid,v,hits) in enumerate(bins):
        theta=i*pitch
        col=c if hits else a
        ang=theta-tau/4
        width=min(pitch*.405,.28)
        b.arc(CX,CY,129,1.7 if hits else .87,ang-width,ang+width,col)
        r=133+32*v/maximum
        line(b,p(133,theta),p(r,theta),1.15,col)
        b.arc(CX,CY,r,.78,ang-width*.83,ang+width*.83,mix(WHITE,col,.56))
        x,y=p(r,theta)
        dot(b,x,y,3.6,WHITE)
        marker(b,x,y,col,3.06 if hits else 2.58,0,bool(hits))
        b.map_links.append(((x-7,y-7,x+7,y+7),qid))
    return '从正上方顺时针读，径向线长'


def ribbons(b,d,art):
    paths=shell(b,d,art,False)
    _,bins=observations(d)
    maximum=max(1,max(v for _,v,_ in bins))
    per=ceil(len(bins)/len(paths))
    for j,path in enumerate(paths):
        group=bins[j*per:(j+1)*per]
        for i,(qid,v,hits) in enumerate(group):
            x,y=path[int(len(path)*(i+.5)/len(group))]
            r=2+3.2*v/maximum
            dot(b,x,y,r+1.2,WHITE)
            marker(b,x,y,d['secondary'] if hits else d['primary'],r,0,bool(hits))
            b.map_links.append(((x-8,y-8,x+8,y+8),qid))
    return '自上而下逐行从左向右读，点的大小'


def cover(b,d,art):
    from . import atelier
    if art.get('programVersion')==atelier.VERSION:
        return atelier.cover(b,d,art)
    b.page('')
    b.map_links=[]
    sw=art['coverColors']
    paper=sw['paper']
    INK=sw['ink']
    TEXT=mix(INK,paper,.15)
    if paper!=WHITE:b.rect(0,0,f.W,f.H,paper)
    a,c=sw['field'],sw['accent']
    plan=d['plan']
    b.rect(L,38,SPAN,1.2,INK)
    b.label(L,47,'GEO     /     生成式搜索研究白皮书',9.4,a,True)
    b.label(R,47,'策略分册    /    02' if plan else '洞察分册    /    01',9.4,TEXT,True,'right')
    brand=b.brand
    b.label(L,79,f.shorten(brand,SPAN,14,True),14,c,True)
    b.label(L,103,b.title,32,INK,True)
    edition=art['edition']
    if art.get('plates'):
        from . import vector_plate
        plate=art['plates'][edition]
        guide=vector_plate.draw(b,d,art)
        title=plate['subject']+'   /   '+('来源与引用' if plan else '品牌在回答中的出现情况')
        kind='图形为行业示意。'
    else:
        guide=ribbons(b,d,art) if edition in ('strata','ridge','current') else medallion(b,d,art)
        title=d.get('subject') or art.get('caption') or '生成式搜索中的品牌表现'
        kind=''
    b.label(L,153,f.shorten(title,SPAN,11.8),11.8,TEXT)
    step,_=observations(d)
    unit='随答域名数' if plan else '回答字数'
    b.label(L,587,guide+'表示'+('每题' if step==1 else '组内')+'首答的平均'+unit+'。'+kind,9.45,TEXT)
    key=metric(d)[0]
    b.label(L,604,('每点一题' if step==1 else '每点最多 %d 题'%step)+'，实心表示至少一份首答'+('有可定位引用' if plan else '写出品牌全名')+'。点击节点可查附录'+('首题' if step>1 else '原问')+'。',9.45,TEXT)
    rows=d['first']
    k=sum(x[key] for x in rows)
    n=len(rows)
    stats=[('%d 道原问'%len(d['groups']),'按附录题序排列'),
           ('%d 份首答'%n,'%d 个平台，未计复测'%len(d['platforms'])),
           ('%d 份'%k+'有可定位引用' if plan else '%d 份写出全名'%k,'占本次首答的 %.1f%%'%(100*k/n))]
    width=(SPAN-22)/3
    for i,(num,desc) in enumerate(stats):
        x=L+(width+11)*i
        b.rect(x,642,width,1.65,[a,c,INK][i])
        sz=13.4
        while sz>10 and f.measure(num,sz,True)>width:sz-=.3
        b.label(x,652,num,sz,INK,True)
        b.label(x,675,desc,9.3,TEXT)
    b.rect(L,709,SPAN,.6,GRID)
    for i,t in enumerate(f.lines(b.subtitle,SPAN,14.3,True)[:2]):
        b.label(L,722+19*i,t,14.3,INK,True)
    note='链接与引用标记来自平台接口，来源内容仍需核实。' if plan else '本册“全名”指项目设置的品牌名“%s”。原文出现该名称不代表平台推荐。'%brand
    if f.measure(note,9.45)>SPAN:
        note='本册“全名”按封面所列品牌名逐字匹配。写出品牌名不代表平台推荐。'
    b.label(L,764,note,9.45,TEXT)
    b.rect(L,787,SPAN,.76,INK)
    b.label(L,797,b.date,9.4,TEXT,True)
    b.label(R,797,'GEO     /     '+('STRATEGY' if plan else 'INSIGHT'),9.4,a,True,'right')
    b.page('阅读目录')
