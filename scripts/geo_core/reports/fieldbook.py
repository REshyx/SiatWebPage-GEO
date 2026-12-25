"""Print two independently readable books from a complete measured matrix."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import math
import re
from ..layout import folio as f
from ..capture import standard as std
from ..design import highlights as graphics, artdesk, surface
from ..study import now,short,digest,checked

TAU=math.tau
R,L,W=f.R,f.L,f.SPAN
MID=(L+R)/2
INK=f.INK
DIM=f.GRAY
PALE='E8E6DF'
AMBER='B27638'
RED='903D2E'
GREEN='316758'
PLUM='714262'


def ratio(v):
    return '%d / %d'%tuple(v)


def safe(t):
    return re.sub(r'[\U00010000-\U0010ffff\u200d\ufe0f]','',str(t)).replace('；','。')


def wheel(b,qs,data,nums):
    # Three measured tracks, one sector per prompt. Radius has no quantitative meaning.
    cy=395
    for i,q in enumerate(qs):
        a=-TAU/4+TAU*i/len(qs)
        mid=a+TAU/80
        color=GREEN if not q['named'] else RED
        for j,c in enumerate('ABC'):
            v=data[q['id']+c]
            b.arc(MID,cy,162-j*23,19,a+.009,a+TAU/40-.009,color if v['hit'] else PALE)
        b.arc(MID,cy,171,4,a+.009,a+TAU/40-.009,color)
        if q['priority']:
            b.arc(MID+88*math.cos(mid),cy+88*math.sin(mid),3.2,3.2,0,TAU,AMBER)
        b.label(MID+188*math.cos(mid),cy+188*math.sin(mid)-5,q['id'][1:],9,color,True,'center')
    b.label(MID,cy-27,ratio(nums['open']),25,INK,True,'center')
    b.label(MID,cy+9,'未点名求推荐中提及',10.6,DIM,False,'center')
    b.label(L,606,'每格是一份首答。由外向内依次为 DeepSeek、千问、豆包，灰格表示未写出品牌全名。',10,DIM)
    b.label(L,625,'外缘绿色为未点名题，陶红为点名题，内侧金点标出预先选定的复测题。题号见附录。',10,DIM)


def cover(b,qs,data,nums,plan):
    b.page('')
    front=b.scenes.get('cover',{})
    custom=front.get('protocol')=='surface-v1'
    accent=f.FOREST if custom else PLUM if plan else GREEN
    b.rect(L,44,W,1.2,accent)
    b.label(L,58,'FIELD STUDY     /     '+('02     STRATEGY' if plan else '01     SEARCH INSIGHTS'),9.6,accent,True)
    b.label(R,58,b.date,10,DIM,False,'right')
    b.label(L,93,f.shorten(b.brand,W,18,True),18,f.CLAY if custom else RED,True)
    b.label(L,124,b.title,32,INK,True)
    b.label(L,166,f.shorten(b.subtitle,W,14),14,DIM)
    if custom:
        surface.draw(b,front,b.groups,qs,data)
    elif 'cover' in b.scenes:
        artdesk.front(b,b.scenes['cover'],b.groups)
    elif not plan:
        wheel(b,qs,data,nums)
    else:
        b.label(L,228,'重点问题',10,INK,True)
        for i,model in enumerate(('DeepSeek','千问','豆包')):
            b.label(L+186+111*i,228,model,11,INK,True,'center')
        for j,q in enumerate(x for x in qs if x['priority']):
            y=270+j*40
            b.rect(L,y-19,W,.6,f.LINE)
            b.label(L,y-7,q['id'],9,DIM,True)
            b.label(L+36,y-7,f.shorten(q['intent'],100,10.8,True),10.8,INK,True)
            for i,c in enumerate('ABC'):
                x=L+186+111*i
                b.rect(x-20,y-.6,40,1.2,'BDB6B1')
                for off,k in ((-20,q['id']+c),(20,q['id']+c+'R')):
                    b.arc(x+off,y,7,7,0,TAU,PLUM if q['named'] else GREEN)
                    if not data[k]['hit']:
                        b.arc(x+off,y,5.6,5.6,0,TAU,'FFFFFF')
        b.rect(L,571,W,.6,f.LINE)
        b.label(L,591,'左点为首答，右点为复测。实心表示写出品牌全名，空心表示没有写出。',10,DIM)
        b.label(L,611,'紫色为点名题，绿色为未点名题。两次都写出全名，仍可能对具体条件给出不同说法。',10,DIM)
    b.rect(L,660,W,.7,f.LINE)
    metrics=[('实测原问',len(qs)),('首答',nums['first'][1]),('重点题复测',nums['repeat'][1]),('回答模型',3)]
    if custom:
        metrics=[('未点名求推荐 · 全名',ratio(nums['open'])),('点名提问 · 全名',ratio(nums['named'])),
                 ('首答 · 链接记录',nums['refs']),('复测 · 全名状态改变','%d / %d'%(nums['changes'],nums['repeat'][1]))]
    for i,(label,number) in enumerate(metrics):
        x=L+i*W/4
        b.label(x,680,number,21,accent,True)
        b.label(x,715,label,10,INK)
    b.rect(L,763,W,.7,f.LINE)
    b.label(L,777,'40 道模拟原问    /    120 份首答    /    24 份复测',9.5,INK,True)
    b.label(R,777,'样本内观察，不能推算市场份额或真实搜索量',9.2,DIM,False,'right')
    b.page('阅读目录')


def fit(b,tag,title,fn):
    n,fig=len(b.pages),b.fig
    for i,(size,lead) in enumerate(((11.7,21.8),(11.3,20.6),(10.8,18.5))):
        b.section_start(tag,safe(title))
        def para(t):
            b.para(safe(t),size,lead,after=12 if i<2 else 7)
        para.tight=i==2
        fn(para)
        if len(b.pages)==n+1 or i==2:
            return
        del b.pages[n:]
        b.contents.pop()
        b.fig=fig


def overview(b,top,nums,plan):
    def body(p):
        b.lead(top['priority' if plan else 'lead'])
        p(top['basis' if plan else 'decision'])
        vals=[('未点名求推荐',*nums['open']),('未点名询问其他事项',*nums['other']),('直接点名',*nums['named'])]
        vals=[x for x in vals if x[-1]]
        b.sub('把点名核实与主动选择分开看')
        p('。'.join('%s时，%d 份首答中有 %d 份写出全名'%(label,den,num) for label,num,den in vals)+'。回答也可能在复述、质疑或排除一个选项。判断是否入选，还要回看具体措辞。')
        b.sub('什么条件会改变投入顺序' if plan else '还要考虑另一种解释')
        p(top['trade' if plan else 'counter'])
        p(top['pilot' if plan else 'next'])
    fit(b,'执行摘要' if plan else '核心发现',top['strategy' if plan else 'headline'],body)


def topic_page(b,topic,i,qs,data,r,plan,graphic):
    rows=[a for a in data.values() if a['topic']==topic and not a['repeat']]
    code=r['code']
    a=data[code]
    def body(p):
        lead=safe(r['why' if plan else 'lead'])
        if p.tight:
            b.para(lead,12,20,INK,True,8)
        else:
            b.lead(lead)
        if plan:
            p(r['move'])
            graphics.topic(b,graphic)
            b.sub('试点怎么做')
            p(r['example'])
            b.quote('原问  '+a['qid']+'    '+a['question'])
            b.note('%s  ·  %s 原答节选，未核实    %s'%(code,short(a['model']),safe(r['excerpt'])))
            b.sub('验收与纠偏')
            p(r['check'])
            b.note('建议牵头岗位    '+r['owner']+'      /      交付    '+r['deliverable'])
        else:
            p(r['body'])
            b.quote('“'+safe(r['excerpt'])+'”')
            b.note('%s   /   %s 首答，未核实    ·    原问  %s'%(code,short(a['model']),a['question']))
            graphics.topic(b,graphic)
            p(r['detail'])
            b.sub(r['sub'])
            p(r['end'])
            p(r['limit'])
            b.note('本节原问    '+'、'.join(q['id'] for q in qs if q['intent']==topic)+'    /    %d 份首答'%len(rows))
    fit(b,'%02d    %s'%(i,topic),r['goal' if plan else 'title'],body)



def discovery(s,data,qs):
    """Contrast on the same held-out choice questions. No external competitor list."""
    brand=s['brand']
    terms=[brand]
    for q in qs:
        if q['named'] and q['task']=='比较':
            match=re.search(re.escape(brand)+r'(?:和|跟|与|对比)([\u4e00-\u9fffA-Za-z0-9]{2,10}?)(?:哪个|哪家|谁)',q['text'])
            if match and match[1] not in terms and not re.search('其他|附近|专业|普通|一般|本地|品牌|别的|平台',match[1]):
                terms.append(match[1])
    rows=[a for a in data.values() if std.choice(a) and not a['repeat']]
    entries=[]
    for article in s.get('standardDraft',{}).get('articles',{}).values():
        for v in article.get('alternatives',[]):
            if v not in terms:
                terms.append(v)
    totals={term:sum(term in s['answers'][r['id']]['answer'] for r in rows) for term in terms}
    terms=[brand]+sorted(terms[1:],key=lambda v:(-totals[v],v))
    for term in terms[:4]:
        hits=[r['code'] for r in rows if term in s['answers'][r['id']]['answer']]
        entries.append([term,*[sum(c.endswith(k) for c in hits) for k in 'ABC'],len(hits)])
    other=[a for a in data.values() if not a['named'] and not std.choice(a) and not a['repeat'] and a['hit']]
    def domains(group):
        counter=Counter(h for r in group for h in r['hosts'])
        return sorted(counter.items(),key=lambda p:(-p[1],p[0]))[:3]
    named=[r for r in data.values() if not r['repeat'] and r['named']]
    paired=[r for r in data.values() if r['repeat'] and r['trace'] and r['search']==data[r['code'][:-1]]['search']]
    return dict(terms=entries,questions=len(rows)//3,other=other[:1],openHosts=domains(rows),namedHosts=domains(named),
                openRefs=sum(bool(r['refs']) for r in rows),openTrace=sum(r['trace'] for r in rows),
                changedHosts=sum(set(r['hosts'])!=set(data[r['code'][:-1]]['hosts']) for r in paired))


def opportunities(b,qs,data,plan):
    """Show the answer pattern for every unprompted selection query, even the zeros."""
    pool=[q for q in qs if std.choice(q)]
    if not pool:
        return
    key='hit'
    def cells(q):
        return [data[q['id']+k] for k in 'ABC']
    def score(q):
        return sum(bool(a[key]) for a in cells(q))
    pool.sort(key=lambda q:(-score(q),q['id']))
    n=len(pool)
    all3=sum(score(q)==3 for q in pool)
    none=sum(score(q)==0 for q in pool)
    # Balance chunks and keep the last question with its comparison on the same page.
    capacity=math.ceil(n/math.ceil(n/16))
    for offset in range(0,n,capacity):
        selected=pool[offset:offset+capacity]
        pitch=min(27,354/len(selected))
        b.section_start('开放选择    /    '+str(offset+1)+'–'+str(offset+len(selected)),
            '未点名时，品牌出现在哪些选择里？' if plan else '哪些问法会带出品牌？')
        if plan:
            count=sum(map(score,pool))
            linked=sum(a['hit'] and bool(a['refs']) for q in pool for a in cells(q))
            b.lead('%d 道求推荐题共取得 %d 份首答，%d 份写出品牌全名。'%(n,n*3,count)+
                   ('其中 %d 份附有链接，仍需核对链接是否支持品牌相关说法。'%linked if count else
                    '其中 %d 份附有链接。要区分回答列出了别的候选，还是只给了筛选条件。'%sum(bool(a['refs']) for q in pool for a in cells(q))))
        else:
            b.lead('在 %d 道未点名的求推荐题中，有 %d 道三家都写出了品牌全名，另有 %d 道三家都没写。'%(n,all3,none)+('其余 %d 道因模型而异。'%(n-all3-none) if n>all3+none else ''))
        y=b.figure('同一份回答，是否提及全名、附了多少链接？' if plan else '同一道原问，哪些模型写出了全名？',
            ('实心圆表示写出全名，空心圆表示未写。数字是该回答的全部链接数，未必与品牌有关。' if plan else
             '实心圆表示出现全名，空心圆表示没有。按命中数排序，同分按题号排列。仅比较首答，提到名字不等于建议购买。')+' 较长的原问按版面节选。',
            26+len(selected)*pitch)
        b.label(L,y,'题号',9.3,DIM,True)
        b.label(L+36,y,'模拟原问',9.3,DIM,True)
        for i,k in enumerate(('DeepSeek','千问','豆包')):
            b.label(R-134+i*55,y,k,9.3,graphics.HUES[i],True,'center')
        for j,q in enumerate(selected):
            cy=y+32+j*pitch
            if not j%2:
                b.rect(L-3,cy-pitch*.45,W+6,pitch*.9,'F4F5F2')
            b.label(L,cy-6,q['id'],9.6,DIM,True)
            b.label(L+36,cy-6,f.shorten(q['text'],W-205,9.7),9.7,INK)
            for i,a in enumerate(cells(q)):
                x=R-134+i*55
                yes=bool(a[key])
                graphics.dot(b,x,cy,6,graphics.HUES[i] if yes else 'BFC6C4')
                if not yes:
                    graphics.dot(b,x,cy,4.7,'FFFFFF')
                if plan:
                    b.label(x+10,cy-6,str(a['refs']),9,DIM)
        if len(selected)>12:
            if plan:
                counts=[sum(bool(data[q['id']+k]['refs']) for q in selected) for k in 'ABC']
                b.note('本页附有链接的首答    DeepSeek %d 份    千问 %d 份    豆包 %d 份。'%tuple(counts))
            else:
                b.note('本页有 %d 道题三家都写出全名，%d 道题三家都未写出全名。'%(sum(score(q)==3 for q in selected),sum(score(q)==0 for q in selected)))
        elif score(selected[0])!=score(selected[-1]):
            a,c=selected[0],next(q for q in selected if score(q)==score(selected[-1]))
            if b.y+142>774:
                continue
            b.sub('核对两条原问')
            for q in (a,c):
                b.para(q['id']+'    '+f.shorten(q['text'],W-47,11),11,18,after=5)
            b.note('两题条件可能同时变化。下一轮只换一个条件，再检查来源是否支持具体说法。' if plan else
                   '原问可能同时改变了多项条件。要判断哪项影响选择，下一轮可保留其他词，只替换其中一个条件。')


def comparison(b,info,nums):
    b.section_start('场景对照','没点名时，回答里出现了谁？')
    b.lead('把同一批 %d 道求推荐题固定下来，每个模型各答一次。这样可以区分答复根本不列选项和答复列出其他名字这两种情况。'%info['questions'])
    graphics.tracks(b,info['terms'],info['questions'],'同一组求推荐题中，多少份首答写出了这些名字？',
        '各模型分母均为 %d。仅统计首答中的连续原文，每份对同一词只计一次。对照词来自题单和原答，按出现份数列出至多三个。各行可以重叠，提到名字不等于正面推荐。'%info['questions'])
    if len(info['terms'])>1:
        row=max(info['terms'][1:],key=lambda x:x[-1])
        b.para('在这 %d 份回答里，“%s”出现于 %d 份，“%s”出现于 %d 份。题单覆盖的是预先选择的情境，不能据此判断市场排名。'%(nums['open'][1],row[0],row[-1],b.brand,nums['open'][0]))
    if info['other']:
        a=info['other'][0]
        b.sub('换一个任务，答案也可能改变')
        b.quote(a['question'])
        b.para('这道题的 %s 首答写出了品牌全名〔%s〕。它属于%s任务，所以计入其他未点名回答。若把它和开放选择题合并，就很难看清品牌是在什么问题下出现的。'%(short(a['model']),a['code'],a['task']))
    b.sub('从名字回到证据')
    b.para('这组首答中，%d 份有检索轨迹，%d 份随答返回了链接。即使答案提供了具体名称或报价，也应先核对链接对应的对象、适用范围和日期。'%(info['openTrace'],info['openRefs']),11.2,20)


def source_plan(b,info,nums,data):
    b.section_start('来源核验','用户需要的依据，能在原页找到吗？')
    b.lead('在 %d 份未点名求推荐的首答中，%d 份有检索轨迹，%d 份附有链接。先核对这些来源是否支持具体判断，再决定应补充什么内容。'%(nums['open'][1],info['openTrace'],info['openRefs']))
    graphics.confluence(b,data)
    for label,key in [('未点名求推荐','openHosts'),('点名提问','namedHosts')]:
        if info[key]:
            b.note(label+'中出现较多的域名    '+'    '.join('%s（%d 份）'%(h,v) for h,v in info[key] if len(h)<=40))
    b.sub('同样的问题再次检索，出处是否改变？')
    b.para('24 对复测中，有 %d 对能确认两轮采用相同检索方式。其中 %d 对返回的域名集合发生变化，%d 对的品牌全名出现状态改变。来源发生变化时，即使品牌仍出现，具体依据也要重新核对。'%(nums['confirmed'],info['changedHosts'],nums['confirmedChanges']))
    b.sub('选择一条附有链接的原问' if info['openRefs'] else '从一条原问开始查证')
    rows=[r for r in data.values() if std.choice(r) and not r['repeat']]
    a=max(rows,key=lambda r:len(r['hosts']))
    b.quote(a['qid']+'    '+a['question'])
    hosts='、'.join(sorted(a['hosts'],key=a['hosts'].get,reverse=True)[:2])
    b.para('%s的首答〔%s〕返回 %d 条链接，涉及 %d 个域名。'%(short(a['model']),a['code'],a['refs'],len(a['hosts']))+
           ('可从 '+hosts+' 开始核对。' if hosts else '')+'逐句核对主体、日期和适用条件。转载同一篇文章的页面合并记录，不能作为独立佐证。',11.3,19)


def retest(b,qs,data,nums,info):
    b.section_start('复测','同一个问题再问一次，哪里变了？')
    b.lead('24 对回答中，%d 对的全名出现状态发生变化。这个指标只能描述文字是否出现，不能衡量推荐立场是否一致。'%nums['changes'])
    graphics.paired(b,qs,data)
    b.note('两轮使用同一原问、模型和请求设置，复测不附首答上下文。逐题对照可在原答记录里回查。')
    b.sub('检索条件也要核对')
    b.para('首答与复测均留有检索轨迹且检索状态相同的有 %d 对，其中 %d 对的全名出现状态不同。其他组合即使没有轨迹，也不能据此认定模型没有检索。'%(nums['confirmed'],nums['confirmedChanges']))
    b.para('上述 %d 对中有 %d 对返回的域名集合发生变化。只要新增或减少一个域名就算变化，不能据此断言答案改了立场。每题只复测一次，无法衡量长期稳定性。'%(nums['confirmed'],info['changedHosts']))



def audit_page(b,m,data,nums):
    b.section_start('证据范围','哪些信息可以复算？')
    b.lead('本轮只使用这份清单对应的模型接口回答和随答返回的检索记录。未将拟题背景、历史回答或外部市场统计计入样本。')
    b.para('原问由研究者模拟并按决策情境选定，覆盖八个主题。每个模型收到相同原问，不附目标品牌背景或期望答案。题目按主任务归类，只有未点名且主动寻找可选对象的题计入求推荐组。回答中按原文查找品牌全名，简称和近似名称没有自动合并。',11.3,20)
    graphics.audit(b,data)
    b.para('首答共返回 %d 条链接记录，涉及 %d 个不同域名。域名按整批去重，不能直接把各行相加。记录只反映接口返回内容，未逐页外查。原生检索已启用，没有返回可核轨迹的回答单列为未确认。不能由此推算网页端曝光、成交率或模型偏好。'%(nums['refs'],nums['domains']),11,19)
    exceptions=[r for r in data.values() if r.get('alternate') and not r['repeat']]
    if exceptions:
        code='、'.join(r['code'] for r in exceptions)
        subset=[r for r in data.values() if not r.get('alternate') and not r['repeat'] and std.choice(r)]
        b.para('%s 因豆包助手接口报错，保留原问和同一模型，改用方舟原生搜索。排除补采记录后，未点名求推荐题中仍有 %d / %d 份首答写出全名。'%(code,sum(r['hit'] for r in subset),len(subset)),10.5,17)
    b.sub('如何回到原答')
    b.para('例如 S01A 表示第一题的 DeepSeek 首答，S01AR 表示相同问题的复测。编号对应随报告提供的明细。摘录去除了部分排版符号、网址和联系方式，标记截断的回答有 %d 份。解读为模型辅助分析，业务建议需业务方另行核验。'%nums['truncated'],11,19)
    for i,model in enumerate(m['models']):
        b.note(chr(65+i)+'    '+model)


def appendix(b,qs,data):
    for offset in (0,20):
        b.section_start('附录    %s'%('A' if not offset else 'B'),'实测原问与全名出现记录')
        b.note('数字表示每题三份首答中出现品牌全名的份数。星号为预选复测题。点名按题面判定。')
        rows=[]
        for q in qs[offset:offset+20]:
            n=sum(data[q['id']+i]['hit'] for i in 'ABC')
            rows.append([q['id']+('*' if q['priority'] else ''),q['intent'],q['text'],'是' if q['named'] else '否',str(n)])
        b.table(['编号','情境','模拟原问','点名','份数'],rows,[11,17,54,9,9],size=9.6,lead=13,pad=4.2)


def contrast_case(b,s,qs,data):
    def rank(q):
        rows=[data[q['id']+k] for k in 'ABC']
        return (0<sum(r['hit'] for r in rows)<3,std.choice(q),len({r['trace'] for r in rows}),
                max(r['refs'] for r in rows))
    q=max(qs,key=rank)
    rows=[data[q['id']+i] for i in 'ABC']
    b.section_start('原答对读','同一道题，三个回答先说了什么？')
    b.lead(q['text'])
    for a in rows:
        t=std.public_text(s['answers'][a['id']])
        b.quote(safe(t[:105])+('…' if len(t)>105 else ''))
        b.note('%s   /   %s 首答开头    ·    %s    ·    %d 条链接记录'%(a['code'],short(a['model']),'有检索轨迹' if a['trace'] else '检索未确认',a['refs']))
    b.note('同一域名的多条链接可能指向相同资料。三份首答分别涉及 %s 个域名。'%'、'.join(str(len(r['hosts'])) for r in rows))
    b.sub('读完原答再判断')
    b.para('这道题的三份首答中，%d 份写出了%s全名。节选只呈现开头，建议或限制也可能出现在后文。链接数量不能替代对正文和具体页面的核对。'%(sum(r['hit'] for r in rows),s['brand']))


def execution(b,order,articles,top):
    b.section_start('执行分工','先明确谁交付，再判断能否上线')
    b.lead('建议由'+articles[order[0]]['owner']+'牵头，先验证“'+articles[order[0]]['deliverable']+'”。下表列出各项工作的验收物和暂缓条件。')
    b.table(['主题','牵头岗位','交付物','暂缓条件'],[[t,articles[t]['owner'],articles[t]['deliverable'],articles[t]['stop']] for t in order],
        [18,21,26,35],size=9.7,lead=13.5,pad=5.5)
    b.sub('先做小范围验证')
    b.para(top['first'],11,19)
    if b.y<640:
        b.sub('交付时如何复查')
        b.para('让未参与编写的同事拿到第一项交付物，按原问重做一次。记录能找到依据的位置、仍需口头解释的步骤和实际负责答复的人。若只能靠撰写人补充说明，先修正交付物，再用同一问题验收。',11,19)


def gates(b,top,nums):
    b.section_start('验收','把业务兑现和模型变化分开验收')
    b.lead('先让用户核对具体说法，再看模型回答有没有变化。内容上线或全名出现次数增加，都不能单独证明经营效果。')
    b.para(top['second'])
    b.table(['复盘问题','本轮起点','下轮如何核对'],[
        ['未点名能否找到','全名出现 '+ratio(nums['open']),'固定求推荐原问，复核是否真正列为候选，排除否定和顺带提及。'],
        ['点名后说得准吗','全名出现 '+ratio(nums['named']),'逐项核对主体、对象与适用条件。有原始凭据才能记为已证实。'],
        ['重复提问有无变化','全名状态改变 %d / 24'%nums['changes'],'保留原始回答和检索状态，区分对象变化和措辞变化。'],
        ['用户能否验证','本轮没有交易数据','给出一条原问，让另一位核验者找出支持答案的原始依据并记录疑点。']
        ],[23,27,50],size=10,lead=15,pad=7)
    b.sub('何时继续，何时停下')
    b.para(top['third'])


def books(s,data,articles,top,volumes=(False,True)):
    m=std.plan(s)
    qs=m['rows']
    nums=std.stats(data)
    info=discovery(s,data,qs)
    date=max(a['at'] for a in data.values())
    day=datetime.fromisoformat(date).astimezone(timezone(timedelta(hours=8))).strftime('%Y.%m.%d')
    # Run the deliverables identified for launch before later workstreams.
    order=sorted(top['order'],key=lambda t:articles[t]['deliverable'] not in top['first']+top['priority'])
    out=[]
    for plan in volumes:
        title='GEO 总体策略报告' if plan else '用户搜索洞察报告'
        b=f.Book(s['brand'],title,top['strategy' if plan else 'headline'],day,('标准研究 · 校订版' if s.get('standardDraft',{}).get('edited') else '标准研究')+'    /    '+day,title)
        b.compact_contents=True
        b.scenes,b.groups=artdesk.compile_art(s,data,'strategy' if plan else 'insight')
        art=b.scenes.get('cover',{})
        b.palette=art.get('palette') if art.get('protocol')=='surface-v1' else None
        b.theme='auto' if b.palette else 'plum' if plan else 'sage'
        topics=order if plan else std.topics(m)
        def compose():
            def fits(t,chart):
                # Test actual text wrapping in the registered font before choosing a page.
                proof=f.Book(s['brand'],title,'',day)
                topic_page(proof,t,topics.index(t)+1,qs,data,articles[t],plan,chart)
                return len(proof.pages)==1
            selected=graphics.select(s,data,topics,articles,plan,fits,art.get('chapters',{}))
            b.visuals={k:list(g['terms']) for k,g in selected.items()}
            cover(b,qs,data,nums,plan)
            overview(b,top,nums,plan)
            if 'topics' in b.scenes:
                artdesk.overview(b,b.scenes['topics'],plan,qs,data)
            if plan:
                execution(b,order,articles,top)
            if info['questions']:
                opportunities(b,qs,data,plan)
                if plan:
                    source_plan(b,info,nums,data)
                else:
                    comparison(b,info,nums)
            targets={}
            for i,t in enumerate(topics,1):
                targets[t]=len(b.pages)+1
                topic_page(b,t,i,qs,data,articles[t],plan,selected.get(t))
            if b.palette:
                b.cover_targets=[]
                for i,group in enumerate(b.groups):
                    x=L+247*(i%2)
                    y=570+23*(i//2)
                    name=data[group['tracks'][0]['code']]['topic']
                    b.cover_targets.append(((x,y-3,x+223,y+17),targets[name]))
            if plan:
                gates(b,top,nums)
            else:
                contrast_case(b,s,qs,data)
                retest(b,qs,data,nums,info)
                appendix(b,qs,data)
            audit_page(b,m,data,nums)
            return b
        html,pdf=f.publish(compose)
        snap=dict(layout='standard-40-v4',title=title,at=now(),pages=len(b.pages),figures=b.fig,stats=nums,
                  executionOrder=order,visuals=b.visuals,contrast=info,evidence=data,manifest=m['hash'],analysis=articles,opening=top,brand=s['brand'],fingerprint=digest(data))
        out.append((snap,html,pdf))
    return out


def reprint(s,source,art,edits=None):
    """Reflow one volume without collection or another authoring pass. Do not mutate its source."""
    data=std.records(s)
    checked(source['manifest']==std.plan(s)['hash'] and source['fingerprint']==digest(data)
            and source['brand']==s['brand'],'原答、题单或品牌与定稿不同')
    checked(source['title'] in ('GEO 总体策略报告','用户搜索洞察报告'),'不支持的分册')
    plan=source['title']=='GEO 总体策略报告'
    name='strategy' if plan else 'insight'
    articles={k:dict(v) for k,v in source['analysis'].items()}
    opening=dict(source['opening'])
    edits=edits or {}
    for topic,fields in edits.get('articles',{}).items():
        checked(topic in articles and set(fields)<=set('goal why move example check owner deliverable stop'.split()),'校订字段无效')
        allowed={r['code'] for r in data.values() if r['topic']==topic}
        articles[topic].update(std.verify(fields,' '.join(fields),allowed))
        std.require_refs(articles[topic])
    fields=edits.get('opening',{})
    checked(set(fields)<=set('strategy priority basis trade pilot first second third'.split()),'开篇校订字段无效')
    opening.update(std.verify(fields,' '.join(fields),set(data)))
    stage=dict(s,standardDraft=dict(articles=articles,opening=opening,art={name:art},edited=bool(edits)))
    snap,html,pdf=books(stage,data,articles,opening,(plan,))[0]
    snap.update(artwork=art,reviews=source.get('reviews',{}),editorialChanges=edits)
    return snap,html,pdf
