"""Continuous model-authored surfaces. Only bounded arithmetic, no scripts or external assets."""
import math
from . import marks, report_colors, generative
from .book_graphics import mix,dot
from .brand_cover import line
from ..layout.folio import W
from ..study import checked

PROTOCOL='surface-v1'


def unit(v):
    checked(type(v) in (float,int) and 0<=v<=1,'参数须在零到一之间')
    return v


def layer(raw):
    checked(isinstance(raw,dict),'缺少曲面')
    # Normalise only single colour indices sometimes emitted as JSON strings.
    if type(raw.get('colors')) is list:
        raw=dict(raw,colors=[int(c) if type(c) is str and c in ('0','1','2','3','4','5') else c
                             for c in raw['colors']])
    if 'fn' in raw:return generative.layer(raw)
    colors=raw['colors']
    checked(type(colors) is list and 1<=len(colors)<=40 and
            all(type(i) is int and 0<=i<6 for i in colors),'色阶无效')
    count=raw.get('lines',0)
    fill=unit(raw['fill'])
    checked(type(count) is int and 0<=count<=90 and (fill or count),'检查填色与线数')
    fields={k:raw[k] for k in ('a','b','r','h','x','y') if k in raw}
    checked('x' in fields and 'y' in fields,'曲面缺少坐标')
    return dict(fields,colors=colors,fill=fill,lines=count)


def plate(raw):
    layers=raw['layers']
    checked(type(layers) is list and 1<=len(layers)<=6,'曲面层数应为一至六')
    data=raw['data']
    checked(isinstance(data,dict) and data.get('mode') in ('rim','base','seam','step'),'缺少观测读法')
    idx=data.get('layer',0) if data['mode']=='seam' else 0
    checked(type(idx) is int and 0<=idx<len(layers),'数据线缺少对应曲面')
    return dict(layers=[layer(row) for row in layers],data=dict(mode=data['mode'],layer=idx,
                u=unit(data.get('u',.5)) if data['mode']=='seam' else .5),
                rationale=report_colors.clean(raw.get('rationale'),520))


def curve(spec):
    # Only the existing whitelisted arithmetic interpreter sees expressions.
    funcs=[(k,marks.expression(spec[k])) for k in ('a','b','r','h','x','y') if k in spec]
    def sample(u,steps):
        path=[]
        for i in range(steps+1):
            env=dict(t=i/steps,u=u)
            for k,fn in funcs:env[k]=fn(env)
            path.append((env['x'],env['y']))
        return path
    return sample


def mesh(item,styles=None):
    surfaces=[]
    by_layer=[]
    for spec in item['layers']:
        if 'fn' in spec:
            paths,track,style=generative.geometry(spec,item['data']['u'])
            surfaces.append(paths)
            if styles is not None:styles.append(style)
            by_layer.append(lambda u,n,path=track:path)
            continue
        if styles is not None:styles.append(None)
        fn=curve(spec)
        by_layer.append(fn)
        n=max(40 if spec['fill'] else 2,spec['lines']-1)
        paths=[fn(i/n,132) for i in range(n+1)]
        surfaces.append(paths)
    cloud=[p for paths in surfaces for row in paths for p in row]
    xs,ys=zip(*cloud)
    w,h=max(xs)-min(xs),max(ys)-min(ys)
    checked(min(w,h)>.01 and max(w,h)<=20*min(w,h),'图形缺少二维轮廓')
    for spec,rows in zip(item['layers'],surfaces):
        if 'fn' in spec:continue
        checked(max(math.dist(p,q) for row in rows for p,q in zip(row,row[1:]))<.36*max(w,h),'曲面存在跳变')
    d=item['data']
    seam=by_layer[d['layer']](d['u'],180) if d['mode']=='seam' else []
    return surfaces,seam,((max(xs)+min(xs))/2,(max(ys)+min(ys))/2,w,h)


def validate(raw):
    try:
        result=plate(raw)
        mesh(result)
        return result
    except (SyntaxError,RecursionError,KeyError,ValueError,ArithmeticError,IndexError,TypeError) as exc:
        raise ValueError('曲面参数无效 '+str(exc)[:45]) from exc


def position(item,n,adjust=None,styles=None):
    from .vector_plate import hull,stations,distance
    data=item['data']
    surfaces,seam,(cx,cy,w,h)=mesh(item,styles)
    mode='rim' if adjust=='space' and data['mode']=='seam' else data['mode']
    for choice in dict.fromkeys([mode,'rim','base']):
        width,height,mid={'rim':(397,286,380),'base':(455,292,354),'step':(455,292,354),'seam':(454,340,381)}[choice]
        scale=min(width/w,height/h)
        if choice in ('base','step'):
            mid=min(389,482-h*scale/2)
            baseline=mid+h*scale/2+62
        def fit(x,y):return W/2+(x-cx)*scale,mid+(y-cy)*scale
        if choice=='seam':
            path=[fit(*p) for p in seam]
            if any(not 54<x<W-54 or not 196<y<564 for x,y in path):continue
        elif choice=='rim':
            path=hull([fit(*p) for rows in surfaces for row in rows for p in row],14)
        else:
            path=[(W/2-225,baseline),(W/2+225,baseline)]
        pts=stations(path,n)
        if pts and distance(pts)>=9.5:break
    checked(pts and distance(pts)>=9.5,'可用数据线间距不足')
    return [[list(fit(*p) for p in row) for row in rows] for rows in surfaces],choice,path,pts


def ramp(colors,u):
    p=(len(colors)-1)*u
    i=int(p)
    return mix(colors[i],colors[min(len(colors)-1,i+1)],p-i)


def paint(b,spec,rows,sw,paper,adjust):
    from .industry_plate import stroke
    colors=[sw[i] for i in spec['colors']]
    n=len(rows)-1
    strength=spec['fill']
    if strength and len(set(colors))==1:
        # A single perimeter avoids seams in opaque masks and constant-colour strips.
        rim=rows[0]+[r[-1] for r in rows[1:-1]]+rows[-1][::-1]+[r[0] for r in rows[-2:0:-1]]
        b.polygon(rim,mix(paper,colors[0],strength))
    elif strength:
        for i,(lo,hi) in enumerate(zip(rows,rows[1:])):
            u=(i+.5)/n
            col=mix(paper,ramp(colors,u),strength)
            b.polygon(lo+hi[::-1],col)
            # Suppress hairline seams at adjoining vector facets in PDF viewers.
            if i:stroke(b,lo,.44,col)
    count=spec['lines']
    weight={'thin':.76,'bold':1.26}.get(adjust,1)
    for j in range(count):
        u=j/(count-1) if count>1 else .5
        pts=rows[round(u*n)]
        color=ramp(colors,u)
        # The darker side of a fold gains mass. Highlights are paper showing through.
        edge=j in (0,count-1)
        ink=mix(paper,color,.92 if edge else .67+.23*math.cos(math.pi*2*u))
        if strength>.65 and not edge:ink=mix(color,paper,.45)
        stroke(b,pts,weight*(1.12 if edge else .59),ink)


def draw(b,d,art):
    from .industry_plate import observations,stroke
    from .vector_plate import distance
    item=art['plates'][art['edition']]
    step,bins=observations(d)
    adjust=art.get('adjustment')
    styles=[]
    surfaces,mode,path,pts=position(item,len(bins),adjust,styles)
    paper=art['coverColors']['paper']
    ink=art['coverColors']['ink']
    palette=(art.get('colorway') or {}).get('colors') or art['palette']
    sw=list(palette)+[paper,ink]
    for spec,rows,style in zip(item['layers'],surfaces,styles):
        if style is None:paint(b,spec,rows,sw,paper,adjust)
        else:generative.paint(b,spec,rows,sw,paper,adjust,style)
    b.cover_mode=mode
    primary,accent=[report_colors.readable(c,paper,4.5) for c in palette[:2]]
    top=max(1,max(v for _,v,_ in bins))
    gap=distance(pts)
    if mode=='seam':stroke(b,path,2.7,paper)
    stroke(b,path,.78,mix(paper,ink,.48))
    plotted=mode=='step' or (mode=='base' and any(styles))
    if plotted:
        from .plot_geometry import baseline
        shapes=baseline(pts,[41*v/top for _,v,_ in bins],mode)
        if mode=='step':
            b.polygon(shapes[0],mix(paper,primary,.19))
            stroke(b,shapes[0],.93,primary)
        else:
            for shape,(_,value,yes) in zip(shapes,bins):
                if value:b.polygon(shape,mix(paper,accent if yes else primary,.83))
    # Both native bars and plotted shapes use the same linear scale.
    if mode in ('base','step'):
        unit=' 个' if d['plan'] else ' 字'
        for dy,label in [(0,'0'),(41,('%g'%round(top,1))+unit)]:
            b.label(61,pts[0][1]-dy-5,label,8.5,ink,False,'right')
    marks=[]
    for i,((x,y),(qid,v,yes)) in enumerate(zip(pts,bins)):
        col=accent if yes else primary
        if mode!='seam':
            if mode in ('base','step') or len(pts)<3:
                dx,dy=0,-1
            else:
                a,c=pts[i-1]
                e,f=pts[(i+1)%len(pts)]
                dx,dy=f-c,a-e
            # The last tick is the last displayed question or bin start.
            # Drop its nearest regular neighbour when one interval is too narrow.
            if mode in ('base','step') and (not i or i==len(bins)-1 or ((i+1)%5==0 and i<len(bins)-2)):
                b.label(x,y+9,'%02d'%(i*step+1),9,ink,False,'center')
            size=(41 if mode in ('base','step') else 23)*v/top/max(.001,math.hypot(dx,dy))
            tip=x+dx*size,y+dy*size
            if v and not plotted:line(b,(x,y),tip,min(7 if mode in ('base','step') else 5,gap*.48),mix(paper,col,.86))
            x,y=tip
        marks.append((x,y,qid,col,yes,v))
    spacing=distance([(x,y) for x,y,*_ in marks])
    checked(spacing>=7.5,'观测标记相交')
    for i,(x,y,qid,col,yes,v) in enumerate(marks):
        r=math.sqrt(4+(min(.36*spacing,4.9)**2-4)*v/top) if mode=='seam' else min(.36*spacing,3.8 if mode in ('base','step') else 2.9)
        dot(b,x,y,r+1.1,paper)
        dot(b,x,y,r,col)
        if not yes:dot(b,x,y,r-1.12,paper)
        if not i:b.arc(x,y,r+2.3,.82,0,math.tau,ink)
        hit=min(8,spacing*.48)
        b.map_links.append(((x-hit,y-hit,x+hit,y+hit),qid))
    if mode=='rim':return '从圈标沿外缘顺时针读，柱长'
    if mode=='step':return '下标为附录题序，从左向右读。阶梯高度'
    if mode=='base':return '下标为附录题序，从左向右读。柱长'
    dx,dy=(pts[1][j]-pts[0][j] for j in (0,1)) if len(pts)>1 else (1,0)
    direction=('右' if dx>0 else '左') if abs(dx)>=abs(dy) else ('下' if dy>0 else '上')
    return '从圈标沿线向'+direction+'读，点面积扣除基础圆后'
