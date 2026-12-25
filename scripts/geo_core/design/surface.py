"""Compile a brand-specific continuous coordinate field. No model-written drawing code."""
import math
import re
from ..layout import folio as f
from . import marks
from ..study import checked,digest

DEFAULT=('155F70','AD573B','5F527D','437B68')
WHITE='FFFFFF'
TAU=math.tau


def tint(c,k):
    return marks.paint(c+':'+str(k),[],0,0)


def validate(obj,brief):
    errors={}
    colors=obj.get('palette')
    if not (isinstance(colors,list) and len(colors)==4 and
            all(isinstance(c,str) and marks.HEX.fullmatch(c.lstrip('#')) for c in colors)):
        colors=DEFAULT
        errors['palette']='调色板格式'
    palette=[]
    for color in colors:
        rgb=bytes.fromhex(color.lstrip('#'))
        brightness=sum(v*w for v,w in zip(rgb,(.299,.587,.114)))
        palette.append(''.join('%02X'%round(v*min(1,129/max(1,brightness))) for v in rgb))
    projection='orbit' if obj.get('projection')=='orbit' else 'flow'
    result=dict(projection=projection,palette=palette,chapters={},fallback=errors,
                motif=str(obj.get('motif',''))[:60])
    for key in ('profile','grain'):
        try:
            expr=obj[key]
            fn=marks.expression(expr)
            test=[fn(dict(z=i/32,u=.5)) for i in range(33)]
            if max(test)-min(test)<.18 and re.search(r'\bz\b',expr):
                # A frequency expressed in turns can otherwise collapse into a flat line.
                expr=re.sub(r'\bz\b','(360*z)',expr)
                fn=marks.expression(expr)
                result.setdefault('turns',[]).append(key)
            for u in (0,.25,.5,.75,1):
                vals=[fn(dict(z=i/180,u=u)) for i in range(181)]
                checked(max(vals)-min(vals)>.22 and max(map(abs,vals))<4,'轮廓缺少变化或越界')
                checked(max(abs(b-a) for a,b in zip(vals,vals[1:]))<.8,'轮廓跳变')
            result[key]=expr
        except (KeyError,TypeError,ValueError,SyntaxError,ArithmeticError,RecursionError):
            errors[key]='曲线不可用，采用连续波形'
            phase=int(digest(brief['brand'])[:4],16)%360
            result[key]=('0.7*sin(720*z+%d+60*u)+0.3*cos(1080*z)'%phase
                         if key=='profile' else 'cos(1800*z+150*u)')
    chapters=obj.get('chapters')
    if isinstance(chapters,dict):
        for key,(_,words) in brief['chapters'].items():
            proposed=chapters.get(key)
            if isinstance(proposed,list):
                result['chapters'][key]=list(dict.fromkeys(w for w in proposed if w in words))
    try:
        curves(result,12)
    except (KeyError,ValueError,ArithmeticError,TypeError):
        errors['sampling']='采样越界'
        result.update(profile='sin(720*z+40*u)',grain='cos(1440*z+30*u)')
    return result


def curves(art,count):
    """Sample once, then interpolate. Limit the derivative across tracks, not along them."""
    orbit=art['projection']=='orbit'
    samples=240 if orbit else 170
    profile,grain=(marks.expression(art[k]) for k in ('profile','grain'))
    tracks=[[] for i in range(count)]
    for j in range(samples+1):
        z=j/samples
        previous=None
        for i,line in enumerate(tracks):
            u=i/(count-1)
            env=dict(z=z,u=u)
            value=profile(env)
            ripple=grain(env)
            amp=18 if orbit else 39
            shift=amp*math.tanh(value)
            if previous is not None:
                limit=1.15 if orbit else 3.6
                shift=min(previous+limit,max(previous-limit,shift))
            previous=shift
            band=i//3
            if orbit:
                angle=math.radians(-88+356*z)
                radius=152-i*7.6-band*5+shift*(1-.64*u)
                x=f.W/2+radius*math.cos(angle)
                y=373+radius*math.sin(angle)
            else:
                x=f.L+8+z*(f.SPAN-16)
                y=248+i*17.6+band*13+shift*.82
            line.append((x,y,math.tanh(ripple)))
    return tracks


def draw(b,art,groups,qs,data):
    tracks=[t for g in groups for t in g['tracks']]
    longest=max(t['size'] for t in tracks)
    orbit=art['projection']=='orbit'
    paths=curves(art,len(tracks))
    colors=art['palette']
    # Contours interpolate only within the same question. Their endpoints are measured tracks.
    for i,path in enumerate(paths):
        c=colors[i//3]
        length=tracks[i]['size']/longest
        if i%3!=2:
            n=(4 if orbit else 9)+round(length*(3 if orbit else 6))
            for j in range(1,n):
                t=j/n
                contour=[]
                for (x,y,r),(a,d,_) in zip(path,paths[i+1]):
                    v=t+.24*math.sin(math.pi*t)*r
                    contour.append((x+(a-x)*v,y+(d-y)*v,.31+.19*abs(r)))
                stroke(b,contour,tint(c,.19+.37*t))
        # Fine contour lines on the edges separate the four material samples.
        if i%3!=1:
            sign=-1 if i%3==0 else 1
            for j in range(1,5 if orbit else 10):
                contour=[]
                for (x,y,r),(a,d,_) in zip(path,paths[i-sign]):
                    v=(.26+j*(.095 if orbit else .055))*(1+.28*r)
                    contour.append((x+(x-a)*v,y+(y-d)*v,.38))
                stroke(b,contour,tint(c,.48-j*(.075 if orbit else .038)))
    pins=[]
    for i,(path,t) in enumerate(zip(paths,tracks)):
        c=colors[i//3]
        width=.85+(4.2 if orbit else 6.3)*t['size']/longest
        stroke(b,[(x,y,width+1.25) for x,y,r in path],WHITE)
        stroke(b,[(x,y,width) for x,y,r in path],c)
        for offset in t['hits']:
            pos=offset*(len(path)-1)/t['size']
            k=int(pos)
            (x,y,_),(a,d,_)=path[k:k+2]
            pins.append((x+(a-x)*(pos-k),y+(d-y)*(pos-k)))
    # Keep one anchor per occurrence. A displaced pin has a leader back to its exact position.
    occupied=set()
    for x,y in pins:
        for dx,dy in OFFSETS:
            a,d=x+dx,y+dy
            cell=(round(a/6),round(d/6))
            if f.L+3<a<f.R-3 and 191<d<553 and cell not in occupied:
                break
        else:
            a,d=x,y
        occupied.add(cell)
        if (a,d)!=(x,y):
            marks.line(b,x,y,a,d,.58,f.INK)
        b.arc(a,d,3.65,3.65,0,TAU,WHITE)
        b.arc(a,d,2.55,2.55,0,TAU,f.INK)
    hits=sum(bool(t['hits']) for t in tracks)
    if orbit:
        b.label(f.W/2,354,'%d / %d'%(hits,len(tracks)),15,f.INK,True,'center')
        b.label(f.W/2,375,'提及全名',9,f.GRAY,False,'center')
    # One triplet per question in manifest order. These are counts, not a market share.
    for i,q in enumerate(qs):
        for k,model in enumerate('ABC'):
            color=colors[0] if data[q['id']+model]['hit'] else 'DADFE0'
            if orbit:
                angle=TAU*i/len(qs)-TAU/4
                a=angle+(.021 if i%5==0 else .009)
                b.arc(f.W/2,373,184-k*3.65,2.85,a,angle+TAU/len(qs)-.009,color)
            else:
                step=(f.SPAN-16)/len(qs)
                b.rect(f.L+8+i*step,543+k*4.2,step-(3 if i%5==4 else 1.2),3.1,color)
    for i,g in enumerate(groups):
        x=f.L+247*(i%2)
        y=570+23*(i//2)
        b.rect(x,y+1,3,12,colors[i])
        b.label(x+9,y,f.shorten(g['label'],167,10,True),10,f.INK,True)
        b.label(x+221,y,'%d / 3'%sum(bool(t['hits']) for t in g['tracks']),10,colors[i],True,'right')
    b.y=614
    direction='从外到内分组，自顶部顺时针' if orbit else '从上到下分组，从左到右'
    count=sum(r['hit'] for r in data.values() if not r['repeat'])
    b.note('四题'+direction+'读。线宽表示篇幅，墨点标出全名位置。'+('外环从顶部顺时针' if orbit else '下沿从左向右')+
           '为 S01 至 S40，深色为提及（%d / 120）。每题依次为 DeepSeek、千问、豆包。点题名看分析。'%count)


OFFSETS=sorted(((i*6,j*6) for i in range(-4,5) for j in range(-4,5)),key=lambda p:math.hypot(*p))


def stroke(b,coords,color):
    xy=marks.outline(coords,16)
    b.polygon(list(zip(xy[::2],xy[1::2])),color)
