"""Apply the same bounded illustration compiler to both standard volumes."""
from . import graphics, cover, marks, folio, standard
from .study import checked, digest, short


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
    from .study import ask,dump
    from . import surface
    from . import outputs
    groups=outputs.groups(s,data) if s.get('v6') else datasets(s,data,j['book'])[0]
    d=s['standardDraft']
    strategy=j['book']=='strategy'
    direction=cover.SKILL.read_text('utf8').split('## 构图')[0]
    graphic=graphics.SKILL.read_text('utf8').split('## 布局')[0]
    skill=graphic+direction+graphics.SKILL.with_name('standard.md').read_text('utf8')
    brief=dict(brand=s['brand'],goal=s.get('goal','')[:480],brief=s.get('brief','')[:350],
               volume='策略册' if strategy else '洞察册',summary=d['opening']['basis' if strategy else 'decision'],
               scenes=[dict(topic=g['label'],question=data[g['tracks'][0]['code']]['question'],
                     lengths=[t['size'] for t in g['tracks']],mentions=[len(t['hits']) for t in g['tracks']]) for g in groups],
               chapters={k:[v['goal' if strategy else 'title'],v.get('visualTerms',[])] for k,v in d['articles'].items()})
    if s.get('v6'):
        skill=skill.replace('四题各有三条主线，每条的宽度来自首答字符数，全名位置由程序计算。主线周围的细线依据本题三份首答长度变化，呈现材质。','全部原问都将映射到图形外围或下沿，出现全名与原答的引用位置取自实测。')
        skill+="""
请独立创作两册各自的视觉语言。结合产品形态、工艺和数据形状决定轮廓。用 projection 选择环状坐标 orbit 或连续地形 flow，按企业选择，不因实体有圆形部件就固定选择环形。
profile 是整体轮廓，grain 是细微变化，线条随深度连续流动，正余弦角度按度。选择有意图的四色关系，第一色是主墨色，第二色与之冷暖对照，第三、四色用于连续变化。避免高饱和亮蓝与统一默认方案。
决定投影时首先判断业务最具辨识度的形态。产品源头的地貌、水体、地层及路径适合横向延展，用 flow。设备的旋转动作、织物循环与回流适合 orbit。不要让外包装形状支配设计。让主色和对比色有清楚的色相距离。用品牌与场景决定底色，不按图形或分册预设明暗。
另外输出 coverBackground 为本册封面底色的六位十六进制 RGB。caption 为二十字内视觉所表达的业务问题。每题的数据将由程序从每份首答重新计算。"""
        from . import report_colors
        active=report_colors.current(s)
        if active:
            brief['colorway']=active
            brief['coverBackground']=active['papers'][int(strategy)]
            skill+='优先遵循项目选定的 colorway，palette 按 colors 原顺序输出，封面底色直接使用本册指定的 coverBackground，不能另行改动。'
        else:
            skill+=report_colors.PROMPT.replace('与 brief 等字段并列的','与 palette 并列的')+'令 palette 与首套 colors 一致，coverBackground 对应首套方案中本册的 background。'
        brief.update(topics=list(dict.fromkeys(x['topic'] for x in data.values()))[:20],
                     questions=len(set(x['qid'] for x in data.values())),first=len(data),
                     named=sum(x['named'] for x in data.values()),mentions=sum(x['hit'] for x in data.values()))
    if s.get('v6'):
        from . import brand_cover
        spatial=brand_cover.identity(s)
        if spatial:
            brief['spatial']=spatial
            skill+='本项目以商业空间为视觉主体。绘制楼层与动线示意，按项目确定配色。不要把资料中的商圈名写成项目名，示意图不得作为实测平面图。'
    if s.get('v6') and s.get('reportStyle','whitepaper')=='whitepaper':
        # Keep the surface protocol for optional reprints, without importing magazine art direction.
        brief.pop('coverBackground',None)
        skill='''为白皮书设计一张白底行业主图，大片留白。找出有行业辨识度的产品结构、工艺或场景，将逐题数据嵌在轮廓上。商业选址按 spatial 的真实楼层与业态画建筑或场馆示意。其他项目按品牌选择轮廓，水系地貌用流线，旋转设备用环线。用 profile 决定整体形态，grain 决定纹理。用高对比、色觉友好的品牌色区分数据点和线，避免大片填色。坐标、多图和分布分析放在内页。请为每章从输入词中选出有比较价值的词。不得捏造数据。
只返回一个 JSON 对象。包含 motif（业务视觉依据）、palette（四个六位 RGB 色值）、chapters（各章编号到词列表）、caption（简述图形表达的业务问题）。主图必须给出 projection（flow 或 orbit）、profile 和 grain（由 z 和 u 在 0 到 1 上与角度制 sin、cos 构成的连续表达式）。'''
        if active:
            brief['coverBackground']=active['papers'][int(strategy)]
            skill+='沿用 colorway.colors，指定底色仅用于另选的品牌版。'
        else:skill+=report_colors.PROMPT.replace('与 brief 等字段并列的','与 palette 并列的')
    log.update(skill='report-graphics',skillHash=digest(skill),coverSkillHash=digest(direction))
    obj=ask(g,j['model'],skill+'\n本次数据\n'+dump(brief)+'\n信息密度要高。每一处视觉强调都应有对应的证据。',3850 if s.get('v6') and not active else 2400,.58,log)
    art=surface.validate(obj,brief)
    if s.get('v6'):
        if not active:art['colorOptions']=report_colors.proposals(obj)
        bg=report_colors.codes([obj.get('coverBackground')],1)
        if active:art['coverBackground']=brief['coverBackground']
        elif bg:art['coverBackground']=bg[0]
        elif obj.get('paper') in ('light','dark'):art['paper']=obj['paper']
        art['caption']=str(obj.get('caption') or '')[:28]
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
