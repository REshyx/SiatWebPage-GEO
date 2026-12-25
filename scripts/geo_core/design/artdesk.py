"""Apply the same bounded illustration compiler to both standard volumes."""
from . import graphics, cover, marks
from ..layout import folio
from ..capture import standard
from ..study import checked, digest, short


def datasets(s,data,book):
    m=standard.plan(s)
    qs=m['rows']
    # Choose four contrasting questions. Do not select on the basis of positive sentiment.
    focus=[q for q in qs if q['priority']] if book=='strategy' else qs
    def count(q):
        return sum(data[q['id']+letter]['hit'] for letter in 'ABC')
    order=sorted(focus,key=lambda q:(not standard.choice(q),q['named'],q['id']))
    picks=[]
    for group in ([q for q in order if standard.choice(q)], [q for q in order if q['named']],order):
        for q in sorted(group,key=count)+sorted(group,key=count,reverse=True):
            if not any(q['intent']==a['intent'] for a in picks):
                picks.append(q)
                if len(picks) in (1,2) and group is not order:
                    break
                if len(picks)==4:
                    break
        if len(picks)==4:
            break
    groups=[]
    for q in picks:
        tracks=[]
        for k in 'ABC':
            a=data[q['id']+k]
            tracks.append(cover.track(a['code'],short(a['model']),s['answers'][a['id']]['answer'],s['brand']))
        groups.append(dict(label=q['id']+'  '+q['intent'],tracks=tracks))
    longest=max(t['size'] for g in groups for t in g['tracks'])
    rows=[]
    for i,g in enumerate(groups):
        for k,t in enumerate(g['tracks']):
            vals=dict(g=i,G=len(groups),k=k,K=3,a=t['size']/longest,b=int(bool(t['hits'])))
            rows.append(graphics.row(t['model'],str(t['size']),vals,
                    [dict(p=z/t['size'],color=k) for z in t['hits']],i))
    front=graphics.dataset('四道题的首答篇幅与品牌出现位置','仅选取首答。',
        'g 为题目序号，G 为题目数，k 为同题模型序号，K 为模型数。a 为原答字符数除以图内最大值，b 为有无全名。p 为全名出现位置。C 按题着色。',rows)
    strategy=book=='strategy'
    rows=[]
    for topic in standard.topics(m):
        aa=[r for r in data.values() if not r['repeat'] and r['topic']==topic]
        if strategy:
            n=sum(bool(r['refs']) for r in aa)
        else:
            n=sum(r['hit'] for r in aa)
        rows.append(graphics.row(topic,str(n)+' / '+str(len(aa)),dict(a=n/len(aa)),color=len(rows)%4))
    chart=graphics.dataset('按主题看有随答链接的首答' if strategy else '按主题看写出品牌全名的首答',
        '每份首答只计一次。'+('链接可能来自检索结果，需打开原页再核实。' if strategy else '包含点名题，只核对出现情况，不代表推荐率。'),
        'a 是每行计数除以该主题首答数，取值零到一。只用 a 作定量编码，共用零点和量尺。',rows)
    return groups,dict(cover=front,topics=chart)


def design(g,s,j,data,log):
    from ..study import ask,dump
    from . import surface
    d=s['standardDraft']
    strategy=j['book']=='strategy'
    chapters={k:[v['goal' if strategy else 'title'],v.get('visualTerms',[])] for k,v in d['articles'].items()}
    if s.get('v6'):
        from . import vector_plate
        return vector_plate.design(g,s,j,chapters,log)
    groups=datasets(s,data,j['book'])[0]
    direction=cover.SKILL.read_text('utf8').split('## 构图')[0]
    graphic=graphics.SKILL.read_text('utf8').split('## 布局')[0]
    skill=graphic+direction+graphics.SKILL.with_name('standard.md').read_text('utf8')
    brief=dict(brand=s['brand'],goal=s.get('goal','')[:480],brief=s.get('brief','')[:350],
               volume='策略册' if strategy else '洞察册',summary=d['opening']['basis' if strategy else 'decision'],
               scenes=[dict(topic=g['label'],question=data[g['tracks'][0]['code']]['question'],
                     lengths=[t['size'] for t in g['tracks']],mentions=[len(t['hits']) for t in g['tracks']]) for g in groups],
               chapters=chapters)
    log.update(skill='report-graphics',skillHash=digest(skill),coverSkillHash=digest(direction))
    obj=ask(g,j['model'],skill+'\n本次数据\n'+dump(brief)+'\n信息密度要高。每一处视觉强调都应有对应的证据。',2400,.58,log)
    art=surface.validate(obj,brief)
    art.update(skill=log['skill'],skillHash=log['skillHash'],coverSkillHash=log['coverSkillHash'],
               model=j['model'],used=['cover','topics'],protocol='surface-v1')
    log['fallback']=art['fallback']
    return art


def compile_art(s,data,book):
    art=s.get('standardDraft',{}).get('art',{}).get(book)
    if not art:
        return {},[]
    groups,sets=datasets(s,data,book)
    if art.get('protocol')=='surface-v1':
        return dict(cover=art,topics=sets['topics']),groups
    scenes,_=graphics.prepare(sets,art)
    return scenes,groups


def front(b,art,groups):
    guide=graphics.draw_front_plot(b,art['scene'],art['data']['rows'],groups,((folio.L+folio.R)/2-176,202,352,352))
    for i,g in enumerate(groups):
        x=folio.L+(i%2)*242
        y=567+19*(i//2)
        b.rect(x,y+3,7,7,art['palette'][i])
        b.label(x+13,y,folio.shorten(g['label'],213,10),10,folio.INK,True)
    b.y=608
    if art['scene']['separated']:
        guide='按图例顺序从外向内读，每组三圈依次为 DeepSeek、千问、豆包。从正上方顺时针读，线宽表示首答篇幅，黑点为品牌全名出现位置。'
    b.note('四道原问，十二份首答。'+guide)


def overview(b,art,plan,qs,data):
    b.section_start('主题对照','哪些主题能继续查到原页？' if plan else '换一个问题，模型还会提到它吗？')
    if 'scene' in art:
        graphics.figure(b,'topics',{},art)
    else:
        from . import highlights
        highlights.atlas(b,qs,data,plan)
    b.sub('逐题核对')
    if plan:
        b.para('先查随答链接与原答中的具体说法能否对应。把页面发布日期、适用对象和限制写在同一条核对记录里。有检索轨迹但没有随答链接的回答单列，避免把缺少出处误读成内容错误。')
    else:
        b.para('同一主题下，提问是否点名会影响读数。下表展示点名问法，后页再看未点名的选择题。两组任务不同，应当分开解读。')
    pool=[q for q in qs if q['named']]
    if not pool:
        pool=qs
    rows=[]
    for q in pool[:5]:
        cells=[data[q['id']+k] for k in 'ABC']
        rows.append([q['id'],q['text']]+[('有链接' if a['refs'] else '未附') if plan else ('有全名' if a['hit'] else '未写') for a in cells])
    b.table(['编号','原问节选','DeepSeek','千问','豆包'],rows,[10,49,15,13,13],size=9.5,lead=13,pad=4)
    b.note('按题号展示前几道原问。'+('有链接仅表示平台记录了来源。' if plan else '全名出现包括保留、反对和列举。'))
