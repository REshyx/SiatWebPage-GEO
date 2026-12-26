"""Bounded, data-bound vector layers. Never execute model output as code."""
import ast
import math
import operator
import re
from ..layout import folio
from ..study import checked

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
FUNCTIONS={'cos':lambda x:math.cos(math.radians(x)),'sin':lambda x:math.sin(math.radians(x)),
           'sqrt':math.sqrt,'min':min,'max':max,'abs':abs}
NAMED={'paper':'FFFFFF','ink':'223733','mist':'EBEEEB'}
ARITY={'dot':3,'ring':4,'arc':6,'trace':3,'path':3,'curve':9,'rect':4,'line':5}
HEX=re.compile('[0-9A-Fa-f]{6}')


def number(v,limit=100000):
    checked(type(v) in (int,float) and abs(v)<=limit,'坐标越界')
    return v


def expression(raw,functions=None,*,intermediate=100000):
    if type(raw)!=str:
        val=number(raw)
        return lambda _:val
    checked(0<len(raw)<=180 and re.fullmatch(r'[\w\s+*/().,-]+',raw),'非法坐标')
    tree=ast.parse(raw.strip(),mode='eval')
    checked(sum(1 for _ in ast.walk(tree))<=85,'表达式过长')
    def visit(node):
        if type(node)==ast.Name:
            return lambda d:number(d[node.id])
        if type(node)==ast.Constant:
            return expression(number(node.value))
        if type(node)==ast.UnaryOp and type(node.op)==ast.USub:
            fn=visit(node.operand)
            return lambda d:-fn(d)
        if type(node)==ast.BinOp and type(node.op) in OPS:
            a,b,op=visit(node.left),visit(node.right),OPS[type(node.op)]
            return lambda d:number(op(a(d),b(d)),intermediate)
        if type(node)==ast.Call and type(node.func)==ast.Name and not node.keywords:
            fn=(functions or FUNCTIONS)[node.func.id]
            args=[visit(v) for v in node.args]
            return lambda d:number(fn(*(arg(d) for arg in args)),intermediate)
        raise ValueError('不支持该计算')
    return visit(tree.body)


def paint(raw,palette,group,point):
    key,_,level=raw.partition(':')
    if key in ('C','M'):
        color=palette[(group if key=='C' else point)%len(palette)]
    elif re.fullmatch('P[0-3]',key):
        color=palette[int(key[1])]
    else:
        color=NAMED.get(key,key.lstrip('#'))
    checked(HEX.fullmatch(color),'无效颜色')
    amount=float(level or 1)
    checked(0<=amount<=1,'着色比例错误')
    return ''.join('%02X'%round(255-(255-int(color[i:i+2],16))*amount) for i in (0,2,4))


def instances(source,r):
    if source in ('row','once'):
        yield {}
        return
    if source=='point':
        points=r['points']
    else:
        checked(type(source)==int and 2<=source<=48,'图元重复上限')
        points=[{}]*source
    m=len(points)
    checked(m<=500,'标记过密')
    for j,p in enumerate(points):
        yield dict(p,j=j,m=m,t=j/max(1,m-1))


def outline(samples,limit):
    front,back=[],[]
    for j,(x,y,weight) in enumerate(samples):
        checked(0<=weight<=limit,'路径宽度错误')
        a=samples[max(0,j-1)]
        b=samples[min(len(samples)-1,j+1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        factor=weight/(2*max(.0001,math.hypot(dx,dy)))
        u,v=-dy*factor,dx*factor
        front.extend((x+u,y+v))
        back.append((x-u,y-v))
    return front+[n for pair in reversed(back) for n in pair]


def separate_closed_tracks(traces,rows,ops):
    """Detect coincident circles even when phase or winding differs."""
    # Standard volumes have four groups of three. Circular paths can wind
    # twice or intersect even when each answer has its own radius.
    grouped=(len(traces)==12 and len({r['color'] for r in rows})==4 and
             all(isinstance(r['values'].get('a'),(int,float)) and 0<=r['values']['a']<=1 for r in rows))
    if not grouped and not 2<=len(traces)<=11:
        return False
    radii=[]
    for _,coords,_,_ in traces:
        rr=[math.hypot(x-180,y-180) for x,y,_ in coords]
        if grouped and max(rr)-min(rr)>1:
            return False
        radii.extend(rr)
        if math.dist(coords[0][:2],coords[-1][:2])>1:
            return False
        if max(x for x,y,_ in coords)-min(x for x,y,_ in coords)<100:
            return False
    if not grouped and max(radii)-min(radii)>1:
        return False
    # Move coincident strokes to independent lanes. Preserve each stroke's
    # color and data-driven width. Give all tracks a common starting point.
    colors=[]
    for _,_,_,args in traces:
        for pos in range(len(ops)-1,-1,-1):
            if ops[pos][2] is args:
                colors.append(ops.pop(pos)[1])
                break
    checked(len(colors)==len(rows),'未能定位重叠轨道')
    gaps=sum(a['color']!=b['color'] for a,b in zip(rows,rows[1:]))
    pitch=(164-52)/(len(rows)-1+.65*gaps)
    r=164
    for i,coords,_,_ in traces:
        if i:
            r-=pitch*(1+.65*(rows[i]['color']!=rows[i-1]['color']))
        def at(z):
            a=math.radians(-87+354*z)
            return (180+r*math.cos(a),180+r*math.sin(a))
        weights=[v[2] for v in coords]
        if grouped:
            # The normalized lanes use width alone to compare response lengths.
            weights=[1.25+4.6*rows[i]['values']['a']]
        checked(max(weights)<pitch*.8,'环形轨道过宽')
        coords[:]=[(*at(j/240),weights[round((len(weights)-1)*j/240)]) for j in range(241)]
        ops.append(('arc',NAMED['paper'],[180,180,r,-88,268,7.8 if grouped else 9]))
        ops.append(('poly',colors[i],outline(coords,360)))
        for j in range(1,10):
            a=-87+35.4*j
            ops.append(('arc',NAMED['paper'],[180,180,r,a-24/r,a+24/r,7.8 if grouped else 9]))
    return True


def compile_scene(plan,rows,palette,cover=False):
    w,h=(360,360) if cover else (plan['width'],plan['height'])
    checked(type(w)==int and type(h)==int and 50<=w<=480 and 12<=h<=360,'画布尺寸')
    guide=plan['guide']
    checked(isinstance(guide,str) and 2<=len(guide)<=100 and not re.search(r'[<>{}\n]|https?://',guide),'图例无效')
    layers=plan['layers']
    checked(isinstance(layers,list) and 1<=len(layers)<=18,'图层数错误')
    shared=cover or plan.get('shared') is True
    operations=[[] for _ in range(1 if shared else len(rows))]
    count=0
    vertices=0
    anchors=[[] for _ in rows]
    columns={}
    separated=False
    traces=[]
    bound=set()
    for source,kind,hue,*params in layers:
        checked((kind=='poly' and 6<=len(params)<=24 and len(params)%2==0)
                or len(params)==ARITY.get(kind),'图元参数数目不符 '+str(kind))
        expr=[expression(z) for z in params]
        for i,row in enumerate(rows):
            if source=='once' and i and shared:
                break
            for point in instances(source,row):
                count+=12 if kind=='curve' else 1
                checked(count<=6500,'图元数过多')
                env=dict(row['values'],i=i,n=len(rows),w=w,h=h,**point)
                if kind in ('path','trace'):
                    if kind=='trace':
                        checked(source=='row','trace 使用 row')
                        if cover:
                            checked(any(re.search(r'\ba\b',str(x)) for x in params),'轨迹未使用篇幅')
                    # Sample a parametric stroke. Its thickness can vary along the path.
                    samples=90 if cover or shared else 48
                    vertices+=samples*2
                    checked(vertices<=120000,'路径采样过多')
                    coords=[]
                    for step in range(samples+1):
                        env['z']=step/samples
                        coords.append([fn(env) for fn in expr])
                    args=outline(coords,max(w,h))
                    if kind=='trace':
                        traces.append((i,coords,row['points'],args))
                else:
                    args=[fn(env) for fn in expr]
                color=paint(hue,palette,row['color'],point.get('color',row['color']))
                if source!='once':
                    bound.update(re.findall('[a-zA-Z]+',' '.join(map(str,params))))
                    if source=='point':
                        bound.add('point')
                if kind in ('ring','arc','dot'):
                    x,y,r=args[:3]
                    checked(0<=r<=max(w,h),'半径不可用')
                    vertices+=int(math.pi*(r+(args[-1]/2 if kind!='dot' else 0))*2)+8
                    checked(vertices<=120000,'圆弧过多')
                    if kind=='arc':
                        checked(abs(args[4]-args[3])<=361,'圆弧过长')
                if kind in ('curve','line','ring','arc'):
                    checked(0<=args[-1]<=max(w,h),'笔画过宽')
                if kind=='rect':
                    checked(min(args[2:])>=0,'矩形尺寸错误')
                checked(all(abs(v)<=2000 for v in args),'坐标太大')
                if kind in ('dot','ring') and source in ('point','row'):
                    anchors[i].append(args[1])
                    if source=='point' and 'u' in point:
                        columns.setdefault(point['color'],set()).add(round(args[0],3))
                operations[0 if shared else i].append(('poly' if kind in ('path','trace') else kind,color,args))
    if traces:
        checked(len(traces)==len(rows),'每行只允许一条主轨')
        if cover:
            separated=separate_closed_tracks(traces,rows,operations[0])
        traces=[(i,line,pins) for i,line,pins,_ in traces]
        checked(sum(len(pins) for _,_,pins in traces)<=500,'标记过密')
        checked(len({tuple((round(x,2),round(y,2)) for x,y,_ in line) for _,line,_ in traces})==len(rows) or not shared,'轨道重合')
        occupied=[]
        for i,coords,points in traces:
            ops=operations[0 if shared else i]
            if not shared:
                occupied=[]
            for pin in points:
                pos=pin['p']*(len(coords)-1)
                j=min(int(pos),len(coords)-2)
                a,b=coords[j:j+2]
                x,y=[u+(v-u)*(pos-j) for u,v in zip(a,b)][:2]
                dx,dy=b[0]-a[0],b[1]-a[1]
                norm=max(.00001,math.hypot(dx,dy))
                for dist in [0,8,-8,16,-16]:
                    px,py=x+dy*dist/norm,y-dx*dist/norm
                    if all(math.hypot(px-ox,py-oy)>7.4 for ox,oy in occupied):
                        break
                occupied.append((px,py))
                if dist:
                    ops.append(('line',NAMED['ink'],[x,y,px,py,.75]))
                ops.extend([('dot',NAMED['paper'],[px,py,4]),('dot',NAMED['ink'],[px,py,2.8])])
        bound.add('p')
    checked(bound,'图层未绑定数据')
    if cover:
        checked(traces,'缺少主轨道')
        for axis in ('k','g'):
            if len({r['values'].get(axis) for r in rows})>1:
                checked({'i',axis} & bound,'封面未区分各份回答')
    if cover and any(r['points'] for r in rows):
        checked('p' in bound,'品牌标记未使用出现位置')
    # Uniform fit keeps the artist's coordinate system and all marks inside the assigned box.
    bounds=[0,0,w,h]
    for ops in operations:
        for kind,color,args in ops:
            if kind in ('ring','arc','dot'):
                x,y,r=args[:3]
                if kind!='dot':
                    r+=args[-1]/2
                coords=[x-r,y-r,x+r,y+r]
            elif kind=='rect':
                x,y,a,b=args
                coords=[x,y,x+a,y+b]
            else:
                coords=args if kind=='poly' else args[:-1]
            pad=args[-1]/2 if kind in ('line','curve') else 0
            bounds=[min(bounds[0],min(coords[::2])-pad),min(bounds[1],min(coords[1::2])-pad),
                    max(bounds[2],max(coords[::2])+pad),max(bounds[3],max(coords[1::2])+pad)]
    checked(bounds[2]-bounds[0]<w*1.55 and bounds[3]-bounds[1]<h*1.8,'超出绘图范围')
    centers=[(min(a)+max(a))/2 if a else None for a in anchors]
    return dict(shared=shared,separated=separated,centers=centers,columns=columns,traces=traces,ops=operations,box=bounds,guide=guide,width=w,height=h,bound=sorted(bound))


def line(b,x,y,x1,y1,width,color):
    dx,dy=x1-x,y1-y
    k=width/(2*max(.0001,math.hypot(dx,dy)))
    u,v=-dy*k,dx*k
    b.polygon([(x+u,y+v),(x1+u,y1+v),(x1-u,y1-v),(x-u,y-v)],color)


def fit(scene,left,top,width,height):
    x0,y0,x1,y1=scene['box']
    scale=min(width/(x1-x0),height/(y1-y0))
    left+=(width-scale*(x1+x0))/2
    top+=(height-scale*(y1+y0))/2
    return left,top,scale


def draw(b,scene,i,left,top,width,height):
    left,top,scale=fit(scene,left,top,width,height)
    for kind,color,values in scene['ops'][i]:
        if kind in ('dot','ring','arc'):
            x,y,r=values[:3]
            a,z=(values[3:5] if kind=='arc' else (0,360))
            thick=values[-1] if kind!='dot' else r
            outer=r if kind=='dot' else r+thick/2
            if thick and r and a!=z:
                b.arc(left+x*scale,top+y*scale,outer*scale,min(outer,thick)*scale,
                      math.radians(a),math.radians(z),color)
        elif kind=='rect':
            x,y,w,h=values
            b.rect(left+x*scale,top+y*scale,w*scale,h*scale,color)
        else:
            pts=[(left+x*scale,top+y*scale) for x,y in zip(values[::2],values[1::2])]
            if kind=='poly':
                b.polygon(pts,color)
                continue
            thickness=values[-1]*scale
            if kind=='line':
                line(b,*pts[0],*pts[1],thickness,color)
                continue
            previous=pts[0]
            for k in range(1,37):
                u=k/36
                v=1-u
                weights=(v**3,3*v*v*u,3*v*u*u,u**3)
                cur=tuple(sum(p[j]*t for p,t in zip(pts,weights)) for j in (0,1))
                line(b,*previous,*cur,thickness,color)
                previous=cur
