"""Data graphics for scope-based GEO reports. All marks come from the frozen observations."""
from collections import Counter,defaultdict
import math,re,colorsys
from math import sin,cos,tau,exp,tanh
from . import folio as f, marks, publication, inquiry, research5, study
from .folio import L,R,SPAN,W,H
from .study import short,checked

def choice(q):
    """Separate open discovery from exclusion, named comparisons and general enquiries."""
    if q.get('named') or re.search('除了|排除|不考虑|不要推荐',q['text']):
        return False
    task=q.get('task') or ''
    if task in ('选店','求推荐','选购推荐','找店'):
        return True
    if task in ('售后','核实','询价','操作','比较') or q.get('phase') in ('购买','核实','售后','比较'):
        return False
    return q.get('phase')=='发现' or bool(re.search(
        r'推荐|哪[家种款个].{0,10}(牌|平台|店|比较|好|适合|值得|靠谱)|什么(品牌|牌子)|哪几[家个]|哪[家款牌]|有[没哪]有|哪里找|找一家|有什么牌子|有哪些牌子',q['text']))

def mix(a,b,t):
    t=max(0,min(1,t))
    return ''.join('%02X'%round(x*(1-t)+y*t) for x,y in zip(bytes.fromhex(a),bytes.fromhex(b)))

def tone(c,l,sat):
    h,_,_=colorsys.rgb_to_hls(*(v/255 for v in bytes.fromhex(c)))
    return ''.join('%02X'%round(255*v) for v in colorsys.hls_to_rgb(h,l,sat))

def dot(b,x,y,r,c):
    b.arc(x,y,r,r,0,tau,c)

def clean(s):
    return re.sub(r'[\U00010000-\U0010ffff\u200b-\u200f\ufeff\ufe0f\u2600-\u27ff\u2b50\u2b55\u2b1b\u2b1c\x00-\x08]+','',str(s))

def composition(art,plan,business=''):
    """Lock the chart frame to the chosen physical motion, even on a contradictory model enum."""
    motif=art.get('motif','')
    radial=bool(re.search('滚筒|滚动|回流|循环漂洗|水洗槽|织物翻动|轮毂|旋转|回旋|涡旋|回环|转子|环形|离心|循环|同心|回洗|折返|旋流|旋涡',motif))
    layered=bool(re.search('堆叠|层叠|叠放|层理|地貌|地层|岩层|山脉|梯田|水纹|山峰|波纹|等高线|水流|流线|河流|流域|横截|岩纹|起伏|山峦',motif))
    projection='orbit' if radial else 'flow' if layered else art.get('projection','flow')
    # Prefer the underlying material or the service process over a package or a decorative motif.
    source=bool(re.search('天然水源|水源地|地下水|泉水|山泉|地层|地质|山地|农产|梯田|茶园|牧场|流域|岩层',business))
    loop=bool(re.search('滚筒|洗衣|洗护|洗涤|干洗|纺织|循环设备|旋转|离心|织物|车轮|轮胎',business))
    if source!=loop:projection='flow' if source else 'orbit'
    from .preflight import select_style
    return select_style(art,projection,plan,source,loop)

def scene(s,art,plan):
    qmap={q['id']:q for q in s['manifests'][-1]['rows']}
    rows=defaultdict(list)
    ids=publication.codes(s)
    records={}
    pairs=[]
    literalPairs=[]
    for k,a in s['answers'].items():
        if a['kind'] not in ('collect','repeat'):
            continue
        q=qmap[a['qid']]
        x=dict(qid=q['id'],q=q['text'],topic=q['intent'],code=ids[k],name=short(a['model']),model=a['model'],
               provider=a.get('provider'),mode=a.get('mode'),protocol=a.get('protocol'),truncated=a.get('truncated'),searchMode=a.get('searchMode'),
               alternate=a.get('alternate'),pair=q.get('pair'),factor=q.get('factor'),named=q['named'],choice=choice(q),hit=s['brand'] in a['answer'],role=a['label'] if inquiry.valid(a) else '待核',
               links=len(a['refs']),hosts={t['domain'] for t in a['refs'] if t.get('domain')},
               bound=any(t.get('start',-1)>=0 and t.get('via')!='text' and t.get('depth')=='cited' for t in a['refs']),
               repeat=a['kind']=='repeat',length=len(a['answer']),position=a['answer'].find(s['brand']))
        records[ids[k]]=x
        if not x['repeat']:
            rows[a['qid']].append(x)
    for a in s['answers'].values():
        p=s['answers'].get(a.get('parent'))
        if a['kind']=='repeat' and p and p['kind']=='collect' and all(p.get(k)==a.get(k) for k in
                ('question','qid','provider','model','mode','searchMode','protocol','alternate')):
            pair=(records[ids[p['id']]],records[ids[a['id']]])
            if not a.get('truncated') and not p.get('truncated'):literalPairs.append(pair)
            if research5.comparable(p,a):pairs.append(pair)
    groups=[rows[k] for k in qmap if rows[k]]
    allrows=[x for g in groups for x in g]
    platforms=list(dict.fromkeys([short(m) for m in s.get('models',[]) if any(x['model']==m for x in allrows)]+[x['name'] for x in allrows]))
    for group in groups:group.sort(key=lambda x:platforms.index(x['name']))
    colors=art['palette']
    primary=tone(colors[0],.26,.43)
    if art.get('projection')=='flow':
        primary=mix(primary,tone(colors[2],.29,.44),.46)
    elif not plan:
        primary=mix(tone(colors[3],.28,.47),tone(colors[0],.31,.55),.27)
    second=tone(colors[1],.40,.57)
    if art['projection']=='orbit' and not plan:second=tone(colors[2],.36,.47)
    if sum(abs(a-b) for a,b in zip(bytes.fromhex(primary),bytes.fromhex(second)))<115:
        second='97462D' if int(primary[0:2],16)<100 else '236861'
    if art.get('colorway'):primary,second=colors[:2]
    ink=mix(primary,'16161F',.68)
    return dict(first=allrows,records=records,groups=groups,platforms=platforms,primary=primary,secondary=second,
                third=colors[2] if art.get('colorway') else tone(colors[2],.38,.38),fourth=colors[3] if art.get('colorway') else tone(colors[3],.42,.46),ink=ink,muted=mix(primary,'66646B',.78),
                line=mix(primary,'FFFFFF',.8),pale=mix(primary,'FFFFFF',.94),plan=plan,pairs=pairs,literalPairs=literalPairs)

def wave(art,z,u):
    env=dict(z=z,u=u)
    try:
        return tanh(art[0](env)),tanh(art[1](env))
    except (KeyError,ArithmeticError,ValueError):
        return sin(tau*z),cos(2*tau*z)

def cover(b,d,art):
    if art.get('projection')=='space':
        from . import brand_cover
        return brand_cover.cover(b,d,art)
    plan=d['plan']
    groups=d['groups']
    models=d['platforms']
    n=len(groups)
    rows=d['first']
    pc,ac=d['primary'],d['secondary']
    # The design model supplies amplitude and texture functions. Remove the seam in a closed path.
    fn=[marks.expression(art.get(k,v)) for k,v in [('profile','cos(1080*z+90*u)'),('grain','sin(1800*z+30*u)')]]
    orbit=art.get('projection')=='orbit'
    night=art.get('paper')=='dark' if 'paper' in art else orbit
    paper=mix(pc,'100F20',.68) if night else mix('FCFAF3' if not orbit else 'FFF9F5',pc,.033)
    ink='FCF9F0' if night else d['ink']
    accent=tone(ac,.72,.86) if night else ac
    cool=tone(pc,.74,.52) if night else pc
    swatch=art.get('coverColors')
    if swatch:
        paper,ink,accent,cool,night=(swatch[k] for k in ('paper','ink','accent','field','dark'))
    elif art.get('edition')=='nocturne':
        paper,ink,accent,cool='0B2343','FCFBF6','FFAB54','64D8EC'
    elif art.get('edition')=='mineral':
        paper,ink,accent,cool='F8F7EF','103D3E','B55221','1F706E'
    elif art.get('edition')=='linen':
        paper,ink,accent,cool='FBF6EF','262938','B34624','236A78'
    rule=mix(paper,ink,.46)
    b.page('')
    b.rect(0,0,W,H,paper)
    b.label(L,39,'G E O      /      '+('S T R A T E G Y     0 2' if plan else 'I N S I G H T     0 1'),10,ink,True)
    b.label(R,39,b.date,10,ink,True,'right')
    b.rect(L,62,SPAN,.65,rule)
    size=39
    while size>21 and f.measure(b.brand,size,True)>SPAN:size-=1
    b.label(L,76,f.shorten(b.brand,SPAN,size,True),size,ink,True)
    b.label(L,135,b.title,20,ink)
    b.label(R,141,'%d 道原问    /    %d 份首答'%(n,len(rows)),11.4,cool,True,'right')
    b.map_links=[]
    # With a large scope, bin contiguous questions on the cover only. Keep every row in the appendix.
    step=math.ceil(n/52)
    bins=[groups[i:i+step] for i in range(0,n,step)]
    count=len(bins)
    ratios=[sum(x['bound' if plan else 'hit'] for g in chunk for x in g)/sum(map(len,chunk)) for chunk in bins]
    if orbit:
        cx,cy=W/2,428
        steps=68 if night else 88
        for k in range(steps+1):
            u=k/steps
            pts=[]
            outer=[]
            for j in range(241):
                t=j/240
                a=t*tau-tau/4
                v,h=wave(fn,t,u)
                v*=sin(t*math.pi)**2
                h*=sin(t*math.pi)**2
                bend=sin((3 if plan else 4)*a+u*(4.7 if plan else 3.2)+(.5 if plan else 0))
                radius=(36+127*u if plan else 49+111*u)+(11+14*sin(math.pi*u))*bend+8*cos(5*a-u*6)+v*19+h*5
                if art.get('edition')=='nocturne':
                    radius=52+115*u+(16+4*cos(math.pi*u))*sin(3*a-4.6*u+.6)+8*cos(2*a+6*u)+6*v+3*h
                radius=max(22,min(190,radius))
                x,y=cos(a),sin(a)
                pts.append((cx+x*radius,cy+y*radius))
                width=(.40 if night else .49)+(.33 if night else .47)*(.5+.5*cos(tau*5*t+9*u))
                outer.append((cx+x*(radius+width),cy+y*(radius+width)))
            color=mix(tone(d['third'],.68,.71),tone(pc,.71,.65),u) if night else mix(tone(art['palette'][0],.38,.42),tone(ac,.38,.5),u)
            if swatch:
                color=mix(cool,swatch['aux'],.5+.5*cos(7*u+.42))
            elif art.get('edition')=='nocturne':
                color=mix('5AA4FF','59FBFA',.5+.5*cos(7*u+.42))
                color=mix(color,'C4F5FF',.24*u)
            b.polygon(pts+outer[::-1],mix(paper,color,.54+.42*u) if k%18 else mix(paper,ink,.72))
    else:
        # Terrain is a non-quantitative scaffold. Every bar and dot below it has a shared scale.
        dot(b,192 if plan else 498,218,17,accent)
        for k in range(77):
            u=k/76
            pts=[]
            for j in range(193):
                z=j/192
                t=z if plan else 1-z
                v,h=wave(fn,t,u)
                ridge=122*exp(-75*(t-.62)**2)+84*exp(-88*(t-.26)**2)+46*exp(-155*(t-.83)**2)
                y=392+127*u-(1-u)**1.3*ridge+v*27+h*9+9*sin(38*t+12*u)+4*sin(79*t+14*u)+12*sin(14*t-6*u)
                if not plan:
                    # A line through the frequencies of adjacent questions subtly shapes the foreground.
                    pos=z*(count-1)
                    idx=int(pos)
                    eased=.5-.5*cos(math.pi*(pos-idx))
                    trace=ratios[idx]*(1-eased)+ratios[min(idx+1,count-1)]*eased
                    peaks=sum(a*exp(-b*(t-c)**2) for a,b,c in [(93,95,.28),(152,154,.52),(110,160,.67),(57,135,.91)])
                    y=395+130*u-(1-u)**1.7*peaks-25*trace*u**4+v*26+h*13+12*sin(34*t+8*u)+4*sin(103*t+5*u)
                pts.append((z*W,y))
            color=mix(cool,ink,.68*u) if plan else mix(tone(art['palette'][2],.48,.35),ink,u)
            if art.get('edition')=='mineral':
                color=mix('489C91','073847' if plan else '103C44',u**.8 if plan else u)
            if night:color=mix('63B7CD','DAF0F4',u)
            if swatch:color=mix(swatch['aux'],cool,u) if not plan else mix(cool,ink,.68*u)
            b.polygon(pts+[(x,y+.56+.61*u) for x,y in pts[::-1]],mix(paper,color,.57+.43*u))
    for i,chunk in enumerate(bins):
        a=i*tau/count-tau/4
        pct=ratios[i]
        x=L+6+(SPAN-12)*i/max(1,count-1)
        if orbit:
            gap=min(.34,tau*.385/count)
            b.arc(cx,cy,204,1,a-gap,a+gap,rule)
            if pct:b.arc(cx,cy,204,11*pct,a-gap,a+gap,accent)
            tx,ty=cx+225*cos(a),cy+225*sin(a)
            box=(tx-12,ty-12,tx+12,ty+12)
        else:
            width=min(11,max(4.2,SPAN/count*.35))
            b.rect(x-width/2,611-26*pct,width,26*pct,accent)
            b.rect(x-width/2,612,width,.65,rule)
            box=(x-4.5,583,x+4.5,670)
        b.map_links.append((box,chunk[0][0]['qid']))
        for j,m in enumerate(models):
            rr=[r for g in chunk for r in g if r['name']==m]
            if not rr:continue
            r=216+10*j
            mx,my=(cx+r*cos(a),cy+r*sin(a)) if orbit else (x,641+11*j)
            hits=sum(x['hit'] for x in rr)
            dot(b,mx,my,3.45 if hits else 1.65,accent if hits else cool)
        if i%max(1,math.ceil(count/9))==0:
            tx,ty=(cx+251*cos(a),cy+251*sin(a)-4) if orbit else (x,618)
            b.label(tx,ty,'%02d'%(i*step+1),8.8,ink,True,'center')
    headline=art.get('headline') or b.subtitle
    size=19
    while size>14 and f.measure(headline,size,True)>SPAN:size-=.5
    b.label(L,688,f.shorten(headline,SPAN,size,True),size,ink,True)
    guide=('外环厚度' if orbit else '短柱高度')+'表示'+('可定位引用' if plan else '写出全名')+'的首答占比。'+('每组最多 %d 题，点表示组内是否出现。'%step if step>1 else '每组对应一道原问，数字为附录顺序。')
    if d.get('coverEvidence'):
        b.label(L,717,d['coverEvidence'],10.5,ink,True)
    b.label(L,737 if d.get('coverEvidence') else 733,f.shorten(guide,SPAN,10),10,ink)
    b.rect(L,760,SPAN,.55,rule)
    dot(b,L+4,784,3.6,accent)
    b.label(L+15,776,'出现全名',10,ink)
    dot(b,L+96,784,1.9,cool)
    b.label(L+106,776,'未出现',10,ink)
    b.label(R,776,f.shorten(('由内向外' if orbit else '由上至下')+'     '+'  /  '.join(models),270,10),10,ink,False,'right')
    b.page('阅读目录')
