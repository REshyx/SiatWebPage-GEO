"""A scoped DeepSeek drawing pass over an immutable longform snapshot."""
import json
import re
from collections import Counter
from ..paths import SKILLS
from . import cover, marks
from ..layout import folio as f
from ..study import ask, checked, digest, now

JOB='edGraphics'
SKILL=SKILLS / 'report-graphics'/'SKILL.md'


def row(title,value,values,points=(),color=0,detail=''):
    return dict(title=title,value=value,values=values,points=list(points),color=color,detail=detail)


def dataset(title,note,fields,rows):
    return dict(title=title,note=note,fields=fields,rows=rows)


def fraction(title,items,note):
    values=[row(name,'%s / %s'%(k,total),dict(a=k/max(total,1)),color=i)
            for i,(name,k,total) in enumerate(items)]
    return dataset(title,note,'a 是该项占比，范围零到一。',values)


def model_order(groups):
    seq=[tuple(t['model'] for t in c['tracks']) for c in groups]
    return '模型依次为'+'、'.join(seq[0])+'。' if len(set(seq))==1 else ''


def facts(s,e,snap):
    data=snap['materials']
    a=data['answers']
    groups=cover.measure(s,e,data)
    article=snap['article']
    longest=max(t['size'] for c in groups for t in c['tracks']) or 1
    tracks={}
    for g,c in enumerate(groups):
        for k,t in enumerate(c['tracks']):
            offsets=[dict(p=o/max(1,t['size']),color=k) for o in t['hits']]
            values=dict(g=g,k=k,G=len(groups),K=len(c['tracks']),a=t['size']/longest,b=int(bool(offsets)))
            tracks[t['code']]=row(t['model'],str(t['size']),values,offsets,g)
    result={'cover':dataset('全名在首答中的位置','全名按原文逐字匹配，未合并复测。',
        'g 题目序号，G 题目数，k 同题模型序号，K 同题模型数。序号从零开始。a 为本答字符数除以全场最长回答字符数，b 为是否出现全名。point 是每次出现，p 是在该回答中的相对位置。每条回答均要有可见轨迹，每个 point 在轨迹上用 p 定位。按 g 分组、k 分轨；C 代表题目。',list(tracks.values()))}
    rows=[]
    for i,c in enumerate(groups):
        ts=c['tracks']
        hits=sum(bool(t['hits']) for t in ts)
        points=[dict(v=int(bool(t['hits'])),color=k,u=(k+.5)/len(ts)) for k,t in enumerate(ts)]
        rows.append(row(c['label'],f'{hits} / {len(ts)}',dict(a=hits/len(ts)),points,i))
    result['summary']=dataset('什么问题会带出品牌全名？','按题统计写出全名的首答份数。提及不代表推荐。',
        'a 出现全名的回答比例，point 是每份回答，u 是模型等分区中点，v 是该回答是否出现全名，取零或一。请明确分辨零与一，用 v 乘以标记半径，零值不要画实心。',rows)
    result['summary']['models']=[t['model'] for t in groups[0]['tracks']] if model_order(groups) else []
    for i,c in enumerate(groups):
        key='case'+str(i)
        if key not in article:
            continue
        ids=[t['code'] for t in c['tracks']]
        if not any(tracks[x]['points'] for x in ids) and len(data['cases'][i]['terms'])>=2 and len(ids)<=4:
            rows=[]
            for term in data['cases'][i]['terms']:
                found=[k for k,x in enumerate(ids) if term in a[x]['excerpt']]
                points=[dict(u=(k+.5)/len(ids),color=k) for k in found]
                models='、'.join(a[ids[k]]['model'] for k in found)
                rows.append(row(term,models or '未出现',dict(a=len(found)/len(ids),K=len(ids)),points,i))
            result[key]=dataset('各份首答中的名称或条件','逐字匹配每份首答开头最多 1,750 字。提及可能含提醒或劝退。模型顺序为'+'、'.join(a[x]['model'] for x in ids)+'。',
                'K 为模型数量，a 为命中该词的回答占比。point 只含命中项，u 是模型固定位置，依次位于 K 个等分区的中点。M 为模型色。请让同一模型的标记在各行对齐。',rows)
            result[key]['models']=[a[x]['model'] for x in ids]
        else:
            rows=[]
            for k,x in enumerate(ids):
                r=tracks[x]
                rows.append(row(x+'  '+a[x]['model'],str(len(r['points']))+' 次   '+a[x]['label'],dict(b=r['values']['b']),
                                r['points'],k,a[x]['extract']))
            result[key]=dataset('品牌出现的位置与回答立场','标记只表示全名出现。复核标签与原答分列，对象存疑的评价不能当作企业事实。',
                '每行一个模型。仅编码 point，每个点是一次全名出现，p 为在本份回答的相对位置。按 p 在等长、全程可见的轨迹上定位。多个点相距极近，须用 j 的奇偶错层或引线做细节放大。',rows)
    links=[(x,r) for x,r in a.items() if r['records'] and r['batch']=='首答'][:9]
    if links:
        top=max(r['records'] for x,r in links)
        rows=[]
        for x,r in links:
            pairs=r['records'],r['domains']
            vals=dict(a=pairs[0]/top,b=pairs[1]/top)
            rows.append(row(x+'  '+r['model'],'%d / %d'%pairs,vals,color=tracks[x]['color']))
        result['links']=dataset('链接记录和去重域名相差多少？','右列为链接记录数 / 去重域名数。只展示前九份有记录的首答。未确认检索不计为零，检索返回不等于引用。',
            'a 链接记录数，b 去重域名数，二者除以相同的全场最大记录数。b 不超过 a。使用相同量尺清楚对照 a 和 b。',rows)
    if 'repeat' in article:
        pairs=[]
        for code,r in a.items():
            if r['batch']=='首答':
                continue
            base=next((x for x in tracks if a[x]['qid']==r['qid'] and a[x]['model']==r['model']),None)
            if base:
                pairs.append((base,code))
        lengths={x:len(cover_text(s,e,x)) for pair in pairs for x in pair}
        top=max(lengths.values(),default=0) or 1
        rows=[row(a[x]['model'],str(lengths[x])+' → '+str(lengths[y]),
                  dict(a=lengths[x]/top,b=lengths[y]/top),color=j,
                  detail=x+'  '+a[x]['label']+'    /    '+y+'  '+a[y]['label']) for j,(x,y) in enumerate(pairs[:5])]
        if rows:
            result['repeat']=dataset('同题复测，原答篇幅怎样变化？','字符数保留空白与格式符。篇幅变化不能用来判断品牌角色稳定性。按同题同模型配对，最多五组。',
                'a 首答字符数，b 后续回答字符数，共同除以最大字符数。两者无大小约束，请用有方向的轨迹展示前后变化。',rows)
    for key in ('service','test'):
        if key in article:
            cells=article[key]['rows']
            rows=[row(t,v,dict(a=(i+1)/len(cells)),color=i,detail=z) for i,(t,v,z) in enumerate(cells)]
            result[key]=dataset('从操作到核验' if key=='service' else '下一轮，如何检验这些判断？',
                 '建议方案，需用实际记录核实。' if key=='service' else '各项为独立验证建议，顺序不代表优先级。',
                 'a 是已走到的步骤占比。每个图是一个连续服务节点。' if key=='service' else '各行是并列的检验项目。用 i 表达不同方位或不同纹理，不表示大小。',rows)
    for i,v in enumerate(data['series']):
        result['history'+str(i)]=fraction(v['title'],[(t,k,v['total']) for t,k in v['items']],v['page']+'，仅用本页历史口径，不与本批相加。')
    if data['samples']:
        counts=Counter(x['tag'] for x in data['samples'])
        result['screen']=fraction('展示词条与业务的相关性',[(t,k,len(data['samples'])) for t,k in counts.most_common()],'按本次模型复核，只适用于所列样例。')
    if data['questions']:
        origin=Counter(x['origin'] for x in data['questions']).most_common(1)[0][0]
        sel=[x for x in data['questions'] if x['origin']==origin]
        counts=Counter(x.get('intent') or '未标注' for x in sel)
        result['questions']=fraction('候选题中的需求',[(t,k,len(sel)) for t,k in counts.most_common(7)],'来源为“'+origin+'”，按意图展示前七类。题量不代表搜索量。')
    return result


def cover_text(s,e,x):
    from ..reports.edition import evidence
    return evidence(s,e,x)['answer']


def propose(g,model,snap,sets,log):
    skill=SKILL.read_text('utf8')
    log.update(skill='report-graphics',skillHash=digest(skill))
    brief=dict(brand=snap['materials']['brand'],summary=snap['article']['summary']['body'][:360],figures={})
    for k,v in sets.items():
        brief['figures'][k]=dict(purpose=v['title'],fields=v['fields'],count=len(v['rows']),
             labels=[r['title'] for r in v['rows']][:12],points=[len(r['points']) for r in v['rows']][:12],
             values=[r['values'] for r in v['rows']][:18],details=[r['points'][:12] for r in v['rows']][:12])
    brief['scenes']=[x['name'] for x in snap['materials']['cases']][:12]
    if snap.get('standardBrief'):
        skill+='\n'+snap['standardBrief']
    if list(sets)==['cover']:
        skill+='\n本次任务只设计封面，忽略正文要求。依据行业相关物件与运动选择独特构图。上一版若用了横向分组，这次请探索不同的布局，例如借助旋转对称或透视投影。封面只写 cover，轨迹务必用 trace。'
    skill+='\n封面以 IEEE VIS 级别的原创数据主图为目标，产品结构决定构图，保留多尺度细节和关键数据。正文平衡可读性与设计感，克制、精确，避免纹理遮住数据，不依赖颜色区分含义。图例只描述顺序、几何编码和数据，不要写具体颜色名，系统会允许读者更换配色。'
    return ask(g,model,skill+'\n本次数据\n'+json.dumps(brief,ensure_ascii=False),10500,.52,log)



def prepare(sets,art,body_only=False):
    palette=art['palette']
    checked(isinstance(palette,list) and len(palette)==4 and
            all(isinstance(x,str) and marks.HEX.fullmatch(x) for x in palette),'调色板无效')
    out={}
    errors={}
    for k,d in sets.items():
        if body_only and k=='cover':
            continue
        try:
            rows=d['rows']
            checked(0<len(rows)<=(36 if k=='cover' else 10),'该组记录超出单图容量')
            scene=marks.compile_scene(art['figures'][k],rows,palette,k=='cover')
            fields=set(scene['bound'])
            if k=='topics':
                checked('a' in fields and not art['figures'][k].get('shared'),'缺少主题计数或分行')
            elif k=='summary':
                checked(fields.intersection({'v','a'}),'未区分是否出现')
            elif k in ('links','repeat'):
                checked({'a','b'}<=fields,'缺少对比变量')
            elif k=='cover':
                checked(len(set(r['color'] for r in rows))<=4,'场景数量过多')
            elif k=='test':
                checked(fields.intersection({'i','n'}),'未区分不同验证项')
            elif any('p' in pt for r in rows for pt in r['points']):
                checked('p' in fields,'未绑定原文位置')
            elif k.startswith('case') and 'models' in d:
                checked('u' in fields,'未绑定模型位置')
            else:
                checked(fields.intersection({'a','b','v','point','i','k','g'}),'没有绑定记录')
            out[k]=dict(scene=scene,data=d,palette=palette,headline=question(art['headline']),layers=art['figures'][k]['layers'])
        except (ArithmeticError,ValueError,TypeError,SyntaxError,KeyError,AttributeError,IndexError) as exc:
            errors[k]=str(exc)[:90]
    return out,errors


def question(text):
    if '：' in str(text) or not re.fullmatch(r'[^<>{}\x00-\x1f%％0-9]{3,30}[?？]',str(text)):
        return '哪些问题的首答中出现了品牌全名？'
    return str(text)


def execute(w,s,j,log):
    from ..reports import edition
    from ..layout import feature_layout
    with w.db() as c:
        snap,original=cover.source(c,s,j['sourceReport'],j['edition'])
    e=edition.entry(s,j['edition'])
    checked(e['pack']['evidence']==snap['evidence'],'原报告证据有变动')
    sets=facts(s,e,snap)
    only=j.get('coverOnly') or snap['materials'].get('reading')
    selection={'cover':sets['cover']} if only else sets
    obj=propose(w.G,j['model'],snap,selection,log)
    headline=question(obj.get('headline',''))
    art=dict(skill=log['skill'],skillHash=log['skillHash'],model=j['model'],at=now(),
             source=j['sourceReport'],headline=headline,palette=[str(x).lstrip('#') for x in obj['palette']],
             figures=obj['figures'])
    drawing,errors=prepare(selection,art)
    log['fallback']=art['fallback']=errors
    art['separatedTracks']=drawing.get('cover',{}).get('scene',{}).get('separated',False)
    checked(drawing,'没有可用设计，已保留原版')
    data=snap['materials']
    design=cover.default(cover.measure(s,e,data))
    body_at=snap.get('bodyAt',snap['at'])
    if only and 'artwork' in snap:
        body,_=prepare(sets,snap['artwork'],body_only=True)
        drawing.update(body)
    html,pdf,b=feature_layout.typeset(data,e,snap['article'],body_at,design,drawing)
    if only:
        mark='<svg id="p2"'
        checked(mark in original and original.partition(mark)[2]==html.partition(mark)[2]
                and len(b.pages)==snap['pages'],'正文排版已变更，已保留原版')
        snap['coverArtwork']=art
    else:
        snap.pop('coverArtwork',None)
        snap['artwork']=art
    snap.update(cover=design,at=art['at'],bodyAt=body_at,pages=len(b.pages),figures=b.fig)
    return snap,html,pdf



def front(b,art,groups,brand,day,title):
    b.page('')
    b.custom_front=True
    b.scene_boxes={}
    b.rect(f.L,43,f.SPAN,1.35,f.INK)
    b.label(f.L,55,'GEO    /    SEARCH INSIGHTS',9.5,f.FOREST,True)
    b.label(f.R,55,day,10,f.GRAY,False,'right')
    b.label(f.L,84,f.shorten(brand,f.SPAN,17,True),17,f.CLAY,True)
    b.label(f.L,113,title,32,f.INK,True)
    b.label(f.L,161,art['headline'],13.4,f.GRAY)
    scene=art['scene']
    guide=draw_front_plot(b,scene,art['data']['rows'],groups)
    tracks=[r for c in groups for r in c['tracks']]
    hits=sum(len(r['hits']) for r in tracks)
    found=sum(bool(r['hits']) for r in tracks)
    for j,t in enumerate(f.lines(guide,f.SPAN,9.5)):
        b.label(f.L,600+j*14,t,9.5,f.GRAY)
    width=f.SPAN/len(groups)
    for i,c in enumerate(groups):
        x=f.L+width*i
        color=art['palette'][i%4]
        b.rect(x,649,width-8,2.8,color)
        b.label(x,660,f.shorten(c['label'],width-7,11.3,True),11.3,f.INK,True)
        counts=[len(r['hits']) for r in c['tracks']]
        line='%d / %d 份出现   ·   %d 次'%(sum(map(bool,counts)),len(counts),sum(counts))
        b.label(x,681,f.shorten(line,width-6,10),10,f.GRAY)
        b.scene_boxes[c['qid']]=(x,647,x+width-5,701)
    b.rect(f.L,709,f.SPAN,.7,f.LINE)
    b.label(f.L,722,'%d 份首答中有 %d 份写出品牌全名，共出现 %d 次。'%(len(tracks),found,hits),13.2,f.INK,True)
    b.label(f.L,748,'按原文逐字匹配，提及不代表推荐。复测另列。点击上方场景可跳至对应分析。',9.8,f.GRAY)
    b.rect(f.L,772,f.SPAN,.7,f.LINE)
    b.label(f.L,782,b.edition,9.2,f.INK,True)
    b.label(f.R,782,'首答样本    %02d 题   ·   %02d 答'%(len(groups),len(tracks)),9.3,f.GRAY,False,'right')
    b.page('阅读目录')


def figure(b,key,d,art):
    if key.startswith('case'):
        c=d['cases'][int(key[4:])]
        b.quote('“'+d['answers'][c['ids'][0]]['question']+'”   ['+c['qid']+']')
    scene,ds=art['scene'],art['data']
    rows=ds['rows']
    guide=scene['guide']
    if ('models' in ds and key.startswith('case') and '空心' in guide
            and all(layer[0]=='point' for layer in art['layers'] if layer[1]=='ring')):
        guide=guide.replace('空心圈','留白').replace('空心点','留白')
    if key=='service' and '节点' in guide:
        guide='按所列步骤阅读。色彩区分各步骤，图示进度不代表实际完成率。'
    if key=='repeat' and '浅色' in guide and '深色' in guide:
        guide='浅色为首答，深色为后续回答。横坐标表示字符数，两次回答共用同一刻度。'
    cap=guide+'  '+ds['note']
    if key=='repeat' and d['repeats']:
        cap+='  '+'。'.join('%s %s / %s 组'%(t,k,n) for c in d['repeats'] for t,k,n in c['rows'])+'。'+d['repeats'][0]['limit']
    if scene['shared']:
        shared_figure(b,art,cap)
        return
    action=key in ('service','test')
    ratio=scene['width']/scene['height']
    rh=min(53,185/len(rows))
    entries=[]
    left=98 if not action else 70
    right=max(68,min(145,max(f.measure(r['value'],10) for r in rows)+5))
    plot=82 if action else f.SPAN-left-right-14
    for r in rows:
        a=f.lines(r['title'],left-5,10,True)
        v=f.lines(r['value'],f.SPAN-left-plot-14 if action else right,10)
        detail=f.lines(r['detail'],f.SPAN-left-plot-14 if action else f.SPAN,9.4) if r['detail'] else []
        h=max(15*max(len(a),len(v))+6,min(rh,plot/ratio+7))
        if action:
            h=max(h,14*len(v)+13*len(detail)+9)
        entries.append((a,v,detail,h))
    total=sum(h+(0 if action else 13*len(detail)+3*bool(detail)) for a,v,detail,h in entries)
    y=b.figure(ds['title'],cap,total)
    for i,(a,v,detail,h) in enumerate(entries):
        if i:
            b.rect(f.L,y,f.SPAN,.45,f.LINE)
        for j,t in enumerate(a):
            b.label(f.L,y+h/2-6+(j-(len(a)-1)/2)*14,t,10,f.INK,True)
        marks.draw(b,scene,i,f.L+left,y+3,plot,h-6)
        for j,t in enumerate(v):
            if action:
                b.label(f.L+left+plot+14,y+4+14*j,t,10,f.INK)
            else:
                b.label(f.R,y+h/2-6+(j-(len(v)-1)/2)*14,t,10,f.INK,False,'right')
        for j,t in enumerate(detail):
            if action:
                b.label(f.L+left+plot+14,y+5+len(v)*14+13*j,t,9.4,f.GRAY)
            else:
                b.label(f.L,y+h+13*j,t,9.4,f.GRAY)
        y+=h+(0 if action else 13*len(detail)+3*bool(detail))


def shared_figure(b,art,caption):
    ds=art['data']
    scene=art['scene']
    if aligned_figure(b,art,caption):
        return
    entries=[]
    width=206 if any(r['detail'] for r in ds['rows']) else 159
    for r in ds['rows']:
        label=f.lines(r['title'],width-13,10.2,True)
        value=f.lines(r['value'],width-13,9.8)
        detail=f.lines(r['detail'],width-13,9.2) if r['detail'] else []
        entries.append((label,value,detail))
    gap=9 if len(entries)<5 else 5
    height=sum(14*(len(a)+len(v))+13*len(d)+gap for a,v,d in entries)
    h=max(height,165)
    y=b.figure(ds['title'],caption,h)
    marks.draw(b,scene,0,f.L,y,f.SPAN-width-19,h)
    y+=(h-height)/2
    x=f.R-width
    for i,(label,value,detail) in enumerate(entries):
        b.rect(x,y+3,5,7,art['palette'][ds['rows'][i]['color']%4])
        for lines,size,color,bold,lead in [(label,10.2,f.INK,True,14),(value,9.8,f.INK,False,14),(detail,9.2,f.GRAY,False,13)]:
            for t in lines:
                b.label(x+12,y,t,size,color,bold)
                y+=lead
        y+=gap



def draw_front_plot(b,scene,rows,groups,box=None):
    box=box or ((f.L+f.R)/2-198,182,396,396)
    traces=scene['traces']
    x,y,scale=marks.fit(scene,*box)
    starts=[line[0] for _,line,_ in traces]
    ends=[line[-1] for _,line,_ in traces]
    def spaced(values):
        ys=sorted(pt[1] for pt in values)
        return all((v-u)*scale>12 for u,v in zip(ys,ys[1:]))
    horizontal=(all(pt[0]<55 for pt in starts) and all(pt[0]>305 for pt in ends)
                and spaced(starts) and spaced(ends))
    marks.draw(b,scene,0,*box)
    if scene['separated']:
        cx,cy=x+180*scale,y+180*scale
        count=sum(bool(r['points']) for r in rows)
        b.arc(cx,cy,26*scale,26*scale,0,6.283185307,'FFFFFF')
        b.label(cx,cy-14,'%d / %d'%(count,len(rows)),14,f.INK,True,'center')
        b.label(cx,cy+5,'提及全名',8.2,f.GRAY,False,'center')
        return ('从外到内依次对应下方各题。'+model_order(groups)+
                '每圈一份首答，线宽表示字符数。从正上方顺时针读，每格为全文的十分之一，黑点表示全名位置。')
    if horizontal:
        for i,line,_ in traces:
            a,z=line[0],line[-1]
            b.label(f.L,y+a[1]*scale-5,f.shorten(rows[i]['title'],48,9,True),9,f.INK,True)
            b.label(f.R,y+z[1]*scale-5,rows[i]['value']+' 字符',9,f.INK,False,'right')
        if (len(set(round(pt[0],1) for pt in starts))==1 and len(set(round(pt[0],1) for pt in ends))==1
                and len(set(round(pt[2],2) for pt in starts))>1):
            return '每条主线是一份首答。线宽表示原答字符数，从左到右是回答进度。黑点标出品牌全名在原文中的位置，密集处用引线分开。'
    guide=scene['guide']
    if not horizontal and not any(r['title'] in guide for r in rows):
        guide+='  '+model_order(groups)
    return guide


def aligned_figure(b,art,caption):
    scene=art['scene']
    ds=art['data']
    rows=ds['rows']
    centers=scene['centers']
    if any(r['detail'] for r in rows) or None in centers or len(centers)<2:
        return False
    lw=max(f.measure(r['title'],10,True) for r in rows)
    rw=max(f.measure(r['value'],9.6) for r in rows)
    span=f.SPAN-lw-rw-15
    if span<215:
        return False
    limit=225
    x,y,scale=marks.fit(scene,f.L+lw+7,0,span,limit)
    if min(z-a for a,z in zip(centers,centers[1:]))*scale<16:
        return False
    h=scale*(scene['box'][3]-scene['box'][1])
    if h<78:
        return False
    columns=scene['columns']
    models=ds.get('models',[])
    headings=models and len(columns)==len(models) and all(len(columns.get(i,()))==1 for i in range(len(models)))
    if headings:
        xs=[x+scale*next(iter(columns[i])) for i in range(len(models))]
        headings=all(r-l>50 for l,r in zip(xs,xs[1:]))
    top=b.figure(ds['title'],caption,h+(17 if headings else 0))
    if headings:
        for i,t in enumerate(models):
            b.label(xs[i],top,f.shorten(t,49,9.3,True),9.3,art['palette'][i%4],True,'center')
        top+=17
    x,y,scale=marks.fit(scene,f.L+lw+7,top,span,h)
    marks.draw(b,scene,0,f.L+lw+7,top,span,h)
    for i,r in enumerate(rows):
        pos=y+centers[i]*scale
        b.label(f.L,pos-6,r['title'],10,f.INK,True)
        b.label(f.R,pos-6,r['value'],9.6,f.INK,False,'right')
    return True
