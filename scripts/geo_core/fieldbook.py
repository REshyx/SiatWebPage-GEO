"""Print two independently readable books from a complete measured matrix."""
from collections import Counter
from datetime import datetime,timezone,timedelta
import math
import re
from . import folio as f, standard as std
from .study import now,short,digest,checked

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
    b.label(MID,cy+9,'未点名选店中提及',10.6,DIM,False,'center')
    b.label(L,606,'每格是一份首答。由外向内依次为 DeepSeek、千问、豆包，灰格表示未写出品牌全名。',10,DIM)
    b.label(L,625,'外缘绿色为未点名题，陶红为点名题，内侧金点标出预先选定的复测题。题号见附录。',10,DIM)


def cover(b,qs,data,nums,plan):
    b.page('')
    b.rect(L,44,W,1.2,INK)
    b.label(L,58,'FIELD STUDY     /     '+('02     STRATEGY' if plan else '01     SEARCH INSIGHTS'),9.6,PLUM if plan else GREEN,True)
    b.label(R,58,b.date,10,DIM,False,'right')
    b.label(L,93,f.shorten(b.brand,W,18,True),18,RED,True)
    b.label(L,124,b.title,32,INK,True)
    b.label(L,174,f.shorten(b.subtitle,W,14),14,DIM)
    if not plan:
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
        b.label(L,611,'紫色为点名题，绿色为未点名题。两次都写出全名，仍可能对服务条件给出不同说法。',10,DIM)
    b.rect(L,660,W,.7,f.LINE)
    for i,(label,number) in enumerate([('实测原问','40'),('首答','120'),('重点题复测','24'),('回答模型','3')]):
        x=L+i*W/4
        b.label(x,680,number,22,PLUM if plan else GREEN,True)
        b.label(x,715,label,10,INK)
    b.rect(L,763,W,.7,f.LINE)
    b.label(L,777,'原生接口实测    /    目的性模拟提问',9.5,INK,True)
    b.label(R,777,'样本内观察，不能推算市场份额或真实搜索量',9.2,DIM,False,'right')
    b.page('阅读目录')


def fit(b,tag,title,fn):
    n,fig=len(b.pages),b.fig
    for i,(size,lead) in enumerate(((11.7,21.8),(11.3,20.6),(10.8,19.1))):
        b.section_start(tag,safe(title))
        def para(t):
            b.para(safe(t),size,lead,after=12)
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
        vals=[('未点名，寻找商家',*nums['open']),('未点名，其他任务',*nums['other']),('点名提问',*nums['named'])]
        vals=[x for x in vals if x[-1]]
        b.bars('不同提问任务中，多少份首答出现了品牌全名？',vals,
            '分母为该类问句的有效首答。写出全名包括否定、保留或复述。点名提问不能用来衡量主动入选。',share=True,spacing=25)
        b.sub('什么条件会改变投入顺序' if plan else '还要考虑另一种解释')
        p(top['trade' if plan else 'counter'])
        p(top['pilot' if plan else 'next'])
    fit(b,'执行摘要' if plan else '核心发现',top['strategy' if plan else 'headline'],body)


def topic_page(b,topic,i,qs,data,r,plan):
    rows=[a for a in data.values() if a['topic']==topic and not a['repeat']]
    code=r['code']
    a=data[code]
    def body(p):
        b.lead(safe(r['why' if plan else 'lead']))
        if plan:
            p(r['move'])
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
            if match and match[1] not in terms and not re.search('其他|附近|专业|普通|一般|本地|门店|别的|平台',match[1]):
                terms.append(match[1])
    rows=[a for a in data.values() if not a['named'] and a['task']=='选店' and not a['repeat']]
    entries=[]
    for term in terms[:4]:
        hits=[r['code'] for r in rows if term in s['answers'][r['id']]['answer']]
        entries.append([term,*[sum(c.endswith(k) for c in hits) for k in 'ABC'],len(hits)])
    other=[a for a in data.values() if not a['named'] and a['task']!='选店' and not a['repeat'] and a['hit']]
    def domains(group):
        counter=Counter(h for r in group for h in r['hosts'])
        return sorted(counter.items(),key=lambda p:(-p[1],p[0]))[:3]
    named=[r for r in data.values() if not r['repeat'] and r['named']]
    paired=[r for r in data.values() if r['repeat'] and r['trace'] and r['search']==data[r['code'][:-1]]['search']]
    return dict(terms=entries,questions=len(rows)//3,other=other[:1],openHosts=domains(rows),namedHosts=domains(named),
                openRefs=sum(bool(r['refs']) for r in rows),openTrace=sum(r['trace'] for r in rows),
                changedHosts=sum(set(r['hosts'])!=set(data[r['code'][:-1]]['hosts']) for r in paired))


def comparison(b,info,nums):
    b.section_start('场景对照','没点名时，回答里出现了谁？')
    b.lead('把同一批 %d 道选店题固定下来，每个模型各答一次。这样可以区分答复根本不列商家和答复列出其他名字这两种情况。'%info['questions'])
    b.table(['检索词','DeepSeek','千问','豆包','合计'],info['terms'],[32,19,17,16,16])
    b.note('仅统计首答中的连续原文，每份对同一词只计一次。对照词从本轮点名比较题抽取，比较题本身不计入。各行可以重叠，提到名字不等于正面推荐。')
    if len(info['terms'])>1:
        row=max(info['terms'][1:],key=lambda x:x[-1])
        b.para('在这 %d 份回答里，“%s”出现于 %d 份，“%s”出现于 %d 份。题单覆盖的是预先选择的服务场景，不能据此给本地商家排座次。'%(nums['open'][1],row[0],row[-1],b.brand,nums['open'][0]))
    if info['other']:
        a=info['other'][0]
        b.sub('换一个任务，答案也可能改变')
        b.quote(a['question'])
        b.para('这道题的 %s 首答写出了品牌全名〔%s〕。它属于%s任务，所以计入其他未点名回答。若把它和选店题合并，就很难看清品牌是在什么问题下出现的。'%(short(a['model']),a['code'],a['task']))
    b.sub('从名字回到证据')
    b.para('这组首答中，%d 份有检索轨迹，%d 份随答返回了链接。即使答案提供了具体名称或报价，也应先核对链接对应的城市、服务项目和适用日期。只有名称相同，无法证明这家店能接下这笔订单。'%(info['openTrace'],info['openRefs']),11.2,20)


def source_plan(b,info,nums,qs):
    b.section_start('搜索策略','先让门店和服务条件能被一起核对')
    sample=next(q for q in qs if not q['named'] and q['task']=='选店')
    b.lead('选择一道未点名原问做试点。先检查公开材料能否回答这个问题，再观察模型会不会把品牌带入选择。')
    b.quote(sample['id']+'    '+sample['text'])
    rows=[]
    for task,k,den in [('未点名选店','openHosts','open'),('点名提问','namedHosts','named')]:
        rows.append([task,nums[den][1],'、'.join('%s（%d）'%(host,n) for host,n in info[k]) or '无域名记录'])
    b.table(['首答范围','份数','返回较多的域名及覆盖回答数'],rows,[21,11,68],size=10,lead=15,pad=6)
    b.note('同一域名在一份回答内计一次，每组最多列三个。随答链接可能只是检索结果，不能证明模型采用了页面内容。没有返回域名的回答仍计入分母。')
    b.sub('先查错配，再决定在哪里发布')
    b.para('请运营从选店组和点名组各取一条实际返回的链接，记录标题、城市、门店和可核对的服务条件。将招聘、企业登记、门店目录和促销信息分开。登记主体可作身份核验线索，不能证明某个地址今天可以取件。域名出现得多也不足以支持广告采购。',11.3,20)
    b.para('先选一家能出具服务记录的门店。在经过核验的官方入口写明服务区域、单件费用、截止时间、例外情况和更新日期。门店目录链接到同一份说明，客服用相同地址演练一次。查不到范围或实际报价不一致时，暂停扩展到其他门店。',11.3,20)
    b.sub('下一轮怎么验收')
    b.para('原样重问选店题，逐条记录有没有进入候选、有没有指向对应门店、服务条件能否被页面支持。若只多了名字却指错门店，应先修正入口。若公开说明已经准确但仍未入选，再检查目录收录与检索可见性。',11.3,20)



def retest(b,qs,data,nums,info):
    b.section_start('复测','同一个问题再问一次，哪里变了？')
    b.lead('24 对回答中，%d 对的全名出现状态发生变化。这个指标只能描述文字是否出现，不能衡量推荐立场是否一致。'%nums['changes'])
    records=[]
    for q in qs:
        if not q['priority']:
            continue
        a=q['id']
        line=[a,q['intent']]
        for m in 'ABC':
            line.append(' → '.join('有' if data[a+m+k]['hit'] else '无' for k in ('','R')))
        records.append(line)
    b.table(['题号','情境','DeepSeek','千问','豆包'],records,[12,25,21,21,21])
    b.note('每格从首答读到复测。两次均使用同一道原问、同一模型和相同的请求设置。没有把首答作为对话上下文。')
    b.sub('检索条件也要核对')
    b.para('首答与复测均留有检索轨迹且检索状态相同的有 %d 对，其中 %d 对的全名出现状态不同。其他组合即使没有轨迹，也不能据此认定模型没有检索。'%(nums['confirmed'],nums['confirmedChanges']))
    b.para('上述 %d 对中有 %d 对返回的域名集合发生变化。只要新增或减少一个域名就算变化，不能据此断言答案改了立场。每题只复测一次，无法衡量长期稳定性。'%(nums['confirmed'],info['changedHosts']))



def audit_page(b,m,data,nums):
    b.section_start('证据范围','哪些信息可以复算？')
    b.lead('本轮只使用这份清单对应的模型接口回答和随答返回的检索记录。没有导入旧报告、企业资料、历史回答或外部市场统计。')
    b.para('原问由研究者模拟并按决策情境选定，覆盖八个主题。每个模型收到相同原问，不附目标品牌背景或期望答案。题目按主任务归类，选店只统计明确要求寻找商家的未点名题。回答中按原文查找品牌全名，简称和近似名称没有自动合并。',11.3,20)
    rows=[]
    for i,model in enumerate(m['models']):
        responses=[a for a in data.values() if a['model']==model and not a['repeat']]
        rows.append([chr(65+i)+'   '+short(model),len(responses),sum(a['trace'] for a in responses),
                     sum(a['refs'] for a in responses),len(set(h for a in responses for h in a['hosts']))])
    b.table(['证据后缀及模型','首答','有轨迹','链接记录','去重域名'],rows,[33,13,16,19,19])
    b.para('首答共返回 %d 条链接记录，涉及 %d 个不同域名。域名按整批去重，不能直接把各行相加。记录只反映接口返回内容，未逐页外查。原生检索已启用，没有返回可核轨迹的回答单列为未确认。不能由此推算网页端曝光、成交率或模型偏好。'%(nums['refs'],nums['domains']),11,19)
    exceptions=[r for r in data.values() if r.get('alternate') and not r['repeat']]
    if exceptions:
        code='、'.join(r['code'] for r in exceptions)
        subset=[r for r in data.values() if not r.get('alternate') and not r['repeat'] and not r['named'] and r['task']=='选店']
        b.para('%s 因豆包助手接口报错，保留原问和同一模型，改用方舟原生搜索。排除补采记录后，未点名选店题中仍有 %d / %d 份首答写出全名。'%(code,sum(r['hit'] for r in subset),len(subset)),10.5,17)
    b.sub('如何回到原答')
    b.para('例如 S01A 表示第一题的 DeepSeek 首答，S01AR 表示相同问题的复测。编号对应随报告提供的明细。摘录去除了部分排版符号、网址和联系方式，标记截断的回答有 %d 份。解读为模型辅助分析，业务建议需要门店另行核验。'%nums['truncated'],11,19)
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


def time_case(b,s,qs,data):
    # Pair numeric estimates with the provider's own uncertainty, retaining the original wording.
    for q in qs:
        if not (q['named'] and q['task']=='核实' and re.search('几天|多久|多长时间',q['text'])):
            continue
        rows=[data[q['id']+i] for i in 'ABC']
        answers=[std.public_text(s['answers'][r['id']]) for r in rows]
        quotes=[re.split('(?<=[。！？])',t,1)[0] for t in answers]
        if max(map(len,quotes))>125 or not any(re.search(r'\d+\s*天',t) for t in quotes) or not any(re.search('没.*统一|未.*统一',t) for t in quotes):
            continue
        b.section_start('原答对读','具体到天数，就能拿来安排日程吗？')
        b.lead(q['text'])
        for a,t in zip(rows,quotes):
            b.quote(safe(t))
            b.note('%s   /   %s 首答开头    ·    %s    ·    %d 条链接记录'%(a['code'],short(a['model']),'有检索轨迹' if a['trace'] else '检索未确认',a['refs']))
        b.sub('区分明确的数字与可兑现的日期')
        b.para('同一道题，一份回答给出具体天数，另有回答表示找不到统一口径。两种说法对临近出行的人意味着不同的决策。前者容易让人照着天数倒排日程，后者还需要在下单前核对一次。')
        b.para('随答链接的数量无法裁定哪个时间准确。先查引用页面是否明确写出同一城市、同一服务和适用日期，再看计时从哪一步开始、到哪一步结束。门店未能确认时，应把模型给出的天数保留为待核线索。')
        break


def execution(b,order,articles,top):
    b.section_start('执行分工','先明确谁交付，再判断能否上线')
    b.lead('先核对启动阶段所需的交付物。下表列出各项工作的建议分工，可并行准备，验收时请一线人员复查。')
    b.table(['主题','牵头岗位','交付物','暂缓条件'],[[t,articles[t]['owner'],articles[t]['deliverable'],articles[t]['stop']] for t in order],
        [18,21,26,35],size=9.7,lead=13.5,pad=5.5)
    b.sub('先做小范围验证')
    b.para(top['first'],11,19)


def gates(b,top,nums):
    b.section_start('验收','把业务兑现和模型变化分开验收')
    b.lead('先确认顾客能否办成事，再验证模型回答有没有变化。内容上线或全名出现次数增加，都不能单独证明经营效果。')
    b.para(top['second'])
    b.table(['复盘问题','本轮起点','下轮如何核对'],[
        ['未点名能否找到','全名出现 '+ratio(nums['open']),'固定选店原问，复核是否真正列为候选，排除否定和顺带提及。'],
        ['点名后说得准吗','全名出现 '+ratio(nums['named']),'逐项核对主体、门店与服务条件。有原始凭据才能记为已证实。'],
        ['重复提问有无变化','全名状态改变 %d / 24'%nums['changes'],'保留原始回答和检索状态，区分对象变化和措辞变化。'],
        ['顾客能否办成','本轮没有交易数据','用服务记录核验预约、费用、交接和售后。无法对应到同一订单时不合并。']
        ],[23,27,50],size=10,lead=15,pad=7)
    b.sub('何时继续，何时停下')
    b.para(top['third'])


def books(s,data,articles,top):
    m=std.plan(s)
    qs=m['rows']
    nums=std.stats(data)
    info=discovery(s,data,qs)
    date=max(a['at'] for a in data.values())
    day=datetime.fromisoformat(date).astimezone(timezone(timedelta(hours=8))).strftime('%Y.%m.%d')
    # Run the deliverables identified for launch before later workstreams.
    order=sorted(top['order'],key=lambda t:articles[t]['deliverable'] not in top['first']+top['priority'])
    out=[]
    for plan in (False,True):
        title='GEO 总体策略报告' if plan else '用户搜索洞察报告'
        b=f.Book(s['brand'],title,top['strategy' if plan else 'headline'],day,'标准研究    /    '+day,title)
        b.theme='plum' if plan else 'sage'
        def compose():
            cover(b,qs,data,nums,plan)
            overview(b,top,nums,plan)
            if plan:
                execution(b,order,articles,top)
            if info['questions']:
                if plan:
                    source_plan(b,info,nums,qs)
                else:
                    comparison(b,info,nums)
            for i,t in enumerate(order if plan else std.topics(m),1):
                topic_page(b,t,i,qs,data,articles[t],plan)
            if plan:
                gates(b,top,nums)
            else:
                time_case(b,s,qs,data)
                retest(b,qs,data,nums,info)
                appendix(b,qs,data)
            audit_page(b,m,data,nums)
            return b
        html,pdf=f.publish(compose)
        snap=dict(layout='standard-40-v1',title=title,at=now(),pages=len(b.pages),figures=b.fig,stats=nums,
                  executionOrder=order,contrast=info,evidence=data,manifest=m['hash'],analysis=articles,opening=top,brand=s['brand'],fingerprint=digest(data))
        out.append((snap,html,pdf))
    return out
