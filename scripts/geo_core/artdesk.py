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
    groups,sets=datasets(s,data,j['book'])
    d=s['standardDraft']
    strategy=j['book']=='strategy'
    direction=cover.SKILL.read_text('utf8').split('## 构图')[0]
    brief=direction+"""
本次只做 cover 和 topics 两幅。封面轨迹只用首答，按四道题分组，每组三条依次为 DeepSeek、千问、豆包。
每组应容易分辨，曲线之间保持间距，避免装饰盖住主线。图例具体说明如何读顺序。正文 topics 只用统一的线性刻度，
每行独立小画布，width 280、height 24、shared 为 false，以 a 编码长度，不写固定比例。无需其他图。"""
    snap=dict(materials=dict(brand=s['brand'],cases=[dict(name=g['label']) for g in groups]),
              article=dict(summary=dict(body=d['opening']['basis' if strategy else 'decision'])),
              standardBrief=brief+('策略篇采用纵向结构和梅紫配色。' if strategy else '洞察篇采用横向结构和松绿配色。'))
    log['coverSkillHash']=digest(direction)
    obj=graphics.propose(g,j['model'],snap,sets,log)
    art=dict(skill=log['skill'],skillHash=log['skillHash'],coverSkillHash=log['coverSkillHash'],
             model=j['model'],headline=graphics.question(obj.get('headline','')),
             palette=[v.lstrip('#') for v in obj['palette']],figures=obj['figures'])
    compiled,errors=graphics.prepare(sets,art)
    checked('cover' in compiled,'封面未通过校验，请重试设计。'+str(errors.get('cover',''))[:48])
    art['fallback']=log['fallback']=errors
    art['used']=list(compiled)
    return art


def compile_art(s,data,book):
    art=s.get('standardDraft',{}).get('art',{}).get(book)
    if not art:
        return {},[]
    groups,sets=datasets(s,data,book)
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
    graphics.figure(b,'topics',{},art)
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
