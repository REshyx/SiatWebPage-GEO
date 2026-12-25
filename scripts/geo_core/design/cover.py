"""A constrained design agent. Counts, coordinates and PDF operations stay local."""
from ..paths import SKILLS
import json
import math
import re
from ..layout import folio as f
from ..study import ask, checked, digest, now, short

SKILL=SKILLS / 'report-cover'/'SKILL.md'
JOB='edCover'
PALETTES={'jade':('27756F','C06C43','78658A'),'clay':('A55641','B2863A','417282'),
          'ink':('485363','358074','994B64')}
SCHEMA="""{"form":"rotor 或 loom","scale":"characters 或 progress","palette":"jade 或 clay 或 ink",
"mark":"dot 或 diamond","headline":"研究问题","motif":"构图依据","focus":"一个题号",
"groups":[{"qid":"原题号","label":"二至七字场景名"}]}"""


def track(code,model,text,brand):
    hits=[m.start() for m in re.finditer(re.escape(brand),text)]
    return dict(code=code,model=model,size=len(text),hits=hits)


def standard(brand,observations):
    # Local-only mode for other report types; never attribute a repeat to the first round.
    by={}
    for code,raw in observations:
        if raw.get('kind')!='collect':
            continue
        if not raw.get('sha') or digest(raw.get('answer',''))!=raw['sha']:
            return None
        q=raw['qid']
        label='点名提问' if brand in raw['question'] else '未点名提问'
        by.setdefault(q,dict(qid=q,label=label,tracks=[]))['tracks'].append(
            track(code,short(raw['model']),raw['answer'],brand))
    if not by:
        return None
    data=list(by.values())
    for group in data:
        group['label']=group['qid']+' '+group['label']
    return default(data)


def measure(s,e,d):
    from ..reports.edition import evidence
    result=[]
    brand=checked(d['brand'].strip(),'缺少品牌')
    for c in d['cases']:
        tracks=[]
        for k in c['ids']:
            row=d['answers'][k]
            if row['batch']!='首答':
                continue
            a=evidence(s,e,k)
            text=a['answer']
            item=track(k,row['model'],text,brand)
            checked(bool(item['hits'])==row['full'] and row['qid']==c['qid'],'首答标记与原答不符')
            tracks.append(item)
        if tracks:
            result.append(dict(qid=c['qid'],label=c['name'],question=d['answers'][tracks[0]['code']]['question'],
                               tracks=tracks))
    keys=[t['code'] for group in result for t in group['tracks']]
    checked(len(keys)==len(set(keys)) and set(keys)=={k for k,a in d['answers'].items() if a['batch']=='首答'},
            '首答轨道须去重且完整')
    return checked(result,'没有首答')


def default(groups):
    return dict(form='loom' if detailed(groups) else 'bars',scale='characters' if detailed(groups) else 'share',palette='jade',mark='dot',headline='哪些回答写出了品牌全名？',
                motif='并列展示首答',focus=max(groups,key=lambda g:sum(bool(t['hits']) for t in g['tracks']))['qid'],
                groups=groups)


def proposal(g,model,log,snap,groups):
    instructions=SKILL.read_text('utf8')
    article=snap['article']
    data=dict(brand=snap['materials']['brand'],summary=article['summary']['body'][:460],
              titles=[row['title'] for row in article.values()],
              questions=[dict(qid=c['qid'],name=c['label'],prompt=c['question'][:130],
                responses=[dict(model=r['model'],chars=r['size'],mentions=len(r['hits'])) for r in c['tracks']])
                         for c in groups])
    log.update(skill='report-cover',skillHash=digest(instructions))
    request=instructions+'\n输出约定\n'+SCHEMA+'\n资料\n'+json.dumps(data,ensure_ascii=False)
    obj=ask(g,model,request,1600,.32,log)
    return validate(obj,groups)


def validate(obj,groups):
    result={}
    for k,options in [('form',('rotor','loom')),('scale',('characters','progress')),
                      ('palette',PALETTES),('mark',('dot','diamond'))]:
        result[k]=checked(obj.get(k) if obj.get(k) in options else None,'无法识别的视觉编码 '+k)
    def label(t,n):
        checked(isinstance(t,str) and 1<=len(t.strip())<=n and not re.search(r'[\x00-\x1f<>%％0-9#/{}]',t),'封面文案格式错误')
        return t.strip()
    result['headline']=label(obj.get('headline'),26)
    checked(result['headline'].endswith(('？','?')),'封面应提出可从图中回答的问题')
    result['motif']=str(obj.get('motif',''))[:140]
    by={c['qid']:c for c in groups}
    sequence=obj.get('groups')
    checked(isinstance(sequence,list) and len(sequence)==len(by) and
            all(isinstance(r,dict) and isinstance(r.get('qid'),str) for r in sequence)
            and {r['qid'] for r in sequence}==set(by) and obj.get('focus') in by,'封面题号与首答不一致')
    result['groups']=[]
    for r in sequence:
        c=by[r['qid']]
        name=label(r.get('label'),8)
        # Keep the report's own compact scene name when a proposed abbreviation loses context.
        if len(c['label'])<=8 and name not in c['question'] and c['label']!=c['qid'] and not name.startswith('点名'):
            name=c['label']
        result['groups'].append(dict(c,label=name))
    result['focus']=obj['focus']
    if not detailed(result['groups']):
        result.update(form='bars',scale='share')
    return result


def detailed(groups):
    return len(groups)<=4 and sum(len(c['tracks']) for c in groups)<=10 and all(len(c['tracks'])>=2 for c in groups)


def enqueue(w,s,b,report=None,after=None):
    model=checked(next((m for m in w.G.DEFAULT_PLATFORMS if m.startswith('deepseek/')),None),'缺少 DeepSeek 模型')
    return w.make(JOB,model=model,edition=b['edition'],sourceReport=report,afterWrite=after)


def source(c,s,rid,edition):
    checked(any(x['id']==rid and x.get('edition')==edition for x in s.get('readings',[])),'未找到本版自动长文')
    row=c.execute('SELECT snapshot,html FROM reports WHERE id=? AND project_id=?',(rid,s['id'])).fetchone()
    checked(row,'原报告不存在')
    snap=json.loads(row[0])
    checked(snap.get('layout')=='feature-v3' and snap['edition']==edition,'该快照不支持独立换封')
    return snap,row[1]


def execute(w,s,j,log):
    from ..reports import edition
    from ..layout import feature_layout
    with w.db() as c:
        snap,original=source(c,s,j['sourceReport'],j['edition'])
    e=edition.entry(s,j['edition'])
    checked(e['pack']['evidence']==snap['evidence'],'原报告证据有变动')
    data=snap['materials']
    groups=measure(s,e,data)
    plan=proposal(w.G,j['model'],log,snap,groups)
    plan.update(skill=log['skill'],skillHash=log['skillHash'],model=j['model'],at=now(),source=j['sourceReport'])
    body=None
    if 'artwork' in snap:
        from . import graphics
        body,_=graphics.prepare(graphics.facts(s,e,snap),snap['artwork'],body_only=True)
        snap['artwork']['figures'].pop('cover',None)
        snap['artwork']['fallback'].pop('cover',None)
    html,pdf,b=feature_layout.typeset(data,e,snap['article'],snap.get('bodyAt',snap['at']),plan,body)
    start='<svg id="p2"'
    checked(start in original and original.partition(start)[2]==html.partition(start)[2]
            and len(b.pages)==snap['pages'],'正文排版已变更，已保留原版')
    snap.pop('coverArtwork',None)
    snap.update(cover=plan,bodyAt=snap.get('bodyAt',snap['at']),at=plan['at'])
    return snap,html,pdf



def tint(hue,fraction):
    return ''.join('%02X'%round(255-(255-int(hue[i:i+2],16))*fraction) for i in (0,2,4))


def dot(b,x,y,r,color,shape='dot'):
    if shape=='diamond':
        b.polygon([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],color)
    else:
        b.arc(x,y,r,r,0,math.tau,color)


def tick(b,x,y,angle,start,end,width,color):
    a,d=math.cos(angle),math.sin(angle)
    b.polygon([(x+r*a-v*d,y+r*d+v*a) for r,v in [(start,-width),(end,-width),(end,width),(start,width)]],color)


def scale_for(tracks,relative):
    if relative:
        return 100,20
    maximum=max(1,max(t['size'] for t in tracks))
    base=10**math.floor(math.log10(maximum/5))
    step=max(1,next(round(base*f) for f in (1,2,2.5,3,4,5,6,8,10) if base*f>=maximum/5))
    return math.ceil(maximum/step)*step,step


def chart(b,plan,groups):
    from ..reports.depth import THEMES
    palette=THEMES.get(getattr(b,'theme','auto'),PALETTES[plan['palette']])
    rel=plan['scale']=='progress'
    rotor=plan['form']=='rotor'
    tracks=[r for c in groups for r in c['tracks']]
    total,step=scale_for(tracks,rel)
    n=len(tracks)
    hit=sum(bool(t['hits']) for t in tracks)
    cx,cy=328,435
    radius=181
    sweep=math.pi*1.5
    zero=-math.pi/2
    gap=6
    spacing=min(23,(radius-43-gap*(len(groups)-1))/n) if rotor else min(51,(335-8*(len(groups)-1))/n)
    stroke=min(spacing*.70,13 if rotor else 23)
    outer=radius if spacing*n>107 else 147
    b.scene_boxes={}
    x0=248
    width=f.R-x0
    if rotor:
        divisions=round(20*total/step)
        for i in range(divisions+1):
            tick(b,cx,cy,zero+sweep*i/divisions,outer+5,outer+(11 if i%4==0 else 9),.28,'95A89F')
        for i in range(0,total+1,step):
            angle=zero+sweep*i/total
            tick(b,cx,cy,angle,outer+5,outer+14,.65,f.INK)
            b.label(cx+(outer+29)*math.cos(angle),cy+(outer+26)*math.sin(angle)-5,
                    str(i)+('%' if rel else ''),9.2,f.GRAY,True,'center')
        b.label(cx,cy-20,'%d / %d'%(hit,n),20,f.INK,True,'center')
        b.label(cx,cy+8,'出现全名',9.3,f.GRAY,False,'center')
        b.label(f.L,outer*-1+cy-29,'问题场景',9,f.GRAY)
        b.label(163,outer*-1+cy-29,'模型',9,f.GRAY)
        b.label(268,outer*-1+cy-29,'字符',9,f.GRAY,False,'right')
        b.label(309,outer*-1+cy-29,'出现',9,f.GRAY,False,'right')
    else:
        b.label(f.L,228,'问题场景',9.5,f.GRAY)
        b.label(148,228,'模型',9.5,f.GRAY)
        b.label(229,228,'字符',9.5,f.GRAY,False,'right')
        for i in range(0,total+1,step):
            x=x0+width*i/total
            b.label(x,228,str(i)+('%' if rel else ''),9,f.GRAY,False,'center')
            b.rect(x,248,.5,spacing*n+gap*(len(groups)-1)+12,f.LINE)
    idx=0
    for group_index,c in enumerate(groups):
        color=palette[group_index%len(palette)]
        top=(cy-outer if rotor else 254)+idx*spacing+gap*group_index
        center=top+len(c['tracks'])*spacing/2
        b.scene_boxes[c['qid']]=(f.L,top,311 if rotor else 238,top+len(c['tracks'])*spacing)
        b.rect(f.L,top+1,2.6,len(c['tracks'])*spacing-2,color)
        b.label(f.L+10,center-12,f.shorten(c['label'],85 if rotor else 74,10.3,True),10.3,f.INK,True)
        b.label(f.L+10,center+3,f.shorten(c['qid'],72,8.7,True),8.7,color,True)
        for j,r in enumerate(c['tracks']):
            mid=top+(j+.5)*spacing
            rad=cy-mid
            shade=tint(color,[1,.8,.62][j%3])
            denom=max(r['size'],1) if rel else total
            t=r['size']/denom
            b.label(163 if rotor else 148,mid-5.3,f.shorten(r['model'],68 if rotor else 46,9.3),9.3,f.TEXT)
            b.label(268 if rotor else 229,mid-5.3,str(r['size']),9.3,f.INK,True,'right')
            if rotor:
                b.label(309,mid-5.3,str(len(r['hits'])),9.3,color if r['hits'] else f.GRAY,True,'right')
                b.arc(cx,cy,rad+stroke/2,stroke,zero,zero+sweep,tint(color,.105))
                if t:
                    b.arc(cx,cy,rad+stroke/2,stroke,zero,zero+t*sweep,shade)
                    b.arc(cx,cy,rad+stroke/2,stroke*.16,zero,zero+t*sweep,tint(shade,.75))
                    # Every very fine split has a fixed meaning in the selected scale.
                    for k in range(1,math.ceil(t*total/(step/5))):
                        tick(b,cx,cy,zero+sweep*k*(step/5)/total,rad-stroke/2,rad+stroke/2,.36,'FFFFFF')
            else:
                b.rect(x0,mid-stroke/2,width,stroke,tint(color,.105))
                b.rect(x0,mid-stroke/2,width*t,stroke,shade)
                for k in range(1,math.ceil(t*total/(step/5))):
                    b.rect(x0+width*k*(step/5)/total,mid-stroke/2,.7,stroke,'FFFFFF')
            # A dense cluster still has a precise count next to its row.
            for offset in sorted({round(o/denom,5) for o in r['hits']}):
                angle=zero+sweep*offset
                x,y=(cx+rad*math.cos(angle),cy+rad*math.sin(angle)) if rotor else (x0+width*offset,mid)
                dot(b,x,y,4.2,'FFFFFF',plan['mark'])
                dot(b,x,y,2.95,f.INK,plan['mark'])
            idx+=1
    return step


def draw(b,plan,brand,date,title):
    b.page('')
    b.rect(f.L,45,f.SPAN,1.35,f.INK)
    b.label(f.L,58,'GEO    /    SEARCH INSIGHTS',9.5,f.FOREST,True)
    b.label(f.R,58,date,10,f.GRAY,False,'right')
    b.label(f.L,93,f.shorten(brand,f.SPAN,18,True),18,f.CLAY,True)
    b.label(f.L,124,f.shorten(title,f.SPAN,33,True),33,f.INK,True)
    b.label(f.L,176,f.shorten(plan['headline'],f.SPAN,14.3),14.3,f.GRAY)
    groups=plan['groups']
    tracks=[r for c in groups for r in c['tracks']]
    n=len(tracks)
    focus=next(c for c in groups if c['qid']==plan['focus'])
    rotor=plan['form']=='rotor'
    if detailed(groups):
        step=chart(b,plan,groups)
        dot(b,f.L+4,665,3.6,f.INK,plan['mark'])
        b.label(f.L+16,658,'全名出现位置',10.2,f.INK,True)
        legend=('从正上方顺时针读取，外圈到内圈对应左表各行。' if rotor else '从左向右读取，每行代表一份首答。')
        legend+=('每段为全文的 %g%%。'%(step/5) if plan['scale']=='progress' else '每小格 %g 个字符。'%(step/5))
        b.label(f.L+102,658,legend,9.3,f.GRAY)
    else:
        # Larger studies use all first answers, with a bounded number of groups on the cover.
        from ..reports.depth import THEMES
        colors=THEMES.get(getattr(b,'theme','auto'),PALETTES[plan['palette']])
        rows=sorted(groups,key=lambda c:c['qid'])
        if len(rows)>9:
            rows=rows[:8]+[dict(label='其余场景',tracks=[t for c in rows[8:] for t in c['tracks']])]
        b.label(f.L,235,'每道题中出现品牌全名的回答占比',13.5,f.INK,True)
        for i,row in enumerate(rows):
            top=282+i*39
            count=sum(bool(t['hits']) for t in row['tracks'])
            size=len(row['tracks'])
            b.label(f.L,top,f.shorten(row['label'],110,11,True),11,f.INK,True)
            b.rect(175,top+1,286,12,'EBEEE9')
            b.rect(175,top+1,286*count/size,12,colors[i%3])
            b.label(f.R,top,'%d / %d'%(count,size),12,f.INK,True,'right')
        b.label(f.L,658,'按首答逐份核对，分母为对应题目的有效回答数。',10,f.GRAY)
    b.rect(f.L,687,f.SPAN,.7,f.LINE)
    marked=sum(bool(t['hits']) for t in tracks)
    selected=sum(bool(t['hits']) for t in focus['tracks'])
    occurrences=sum(len(t['hits']) for t in tracks)
    if marked and selected==marked:
        finding='品牌全名共出现 %d 次，全部集中在“%s”一题的 %d 份回答中。'%(occurrences,focus['label'],marked)
    else:
        finding='共 %d 份首答，%d 份出现全名。其中“%s”一题为 %d / %d。'%(n,marked,focus['label'],selected,len(focus['tracks']))
    b.label(f.L,703,f.shorten(finding,f.SPAN,12.2,True),12.2,f.INK,True)
    b.label(f.L,729,'统计完整首答原文，保留空白与格式符。全名按字面匹配，提及不代表推荐。复测另列。',9.8,f.GRAY)
    b.rect(f.L,766,f.SPAN,.7,f.LINE)
    b.label(f.L,778,f.shorten(b.edition,235,9.3,True),9.3,f.INK,True)
    b.label(f.R,778,'首答样本    %02d 题   ·   %02d 答'%(len(groups),n),9.3,f.GRAY,False,'right')
    b.page('阅读目录')


def bind(b,targets):
    boxes=getattr(b,'scene_boxes',{})
    if not boxes:
        return
    extra=(max(1,len(b.contents))-1)//16
    ops=b.pages[0][1]
    for q,area in boxes.items():
        if q in targets:
            ops.append(('link',*area,targets[q]+extra))
    if boxes.keys()<=targets.keys() and not getattr(b,'custom_front',False):
        ops.append(('text',f.L,208,'点击场景查看对应分析',8.7,f.GRAY,False))
