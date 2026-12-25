"""Spatial identity for property studies. Illustrations never assert a surveyed plan."""
import math,re
from . import folio as f
from .book_graphics import mix,dot,tone
from .study import digest

def identity(s):
    brief=' '.join(str(s.get(k) or '') for k in ('products','matter','brief','goal'))
    if not re.search(r'铺位|商铺|招租|商业地产|租赁空间|写字楼出租',brief):
        return {}
    floor=re.search(r'([一二三四五六七八九]|[1-9]\d?)\s*[楼层]',brief)
    area=re.search(r'(\d{2,5})\s*(?:㎡|平米|平方米)',brief)
    index='一二三四五六七八九'
    level=(index.index(floor[1])+1 if floor[1] in index else int(floor[1])) if floor else 0
    full=next((a for a in s.get('aliases',[]) if isinstance(a,str) and a.startswith(s['brand']) and a in brief and len(a)>len(s['brand'])),'')
    return dict(family='space',full=full,level=level,area=area[1] if area else '',
                cue=bool(re.search('桌球|台球',brief)),chess='棋牌' in brief,region=(s.get('region') or '')[:22],
                seed=int(digest([s['brand'],brief])[:6],16))

def prepare(art,identity,plan):
    if not identity:return art
    return dict(art,identity=identity,projection='space',edition='axon',
                candidates=dict(axon=10 if not plan else 8,plan=10 if plan else 8,section=7))

def line(b,p,q,w,c):
    x,y=p;X,Y=q
    a=math.hypot(X-x,Y-y)
    if a<.01:return
    u,v=w*(Y-y)/(2*a),w*(x-X)/(2*a)
    b.polygon([(x+u,y+v),(X+u,Y+v),(X-u,Y-v),(x-u,y-v)],c)

def outline(b,pts,w,c):
    for p,q in zip(pts,pts[1:]+pts[:1]):line(b,p,q,w,c)

def table(b,point,x,y,a,c,ivory):
    def box(u,v,w,h,col):
        b.polygon([point(x+i,y+j) for i,j in ((u,v),(u+w,v),(u+w,v+h),(u,v+h))],col)
    box(-1,1,75,39,'14292C')
    box(0,0,73,37,c)
    box(3,3,67,31,a)
    for i in (3,36.5,70):
        for j in (3,34):dot(b,*point(x+i,y+j),1.65,'132127')
    for i,j in ((49,18),(52,16),(52,20),(55,14),(55,18),(55,22)):
        dot(b,*point(x+i,y+j),1.42,ivory if i==49 else 'ED8345')
    dot(b,*point(x+19,y+18),1.8,ivory)
    line(b,point(x+11,y+4),point(x+11,y+33),.45,ivory)

def floors(b,meta,paper,ink,accent,field,variant):
    # Orthographic floor plates. Window rhythm is decorative, not a unit count.
    n=meta['level'] if 1<=meta['level']<=4 else 1
    step=min(76,132/max(1,n-1))
    center=347 if n>1 else 420
    shift=(meta['seed']%9)-4
    def pt(x,y,z=0):
        return (240+(x-y)*1.1,center+(.39+shift*.004)*(x+y-212)+z)
    def face(points,col,z=0):b.polygon([pt(x,y,h+z) for x,y,h in points],col)
    def tile(x,y,w,h,c,z=0):
        face([(x,y,0),(x+w,y,0),(x+w,y+h,0),(x,y+h,0)],c,z)
    def rule(x,y,X,Y,z,c,w=.65):
        line(b,pt(x,y,z),pt(X,Y,z),w,c)
    far=(n-1)*step
    for y in range(0,181,10):
        rule(-18,y,288,y,far+25,mix(paper,ink,.19),.4)
    for x in range(-10,291,10):
        rule(x,0,x,182,far+25,mix(paper,ink,.19),.4)
    tile(-6,-6,276,172,mix(paper,ink,.13),far+23)
    for k in range(n-1,-1,-1):
        z=step*k
        col=accent if k==0 else mix(paper,ink,.35+.075*k)
        tile(0,0,264,160,mix(paper,field,.17 if k==0 else .075),z)
        for i in range(0,265,22):rule(i,0,i,160,z,mix(paper,ink,.32),.46)
        for i in range(0,161,20):rule(0,i,264,i,z,mix(paper,ink,.32),.46)
        for x,y,u,v,m in [(0,160,22,0,12),(264,0,0,20,8)]:
            def wall(t,h):return (x+t*u,y+t*v,h)
            side=mix(col,'101F26',.28 if x else .09)
            face([wall(0,0),wall(m,0),wall(m,19),wall(0,19)],side,z)
            for j in range(m):
                face([wall(j+.075,3),wall(j+.92,3),wall(j+.92,16),wall(j+.075,16)],mix(side,paper,.55 if j%4 else .22),z)
                if (j+k)%3==0:face([wall(j+.15,4),wall(j+.65,4),wall(j+.15,13)],mix(col,paper,.78),z)
        outline(b,[pt(x,y,z) for x,y in [(0,0),(264,0),(264,160),(0,160)]],1.6,col)
        if k:
            for x,y in [(0,160),(264,160),(264,0)]:
                for i in range(23,int(step)-4,6):line(b,pt(x,y,z-i),pt(x,y,z-i-3),.75,field)
            continue
        tile(10,10,188,122,mix(paper,field,.25))
        for x,y,X,Y in [(10,10,198,10),(10,10,10,132),(10,132,93,132),(122,132,198,132),(198,10,198,132)]:
            face([(x,y,0),(X,Y,0),(X,Y,-19),(x,y,-19)],mix(field,ink,.28))
            rule(x,y,X,Y,-19,accent,2.1)
        for i in range(12):rule(213,29+i*5,248,29+i*5,-i*.6,field,1.8)
        if meta['cue']:
            for x in (22,113):
                for y in (27,87):table(b,pt,x,y,field,ink,'FFF6DB')
        else:
            for i in range(5):tile(24+33*i,28,24,87,mix(field,paper,.33))
        for p,q in [((246,128),(228,146)),((228,146),(107,146)),((107,146),(107,116))]:
            rule(*p,*q,-2,accent,2.7)
        dot(b,*pt(246,128,-2),4,accent)
        dot(b,*pt(107,116,-2),4,accent)
        origin=pt(198,10,-19)
        line(b,origin,(490,origin[1]-36),1.1,accent)
        line(b,(490,origin[1]-36),(539,origin[1]-36),1.1,accent)
        dot(b,*origin,3.5,accent)
        if meta['level']:b.label(538,origin[1]-58,str(meta['level'])+'F',14,accent,True,'right')

def plan_view(b,meta,paper,ink,accent,field):
    # Top-down circulation study with one highlighted entrance.
    dim=mix(paper,ink,.18)
    for x in range(51,545,12):b.rect(x,275,.45,306,dim)
    for y in range(275,582,12):b.rect(51,y,494,.45,dim)
    for x,y,w,h in [(76,303,444,4),(76,303,4,249),(76,548,192,4),(338,548,182,4),(516,303,4,249),
                     (170,304,3,84),(170,422,3,127),(418,304,3,80),(418,419,3,131),(77,391,63,3),(445,468,73,3)]:
        b.rect(x,y,w,h,ink)
    for x in (78,170,418,518):
        for y in (305,548,450):b.rect(x-4,y-4,8,8,accent)
    for y in range(322,377,5):b.rect(93,y,60,1,ink)
    for x in range(450,510,5):b.rect(x,486,1,48,ink)
    for x,y,r in [(120,437,18),(120,492,18),(465,351,25),(466,430,16)]:
        dot(b,x,y,r,dim);b.arc(x,y,r,.95,0,math.tau,ink);dot(b,x,y,4,ink)
    for x in (190,322):
        for y in (340,462):
            if meta['cue']:table(b,lambda u,v:(x+1.09*u,y+1.09*v),0,0,field,ink,'FFF6DB')
            else:b.rect(x,y,74,44,field)
    for x,y,X,Y in [(298,583,298,404),(298,404,232,404),(232,404,232,378)]:
        line(b,(x,y),(X,Y),3,accent)
    for x,y in [(298,583),(232,378)]:
        dot(b,x,y,8,accent);dot(b,x,y,3,paper)
    for x in [267,338]:
        b.arc(x,548,31,.9,-math.pi/2 if x==267 else math.pi,-.01 if x==267 else math.pi*1.5,ink)
        b.rect(x,516,1.7,32,ink)

def cover(b,d,art):
    meta=art['identity']
    plan=d['plan']
    variant=art['edition']
    base=art['palette'][0]
    dark=plan if variant!='section' else not plan
    field=tone(base,.34,.48)
    paper=tone(base,.125,.48) if dark else 'F8F4E9'
    ink='FAF5E5' if dark else tone(base,.145,.49)
    accent=tone(art['palette'][1],.69 if dark else .4,.84)
    b.page('')
    b.rect(0,0,f.W,f.H,paper)
    b.rect(0,0,16,f.H,accent)
    b.label(f.L,37,'GEO     /     SITE STRATEGY' if plan else 'GEO     /     SITE INSIGHT',10,ink,True)
    b.label(f.R,37,b.date,10,ink,True,'right')
    b.rect(f.L,59,f.SPAN,.9,ink)
    b.label(f.L,79,f.shorten(b.brand,370,39,True),39,ink,True)
    b.label(f.R,68,'02' if plan else '01',54,accent,True,'right')
    b.label(f.L,142,b.title,23,ink,True)
    context='  /  '.join(x for x in (meta['full'],meta['region']) if x)
    b.label(f.L,188,f.shorten(context,288,11.5),11.5,ink)
    tag=' / '.join(v for v in [str(meta['level'])+'F' if meta['level'] else '',
            '约 '+meta['area']+'㎡' if meta['area'] else '',('桌球棋牌选址' if meta.get('chess') else '桌球选址') if meta['cue'] else '商业选址'] if v)
    b.label(f.R,188,f.shorten(tag,179,12,True),12,accent,True,'right')
    if variant=='plan':plan_view(b,meta,paper,ink,accent,field)
    else:floors(b,meta,paper,ink,accent,field,variant)
    b.label(f.L,614,'空间示意，非实测图',9.8,ink)
    b.label(f.R,614,'%d 道原问    /    %d 份首答'%(len(d['groups']),len(d['first'])),10.3,ink,True,'right')
    b.rect(f.L,638,f.SPAN,.8,ink)
    b.label(f.L,656,f.shorten(b.subtitle,f.SPAN,17.5,True),17.5,ink,True)
    b.map_links=[]
    groups=d['groups']
    step=max(1,math.ceil(len(groups)/54))
    bins=[groups[i:i+step] for i in range(0,len(groups),step)]
    pitch=f.SPAN/len(bins)
    for i,chunk in enumerate(bins):
        x=f.L+i*pitch
        rows=[row for g in chunk for row in g]
        ratio=sum(r['hit'] for r in rows)/len(rows)
        b.rect(x,702,pitch*.7,31,mix(paper,ink,.17))
        b.rect(x,733-31*ratio,pitch*.7,31*ratio,accent)
        if i%max(1,math.ceil(len(bins)/9))==0:b.label(x,740,'%02d'%(i*step+1),8.7,ink)
        b.map_links.append(((x,699,x+pitch,758),chunk[0][0]['qid']))
    b.label(f.L,780,'按附录题序排列，色柱高度表示写出品牌全名的首答占比。'+('每组最多 %d 题。'%step if step>1 else ''),10.3,ink)
    b.page('阅读目录')
