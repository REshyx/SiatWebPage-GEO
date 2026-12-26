"""Set each argument and its evidence in one reading column.

The marks below are derived from the publication's frozen observations. The
writer's prose and reference list never pass through a summarizer or ellipsis.
"""
import re
from collections import Counter, defaultdict
from copy import copy

from . import folio as f
from .folio import L, R, SPAN
from ..capture.standard import public_text
from ..design.book_graphics import clean, dot, mix
from ..design.report_colors import readable


def _text(b,text,size,step,color,bold=False,pad=0):
    t=clean(text)
    width=SPAN-pad
    lines=f.lines(t,width,size,bold)
    # Keep short source labels and a few trailing characters from standing alone.
    if len(lines)>1 and f.measure(lines[-1],size,bold)<size*5:
        for n in (2,4,6):
            trial=f.lines(t,width-n*size,size,bold)
            if len(trial)>len(lines):break
            lines=trial
            if f.measure(trial[-1],size,bold)>=size*5:break
    for line in lines:
        b.label(L+pad,b.y,line,size,color,bold)
        b.y+=step


def _label(b,x,text,w,size=10.1,color=None,bold=False,align='left'):
    title=f.shorten(clean(text),w,size,bold)
    b.label(x,b.y,title,size,color or b.d['ink'],bold,align)


def _title(b,title):
    b.fig+=1
    b.label(L,b.y,'图 %02d'%b.fig,10.1,b.d['secondary'],True)
    _label(b,L+46,title,SPAN-46,11.1,b.d['ink'],True)
    b.y+=23


def _caption(b,note):
    b.y+=2
    b.rect(L,b.y,SPAN,.55,b.d['line'])
    b.y+=7
    _text(b,note,9.45,15,b.d['muted'])
    b.y+=13


def _palette(d,n):
    return [d['primary'],d['secondary'],d['third'],d.get('fourth',d['ink'])][n%4]


def _platforms(d):
    # Keep subcolumns readable even when a manifest includes many platforms.
    names=d['platforms']
    if len(names)<=4:return [(n,{n}) for n in names]
    return [(n,{n}) for n in names[:3]]+[('其余平台',set(names[3:]))]


def _columns(b,labels,rows,pitch,first,*,shade=False):
    """Each data cell supplies its own fraction. Missing is distinct from zero."""
    width=(SPAN-first)/len(labels)
    d=b.d
    reserve=max((f.measure('%d / %d'%(n,base),9.6,True) for _,vals in rows for n,base in vals),default=0)
    extent=max(0,width-reserve-14)
    for i,name in enumerate(labels):
        _label(b,L+first+i*width+width/2,name,width-4,9.8,_palette(d,i),True,'center')
    b.y+=18
    for name,vals in rows:
        _label(b,L,name,first-5,10.2,d['ink'],True)
        for i,(n,base) in enumerate(vals):
            x=L+first+width*i
            col=_palette(d,i)
            if shade:
                bg=mix('FFFFFF',d['primary'],.075+.925*n/base) if base else 'FFFFFF'
                b.rect(x+1,b.y-(pitch-13)/2,width-2,pitch-2,bg)
                word='%d / %d'%(n,base) if base else '—'
                _label(b,x+width/2,word,width-6,9.8,readable(d['ink'],bg),True,'center')
            elif base:
                word='%d / %d'%(n,base)
                b.rect(x+2,b.y+4,extent,6,d['pale'])
                b.rect(x+2,b.y+4,extent*n/base,6,col)
                _label(b,x+width-6,word,width-8,9.6,d['ink'],True,'right')
            else:
                b.label(x+width/2,b.y,'—',10,d['muted'],False,'center')
        b.y+=pitch


def _topics(b,refs,limit,pitch):
    d=b.d
    platforms=_platforms(d)
    groups=defaultdict(list)
    for x in d['first']:groups[x['topic']].append(x)
    cited={x['topic'] for x in refs}
    topics=sorted(groups,key=lambda t:(t not in cited,-len(groups[t])))[:limit]
    rows=[]
    for topic in topics:
        cells=[]
        for _,names in platforms:
            group=[x for x in groups[topic] if x['name'] in names]
            cells.append((sum(x['hit'] for x in group),len(group)))
        rows.append((topic,cells))
    _title(b,'哪些主题的首答写出了品牌全名')
    _columns(b,[n for n,_ in platforms],rows,pitch,132)
    shown=[x for topic in topics for x in groups[topic]]
    _caption(b,'每格为写出全名的份数 / 该平台在本主题的首答数。图中 %d 份首答有 %d 份写出全名，优先列本章涉及的主题，题量不代表搜索热度。'%
             (len(shown),sum(x['hit'] for x in shown)))


def _recognition(b,pitch):
    d=b.d
    groups=[[x for x in d['first'] if bool(x['named'])==named] for named in (False,True)]
    cats=['未提及','提及','候选','明确推荐','劝退','待核']
    present={x['role'] for x in d['first']}
    keys=[k for k in cats if k in present]+sorted(present-set(cats))
    rows=[('写出全名',[(sum(x['hit'] for x in g),len(g)) for g in groups])]
    for k in keys:
        rows.append(({'提及':'仅提及','候选':'列为候选','待核':'角色待核'}.get(k,k),
                     [(sum(x['role']==k for x in g),len(g)) for g in groups]))
    _title(b,'题面是否点名，首答里的品牌角色有何不同')
    _columns(b,['题面未点名','题面已点名'],rows,pitch,101)
    open_rows=[x for x in groups[0] if x['choice']]
    note='条长表示本列首答中所占比例。首行逐字查找品牌全名，其余各行按角色统计。'
    if open_rows and len(open_rows)<len(groups[0]):
        note+='未点名的 %d 份中有 %d 份写出全名，若只看开放选择题的 %d 份，则为 %d 份。'%(len(groups[0]),sum(x['hit'] for x in groups[0]),len(open_rows),sum(x['hit'] for x in open_rows))
    _caption(b,note)


def _sources(b,limit,pitch):
    d=b.d
    names=_platforms(d)
    counts=Counter(h for x in d['first'] for h in x['hosts'])
    if not counts:return False
    hosts=sorted(counts,key=lambda h:(-counts[h],h))[:limit]
    _title(b,'哪些域名随首答返回得最多')
    start=L+151
    width=R-start-34
    for i,(name,_) in enumerate(names):
        x=start+i*width/len(names)
        b.rect(x,b.y+3,7,7,_palette(d,i))
        _label(b,x+11,name,width/len(names)-13,9.5,d['muted'],True)
    b.label(R,b.y,'份数',9.5,d['muted'],True,'right')
    b.y+=19
    for host in hosts:
        _label(b,L,host,145,10.25,d['ink'],True)
        x=start
        for i,(_,platforms) in enumerate(names):
            n=sum(r['name'] in platforms and host in r['hosts'] for r in d['first'])
            w=width*n/counts[hosts[0]]
            b.rect(x,b.y+1.7,max(0,w-min(.8,w*.1)),9.5,_palette(d,i))
            x+=w
        b.label(R,b.y,str(counts[host]),10.6,d['ink'],True,'right')
        b.y+=pitch
    host=hosts[0]
    count=len({r['name'] for r in d['first'] if host in r['hosts']})
    _caption(b,'同一域名在每份首答中只计一次。%d 份中有 %d 份返回 %s，涉及 %d 个平台。链接可能来自检索候选，仍需核对原页。'%
             (len(d['first']),counts[host],host,count))
    return True


def _positions(b,refs,pitch):
    d=b.d
    group=next((g for g in d['groups'] if g[0]['qid']==refs[0]['qid']),[])
    if not group or len(group)>6 or not any(x['hit'] for x in group):return False
    peak=max(1,max(x['length'] for x in group))
    _title(b,'同一原问，读到哪里才看见品牌全名')
    _label(b,L,'编号与平台',110,9.6,d['muted'])
    _label(b,L+117,'首答篇幅与全名首现位置',236,9.6,d['muted'])
    _label(b,R,'首现字位 / 总字符数',116,9.6,d['muted'],False,'right')
    b.y+=20
    for x in group:
        _label(b,L,x['code']+'  '+x['name'],111,10,d['ink'],True)
        b.rect(L+117,b.y+4,249*x['length']/peak,6,mix(d['primary'],'FFFFFF',.42))
        if x['hit']:dot(b,L+117+249*x['position']/peak,b.y+7,4.2,d['secondary'])
        word=str(x['position']+1) if x['hit'] else '未出现'
        b.label(R,b.y,word+' / '+str(x['length']),10,d['ink'],True,'right')
        b.y+=pitch
    hits=sorted((x for x in group if x['hit']),key=lambda x:x['position'])
    early,late=hits[0],hits[-1]
    note='条长按首答总字符数绘制，圆点标示全名首现。'
    if early['position']!=late['position']:
        note+='%s 在第 %d 个字符写出全名，%s 在第 %d 个，相差 %d 个字符。'%(
            early['name'],early['position']+1,late['name'],late['position']+1,late['position']-early['position'])
    else:
        note+='%d 份首答中有 %d 份写出全名，首现均在第 %d 个字符。'%(len(group),len(hits),early['position']+1)
    _caption(b,note+'名称靠前不代表优先推荐。')
    return True


def _links(b,refs,limit,pitch):
    d=b.d
    cols=_platforms(d)
    cited={x['qid'] for x in refs}
    groups=sorted(d['groups'],key=lambda g:(g[0]['qid'] not in cited,
                  -len({x['bound'] for x in g}),not g[0]['choice']))[:limit]
    rows=[]
    for group in groups:
        vals=[]
        for _,names in cols:
            xs=[x for x in group if x['name'] in names]
            vals.append((sum(x['bound'] for x in xs),len(xs)))
        lead=group[0]
        rows.append((lead['code']+'  '+lead['topic'],vals))
    _title(b,'哪道原问的首答附有可定位引用')
    _columns(b,[n for n,_ in cols],rows,pitch,176,shade=True)
    shown=[x for g in groups for x in g]
    _caption(b,'每行用首份回答编号标识原问。颜色越深，可定位引用占比越高。图中 %d 份首答有 %d 份返回引用位置，仍需核实链接所指原文。'%
             (len(shown),sum(x['bound'] for x in shown)))


def _flow(b,pitch):
    """An alluvial diagram. Ribbon width on both banks = number of actual pairs."""
    pairs=b.d['pairs']
    if not pairs:return False
    d=b.d
    moves=Counter((x['role'],z['role']) for x,z in pairs)
    left=Counter(x['role'] for x,z in pairs)
    right=Counter(z['role'] for x,z in pairs)
    keys=sorted(left.keys()|right.keys(),key=lambda k:(-left[k]-right[k],k))
    _title(b,'原题复测，品牌角色如何变化')
    b.label(L,b.y,'首答（份）',9.8,d['muted'],True)
    b.label(R,b.y,'复测（份）',9.8,d['muted'],True,'right')
    b.y+=19
    row=max(19,pitch)
    total=row*max(3,len(keys))
    height=(total-7)/len(keys)
    scale=min(height,16)/max(1,max(left.values()),max(right.values()))
    for i,key in enumerate(keys):
        y=b.y+i*total/len(keys)+(height-12)/2
        b.label(L,y,key,10,d['ink'])
        b.label(L+80,y,str(left[key]),10.4,d['ink'],True,'right')
        b.label(R-80,y,str(right[key]),10.4,d['ink'],True)
        b.label(R,y,key,10,d['ink'],False,'right')
    paths=[]
    for i,key in enumerate(keys):
        for j,end in enumerate(keys):
            n=moves[key,end]
            if not n:continue
            def top(idx,offset,base):
                return b.y+idx*total/len(keys)+height/2+scale*(offset-base/2)
            y=top(i,sum(moves[key,z] for z in keys[:j]),left[key])
            yy=top(j,sum(moves[x,end] for x in keys[:i]),right[end])
            paths.append((key!=end,y,yy,scale*n))
    for change,y,yy,w in sorted(paths):
        edge=[]
        for step in range(33):
            t=step/32
            edge.append((L+91+t*(SPAN-182),y+(yy-y)*t*t*(3-2*t)))
        b.polygon(edge+[(x,v+w) for x,v in reversed(edge)],
                  d['secondary'] if change else mix('FFFFFF',d['primary'],.43))
    b.y+=total
    _caption(b,'共 %d 组同题、同平台的可比复测，%d 组角色改变。横带表示角色相同，斜带表示改变，带宽对应配对数。'%
             (len(pairs),sum(x['role']!=z['role'] for x,z in pairs)))
    return True


def _detail(b,refs,pitch):
    d=b.d
    _title(b,'逐份核对回答中的品牌与来源')
    heads=['原答与平台','全名','角色','链接记录 / 域名数','可定位引用']
    columns=[0,133,192,263,416]
    for x,v in zip(columns,heads):
        b.label(L+x,b.y,v,9.6,d['primary'],True)
    b.y+=18
    peak=max(1,max(x['links'] for x in refs))
    for x in refs:
        b.rect(L,b.y-3,SPAN,.5,d['line'])
        _label(b,L,x['code']+'  '+x['name']+(' 复测' if x['repeat'] else ''),128,9.8,d['ink'],True)
        b.label(L+133,b.y,'出现' if x['hit'] else '未出现',9.9,d['ink'])
        b.label(L+192,b.y,x['role'],9.9,d['ink'])
        b.rect(L+263,b.y+4,72,5.8,d['pale'])
        b.rect(L+263,b.y+4,72*x['links']/peak,5.8,d['primary'])
        _label(b,L+396,'%d / %d'%(x['links'],len(x['hosts'])),57,9.9,d['ink'],True,'right')
        b.label(L+416,b.y,'有' if x['bound'] else '未见',9.9,d['ink'])
        b.y+=pitch
    linked=[x for x in refs if x['links']]
    note='条长表示链接条数，域名去重计数。'
    if linked:
        note+='%d 份回答带链接，其中 %d 份返回了正文引用位置，须逐条核实原页能否支持回答中的说法。'%(
            len(linked),sum(x['bound'] for x in linked))
    else:note+='本组原答未返回链接记录，无法据此核对来源。'
    _caption(b,note)


def _passage(d,x,row):
    """Choose a contiguous, complete sentence with terms used in this chapter."""
    raw=d.get('bycode',{}).get(x['code'])
    if not raw:return ''
    sentences=re.split(r'(?<=[。！？])',public_text(raw))
    usable=[]
    for item in sentences:
        s=re.sub(r'^\s*(?:[-·•]\s+)?','',item).strip()
        if not 15<=len(s)<=86 or not s.endswith(('。','！','？')):continue
        if re.search(r'[|…]|^\d+[.、]|[一二三四五六七八九]、|[-]{2,}|\s\d+[.] ',s):continue
        if re.search('告诉我|我可以|你愿意|您愿意|如需|如果需要|我帮你',s):continue
        if s.count('“')!=s.count('”') or s in row['body'] or s in row['contrast']:continue
        # Reward a shared phrase, not repeated uses of the same word.
        terms={s[i:i+n] for n in (2,3) for i in range(len(s)-n+1)
               if re.fullmatch('[一-龥]+',s[i:i+n])}
        score=sum((len(t)-1)*(2*(t in row['body'])+(t in row['contrast'])) for t in terms)
        if score>=3:usable.append((score/(30+len(s)),s))
    return max(usable,key=lambda pair:pair[0])[1] if usable else ''


def _quote(b,text,source):
    start=b.y
    _text(b,source+'　'+text,10.65,17.6,b.d['ink'],pad=13)
    b.rect(L,start+1,1.8,b.y-start-5,b.d['secondary'])
    b.y+=10


def _excerpts(b,items):
    # Display a single source list beneath the question. The hanging labels
    # belong to the quotations, never to an independent stream of prose.
    width=min(122,max(f.measure(_name(x),9.9,True) for x,s in items)+12)
    for x,s in items:
        _label(b,L,_name(x),width-5,9.9,b.d['primary'],True)
        _text(b,s,10.7,17.6,b.d['ink'],pad=width)
        b.y+=7
    b.rect(L,b.y,SPAN,.5,b.d['line'])
    b.y+=6
    _text(b,'以上为同题原答节选，所述情况仍需核实。',9.45,15,b.d['muted'])
    b.y+=10


def _name(x):
    return x['code']+' '+x['name']+(' 复测' if x['repeat'] else '')


def _plot(b,key,refs,limit,pitch,chart):
    if chart:
        if key=='behavior':return _topics(b,refs,limit,pitch)
        if key=='recall':return _recognition(b,pitch)
        if key=='roles' and _positions(b,refs,pitch):return
        if key=='evidence' and _sources(b,limit,pitch):return
        if key=='strategy':return _links(b,refs,limit,pitch)
    if key=='special' and _flow(b,pitch):return
    _detail(b,refs,pitch)


def _next(key,plan):
    tests={'behavior':'哪些真实需求要先核实','recall':'如何验证自然入选',
           'roles':'什么会改变选择','evidence':'还要补查哪些原件',
           'special':'如何复核这次变化','strategy':'下一步验证什么'}
    actions={'behavior':'先核对实际需求','recall':'再测一次未点名的问法',
             'roles':'怎样检验备选方案','evidence':'先核对原始凭据',
             'special':'追加投入前再测什么','strategy':'如何决定是否继续'}
    return (actions if plan else tests).get(key,'下一步验证什么')


def _compose(b,row,refs,chart,tier,passages):
    d=b.d
    size,leading,pitch,limit=[
        (12.45,21.7,24,6),(12.3,21.2,23,6),(12.1,20.6,22,5),
        (11.9,20,21,5),(11.6,19,20,4),(11.2,18.2,19,4),(10.85,17.5,18,3)][tier]
    opening,body=('',row['body'])
    split=re.match(r'^(.{12,66}?[。！？])(.{46,})$',body)
    if split and tier<4 and split[1].count('“')==split[1].count('”'):
        opening,body=split.groups()
    if opening:
        _text(b,opening,size+.1,leading,d['ink'],True)
        b.y+=8
    _text(b,body,size,leading,f.TEXT)
    b.y+=12
    q=refs[0]['q'].strip()
    if q and q not in row['body'] and q!=row['title'] and tier<6 and len(q)<110:
        _quote(b,'“'+q+'”','原问 '+refs[0]['code'])
    key=row['key']
    extract=not chart and key in ('behavior','roles','strategy') and bool(passages)
    if extract and tier<5:
        _excerpts(b,passages[:3 if tier==0 else (2 if tier<3 else 1)])
    elif chart or tier<5:
        _plot(b,key,refs,limit,pitch,chart)
    if chart and tier==0 and passages:
        x,s=passages[0]
        _quote(b,s,_name(x)+' 节选')
    _text(b,row['contrast'],size,leading,f.TEXT)
    b.y+=11
    if len(b.contents)<2 or b.contents[-2][0]!=b.contents[-1][0]:
        _text(b,_next(key,d['plan']),11.8,21,d['primary'],True)
    _text(b,row['next'],size,leading,f.TEXT)
    b.y+=8
    _text(b,'原答　'+'　　'.join(_name(x) for x in refs),9.5,14.5,d['muted'])


def _continued(b,row,refs,chart):
    # Rare long-form input: retain the complete argument and keep the source
    # line with the end of the final paragraph even on a continuation.
    b.para(row['body'],11.7,20)
    if chart:
        probe=copy(b)
        probe.operations=[]
        probe.y=0
        _plot(probe,row['key'],refs,5,21,True)
        b.need(probe.y+56)
        _plot(b,row['key'],refs,5,21,True)
    b.para(row['contrast'],11.7,20)
    b.need(110)
    b.sub(_next(row['key'],b.d['plan']))
    refs_text='原答　'+'　　'.join(_name(x) for x in refs)
    lines=f.lines(row['next'],SPAN,11.7)
    while lines:
        space=int((769-b.y)/20)
        if len(lines)*20+8+15*len(f.lines(refs_text,SPAN,9.5))<=769-b.y:
            take=len(lines)
        else:take=min(space,len(lines)-3)
        if take<2 and take<len(lines):
            b.page(b.section+' · 续')
            continue
        for line in lines[:take]:
            b.label(L,b.y,line,11.7)
            b.y+=20
        lines=lines[take:]
    b.y+=8
    _text(b,refs_text,9.5,15,b.d['muted'])


def chapter(b,row,tag,index,chart=False):
    """Measure actual wrapped lines before committing one column to the page."""
    refs=[b.d['records'][k] for k in dict.fromkeys(row['refs'])]
    b.section_start(tag,row['title'])
    passages=[]
    if row['key'] in ('behavior','roles','strategy'):
        for x in refs:
            if x['qid']!=refs[0]['qid']:continue
            s=_passage(b.d,x,row)
            if s and not any(s==t for _,t in passages):
                passages.append((x,s))
    for tier in range(7):
        draft=copy(b)
        draft.operations=[]
        _compose(draft,row,refs,chart,tier,passages)
        if draft.y<=773:
            b.operations.extend(draft.operations)
            b.y,b.fig=draft.y,draft.fig
            return
    _continued(b,row,refs,chart)
