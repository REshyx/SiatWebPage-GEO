"""Publication graphics for the audited article; numbers are computed from frozen records."""
import math
from collections import Counter
from datetime import datetime
from . import folio as f
from ..reports import depth
from ..reports.feature import plan,groups,TZ,finalize
from ..study import now


def ref(key):
    return key.replace('p',' 第 ')+' 页'


def visual(b,k,d,r):
    obs=d['answers']
    by=groups(d)
    if k=='summary':
        cols=list(dict.fromkeys(obs[x]['model'] for ids in by.values() for x in ids))
        matrix=[]
        for c in d['cases'][:8]:
            cells=[]
            for m in cols:
                a=next((obs[x] for x in c['ids'] if obs[x]['model']==m),None)
                cells.append(('未纳入',0) if not a else ('出现全名',2) if a['full'] else ('未见全名',1))
            matrix.append((c['qid']+'  '+c['name'],cells))
        b.matrix('用户这样问时，回答有没有写出品牌全名？',cols,matrix,
                 '逐份核对首答全文，按题展示前 %d 个场景。出现全名不代表推荐。题目和检索条件不同，不作平台排名。'%len(matrix))
        b.note('不同问题的提问方式和任务有别，不能据此估算点名带来的提升。原答摘录与检索条件见附录。')
    elif k.startswith('history'):
        v=d['series'][int(k[7:])]
        caption='%s，原报告合计 %d 条。占比由所列分类计数重算。未与本次候选问句或实测回答合并。'%(ref(v['page']),v['total'])
        if len(v['items'])<=4:
            b.bars(v['title'],[(t,n,v['total']) for t,n in v['items']],caption,palette=f.COLORS,spacing=34)
        else:
            b.ring(v['title'],v['items'],caption,'历史记录')
        b.note('本节以历史研究为背景。下文问句示例取自本次委托，用于说明不同情境下需要哪些信息。')
    elif k=='screen':
        counter=Counter(x['tag'] for x in d['samples'])
        b.bars('原报告已展示词条的业务相关性',[(t,n,len(d['samples'])) for t,n in counter.most_common()],
               '共 %d 条。分类由本次模型结合业务简介判断，逐条结果见附录。展示样本有选择性，不能推算全量噪声比例。'%len(d['samples']),palette=f.COLORS,spacing=29)
        examples=[next(x for x in d['samples'] if x['tag']==tag) for tag in counter]
        b.quote('　'.join(x['id']+'  '+x['text']+'（'+x['tag']+'）' for x in examples))
    elif k=='questions':
        pool=d['questions']
        origin=Counter(x['origin'] for x in pool).most_common(1)[0][0]
        sel=[x for x in pool if x['origin']==origin]
        counts=Counter(x.get('intent') or '未标注' for x in sel)
        b.bars('候选问题涉及哪些需求？',[(t,n,len(sel)) for t,n in counts.most_common(7)],
               '只统计来源为“%s”的 %d 道题，按意图显示前七类，其余来源见附录。频次仅反映出题构成。'%(origin,len(sel)),palette=f.COLORS,spacing=23)
        phases=Counter(x.get('phase') or '未标注' for x in sel)
        if 2<=len(phases)<=5:
            y=b.figure('同一批问题分别处在哪个阶段？','按原有阶段标签分组。阶段分布无法还原同一名顾客的行动顺序。',48)
            x=f.L
            for j,(name,n) in enumerate(phases.items()):
                width=f.SPAN*n/len(sel)
                b.rect(x,y+3,width-1,12,f.COLORS[j])
                x+=width
                cell=f.SPAN/len(phases)
                b.rect(f.L+j*cell,y+28,7,7,f.COLORS[j])
                b.label(f.L+j*cell+13,y+23,f.shorten(name,cell-52,10)+'  '+str(n)+' 条',10)
    elif k.startswith('case'):
        case=d['cases'][int(k[4:])]
        ids=case['ids']
        b.quote('“'+obs[ids[0]]['question']+'”   ['+case['qid']+']')
        if len(case['terms'])>=2 and len(ids)<=4 and int(k[4:])%2==0:
            rows=[]
            for term in case['terms']:
                rows.append((term,[('出现',2) if term in obs[x]['excerpt'] else ('—',0) for x in ids]))
            b.matrix('各份原答中的名称或条件', [obs[x]['model'] for x in ids],rows,
                     '逐字对照每份回答开头最多 1,750 字。“—”表示片段未命中，不排除同义说法。提及可能包含提醒或劝退。')
        else:
            b.table(['回答','模型','复核标签','原答片段'],[[x,obs[x]['model'],obs[x]['label'],obs[x]['extract']] for x in ids],
                    [13,16,21,50],size=9.6,lead=14,pad=6)
            b.note('原答节选仅说明当时的措辞。对象存疑的评价不能当作企业事实。')
    elif k=='links':
        data=[(x+'  '+a['model']+'  '+a['qid'],a['records'],a['domains']) for x,a in obs.items() if a['records'] and a['batch']=='首答']
        b.sources(data[:9])
        b.note('按证据编号展示前九份有记录的首答。接口未返回可核对轨迹的回答未按零记录处理。域名分布见附录。')
    elif k=='repeat':
        rows=[(name,n,total) for c in d['repeats'] for name,n,total in c['rows']]
        if rows:
            b.table(['比较范围','可比组数','候选组数'],rows,[58,21,21])
            b.note(d['repeats'][0]['limit'])
        pairs=[]
        for code,a in obs.items():
            if a['batch']=='首答':
                continue
            first=next((x for x in by.get(a['qid'],[]) if obs[x]['model']==a['model']),None)
            if first:
                pairs.append([a['model'],first+'  '+obs[first]['label'],code+'  '+a['label']])
        if pairs:
            cells=[]
            for name,v1,v2 in pairs[:5]:
                cells.append((name,[(v,3 if '存疑' in v or '混合' in v else 1) for v in (v1,v2)]))
            b.matrix('复测前后，回答把品牌放在什么位置？',['首答认定','后续回答认定'],cells,
                     '按同一模型和原题配对。杏色表示对象有疑问或混合，仅展示前五组。')
    elif k=='service' and all(len(f.lines(t,w,10.2,j==0))<=3 for row in r['rows'] for j,(t,w) in enumerate(zip(row,[96,177,159]))):
        rows=r['rows']
        y=b.figure('顾客做决定时需要看到的条件','从左到右分别为步骤、建议写明的条件和可核对的业务凭据。图中列出的是设计建议。',len(rows)*49+3)
        b.rect(f.L+11,y+13,1,49*(len(rows)-1),f.LINE)
        for i,row in enumerate(rows):
            top=y+49*i
            b.arc(f.L+11,top+12,10,10,0,math.tau,f.COLORS[i])
            b.label(f.L+11,top+5,str(i+1),10,f.INK if i==2 else 'FFFFFF',True,'center')
            for j,(x,w) in enumerate([(31,96),(133,177),(320,159)]):
                txt=f.lines(row[j],w,10.2,j==0)
                for line,t in enumerate(txt):
                    b.label(f.L+x,top+4+line*14,t,10.2,[f.INK,f.TEXT,f.GRAY][j],j==0)
    elif k in ('test','service'):
        headers=['顾客步骤','需要查清的条件','对应凭据'] if k=='service' else ['核验目标','保持条件与追问方式','观察结果']
        b.table(headers,r['rows'],[21,41,38],size=10.2,lead=15,pad=7)
        b.note('此表为建议方案，尚需业务人员用实际记录核验。')


def appendix(b,d):
    i=0
    if d['samples']:
        b.section_start('附录 A','历史报告展示的搜索词')
        i+=1
        b.note('按原报告展示顺序摘录，保留原意图标签。末列由本次模型根据企业业务范围复核，仅作筛查。')
        b.table(['编号','原页','搜索词','原意图','本次复核'],[[x['id'],x['page'],x['text'],x['intent'],x['tag']] for x in d['samples']],
                [10,12,44,14,20],size=9.4,lead=13,pad=5)
    if d['questions']:
        b.section_start('附录 '+'ABC'[i],'本次研究的候选问句')
        i+=1
        b.note('不同来源按原标签分列。模型模拟题用于设计实验，题单不表示真实问句的发生率。')
        b.table(['编号','问句原文','需求意图','来源'],[[q['id'],q['text'],q.get('intent',''),q['origin']] for q in d['questions']],
                [10,54,21,15],size=9.3,lead=13,pad=4.4)
    b.section_start('附录 '+'ABC'[i],'回答摘录与证据编号')
    b.note('引文取自回答原文，去除排版符号并合并空白。检索未确认表示接口证据不足。首答与后续批次分列。')
    grouped={}
    for code,a in d['answers'].items():
        grouped.setdefault((a['batch'],a['qid']),[]).append([code,a['model'],a['search'].replace('豆包助手 · ',''),a['extract']])
    for (batch,q),rows in grouped.items():
        b.need(min(560,60+39*len(rows)))
        b.sub(batch+'   /   '+q+'    '+d['answers'][rows[0][0]]['question'])
        b.table(['编号','模型','检索情况','原文节选'],rows,[13,15,16,56],size=9.2,lead=12.6,pad=3.7)
    evidence=[[code,a['model']+'  '+a['qid'],str(a['records']),str(a['domains']),
               '%s（%d）'%tuple(a['main'][0]) if a['main'] else '未标识']
              for code,a in d['answers'].items() if a['records'] and a['batch']=='首答']
    if evidence:
        b.need(115+26*min(10,len(evidence)))
        b.sub('链接集中在哪些站点？')
        b.table(['编号','模型与原题','记录','域名','最多记录的域名及条数'],evidence,[11,24,10,10,45],size=9.6,lead=13,pad=5)
        b.note('按首答统计。括号内是域名对应的记录数。多个域名并列时展示先出现的一个。域名相同不等于作者相同。')
    b.section_start('资料与方法','本报告如何核对证据？')
    if d['docs']:
        b.sub('历史报告')
        for key,v in d['docs'].items():
            b.para(key+'    '+v['name'],10.6,18)
        b.para('历史统计仅在分类数值能从指定页匹配、合计与原文总量相符时入图。这里只核对报告转录，未重建历史采集库。原报告页号用 p 标记。',11,19)
    b.sub('回答与检索')
    obs=d['answers']
    dates=sorted(datetime.fromisoformat(v['at']).astimezone(TZ).date().isoformat() for v in obs.values())
    b.para('采集日期（北京时间）为 '+dates[0]+(' 至 '+dates[-1] if dates[-1]!=dates[0] else '')+'。回答来自模型接口，不能等同于网页端展示。正文由模型依据选定的证据撰写并经另一模型审读，仍可能有判断误差。',11,19)
    models=sorted(set(a['model'] for a in obs.values()))
    b.table(['模型','首答','其他批次','有链接记录的回答'],[[m,sum(a['batch']=='首答' for a in group),sum(a['batch']!='首答' for a in group),
             sum(bool(a['records']) for a in group)] for m in models for group in [[a for a in obs.values() if a['model']==m]]],[25,21,22,32])
    b.para('检索结果、正文引用和网页核实是不同层次的证据。未对每个外部页面逐一核验。题目、对象与检索状态不同的记录不用于推断平台排名。',11,19)
    if d['business']:
        b.sub('委托材料')
        b.para('项目资料用于理解业务与顾客常见疑问。企业自述不构成独立证明，服务范围和履约条件需要以对应日期的实际记录为准。',11,19)


def render(d,e,rows,changes,design=None):
    finalize(d,rows)
    at=now()
    html,pdf,b=typeset(d,e,rows,at,design)
    snap=dict(at=at,layout='feature-v3',edition=e['id'],evidence=e['pack']['evidence'],stats=e['pack']['charts'],
              pages=len(b.pages),figures=b.fig,reviewed=list(changes),article=rows,materials=d)
    if design:
        snap['cover']=design
    return snap,html,pdf


def typeset(d,e,rows,at,design,artwork=None):
    from ..design import graphics
    title='用户搜索洞察报告'
    b=None
    def compose():
        nonlocal b
        day=datetime.fromisoformat(at).astimezone(TZ).strftime('%Y.%m.%d')
        b=f.Book(d['brand'],title,rows['summary']['title'],day,'自动长文    /    研究审阅稿','用户搜索与选择研究')
        b.theme=d.get('theme','auto')
        b.reading=d.get('reading',False)
        if artwork and 'cover' in artwork and b.theme in depth.THEMES:
            original=artwork['cover']
            palette=list(depth.THEMES[b.theme])
            from ..design import marks
            scene=marks.compile_scene(dict(guide=original['scene']['guide'],layers=original['layers']),
                                       original['data']['rows'],palette,True)
            front=dict(original,palette=palette,scene=scene)
        else:
            front=(artwork or {}).get('cover')
        n=sum(len(x) for x in groups(d).values())
        if design:
            from ..design import cover
            if artwork and 'cover' in artwork:
                graphics.front(b,front,design['groups'],d['brand'],day,title)
            else:
                cover.draw(b,design,d['brand'],day,title)
        else:
            b.cover('本次研究涉及 %d 道首答原题、%d 份首答与 %d 份后续回答。'%(len(groups(d)),n,len(d['answers'])-n)+
                ('另参考 %d 份历史报告，统计分别列示。'%len(d['docs']) if d['docs'] else '')+'原问与引文见附录。')
        left,right=plan(d)
        ordered=['summary']+[k for k in left if k!='service']+[k for k in right if k!='test']+['service','test']
        targets={}
        for i,key in enumerate(ordered):
            r=rows[key]
            label='%02d   %s'%(i,{**left,**right}[key][0]) if i else '决策摘要'
            start=len(b.pages)
            if key.startswith('case'):
                targets[d['cases'][int(key[4:])]['qid']]=start+1
            fig=b.fig
            for size,lead in [(11.7,21.5),(11.1,19.8),(10.6,18.2)]:
                b.section_start(label,r['title'])
                b.lead(r['lead'])
                if d.get('reading'):
                    depth.chapter(b,key,d,r,size,lead)
                else:
                    b.para(r['body'],size,lead)
                    if artwork and key in artwork:
                        graphics.figure(b,key,d,artwork[key])
                    else:
                        visual(b,key,d,r)
                    b.sub(r['sub'])
                    b.para(r['end'],size,lead)
                if len(b.pages)==start+1 or size==10.6:
                    break
                del b.pages[start:]
                b.contents.pop()
                b.fig=fig
        appendix(b,d)
        if design:
            cover.bind(b,targets)
        return b
    html,pdf=f.publish(compose)
    return html,pdf,b
