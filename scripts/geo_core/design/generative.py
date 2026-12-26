"""Deterministic drawing functions. Inputs are bounded numbers, never user code or project text."""
import math
from math import sin, cos, tau, exp
from ..study import checked
from .book_graphics import mix

COUNTS=dict(orbit=3, rotor=10, ridge=3, loom=3, braid=3, arcade=7,
            terrace=5, fan=6, sieve=15, contour=15, disc=2)


def number(v,lo,hi):
    checked(type(v) in (int,float) and lo<=v<=hi,'绘图参数超出范围')
    return v


def layer(raw):
    fn=raw['fn']
    checked(isinstance(fn,str) and fn in COUNTS,'未知绘图函数')
    checked(set(raw)<=set('fn box colors count phase turn depth focus strength wave'.split()),'请只使用函数约定的参数')
    box=raw.get('box',[0,0,480,340])
    checked(type(box) is list and len(box)==4,'box 需要四项')
    box=[number(x,-4096 if i<2 else .01,4096) for i,x in enumerate(box)]
    colors=raw['colors']
    checked(type(colors) is list and 1<=len(colors)<=8 and all(type(i) is int and 0<=i<=5 for i in colors),'色号无效')
    count=raw.get('count',COUNTS[fn])
    checked(type(count) is int and 2<=count<=24,'count 需要2至24的整数')
    return dict(fn=fn,box=box,colors=colors,count=count,
                **{k:number(raw.get(k,0),-3600,3600) for k in ('turn','phase')},
                **{k:number(raw.get(k,v),0,1) for k,v in
                   [('depth',.65),('wave',.6),('focus',.5),('strength',1)]})


def circle(x,y,r,n=48):
    return [(x+r*cos(tau*i/n),y+r*sin(tau*i/n)) for i in range(n+1)]


class Drawing:
    """Coordinates in a local unit square. Map paths to the requested rotated box."""
    def __init__(self,s):
        self.n=s['count']
        self.f=s['focus']
        self.d=s['depth']
        self.w=s['wave']
        self.p=math.radians(s['phase'])
        self.shapes=[]
        self.trace=lambda u:[(0,u),(1,u)]

    def mark(self,path,t=.5,width=0,opacity=1):
        self.shapes.append((path,t,width,opacity))

    def slab(self,x,y,w,h,t,opacity=1):
        self.mark([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],t,0,opacity)

    def orbit(self):
        # Generalised 95-section strategy press orbit.
        def path(u):
            ps=[]
            for i in range(241):
                a=i*tau/240
                r=.09+.21*self.f+(.31-.21*self.f)*u
                r+=self.w*(.05+.085*sin(math.pi*u))*sin(self.n*a+6.15*self.d*u+self.p)
                r+=.037*self.w*cos((self.n+2)*a+4*u-self.p)
                ps.append((.5+r*cos(a),.5+r*sin(a)))
            return ps
        self.trace=path
        for j in range(95):
            u=j/94
            self.mark(path(u),.97-.92*u if j%12 else 1,1.06+.22*cos(6*u),.94 if j%12 else 1)

    def rotor(self):
        def path(u):
            r=.06+.24*self.f+(.43-.24*self.f)*u
            a=self.p-.5*math.pi
            span=tau*(.39+.54*self.d-.23*self.w*(1-u))
            return [(.5+r*cos(a+span*i/180),.5+r*sin(a+span*i/180)) for i in range(181)]
        self.trace=path
        for j in range(self.n):
            a=path(j/self.n)
            b=path((j+.79)/self.n)
            for k in range(0,180,10):
                self.mark(a[k:k+10]+b[k:k+10][::-1],(j+.2)/self.n,0,.45+.53*k/180)

    def ridge(self):
        # The V5 peaks, with movable central massif and phase-controlled fine relief.
        def path(u):
            ps=[]
            for i in range(201):
                z=i/200
                peak=127*exp(-100*(z-.16-.72*self.f)**2)+77*exp(-64*(z-.27)**2)+52*exp(-180*(z-.49)**2)
                peak+=self.w*(27*sin(z*28+9*u+self.p)+13*sin(z*59+21*u)+7*sin(z*110+14*u))
                y=(80+131*self.d)*u-(1-u)**1.35*peak
                y+=self.w*(35*sin(10*z+5*u+self.p)+12*cos(21*z-8*u))
                ps.append((z,y/340))
            return ps
        self.trace=path
        for k in range(88):
            u=k/87
            self.mark(path(u),u,.58+.98*u,.58+.42*u)

    def loom(self):
        n=self.n
        def line(i,z):
            return [(t,(i+.5+(.34+.45*self.d)*(z-.5)+self.w*(.23*sin(8*t+3*z+self.p+i)+
                    .12*sin(13*t-z*6+i*3)+.17*cos(5*t+z*8+i)))/n) for t in (j/144 for j in range(145))]
        self.trace=lambda u:line(min(n-1,int(u*n)),.5)
        for i in range(n):
            for j in range(max(9,84//n)):
                u=j/(max(9,84//n)-1)
                heavy=abs(u-self.f)<.08 or j%8==0
                self.mark(line(i,u),(i+.45*u)/max(1,n-.55),1.45 if heavy else .55,.93 if heavy else .34)

    def braid(self):
        n=self.n
        def path(u,side,a,b):
            row=[]
            for j in range(33):
                x=a+(b-a)*j/32
                ang=math.pi*n*x+self.p
                y=.5+side*(.14+.14*self.w)*cos(ang)+(.16+.19*self.d)*(u-.5)*(.72+.28*abs(sin(ang)))
                row.append((x,y))
            return row
        self.trace=lambda u:[p for k in range(n) for p in path(u,1,k/n,(k+1)/n)]
        for k in range(n):
            order=1 if k%2 else -1
            for sign in (order,-order):
                lines=[path(i/17,sign,k/n,(k+1)/n) for i in range(18)]
                self.mark(lines[0]+lines[-1][::-1],'paper')
                for i,line in enumerate(lines):
                    self.mark(line,(i/17)*.46+(.54 if sign==1 else 0),1.22,.55+.43*abs(2*i/17-1))

    def disc(self):
        self.mark(circle(.5,.5,.5,144),0)
        self.trace=lambda u:circle(.5,.5,.5*u,144)

    def fan(self):
        def path(u):
            pts=[]
            for i in range(121):
                t=i/120
                z=t*t*(3-2*t)
                y=self.f*(1-z)+u*z+.13*self.w*sin(t*8+u*4+self.p)*sin(math.pi*t)
                pts.append((t,y))
            return pts
        self.trace=path
        for i in range(self.n):
            u=.5+(.44+.56*self.d)*(i/(self.n-1)-.5)
            half=.25/self.n
            self.mark(path(u-half)+path(u+half)[::-1],u,0,.28)
            for j in range(9):
                self.mark(path(u+half*(j-4)/4),u,1 if j==4 else .54,.45+.5*abs((j-4)/4))
            x,y=path(u)[-1]
            self.mark(circle(x,y,.038/math.sqrt(self.n)),u)

    def sieve(self):
        x=.2+.6*self.f
        n=self.n
        m=max(1,round(n*(.8-.64*self.d)))
        self.slab(x-.022,0,.044,1,.45,.18)
        for j in range(8):
            xx=x-.025+.05*j/7
            self.mark([(xx,0),(xx,1)],j/7,.75)
        for i in range(n):
            y=(i+.5)/n
            v=.5+((i%m+.5)/m-.5)*(.85-.45*self.d)
            line=[]
            for j in range(81):
                t=j/80
                z=t*t*(3-2*t)
                line.append((x*t,y*(1-z)+z*v+.05*self.w*sin(6*t+i+self.p)*sin(math.pi*t)))
            self.mark(line,i/n,.82,.68)
            self.mark(circle(0,y,.015),i/n)
        for j in range(m):
            v=.5+((j+.5)/m-.5)*(.85-.45*self.d)
            self.mark([(x,v),(1,v)],'accent',1.9)
            self.mark(circle(1,v,.02),'accent')
        self.trace=lambda u:[(x,0),(x,1)]

    def arcade(self):
        n=self.n
        idx=min(n-1,int(n*self.f))
        # Receding shopfronts with a discontinuity in the repeated facade.
        skew=.19*self.w
        run=.085+.115*self.d
        def point(x,y,z=0):
            return (x+run*z, .5+(y-.5)*(1-skew*x)-.10*self.w*x-run*.75*z)
        def quad(x0,x1,y0,y1,z,t,alpha=1):
            self.mark([point(x0,y0,z),point(x1,y0,z),point(x1,y1,z),point(x0,y1,z)],t,0,alpha)
        self.trace=lambda u:[point(0,u),point(1,u)]
        for y in (0,.965):
            self.mark([point(0,y),point(1,y),point(1,y,1),point(0,y,1)],.2,0,.35)
            for k in range(12):
                self.mark([point(0,y,k/11),point(1,y,k/11)],.6,.46,.55)
        self.mark([point(1,0),point(1,1),point(1,1,1),point(1,0,1)],.94,0,.88)
        for i in reversed(range(n)):
            x=i/n
            end=x+1/n
            chosen=i==idx
            hot='accent' if chosen else .84
            quad(x,end,.12,.965,0,'paper')
            quad(x,end,.12,.965,0,hot,.065 if chosen else .21+.2*i/n)
            if not chosen:
                for j in range(24):
                    q=(i+(j+.5)/24)/n
                    self.mark([point(q,.13),point(q,.955)],.12+.83*(j/23),.72,.66)
                for h in (.32,.385):
                    self.mark([point(x,h+.13),point(end,h)],'paper',1.3,.86)
                quad(x,end,.68,.695,0,.74)
                quad(x+.12/n,x+.88/n,.26,.29,0,'paper',.92)
                for j in (0,.5):
                    q=(i+j)/n
                    self.mark([point(q,.12),point(q,.965)],.9,1)
                quad(x+.08/n,x+.92/n,.22,.245,0,.82)
                quad(x,end,.81,.95,0,.76,.76)
            else:
                r=.19/n
                self.mark([point(x,.12),point(x+r,.23),point(x+r,.84),point(x,.965)],hot,0,.76)
                self.mark([point(x,.12),point(x+r,.23),point(end,.23),point(end,.12)],hot)
                self.mark([point(x,.965),point(x+r,.84),point(end,.84),point(end,.965)],hot,0,.38)
                for j in range(5):
                    self.mark([point(x+j*r/5,.965-j*.025),point(end,.965-j*.025)],hot,.72)
            quad(x,x+.063/n,.10,.97,0,hot)
            quad(x,end,0,.12,0,hot,.98 if chosen else .8)
            quad(x,end,.965,1,0,hot)
            self.mark([point(x,0),point(x,1)],'paper',.7)
            self.mark([point(x,0),point(x,0,1)],.55,.62)

    def terrace(self):
        n=self.n
        idx=min(n-1,int(n*self.f))
        dz=(.16+.42*self.d)/n
        b=.20+.15*self.d
        def line(i,u=0):
            s=(i-idx)*.73/n
            shift=(.09+.3*self.w) if i==idx else 0
            return [(-shift,s+shift*.33+u*dz),(1-shift,s+shift*.33+.12+u*dz),
                    (1+b-shift,s+shift*.33-.12+u*dz),(b-shift,s+shift*.33-.24+u*dz)]
        self.trace=lambda u:line(idx,u)[:2]
        for i in reversed(range(n)):
            a=line(i)
            lo=line(i,1)
            t='accent' if i==idx else .45+.51*i/n
            self.mark(a,'paper')
            self.mark(a,t,0,.42 if i==idx else .19)
            for j in range(19):
                z=j/18
                self.mark([(x+b*z,y-.24*z) for x,y in a[:2]],t,.57,.64)
            for j in range(10):
                z=j/9
                self.mark([(x+z,y+.12*z) for x,y in (a[0],a[-1])],t,.58,.8)
            self.mark([a[1],a[2],lo[2],lo[1]],1)
            self.mark([a[0],a[1],lo[1],lo[0]],t)
            self.mark(a+[a[0]],t,.95)

    def contour(self):
        from .plot_geometry import contours
        paths=contours(self.n,self.f,self.d,self.w,self.p)
        for u,path in paths:
            self.mark(path,u,.55+u*1.15)
        self.trace=lambda u:max(paths,key=lambda x:len(x[1])/(1+abs(x[0]-u)*3))[1]


def geometry(spec,u):
    spec=layer(spec)
    drawing=Drawing(spec)
    getattr(drawing,spec['fn'])()  # layer() admits the fixed COUNTS keys only
    rows=[row[0] for row in drawing.shapes]
    points=[p for row in rows for p in row]
    xs,ys=zip(*points)
    x0,y0=min(xs),min(ys)
    sx,sy=max(xs)-x0,max(ys)-y0
    checked(sx>0 and sy>0,'图层缺少面积')
    x,y,w,h=spec['box']
    a=math.radians(spec['turn'])
    c,s=cos(a),sin(a)
    def fit(p):
        dx,dy=((p[0]-x0)/sx-.5)*w,((p[1]-y0)/sy-.5)*h
        return x+w/2+c*dx-s*dy,y+h/2+s*dx+c*dy
    return [[fit(p) for p in row] for row in rows],[fit(p) for p in drawing.trace(u)], [r[1:] for r in drawing.shapes]


def paint(b,spec,rows,sw,paper,adjust,style):
    from .cover_field import ramp
    from .industry_plate import stroke
    colors=[sw[i] for i in spec['colors']]
    # Keep the focus swatch out of the shading ramp on sectional forms.
    ramp_colors=colors
    if spec['fn'] in ('arcade','terrace','sieve'):
        ramp_colors=[colors[0]]+colors[2:]
        if len(ramp_colors)==1:ramp_colors.append(mix(colors[0],sw[5],.78))
    weight={'thin':.8,'bold':1.24}.get(adjust,1)
    for path,(t,width,alpha) in zip(rows,style):
        if t=='paper':color=paper
        elif t=='accent':color=colors[1] if len(colors)>1 else colors[0]
        else:color=ramp(ramp_colors,min(1,max(0,t)))
        color=mix(paper,color,alpha*spec['strength'])
        if width:stroke(b,path,weight*width,color)
        else:b.polygon(path,color)


def description(chosen,mode):
    if chosen.get('layers') and 'mark' in chosen['layers'][0]:
        return '%s　／　%d 层，%d 笔　／　逐题观测'%(chosen['name'],len(chosen['layers']),sum(l['n'] for l in chosen['layers']))
    names=dict(orbit='扭转环',rotor='同心轨道',ridge='层叠山脊',loom='经纬织物',braid='交织带',
               arcade='透视开间',terrace='立体层板',fan='分流线束',sieve='筛选面',
               contour='Matplotlib 等高线',disc='椭圆')
    stages=[names.get(s.get('fn'),'自由曲面') for s in chosen['layers']]
    mode=mode or chosen['data']['mode']
    modes=dict(rim='外缘柱列',seam='沿线圆点',step='Matplotlib 阶梯图',
               base='Matplotlib 柱图' if any('fn' in r for r in chosen['layers']) else '基线柱图')
    return ' + '.join(stages)+'　／　'+modes[mode]
