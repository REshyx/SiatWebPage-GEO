"""Single industry illustration with observation marks for white-paper covers."""
from math import cos,sin,tau,hypot,ceil
from . import folio as f, marks
from .folio import L,R,SPAN
from .book_graphics import mix,dot,wave
from .brand_cover import line,outline
from .whitepaper import WHITE,INK,TEXT,GRID,RULE,metric,value,marker

CX,CY=f.W/2,383


def variants(art,d):
    if art.get('identity'):
        modes=['court','terrace','gallery'] if art['identity'].get('cue') else ['terrace','gallery','atrium']
        if d['plan']:modes=modes[1:]+modes[:1]
    elif art.get('projection')=='orbit':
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


def table(b,pt,a,c,scale=1):
    # Normalised 2:1 playing surface, six pockets, diamonds, break line and rack.
    def seg(x,y,u,v,w,col):line(b,pt(x,y),pt(u,v),w*scale,col)
    for m,w,col in [(9,1.55,a),(6,.55,a),(2,.6,c),(0,1.2,a)]:
        corners=[pt(x*(80+m),y*(40+m)) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        if m==9:b.polygon(corners,WHITE)
        outline(b,corners,w*scale,col)
    for x in (-80,0,80):
        for y in (-40,40):
            dot(b,*pt(x,y),3.45*scale,WHITE)
            dot(b,*pt(x,y),2.65*scale,INK)
    for y in (-1,1):
        for x in (-60,-40,-20,20,40,60):dot(b,*pt(x,y*44),.83*scale,a)
        for v in (-20,0,20):dot(b,*pt(y*84,v),.83*scale,a)
    seg(-42,-39,-42,39,.59,RULE)
    stroke(b,[pt(-42-16*cos(j*tau/80),16*sin(j*tau/80)) for j in range(-20,21)],.65*scale,RULE)
    for j in range(5):
        for i in range(j+1):
            point=pt(31+j*5.7,(i-j*.5)*6.48)
            col=c if (i+j)%3 else a
            dot(b,*point,2.95*scale,col)
            if j>1 and i%2:dot(b,*point,1.44*scale,WHITE)
    for x in range(-32,29,6):seg(x,0,x+2.6,0,.86,c)
    dot(b,*pt(-38,0),3.8*scale,a)
    dot(b,*pt(-38,0),2.55*scale,WHITE)
    b.polygon([pt(-110,-1.55),pt(-46,-.55),pt(-46,.55),pt(-110,1.55)],c)
    seg(-107,-1.6,-107,1.6,1.45,INK)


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
    if art['edition']=='court':
        r=-tau/12
        def pt(x,y):return CX+x*cos(r)-y*sin(r),CY+x*sin(r)+y*cos(r)
        table(b,pt,a,c)
    else:shell(b,d,art,True)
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


def terraces(b,d,art):
    """Exploded building illustration. Only the stems on the facade encode observations."""
    a,c=d['primary'],d['secondary']
    meta=art['identity']
    gallery=art['edition']=='gallery'
    floors=meta.get('level') or 1
    count=floors if 1<=floors<=3 else 1
    rise=79 if gallery else 73
    # The near facade runs left to right. Leave a continuous white interval for each floor.
    def p(u,v,z=0):
        x=CX-72+284*u-142*v
        y=-140+52*u+91*v if gallery else -156+104*u+64*v
        return x,CY+y+z+(3-count)*rise/2
    def seg(x,y,X,Y,z,w,col):
        line(b,p(x,y,z),p(X,Y,z),w,col)
    def frame(z,w,col):
        outline(b,[p(0,0,z),p(1,0,z),p(1,1,z),p(0,1,z)],w,col)
    bottom=(count-1)*rise
    for i in range(21):
        t=i/20
        seg(-.06,t,1.06,t,bottom+22,.37,GRID)
        if not i%2:seg(t,-.13,t,1.13,bottom+22,.37,GRID)
    for j in range(count-1,-1,-1):
        z=j*rise
        col=mix(WHITE,a,.54 if j else 1)
        for u,v,du,dv,n in [(0,1,1,0,42),(1,0,0,1,21)]:
            for k in range(n+1):
                x,y=u+du*k/n,v+dv*k/n
                line(b,p(x,y,z+1),p(x,y,z+13),.62 if k%3 else .95,col if k%3==0 else RULE)
                if j and k%7==0:
                    line(b,p(x,y,z),p(x,y,z-rise+13),.55,GRID)
            for offset in (4,12,15):seg(u,v,u+du,v+dv,z+offset,.65 if offset<14 else 1.2,col)
        plane=[p(0,0,z),p(1,0,z),p(1,1,z),p(0,1,z)]
        b.polygon(plane,WHITE)
        for k in range(1,24):
            t=k/24
            seg(t,0,t,1,z,.45,GRID)
            if k%2==0:seg(0,t,1,t,z,.45,GRID)
        frame(z,1.35 if not j else .78,col)
        if j:continue
        def room(x,y,X,Y,w,color):
            outline(b,[p(x,y),p(X,y),p(X,Y),p(x,Y)],w,color)
        room(.025,.05,.975,.95,.81,a)
        for k in range(14):
            seg(.79,.14+k*.031,.93,.14+k*.031,-k*.28,.87,a)
        for x,y,X,Y in [(.06,.115,.73,.115),(.06,.115,.06,.87),(.06,.87,.33,.87),(.45,.87,.73,.87),(.73,.87,.73,.115)]:
            seg(x,y,X,Y,-14,1.55,a)
            seg(x,y,X,Y,-10,.45,a)
            for h,k in [(x,y),(X,Y)]:line(b,p(h,k),p(h,k,-14),.82,a)
        if meta.get('cue'):
            table(b,lambda x,y:p(.40+x*.00325,.49+y*.0065,-5),a,c,.87)
        elif art['edition']=='atrium':
            for k in range(6):
                r=.14+.022*k
                stroke(b,[p(.4+r*cos(tau*i/96),.49+1.25*r*sin(tau*i/96)) for i in range(96)],.82,a,True)
        else:
            for k in range(5):room(.12+.115*k,.22,.19+.115*k,.73,.93,a)
        for x,y,X,Y in [(.87,.59,.87,.78),(.87,.78,.66,.78),(.66,.78,.66,.94),(.66,.94,.39,.94),(.39,.94,.39,.83)]:
            seg(x,y,X,Y,-2,1.6,c)
        for x,y in [(.87,.59),(.39,.83)]:dot(b,*p(x,y,-2),2.9,c)
        if meta.get('level'):
            x,y=p(.75,.115,-14)
            line(b,(x,y),(x+43,y-44),.9,c)
            line(b,(x+43,y-44),(x+85,y-44),.9,c)
            dot(b,x,y,2.9,c)
            b.label(x+86,y-66,'%dF'%floors,13,c,True,'right')
    _,bins=observations(d)
    maximum=max(1,max(v for _,v,_ in bins))
    for i,(qid,v,hits) in enumerate(bins):
        t=(i+.5)/len(bins)
        x,y=p(t,1,17)
        height=42*v/maximum
        col=c if hits else a
        line(b,(x,y),(x,y+height),1.15,col)
        dot(b,x,y+height,3.4,WHITE)
        marker(b,x,y+height,col,2.75,0,bool(hits))
        w=min(6,140/len(bins))
        b.map_links.append(((x-w,y-1,x+w,y+46),qid))
    return '沿上层立面从左向右读，垂线长度'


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
    b.page('')
    b.map_links=[]
    meta=art.get('identity') or {}
    a,c=d['primary'],d['secondary']
    plan=d['plan']
    b.rect(L,38,SPAN,1.2,INK)
    b.label(L,47,'GEO     /     生成式搜索研究白皮书',9.4,a,True)
    b.label(R,47,'策略分册    /    02' if plan else '洞察分册    /    01',9.4,TEXT,True,'right')
    brand=meta.get('full') or b.brand
    b.label(L,79,f.shorten(brand,SPAN,14,True),14,c,True)
    b.label(L,103,b.title,32,INK,True)
    context=[meta.get('region') or d.get('region'),('%d 楼'%meta['level']) if meta.get('level') else '',
             ('约 '+meta['area']+'㎡') if meta.get('area') else '',
             ('桌球棋牌选址' if meta.get('chess') else '桌球选址') if meta.get('cue') else '商业选址' if meta else '']
    title='   /   '.join(x for x in context if x) if meta else d.get('subject') or art.get('caption') or '生成式搜索中的品牌表现'
    b.label(L,153,f.shorten(title,SPAN,11.8),11.8,TEXT)
    edition=art['edition']
    if edition in ('terrace','gallery','atrium'):
        guide=terraces(b,d,art)
        kind='楼层与动线仅为选址示意。'
    elif edition in ('strata','ridge','current'):
        guide=ribbons(b,d,art)
        kind=''
    else:
        guide=medallion(b,d,art)
        kind='球台为业态示意。' if edition=='court' else ''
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
    b.label(L,764,'链接与引用标记来自平台接口，来源内容仍需核实。' if plan else '品牌全名按原文匹配。出现全名不等于平台推荐。',9.45,TEXT)
    b.rect(L,787,SPAN,.76,INK)
    b.label(L,797,b.date,9.4,TEXT,True)
    b.label(R,797,'GEO     /     '+('STRATEGY' if plan else 'INSIGHT'),9.4,a,True,'right')
    b.page('阅读目录')
