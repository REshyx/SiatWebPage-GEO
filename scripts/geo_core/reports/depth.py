"""Longform evidence and print preferences. Independent of the illustrator."""
from ..study import checked

FORMAT="""{"章节键":{"title":"具体发现，二十字以内","lead":"四十至六十字，给出核心判断","body":"一百四十至一百八十字，还原具体问题和原答怎样做选择","detail":"一百四十至一百八十字，另一个模型不同的处理、支持它的措辞与限制","sub":"引出影响的短小标题","end":"一百二十至一百六十字，解释什么条件下读者会作不同选择，什么仍未核实","action":"一百至一百四十字，给出可操作的核查示例、对应凭据、出现什么结果会改变判断"}}"""
GUIDE="""写精读长文，保持四个紧凑自然段，每段不超过一百六十字。不要按表的第一行第二行逐行复述，正文可独立阅读。禁止录音建议。每一题只参考该题的首答。首答和复测不得混淆，复测由程序呈现引文，模型仅在 end 和 action 写对比方法和下一次实验，不能讲具体哪句话新增或消失。避免把条件性意见说成绝对结论。每个字段是一个有内容的自然段，不要一句话概括整段，不要反复改写同一判断。材料薄弱宁可简短。每个案例逐一比对同题不同模型的原话和选择依据，说明限定词如何改变判断，给出一个具体反例或相反解释。未点名问题说清入选服务商在原回答中凭什么被列入。点名问题区分评价能否归到同一主体，说明对象存疑的回答。不能将另一道题的答案移过来。服务设计用一个贯穿全段的任务示范，给出可验证的示例问答，用条件句，不捏造企业承诺。验证方案列出对照问法、保持什么条件、预期相反时如何处理。信源章节只讲怎样从原页验证具体说法，域名和引文由程序呈现。保留限定条件，用“原答建议”等清楚归属。每段聚焦不同证据，detail 和 action 不能缺。没有历史材料、模拟题库、企业资料时，不推测其内容或提及历史结论。仅用实测时只使用 answers 及其复核信息。正文不写统计量，程序单列实测结果。不要擅自列出联系方式和报价，称呼模型用 DeepSeek、千问、豆包等原名。"""


def counts(d,rows):
    obs=d['answers']
    anchors(d,rows)
    first=[a for a in obs.values() if a['batch']=='首答']
    counts=[]
    for named in (False,True):
        block=[a for a in first if (d['brand'] in a['question'])==named]
        if block:
            counts.append('%s的 %d 份首答%s'%('点名提问' if named else '未点名提问',len(block),('均未写出品牌全名' if not any(a['full'] for a in block) else '均写出品牌全名' if all(a['full'] for a in block) else '中有 %d 份写出品牌全名'%sum(a['full'] for a in block))))
    rows['summary']['finding']='本次实测 %d 道题，取得 %d 份首答'%(len({a['qid'] for a in first}),len(first))+('和 %d 份后续回答'%(len(obs)-len(first)) if len(obs)>len(first) else '')+'。'+'。'.join(counts)+'。'+('不同问法承担的任务不同，不能据此估算点名带来的提升。' if len(counts)>1 else '')
    for i,c in enumerate(d['cases']):
        key='case'+str(i)
        if key not in rows:
            continue
        ids=c['ids']
        supported=[obs[x]['model']+'（'+obs[x]['label'].split('·')[-1].strip()+'）' for x in ids if obs[x]['label'].startswith('相符')]
        text='本题 %d 份首答中，%d 份写出了品牌全名。'%(len(ids),sum(obs[x]['full'] for x in ids))
        if supported:
            text+='复核确认主体相符的有'+'、'.join(supported)+'。'
        rows[key]['finding']=text+'原答见附录 '+ '、'.join(ids)+'。'
    if 'links' in rows:
        valid=[a for a in first if a['main'] and a['records']]
        if valid:
            a=max(valid,key=lambda a:(a['main'][0][1]/a['records'],a['records']))
            host,count=a['main'][0]
            rows['links']['finding']='在“%s”一题中，%s 返回的 %d 条链接记录中有 %d 条来自 %s。'%(a['question'],a['model'],a['records'],count,host)
    if 'repeat' in rows:
        stats=[r for x in d['repeats'] for r in x['rows']]
        if stats:
            rows['repeat']['finding']='。'.join('%s复测的 %d 组中，有 %d 组可比较品牌角色'%(name.split('·')[0].strip(),total,ok) for name,ok,total in stats)+'。'+d['repeats'][0]['limit']


THEMES={
    'umber':('87402D','986127','586A49','775560'),
    'plum':('673E62','97535A','665685','526349'),
    'sage':('305E51','74602A','864C35','505B67'),
    'graphite':('3D4248','6C5151','575C63','705F3C')
}


def theme(key):
    checked(isinstance(key,str) and (key in THEMES or key=='auto'),'未知报告配色')
    return key


def apply(book):
    from ..layout import folio as f
    colors=getattr(book,'palette',None) or THEMES.get(getattr(book,'theme','auto'))
    if not colors:
        return
    def tint(c,t):
        return ''.join('%02X'%round(255-(255-int(c[i:i+2],16))*t) for i in (0,2,4))
    mapping={f.FOREST:colors[0],f.CLAY:colors[1],f.PLUM:colors[2],'786129':colors[3],
             f.INK:'282526',f.TEXT:'343132',f.GRAY:'615D5A',f.LINE:tint(colors[0],.19),
             'E8EDE6':tint(colors[0],.1),'F7F6F1':tint(colors[0],.04),'EDEDE6':tint(colors[0],.09)}
    for i,c in enumerate(f.COLORS):
        mapping[c]=colors[i%4]
    for tag,ops in book.pages:
        for i,op in enumerate(ops):
            if op[0]=='link':
                continue
            idx=5 if op[0]=='text' else len(op)-1
            if op[idx] in mapping:
                ops[i]=op[:idx]+(mapping[op[idx]],)+op[idx+1:]


def chapter(b,key,d,r,size,lead):
    from ..layout import folio as f
    obs=d['answers']
    if key.startswith('case'):
        c=d['cases'][int(key[4:])]
        b.quote('“'+obs[c['ids'][0]]['question']+'”')
    if r.get('finding'):
        b.para(r['finding'],size-.35,lead-1,f.FOREST,False,10)
    for text in r.get('pairs',[]):
        b.para(text,size,lead,after=10)
    for name in ('body','detail'):
        b.para(r.get(name),size,lead,after=10)
    if key=='summary':
        values=[(c['name'],sum(obs[x]['full'] for x in c['ids']),len(c['ids'])) for c in d['cases']]
        if 2<=len(values)<=7 and len(set((v/n) for _,v,n in values))>1:
            b.bars('不同问法下，多少份首答出现了品牌全名？',values,'按首答全文逐字匹配。提及包含否定与保留意见，不能直接视为推荐。',share=True,spacing=23)
    if key=='links':
        items=[(x+'  '+a['model']+'  '+a['qid'],a['records'],a['domains']) for x,a in obs.items() if a['batch']=='首答' and a['records']]
        if 2<=len(items)<=9 and any(n!=v for _,n,v in items):
            b.sources(items)
    b.need(90)
    b.sub(r['sub'])
    for name in ('end','action'):
        b.para(r.get(name),size,lead,after=10)
    if key in ('service','test') and (d.get('preserveText') or b.y<600 or size>10.6):
        headers=['顾客步骤','需要查清的条件','对应凭据'] if key=='service' else ['核验目标','保持条件与追问方式','观察结果']
        b.table(headers,r['rows'],[20,42,38],size=10,lead=14,pad=5)


def coverage(pack):
    """Report observations separately from untested prompts."""
    first=[a for a in pack.get('evidence',{}).values() if a.get('batch')=='首答']
    pool={q['id'] for c in pack.get('charts',{}).values() if c.get('topic')=='query' for q in c.get('source',{}).get('questions',[])}
    pairs=[m for c in pack.get('charts',{}).values() if c.get('topic')=='repeat' for m in c.get('source',{}).get('matches',[])]
    return dict(questions=len({a['qid'] for a in first}),first=len(first),
                later=len(pack.get('evidence',{}))-len(first),candidates=len(pool),pairs=len(pairs),
                comparable=sum(bool(m.get('comparable')) for m in pairs))


def reflow(w,c,s,request):
    from ..design import cover
    from . import edition, feature
    from ..layout import feature_layout
    from ..design import graphics
    from ..study import now
    rid=request.get('report')
    snap,_=cover.source(c,s,rid,request['edition'])
    e=edition.entry(s,request['edition'])
    checked(snap['evidence']==e['pack']['evidence'],'原报告证据有变动')
    d=snap['materials']
    prior=d.get('reading')
    d.update(reading=True,theme=theme(request.get('theme','auto')))
    if not prior:
        # Preserve the original article on layout-only requests.
        d['preserveText']=True
    groups=cover.measure(s,e,d)
    design=snap.get('cover') or cover.default(groups)
    art=snap.get('coverArtwork') or snap.get('artwork')
    drawing={}
    if art and 'cover' in art['figures'] and 'cover' not in art.get('fallback',{}):
        sets=graphics.facts(s,e,snap)
        drawing,errors=graphics.prepare({'cover':sets['cover']},art)
        checked(not errors,'封面绘图与当前引擎不兼容，请保留原文件')
        snap['coverArtwork']=art
    snap.pop('artwork',None)
    body=snap.get('bodyAt',snap['at'])
    html,pdf,b=feature_layout.typeset(d,e,snap['article'],body,design,drawing)
    snap.update(cover=design,bodyAt=body,at=now(),pages=len(b.pages),figures=b.fig,reflowOf=rid)
    feature.publish(w,c,s,(snap,html,pdf))



def passage(a,needle=''):
    """Keep complete clauses, including any qualifying context around a short ruling quote."""
    import re
    text=a['excerpt']
    start=text.find(needle) if needle else 0
    if start<0 or len(needle)>90:
        start=0
    begin=max(0,text.rfind('。',0,start)+1,text.rfind('！',0,start)+1,text.rfind('？',0,start)+1)
    begin=max(begin,start-40)
    sample=text[begin:begin+109].strip()
    ends=[m.end() for m in re.finditer(r'[。！？]',sample) if m.end()>=max(22,start-begin+len(needle))]
    if ends:
        return sample[:ends[0]]
    ends=[m.start() for m in re.finditer(r'[，、；：]',sample) if m.start()>=max(23,start-begin+len(needle))]
    return sample[:ends[-1] if ends else 92].rstrip()+'…'


def anchors(d,rows):
    """Compute attribution and paired evidence directly, never from a pooled LLM summary."""
    obs=d['answers']
    if 'links' in rows:
        valid=[(k,a) for k,a in obs.items() if a['batch']=='首答' and a['records'] and a['main']]
        if valid:
            k,a=max(valid,key=lambda t:(t[1]['main'][0][1]/t[1]['records'],t[1]['records']))
            others=[(x,b) for x,b in valid if x!=k and b['qid']==a['qid']]
            if not others:
                others=[(x,b) for x,b in valid if x!=k]
            pieces=[]
            if others:
                x,b=max(others,key=lambda t:t[1]['domains']/t[1]['records'])
                parts='同一道题中，' if b['qid']==a['qid'] else '另看“'+b['question']+'”，'
                pieces.append(parts+'%s（%s）返回 %d 条链接记录，分布在 %d 个域名，其中 %s 有 %d 条。'%(b['model'],x,b['records'],b['domains'],*b['main'][0]))
            pieces.append('多条记录可能指向同一站点，同一站点也可能包含不同作者的页面。要核对具体承诺，仍需逐页查看发布者、适用范围和更新时间。')
            missing=[x for x,b in obs.items() if b['batch']=='首答' and not b['records']]
            if missing:
                pieces.append('、'.join(missing[:9])+' 等回答没有可核对的链接记录，不能据此断言模型没有检索。')
            rows['links'].update(lead='链接数量说明检索接口返回了多少条记录。一项说法能否采信，还要看原页写了什么、谁对它负责。',body=''.join(pieces),detail='')
    if 'repeat' not in rows:
        return
    pairs=[]
    for code,b in obs.items():
        if b['batch']=='首答':
            continue
        base=next(((x,a) for x,a in obs.items() if a['batch']=='首答' and
                   (a['qid'],a['model'],a['question'])==(b['qid'],b['model'],b['question'])),None)
        if not base:
            continue
        x,a=base
        left,right=passage(a),passage(b)
        if left==right:
            pairs.append('%s 两次回答（%s、%s）的开头相同，都写道「%s」'%(a['model'],x,code,left))
        else:
            pairs.append('%s 首答（%s）写道「%s」后续回答（%s）写道「%s」'%(a['model'],x,left,code,right))
    if pairs:
        r=rows['repeat']
        r.update(lead='把同一问题交给同一个模型，再读两次回答的开头。措辞可以改变，读者需要核实的条件可能仍然相同。',body='',detail='',pairs=pairs[:5])



def overview(d,rows):
    """Use measured visibility and review labels for the opening, rather than asking
    a second writer to infer coverage from a pooled description of the cases."""
    obs=d['answers']
    first=[a for a in obs.values() if a['batch']=='首答']
    named=[a for a in first if d['brand'] in a['question']]
    free=[a for a in first if d['brand'] not in a['question']]
    base=sum(a['full'] for a in free)
    direct=sum(a['full'] for a in named)
    summary=rows['summary']
    if named and free:
        if direct and not base:
            title='品牌全名只出现在点名提问的首答中'
            lead='读者已经知道'+d['brand']+'时，可以从回答中看到对它的具体判断。但在本次没有写出品牌名的问题里，回答没有主动写出这个全名。'
        else:
            title='提问方式与品牌在首答中的位置'
            lead='先看回答是否写出了'+d['brand']+'，再核对它指的是哪个经营主体。读者直接询问品牌时得到的评价，需要和开放式提问分开理解。'
    else:
        title='从品牌提及到具体选择'
        lead='本次只观察了'+('点名提问' if named else '未点名提问')+'。要判断 '+d['brand']+' 是否进入备选，需要核对原问、回答中的对象和具体限定条件。'
    supported=[a for a in first if a['full'] and a['label'].startswith('相符')]
    unsure=[a for a in first if a['full'] and a['label'].startswith('存疑')]
    parts=[]
    if supported:
        a=supported[0]
        parts.append('在“'+a['question']+'”这道题上，'+a['model']+'的回答经复核为“'+a['label'].split('·')[-1].strip()+'”。')
        if a.get('extract'):
            import re
            quote=re.sub(r'^先?一句话结论[：:]\s*-?\s*','',a['extract'])
            first_clause=re.split(r'[；;]\s*-',quote)[0].strip()
            if d['brand'] in first_clause and len(first_clause)>25:
                quote=first_clause
            parts.append('原答写道「'+quote+'」'+('。' if quote[-1:] not in ('。','！','？','…') else ''))
    if unsure:
        parts.append('另有 %d 份写出全名的首答，复核时仍无法确认所指主体。把这些回答中的评价直接归给某个经营主体，可能误导读者。'%len(unsure))
    if not parts:
        parts.append('阅读时要区分原题要求。问怎样操作时，模型可以只解释步骤。问有哪些选择时，才有机会观察它列出哪些候选。没有出现全名也可能是用了简称。')
    cases=[c for c in d['cases'] if d['brand'] not in obs[c['ids'][0]]['question']]
    context=''
    if cases and supported:
        a=obs[cases[0]['ids'][0]]
        context='再看“'+a['question']+'”这道题，'+a['model']+'的回答开头是「'+passage(a)+'」判断品牌能否在这类问题中进入备选，要保留原题的地区和条件，另做同类提问。'
    tests=rows['test'].get('rows',[])
    action='建议先核实'+ '、'.join(str(r[0]) for r in tests[:3])+'。' if tests else ''
    action+='把可公开查阅的说明与实际处理记录放在一起核对，标出适用对象、例外和有效期。若两者有出入，先查清差异再对外说明。'
    summary.update(title=title,lead=lead,body=''.join(parts),detail=context,sub='先把哪些条件说清楚',end=action,
                   action='下一轮保留原问，再增加一组只改动一个条件的追问。分别记录回答有没有写出全名、指向谁、附带什么条件。这样可以分清问题出在没有进入备选，还是进入备选后缺少可核对的依据。')


def polish(d,rows):
    import re
    overview(d,rows)
    for key,r in rows.items():
        if key.startswith('case'):
            for field in ('lead','body','detail','end','action'):
                # Retrieval status belongs only in the verified appendix.
                r[field]=''.join(t for t in re.findall(r'[^。！？]+[。！？]?',r[field]) if not re.search('检索状态|未确认检索|没有检索',t)) or r[field]
        for field in ('lead','body','detail','end','action'):
            r[field]=re.sub('反例是[：:]|反例在于[：:]','',r[field]).replace('；','。') if key not in ('summary','links','repeat') else r[field]
        if key=='repeat':
            r['end']='两次回答的开头相近，只能说明这几句话相近。判断品牌角色还需要核对完整回答中指的是谁，有没有进入候选，以及是否附带限制条件。即使出现一模一样的措辞，只要对象不清，仍无法比较推荐立场。'
            r['action']='下一轮先按原题复测，保留同一模型、检索设置和问法，单独登记检索状态。随后再改变一个条件，观察回答中的限制条款是否变化。把追问与原题复测分开记录，才能区分问法改变和同题波动。'
