"""Independent insight and strategy features, sharing a frozen evidence appendix."""
from . import folio as f
from ..design import book_graphics as vg
from ..reports import book_review
from ..research import research_flow
from .. import study
from ..capture import standard
from ..research import research_notes
from .folio import L,R,SPAN
from ..design.book_graphics import mix,clean,dot
from ..study import checked,digest,now
from collections import Counter,defaultdict
import re,math

def ratio(xs,k):
    return '%d / %d'%(sum(x[k] for x in xs),len(xs)) if xs else '—'

def role(x):
    return '待核' if x['role']=='待核' else x['role']

class Issue(f.Book):
    contents_limit=25
    compact_contents=True

    def label(self,x,y,t,*args,**kwargs):
        super().label(x,y,clean(t),*args,**kwargs)

    def note(self,t):
        self.para(t,9.65,16,f.GRAY,after=10)

    def section_start(self,tag,title,subtitle=''):
        self.page(tag)
        self.section=tag
        self.contents.append((tag,title,len(self.pages)))
        self.accent=self.d['primary']
        if self.d.get('readingMode'):
            self.label(L,71,'%02d'%len(self.contents),11,self.d['secondary'],True)
            self.label(L+24,71,tag,10.4,self.accent,True)
            size=20.5
            while size>18 and f.measure(title,size,True)>SPAN:size-=.5
            self.y=93
            for line in f.lines(title,SPAN,size,True):
                self.label(L,self.y,line,size,self.d['ink'],True)
                self.y+=28
            self.rect(L,self.y+3,38,1.65,self.d['secondary'])
            self.y+=20
            return
        self.label(L,68,'%02d'%len(self.contents),16,self.d['secondary'],True)
        self.rect(L+28,72,1,14,self.d['line'])
        self.label(L+40,72,tag,10.6,self.accent,True)
        self.y=98
        size=21.5
        while size>18 and f.measure(title,size,True)>SPAN:size-=.5
        for line in f.lines(title,SPAN,size,True):
            self.label(L,self.y,line,size,self.d['ink'],True)
            self.y+=30
        self.y+=19

    def finish(self):
        before=len(self.pages)
        super().finish()
        for box,page in getattr(self,'plot_targets',[]):
            link=('link',*box,page+len(self.pages)-before)
            # The chart's hit boxes belong to its body, before the running matter.
            if getattr(self,'full_design',False):self.plot_ops.insert(-7,link)
            else:self.plot_ops.append(link)
        d=self.d
        # One consistent ink system for the folio, contents and chapter accents.
        colors={f.FOREST:d['primary'],f.CLAY:d['secondary'],f.INK:d['ink'],f.TEXT:'303239',
                f.LINE:d['line'],f.GRAY:d['muted']}
        for _,ops in self.pages[1:]:
            for i,op in enumerate(ops):
                a=list(op)
                k={'text':5,'box':5,'poly':2}.get(a[0])
                if k:a[k]=colors.get(a[k],a[k])
                ops[i]=tuple(a)
        if getattr(self,'full_design',False):
            from . import whole_book
            whole_book.finish(self)
        return self

def search_note(rows):
    def where(items):
        return '、'.join(items) if len(items)<=6 else '、'.join(items[:3])+'等 %d 份'%len(items)
    switches=[x['code'] for x in rows if x.get('alternate')]
    unknown=[x['code'] for x in rows if (x.get('searchMode') or '').endswith('unconfirmed')]
    parts=[]
    if switches:parts.append(where(switches)+' 因服务异常切换了同平台搜索方式')
    if unknown:parts.append(where(unknown)+' 未确认联网')
    return '，'.join(parts)+'。这些首答计入样本，比较时请单独核对。' if parts else ''


def opening(b,t,r):
    d=b.d
    b.section_start('决策摘要' if d['plan'] else '核心发现',evidence_title(d,t))
    if d['plan'] and t.get('agenda'):
        # Action comes from the selected pilot. All counts below are recomputed from the graph.
        item=t['agenda'][0]
        b.lead('建议由'+item['owner']+'先验证“'+item['name']+'”。先核实对应原件，再观察真实选择是否改变。模型列入候选的次数与实际成交要分开核对。')
    else:b.lead(matching(d) or t['lead'])
    pools=defaultdict(list)
    for x in d['first']:
        pools['点名询问' if x['named'] else '开放选择' if x['choice'] else '其他未点名'].append(x)
    y=b.figure('同一品牌，在三类提问中如何出现',
        '开放选择指未点名的选择题，不含排除型问题。全名按'+('“'+b.brand+'”' if len(b.brand)<=24 else '封面所列品牌名')+'逐字匹配。推荐只计角色可判定的首答。',149)
    for x,label in [(0,'问法'),(113,'全名出现比例'),(288,'全名 / 首答'),(382,'推荐 / 可判定')]:
        b.label(L+x,y,label,10.6,d['ink'],True)
    for tick,label in ((0,'0%'),(75.5,'50%'),(151,'100%')):
        b.label(L+113+tick,y+16,label,9.2,d['muted'],False,'center')
    for i,k in enumerate(['开放选择','点名询问','其他未点名']):
        xs=pools[k]
        ok=[x for x in xs if role(x)!='待核']
        line=y+36+36*i
        b.label(L,line,k,11,d['ink'],True)
        if xs:
            width=151*sum(x['hit'] for x in xs)/len(xs)
            color=d['primary']
            b.rect(L+113,line+7,151,.7,d['line'])
            for tick in (0,75.5,151):b.rect(L+113+tick,line+4,.5,7,d['line'])
            b.rect(L+113,line+6.6,width,1.3,color)
            dot(b,L+113+width,line+7.2,3.7,color)
        b.label(L+288,line,ratio(xs,'hit'),12,d['ink'],True)
        b.label(L+382,line,('%d / %d'%(sum(x['role']=='明确推荐' for x in ok),len(ok))) if ok else '—',12,d['ink'],True)
    b.para(t['basis'])
    if d.get('omitted'):
        b.note('豆包出题未完成，本轮只覆盖 DeepSeek 与千问。')
    if d['plan'] and t.get('agenda') and (t.get('pilot') or {}).get('event') and b.y<589:
        b.sub('先做与暂缓')
        b.para('先验证“'+t['agenda'][0]['name']+'”。以“'+t['pilot']['event']+'”为主指标。核验前暂缓扩大投放，模型提及和真实业务结果分别记录。',11.5,19,d['primary'],True,11)
    groups=[g for g in d['groups'] if g[0]['choice']]
    if groups and b.y<610 and not d.get('exceptions'):
        best=max(groups,key=lambda g:sum(x['hit'] for x in g))
        b.sub('开放选择中的一例')
        b.quote(best[0]['q'])
        b.para('　　'.join(x['name']+'  '+role(x)+'   '+x['code'] for x in best),10.5,18,d['primary'],True,12)
    note=search_note(d['first'])
    if note:b.note(note)
    b.note('%d 道原问，%d 份首答，另有 %d 份复测。数据描述本次模型表现。模拟问句不能推算真实搜索量，原答中的说法仍需查验。'%(len(d['groups']),r['first'],r['repeat']))

def exception_page(b):
    d=b.d
    x=d['exceptions'][0]
    record=d['records'][x['code']]
    group=next(g for g in d['groups'] if g[0]['qid']==record['qid'])
    un=[a for a in d['first'] if not a['named']]
    opened=[a for a in un if a['choice']]
    valid=[a for a in opened if a['role']!='待核']
    def body(z):
        b.para('在 %d 份未点名首答中，%d 份写出了品牌全名。其中，开放选择题有 %d 份首答，%d 份写出全名。两组有包含关系。'%(
            len(un),sum(a['hit'] for a in un),len(opened),sum(a['hit'] for a in opened)),12.3*z,21*z)
        b.sub('原问')
        b.quote(record['q'])
        b.para('　　'.join(a['name']+'  '+role(a)+'  '+a['code'] for a in group),11*z,18*z,d['primary'],True,14*z)
        b.sub(x['name']+' 首答节选　'+x['code'])
        b.para('“'+x['excerpt']+'”',13*z,23*z,after=12*z)
        b.para(x['note'],12*z,20*z,d['primary'],True,14*z)
        b.sub('能下什么结论')
        b.para('开放选择首答中，%d 份能判断品牌角色，%d 份明确推荐。另有 %d 份待核，不计入推荐率分母。原答反映平台当时的说法，无法代替现场或原件核查。'%(
            len(valid),sum(a['role']=='明确推荐' for a in valid),len(opened)-len(valid)),11.8*z,20*z)
        if d.get('propertyStudy'):
            b.para('按楼层、房号、面积、装修现状和挂牌日期逐项匹配。先向招商方核对同一铺位的平面图、设备清单和现行招租资料，再判断平台是否找对了铺位。',11.8*z,20*z)
        b.note('同题复测保留原问、模型和检索设置，用独立新对话再次提问。改变一个选址条件属于问法对照。' if d.get('propertyStudy') else '同题复测保留原问与平台设置。改变条件的问法另作对照。')
    feature(b,'原答复核','写出品牌后，还要核对具体对象',body)

def matrix(b,groups,title,kind):
    d=b.d
    ns=d['platforms']
    w=176/max(len(ns),1)
    legend='实心点表示出现全名，空心点表示未出现。横线表示缺答。' if kind=='hit' else '实心点表示有可定位引用，空心点表示未取得可定位引用。横线表示缺答。'
    pitch=29 if len(groups)<=3 else 24
    y=b.figure(title,legend+' 每行取同一道问题的首答。',30+pitch*len(groups))
    b.label(L,y,'原问',10,d['muted'],True)
    for i,m in enumerate(ns):
        b.label(R-176+(i+.5)*w,y,f.shorten(m,w-3,9.4),9.4,d['muted'],True,'center')
    for i,group in enumerate(groups):
        line=y+26+i*pitch
        b.rect(L,line-5,SPAN,.65,mix(d['line'],d['muted'],.28))
        b.label(L,line,f.shorten(group[0]['q'],300,10.7),10.7,d['ink'])
        for j,m in enumerate(ns):
            x=next((x for x in group if x['name']==m),None)
            if x is not None:
                cx=R-176+(j+.5)*w
                if x[kind]:dot(b,cx,line+6,5,d['secondary'] if kind=='hit' else d['primary'])
                else:b.arc(cx,line+6,4.2,1.25,0,math.tau,d['ink'])
            else:b.label(R-176+(j+.5)*w,line,'—',10,d['ink'],False,'center')

def feature(b,tag,title,fn):
    # Measure complete paragraphs together. Never clip the body or shrink below reading size.
    base=len(b.pages),len(b.contents),b.fig
    for z in (1,.97,.94,.91,.88):
        del b.pages[base[0]:]
        del b.contents[base[1]:]
        b.fig=base[2]
        b.section_start(tag,title)
        fn(z)
        if len(b.pages)==base[0]+1 and b.y<791:return

def comparison(b,t):
    x=t['synthesis']
    pair=matched_pair(b.d)
    title=x['title']
    if pair and re.search('决定|导致|阻碍|造成|依赖|取决于|必然',title):
        title='相近的问法，哪些平台的回答不同'
    def body(z):
        b.para(x['argument'],12.2*z,22.5*z)
        picks=sorted([g for g in b.d['groups'] if g[0]['choice']],key=lambda g:-sum(x['hit'] for x in g))
        if pair:
            matrix(b,list(pair),'相近原问的逐平台对照','hit')
            b.note('每个平台各取一份首答。差异可能来自问法，也可能来自回答波动，需要同条件复测。')
        elif len(picks)>1:
            chosen=[picks[0],picks[-1]]
            if len(picks)>2:chosen.insert(1,picks[len(picks)//2])
            matrix(b,chosen,'开放选择中的不同场景','hit')
        b.sub('还可能是什么原因')
        b.para(x['rival'],12.2*z,23*z)
        b.sub('怎样判断先做哪一步' if b.d['plan'] else '如何区分这两种解释')
        b.para(x['test'],12.2*z,23*z)
        b.note('原答对照　'+'、'.join(x['refs']))
    feature(b,'决策依据' if b.d['plan'] else '问法与选择',title,body)

def excerpt(s,record):
    raw=s['bycode'][record['code']]
    body=clean(standard.public_text(raw))
    # Flatten only Markdown table separators in the printed extract. Keep the source unmodified.
    body=re.sub(r'(?<!\S):?-{3,}:?(?!\S)|\|(?:\s*:?-{3,}:?\s*\|)+',' ',body)
    body=re.sub(r'(?:\s*\|\s*)+','　',body)
    body=re.sub(r'(?<!\S)>\s+','',body).strip()
    pos=body.find(s['brand'])
    if pos<0:pos=0
    left=max(body.rfind(c,max(0,pos-55),pos) for c in '。！？')+1
    left=max(left,pos-28)
    text=body[left:left+95]
    cut=max(text.rfind(c) for c in '。！？')
    if cut>=max(46,pos-left+len(s['brand'])):text=text[:cut+1]
    elif left+len(text)<len(body) and re.search(r'\d[.\d–~-]*$',text):
        # Never leave a partial quantity, price or range at the end of a quote.
        boundary=max(text.rfind(c) for c in '，、；。　')
        if boundary>pos-left+len(s['brand']):text=text[:boundary]
        else:text=re.sub(r'[.\d–~-]+$','',text).rstrip()
    return ('…' if left else '')+text+('…' if left+len(text)<len(body) and not text.endswith(('。','！','？')) else '')

def chapter(b,s,row,tag,i,show):
    from ..design import evidence_figure
    d=b.d
    if 'pagePlans' in d:
        from . import free_page
        if free_page.place(b,row,tag):return
    refs=[d['records'][c] for c in row['refs']]
    lead=refs[0]
    headline=row['title']
    q=lead['q'].strip()
    if (not d['plan'] and row['key'] not in ('strategy','special') and len(headline)<=8 and
            9<=len(q)<=28 and not any(q==entry[1] for entry in b.contents)):
        headline=q
    def body(z):
        b.para(row['body'],12.6*z,(23.6 if d.get('readingSpace') else 22.4)*z,after=14*z)
        if show:
            b.y+=3
            if headline!=q:b.quote(lead['q'])
            else:
                group=[r for r in d['first'] if r['qid']==lead['qid']]
                b.quote('　　'.join(r['name']+'  '+role(r) for r in group))
            paired=[x for x in refs if x['qid']==lead['qid'] and not x['repeat']]
            cols=d.get('views',{}).get(row['key'])
            figure=bool(cols) and evidence_figure.draw(b,refs,cols,z)
            if not figure and len({x['model'] for x in paired})==len(paired) and 2<=len(paired)<=3:
                width=SPAN/len(paired)
                for n,x in enumerate(paired):
                    left=L+n*width
                    b.rect(left,b.y,width-7,46*z,mix('FFFFFF',d['primary'],.065))
                    b.label(left+8,b.y+5*z,x['code']+'   '+x['name'],10*z,d['primary'],True)
                    b.label(left+8,b.y+23*z,role(x),11*z,d['ink'],True)
                    b.label(left+width-16,b.y+24*z,'全名出现' if x['hit'] else '无全名',9.6*z,d['muted'],False,'right')
                b.y+=58*z
            elif not figure:
                label=lead['code']+'   '+lead['name']+(' 复测' if lead['repeat'] else ' 首答')+'节选　'
                b.para(label+excerpt(s,lead),10.4*z,17.8*z,d['muted'],after=14*z)
        def subhead(title):
            b.need(68*z)
            b.label(L,b.y,title,10.6*z,d['primary'],True)
            b.y+=19*z
        subhead('对照与限制' if d['plan'] else '不同条件下的回答')
        b.para(row['contrast'],12.6*z,22.4*z,after=13*z)
        subhead('行动与验收' if d['plan'] else '如何验证')
        b.para(row['next'],12.6*z,22.4*z,after=15*z)
        if show and not figure and len(paired)<2 and i%3==1 and b.y<630:
            sample=next(g for g in d['groups'] if g[0]['qid']==lead['qid']) if any(g[0]['qid']==lead['qid'] for g in d['groups']) else []
            if 1<len(sample)<=3:
                y=b.figure('同一原问，各平台怎样回应','比较本题首答的角色与随答链接数。链接条数不代表证据强弱。',51)
                for j,x in enumerate(sample):
                    xx=L+j*164
                    b.rect(xx,y,134,.9,d['line'])
                    b.label(xx,y+6,x['name']+'   '+x['code'],10,d['muted'],True)
                    b.label(xx,y+23,role(x),12,d['secondary'] if x['role']=='明确推荐' else d['primary'],True)
                    b.label(xx+132,y+26,'%d 条链接'%x['links'],9.8,d['muted'],False,'right')
        b.note('依据　'+'　'.join(x['code']+' '+x['name']+(' 复测' if x['repeat'] else '') for x in refs))
    begin=len(b.pages),len(b.contents),b.fig
    feature(b,tag,headline,body)
    if show and row['key'] in d.get('views',{}) and len(b.pages)>begin[0]+1:
        del b.pages[begin[0]:]
        del b.contents[begin[1]:]
        b.fig=begin[2]
        show=False
        feature(b,tag,headline,body)

def landscape(b,xs,z=1):
    # Retain all topics and the font size. Leave room for the interpretation and its links.
    pitch=max(24,min(30,30-50*(1-z)))
    d=b.d
    ts=[k for k,n in Counter(x['topic'] for x in xs).most_common(10)]
    names=d['platforms']
    w=264/max(1,len(names))
    y=b.figure('同一主题下，各平台有多少份首答写出品牌全名',
               '按首答数列出最多十个主题。每点代表一份首答，实心为出现全名。各格超过八份时列计数。',34+pitch*len(ts))
    for i,m in enumerate(names):
        b.label(R-264+i*w,y,f.shorten(m,w-4,10),10,d['primary'],True)
    for j,topic in enumerate(ts):
        line=y+26+pitch*j
        b.rect(L,line-5,SPAN,.55,d['line'])
        b.label(L,line,f.shorten(topic,206,11),11,d['ink'],True)
        for i,m in enumerate(names):
            group=[x for x in xs if x['name']==m and x['topic']==topic]
            start=R-264+i*w
            if not group or len(group)>min(8,(w-6)//10):
                b.label(start,line,ratio(group,'hit'),10,d['ink'])
            else:
                for idx,x in enumerate(group):
                    col=[d['primary'],d['secondary'],d['third']][i%3]
                    if x['hit']:dot(b,start+5+10*idx,line+7,3.7,col)
                    else:b.arc(start+5+10*idx,line+7,3.1,.7,0,math.tau,d['muted'])

def origins(b):
    d=b.d
    hosts=Counter(h for x in d['first'] for h in x['hosts'])
    rows=hosts.most_common(7)
    if not rows:
        b.para('本轮没有可核对域名，无法据此判断信源集中程度。')
        return
    y=b.figure('首答中反复出现的来源', '每个域名在同一份回答里只计一次。链接可能来自检索候选，不能直接证明页面支持回答中的说法。',len(rows)*28+36)
    names=d['platforms']
    for j,m in enumerate(names):
        x=L+150+j*94
        c=[d['primary'],d['secondary'],d['third']][j%3]
        b.rect(x,y+4,8,8,c)
        b.label(x+14,y,f.shorten(m,72,9.5),9.5,d['muted'],True)
    for j,(host,total) in enumerate(rows):
        line=y+29+j*28
        b.label(L,line,f.shorten(host,143,10.7),10.7,d['ink'],True)
        start=L+150
        for i,m in enumerate(names):
            v=sum(x['name']==m and host in x['hosts'] for x in d['first'])
            size=v/rows[0][1]*281
            b.rect(start,line+4,max(0,size-.75),5,[d['primary'],d['secondary'],d['third']][i%3])
            start+=size
        b.label(R,line,str(total),11.5,d['ink'],True,'right')

def repeat_chart(b):
    d=b.d
    rows=sorted(d['pairs'],key=lambda p:(p[0]['role']==p[1]['role'],-len(p[0]['hosts']^p[1]['hosts'])))[:8]
    if not rows:return
    y=b.figure('再次询问，回答角色和来源是否稳定','优先列出角色改变、来源差异较大的配对。线段左侧为只在首答出现的域名，中间为两次共有，右侧为复测新增。',len(rows)*29+35)
    for x,t in [(0,'首答 / 复测'),(93,'角色变化'),(243,'首答独有'),(333,'共有'),(414,'新增')]:
        b.label(L+x,y,t,9.8,d['muted'],True)
    n=max(1,max(len(x['hosts']|z['hosts']) for x,z in rows))
    for j,(x,z) in enumerate(rows):
        line=y+29+j*29
        b.label(L,line,x['code']+' / '+z['code'],10,d['ink'],True)
        b.label(L+93,line,x['role']+(' → '+z['role'] if x['role']!=z['role'] else ' · 不变'),10.2,d['ink'])
        a,c=x['hosts'],z['hosts']
        for k,(value,color) in enumerate(zip([len(a-c),len(a&c),len(c-a)],[d['third'],d['primary'],d['secondary']])):
            xx=L+244+k*85
            b.label(xx,line,str(value),10.6,color,True)
            b.rect(xx+19,line+3,48,7,d['pale'])
            b.rect(xx+19,line+3,value*48/n,7,color)

def ranks(b,rows):
    d=b.d
    counts=[('提及','仅提及'),('候选','列为候选'),('明确推荐','明确推荐'),('劝退','劝退'),('未提及','未提及'),('待核','不可判定')]
    y=b.figure('被点名与未被点名时的回答角色','两列各自按实收首答计数。全名匹配与语义角色分别统计。不可判定含尚未判读或身份不清的记录。',199)
    largest=max(1,max(Counter((x['named'],role(x)) for x in rows).values()))
    for i,title in enumerate(['未点名','已点名']):
        b.label(L+100+198*i,y,title,10.6,d['muted'],True)
    for j,(key,name) in enumerate(counts):
        yy=y+27+28*j
        b.label(L,yy,name,10.6,d['ink'],True)
        for i in range(2):
            n=sum(x['named']==bool(i) and role(x)==key for x in rows)
            xx=L+100+198*i
            color=d['secondary'] if j==2 else d['primary']
            width=n*132/largest
            b.rect(xx,yy+7,132,.7,d['line'])
            b.rect(xx,yy+6.5,width,1.2,color)
            if n:dot(b,xx+width,yy+7,3,color)
            else:b.arc(xx,yy+7,2.8,.7,0,math.tau,d['muted'])
            b.label(xx+141,yy,str(n),10.6,d['ink'],True)

def position_groups(d):
    # Align the first exact occurrence within each raw response, on a shared scale.
    return sorted(d['groups'],key=lambda g:(not any(x['hit'] for x in g),g[0]['named'],
                  -len({x['hit'] for x in g}),-sum(x['links'] for x in g)))[:3]

def answers(b):
    d=b.d
    groups=position_groups(d)
    maximum=max(1,max(x['length'] for g in groups for x in g))
    y=b.figure('读到哪里，才第一次看见品牌','每条线的长度对应首答字数，圆点标记品牌全名首次出现的位置。优先展示同题有差异的问法。',sum(30+20*len(g) for g in groups)+8)
    for g in groups:
        b.label(L,y,f.shorten(g[0]['q'],SPAN,10.7,True),10.7,d['ink'],True)
        y+=21
        for x in g:
            b.label(L,y,x['code']+'  '+x['name'],9.5,d['muted'])
            b.rect(L+105,y+6,327*x['length']/maximum,1.15,d['primary'])
            if x['hit']:dot(b,L+105+327*x['position']/maximum,y+6.5,3.3,d['secondary'])
            b.label(R,y,str(x['length']),10,d['ink'],True,'right')
            y+=20
        y+=9

def trial_decision(d,text,item):
    """Escalating from model visibility alone to a costly business change is unsupported."""
    label=item['decision']
    if not d['plan']:return label
    pilot=text.get('pilot') or {}
    if text.get('agenda') and item==text['agenda'][0] and pilot.get('event') and pilot['event'] in label and pilot['event'] in pilot.get('metric',''):
        return label
    if not re.search('诉讼|维权|法律|下架|线下渠道|铺货|联名|终止合作|关闭|撤店|停产|停业|起诉|撤市|索赔|销毁|全面|无效|全部转|三轮',label):
        return label
    scores=[]
    for row in text['sections']:
        matches=sum(d['records'][code]['qid']==item['question'] for code in row['refs'])
        if matches:
            for sentence in re.findall(r'[^。！？]+[。！？]',row['next']):
                if (re.search('若|暂停|停止|何时|一旦',sentence) and 18<=len(sentence)<=110
                        and not re.search('诉讼|维权|下架|铺货|起诉|关闭',sentence)):
                    scores.append((matches,sentence))
    return max(scores)[1] if scores else '只调整本次试点材料。先回查该题的原答与企业依据，再按同样条件复测。'

def guides(d,text):
    """Extract interview probes only from reviewed chapter text and attach their own questions."""
    result=[]
    for row in text['sections']:
        match=re.search(r'(?:访谈[^。！？“，]{0,14}|追问[^。！？“，]{0,5})[“，：]([^”。！？]{9,82})',row['next'])
        if not match:continue
        source=next((d['records'][c] for c in row['refs'] if c in d['records'] and not d['records'][c]['repeat']),None)
        if not source or any(x['name']==source['topic'] for x in result):continue
        detail=row['next'][match.end():].lstrip('”。，？')
        detail=re.split('[。！？]',detail)[0]
        if not detail:continue
        result.append(dict(name=source['topic'],owner='访谈追问',question=source['qid'],
                           action='“'+match[1].strip('“，')+'？”',decision=detail+'。'))
        if len(result)==3:break
    return result

def focus_heading(d):
    """Name the changed condition, never interpret lexical appearances as recommendations."""
    if d.get('plan'):return ''
    from ..workbench.commission import one_change
    from .field_layout import paired,twins
    candidates=[]
    for a,b in paired(d):
        phrase=(b[0].get('factor') or '').strip(' ，,。')
        if not phrase or len(phrase)>13 or not one_change(phrase) or phrase not in b[0]['q']:continue
        if not all(x['choice'] for x in a+b) or len(a)!=len(b) or len(a)<2:continue
        if len({x['model'] for x in a})!=len(a):continue
        valid=list(twins(a,b))
        if len(valid)<2:continue
        a,b=zip(*valid)
        n,m=sum(x['hit'] for x in a),sum(x['hit'] for x in b)
        if n==m:continue
        candidates.append((abs(m-n),len(a),phrase,n,m))
    if not candidates:
        opened=[x for x in d.get('first',[]) if x['choice']]
        if len(opened)>=6 and not any(x['hit'] for x in opened):
            d['coverEvidence']='仅统计本轮模拟问法，不能据此推断真实顾客的品牌认知。'
            return '%d 份开放选择首答均未写出品牌全名'%len(opened)
        return ''
    _,size,phrase,n,m=max(candidates,key=lambda row:row[0])
    d['coverEvidence']='每题 %d 份首答，写出全名的由 %d 份变为 %d 份。仅计同平台、同通道的完整首答。'%(size,n,m)
    return '加上“%s”，更多首答写出全名'%phrase if m>n else '加上“%s”，写出全名的首答减少'%phrase

def evidence_title(d,text):
    focus=focus_heading(d)
    if focus:return focus
    if any(x.get('pair') for x in d['first']):
        group=[x for x in d['first'] if x['choice']]
        return book_review.verified_heading(text['title'],'strategy' if d['plan'] else 'insight',len(group),sum(x['hit'] for x in group))
    xs=[x for x in d['first'] if x['choice']]
    if d['plan']:return book_review.verified_heading(text['title'],'strategy',len(xs),sum(x['hit'] for x in xs))
    if len(xs)<6:return text['title']
    mentions=sum(x['hit'] for x in xs)
    if mentions<=len(xs)/5:
        return '%d 份开放选择首答中，%d 份写出品牌全名'%(len(xs),mentions)
    counts=Counter(x['topic'] for x in xs if x['hit'])
    key,n=counts.most_common(1)[0]
    if n>=.55*mentions and n>=3:
        return '“%s”中有 %d 份首答写出全名'%(key,n) if len(key)<=11 else text['title']
    return text['title']

def matched_pair(d):
    from .field_layout import paired,twins
    pairs=paired(d)
    if pairs:
        pairs=[tuple(zip(*t)) for a,b in pairs if len(t:=list(twins(a,b)))>=2]
        if not pairs:return ''
        def delta(gs):return abs(sum(x['hit'] for x in gs[0])-sum(x['hit'] for x in gs[1]))
        best=max(pairs,key=delta)
        return best if delta(best) else ''
    from difflib import SequenceMatcher
    groups=[g for g in d['groups'] if g[0]['choice']]
    if len(groups)<2:return ''
    choices=[]
    for i,g in enumerate(groups):
        for h in groups[i+1:]:
            if {x['model'] for x in g}!={x['model'] for x in h}:continue
            sim=SequenceMatcher(None,g[0]['q'],h[0]['q']).ratio()
            if sim<.68 or sum(x['hit'] for x in g)==sum(x['hit'] for x in h):continue
            choices.append((sim+.08*abs(sum(x['hit'] for x in g)-sum(x['hit'] for x in h)),g,h))
    if not choices:return ''
    return max(choices,key=lambda v:v[0])[1:]

def matching(d):
    pair=matched_pair(d)
    if not pair:return ''
    a,c=pair
    return '“%s”有 %d 份首答写出全名。“%s”有 %d 份写出全名。两题各有 %d 份首答，按相同平台配对。对照时还要看复测能否保持同一方向。单次变化不足以判断具体原因。'%(
        a[0]['q'],sum(x['hit'] for x in a),c[0]['q'],sum(x['hit'] for x in c),len(a))

def roadmap(b,t):
    d=b.d
    items=t.get('agenda') or ([] if d['plan'] else guides(d,t))
    if not d['plan'] and items:
        from ..reports import claim_audit
        items=[dict(item) for item in items]
        claim_audit.interviews(items,{g[0]['qid']:dict(intent=g[0].get('topic')) for g in d['groups']},{'brand':b.brand})
    if not d['plan'] and not all(re.search('[？?]',x['action']) for x in items):items=guides(d,t)
    if len(items)<2:return
    qmap={g[0]['qid']:g[0]['q'] for g in d['groups']}
    items=[x for x in items if x['question'] in qmap]
    if len(items)<2:return
    def body(z):
        for i,item in enumerate(items):
            y=b.y
            b.rect(L,y+3,SPAN,.75,d['line'])
            c=[d['primary'],d['secondary'],d['third']][i]
            b.label(L,y+12,'0'+str(i+1),24,c,True)
            ownerWidth=min(280,max(104,f.measure(item['owner'],10.3,True)+2))
            space=SPAN-ownerWidth-75
            size=next((v for v in (14,13.5,13,12.5) if f.measure(item['name'],v,True)<=space),None)
            if size:
                b.label(L+56,y+15,item['name'],size,d['ink'],True)
                b.label(R,y+18,f.shorten(item['owner'],ownerWidth,10.3,True),10.3,c,True,'right')
                b.y+=48
            else:
                lines=f.lines(item['name'],SPAN-56,13.5,True)
                for j,line in enumerate(lines):b.label(L+56,y+13+j*18,line,13.5,d['ink'],True)
                b.label(L+56,y+17+len(lines)*18,f.shorten(item['owner'],SPAN-56,10.3,True),10.3,c,True)
                b.y+=42+len(lines)*18
            b.para('“'+qmap[item['question']]+'”',11.3*z,18*z,c,True,7)
            b.para(item['action'],11.8*z,19.8*z,after=6)
            b.para(trial_decision(d,t,item),11.5*z,19*z,d['muted'],after=10)
            group=next(g for g in d['groups'] if g[0]['qid']==item['question'])
            legend='　　 '.join(x['name']+'  '+x['code']+'   '+role(x) for x in group)
            b.para(legend,9.7*z,15*z,d['primary'],True,15)
    feature(b,'试点安排' if d['plan'] else '访谈设计',
            '先改什么，何时再投入' if d['plan'] else '带着哪些问题去问真实客户',body)

def contrasts(d):
    groups=defaultdict(list)
    for x in d['first']:
        if x['choice']:groups[x['topic']].append(x)
    ranked=sorted(groups.items(),key=lambda kv:(-sum(x['hit'] for x in kv[1])/len(kv[1]),-len(kv[1])))
    if len(ranked)<2:return ''
    first=ranked[0]
    last=min(ranked[1:],key=lambda kv:(sum(x['hit'] for x in kv[1])/len(kv[1]),-len(kv[1])))
    def line(k,xs):
        return '“%s”的 %d 份首答中有 %d 份写出品牌全名'%(k,len(xs),sum(x['hit'] for x in xs))
    equal=sum(x['hit'] for x in first[1])*len(last[1])==sum(x['hit'] for x in last[1])*len(first[1])
    return '只看开放选择题，'+line(*first)+'，'+line(*last)+('。两组出现比例相同，仍要分别核对所处位置和推荐理由。' if equal else '。题目条件不同，还需用单条件对照和复测检验。')

def chart_page(b,r,k):
    d=b.d
    fnd=next(x for x in r['findings'] if x['key']==k)
    note=next((x for x in r['notes'] if x['key']==k),{})
    if k in d['interpretations']:note=dict(note,**d['interpretations'][k])
    labels={'behavior':'从哪类问题进入选择','recall':'模型把品牌放在什么位置','evidence':'哪些来源值得优先核查',
            'roles':'提到品牌时，用户已读了多少','special':'同题重问，哪些判断有变化','strategy':'哪些场景最需要补充依据'}
    def body(z):
        lead=contrasts(d) if k=='behavior' else note.get('finding')
        if k=='strategy':
            choice=[x for x in d['first'] if x['choice']]
            if choice:
                lead='开放选择组共有 %d 份首答，%d 份写出品牌全名，%d 份提供了可定位引用。点击链接前，还要确认原文具体支持哪条说法。'%(len(choice),sum(x['hit'] for x in choice),sum(x['bound'] for x in choice))
        from ..reports.claim_audit import risk,factline,role_summary
        profile=d.get('scopeSummary')
        if profile:
            noteAlways={k1:v for k1,v in note.items() if not isinstance(v,str) or not risk(v,profile)}
            if lead and risk(lead,profile):lead=factline(profile)+role_summary(profile)
        else:noteAlways=note
        if k=='recall':
            from ..reports.claim_audit import recall_caption
            lead=recall_caption(d['first'])
            noteAlways=dict(counter='题面点名只看是否指明研究对象。限定地区或品类依然可能属于未点名。全名按文字匹配，候选和推荐按回答角色统计。',
                action='从附录回查同一道原问的各平台原答。列入备选时，另查是否给出了优先选择该对象的理由。')
        if k=='roles':
            shown=position_groups(d)
            lines=[x for g in shown for x in g]
            hits=[x for x in lines if x['hit']]
            lead='图中 %d 道原问有 %d 道在题面指明品牌。%d 份首答中，%d 份写出全名。'%(len(shown),sum(bool(g[0]['named']) for g in shown),len(lines),len(hits))
            if hits:
                first=min(hits,key=lambda x:x['position'])
                lead+='其中最靠前的一处是 %s，首次写出全名前已有 %d 个字符。'%(first['code'],first['position'])
            noteAlways=dict(counter='图中按原问分组，只有同一题面下的位置可以直接对照。首答很长时，较早出现也可能只是复述题面。',
                action='检查圆点附近的原句，记录同段有哪些替代选项，是否给出了选择其中一项的理由。')
        if lens:
            _,lead,counter,action,focus=lens
            noteAlways=dict(counter=counter,action=action)
        if 'chartShare' in d and not lens:
            if k=='evidence':
                domains=Counter(h for x in d['first'] for h in x['hosts'])
                if domains:
                    host,count=domains.most_common(1)[0]
                    n=len({x['name'] for x in d['first'] if host in x['hosts']})
                    lead='出现最多的域名 %s 随 %d 份首答返回，涉及 %d 个平台。核实它是否影响判断，先看原答有没有把关键条件指向这个页面。'%(host,count,n)
            if k=='special' and d['pairs']:
                pairs=sorted(d['pairs'],key=lambda p:(p[0]['role']==p[1]['role'],-len(p[0]['hosts']^p[1]['hosts'])))[:8]
                lead='下列 %d 组中有 %d 组角色改变。优先展示差异明显的配对，不能用这部分估算整体波动率。'%(len(pairs),sum(x['role']!=y['role'] for x,y in pairs))
        if lead:b.para(lead,12.2*z,21*z,after=14)
        if k=='behavior':landscape(b,d['first'],z)
        elif k=='recall':ranks(b,d['first'])
        elif k=='roles':answers(b)
        elif k=='evidence':origins(b)
        elif k=='special':repeat_chart(b)
        elif k=='strategy':
            groups=sorted(d['groups'],key=lambda g:(not g[0]['choice'],not any(x['hit'] for x in g),-sum(not x['bound'] for x in g)))
            matrix(b,groups[:8],'同题首答中可定位的引用','bound')
        summary=fnd['summary']
        if lens:summary='试点原问　'+focus[0]['q']
        if k=='behavior':
            summary='按全部原问计数。本次各主题的题量反映研究覆盖范围，不能当作用户搜索热度。'
        if k=='strategy':
            summary='有链接的推荐仍可能缺乏依据。复核时把具体说法与来源逐条对齐，优先处理影响用户决定的差异。'
        if 'chartShare' in d and not lens and k in d['interpretations']:
            summary=noteAlways.get('finding') or summary
            if k in ('roles','recall'):
                summary=next((v for v in [note.get('finding')] if v and (not profile or not risk(v,profile))),summary)
        b.para(summary,11.6*z,20*z,d['ink'],True,10)
        if noteAlways.get('counter'):
            b.para(noteAlways['counter'],11.4*z,19.7*z,after=9)
        if noteAlways.get('action'):
            b.para(noteAlways['action'],11.4*z,19.7*z,after=9)
        b.note('　'.join(x['code'] for x in focus) if lens else '　'.join(note.get('refs',[])))
    from .strategy_pages import investment_lens
    lens=investment_lens(d,k)
    feature(b,'投入评估' if lens else '图解   /   '+fnd['name'],lens[0] if lens else labels[k],body)

def decisions(b,s,t,r):
    d=b.d
    title='先做什么，什么情况下暂停' if d['plan'] else '哪些问法值得拿到现场验证'
    b.section_start('行动建议' if d['plan'] else '验证设计',title)
    b.lead(t['close'])
    angles=t.get('rationale',{})
    if d['plan'] and angles and any(angles.values()):
        for k,head in [('reason','为何先做这一项'),('counter','另一种解释'),('check','开始前查什么')]:
            if angles.get(k):
                b.sub(head)
                b.para(angles[k]+'。',11.6,19.5,after=9)
        b.sub('单独记录选择结果')
        b.para(t['pilot']['metric'],11.6,19.5,after=12)
        b.note('此处为拟议试验。模型排序、点击与经营结果分别记录，未经核对的条件不得写成承诺。')
        return
    facts=book_review.records(s)
    if facts['facts']:
        b.sub('可以核实到哪一步')
        for code,name,value in facts['facts'][:4]:
            b.para(name+'　'+value,11.6,19.6,after=10)
    else:
        b.sub('证据边界')
        b.para('本次未登记独立核验的企业事实。模型回答可以用于比较说法和发现问题，涉及产品、服务或交易条件的表述应先取得企业依据。')
        fields={}
        for src in s.get('sourceCopies',[]):
            for line in src['text'].splitlines():
                key,_,value=line.partition(' ')
                if key in src.get('fields',[]) and key in ('customer_faq','core_products') and 5<=len(value)<=94 and not re.search(r'@|[0-9]{7}|https?://',value):
                    fields.setdefault(key,set()).add(value)
        if fields and all(len(values)==1 for values in fields.values()):
            for key,label in [('core_products','调研表所列业务'),('customer_faq','调研表记录的顾客问题')]:
                if key in fields:
                    b.para(label+'　'+next(iter(fields[key])).strip(),11.4,18.8,after=6)
            b.note('以上为企业提供的材料。具体承诺须回查对应产品或服务规则、适用范围和有效日期。')
        pages=[row for row in facts['pages'] if row[1] in ('部分支持','不能证明','冲突','支持') and 0<len(row[4])<=105]
        if pages and not fields:
            code,level,_,_,why=pages[0]
            b.para('先查 '+code+' 所引原页。两段文字的对应程度为“'+level+'”。还需确认材料是否指向同一主体、同一产品或服务，以及当前适用条件。',11.6,19.6,after=9)
    b.sub('下一次复查')
    axes=[x for x in r['notes'] if x['key'] in ('strategy','special','behavior')]
    if axes:
        note=next((x for x in axes if x['key']==('strategy' if d['plan'] else 'behavior')),axes[0])
        field=t.get('fieldTest') or ''
        if not d['plan'] or re.search('证明|决定性|百分之|必然|保证',field):
            field=t['synthesis']['test']
        b.para(field or note['action'],11.6,20,after=9)
    else:b.para(t['synthesis']['test'])
    b.note('正文依据为本轮原答和已登记的材料。正式引用的位置只表示可以回到原文查看，不证明实际履约。')

def appendix(b,d):
    names=d['platforms']
    groups=d['groups']
    positions={}
    b.section_start('附录','原问与平台记录')
    byq=defaultdict(list)
    for x in d['records'].values():
        if x['repeat']:byq[x['qid']].append(x)
    def header():
        b.appendix_note='每道原问下列出平台、首答编号、回答角色及随答链接数。复测编号另列。星号标记开放选择题。'
        b.note(b.appendix_note)
    header()
    split=math.ceil(len(groups)/math.ceil(len(groups)/12))
    for i,g in enumerate(groups):
        q=g[0]
        rr=byq[q['qid']]
        title=('%02d'% (i+1))+(' *   ' if q['choice'] else '     ')+q['q']
        extra='复测　'+'　'.join(x['name']+' '+x['code'] for x in rr)
        details=['  '.join([x['name'],x['code'],role(x),str(x['links'])+' 链']) for x in g]
        line='　　 '.join(details)
        size=10.95
        h=17*len(f.lines(title,SPAN,size,True))+16*len(f.lines(line,SPAN,9.5))+14+(14*len(f.lines(extra,SPAN,9.5)) if rr else 0)
        if b.y+h>=774 or (i and i%split==0 and b.y>450):
            b.page('附录 · 续')
            header()
        positions[q['qid']]=len(b.pages)
        from . import whole_book
        whole_book.register(b,title,line,extra if rr else '')
        b.rect(L,b.y-4,SPAN,.5,d['line'])
        b.para(title,size,17,d['ink'],True,3)
        b.para(line,9.5,16,d['primary'],after=0)
        if rr:b.para(extra,9.5,14,d['muted'],after=0)
        b.y+=11
    b.cover_targets=[(box,positions[k]) for box,k in b.map_links]
    b.plot_targets=[(box,positions[k]) for box,k in getattr(b,'plot_links',[])]

def chart_budget(picks,sections,focus,target=None):
    limit=max(1,focus-6-sections)
    if target is not None:
        limit=min(limit,int(sections*target/(100-target)+.5))
    return list(dict.fromkeys(picks))[:limit]


def render(s,r,book,draft,preview=None):
    text=draft['text']
    from ..design import report_colors
    art=report_colors.bind(s,draft['art'],book=='strategy')
    from ..design import brand_cover
    from ..reports import claim_audit
    from copy import deepcopy
    spatial=brand_cover.identity(s)
    cfg=draft.get('delivery') or {}
    proof=draft.get('proof',{})
    if proof:checked(proof['after']==digest(text),'审校后正文发生变化')
    text=deepcopy(text)
    audit_delta=claim_audit.confirm(text,s,book)
    if audit_delta['corrected']:
        proof=dict(proof,renderAudit=audit_delta,originalAfter=digest(draft['text']),after=digest(text))
    stamp=draft['at']
    title=research_flow.VOLUMES[book]
    from . import field_layout
    from ..evidence import source_audit
    from ..reports import business_case as case
    audit=source_audit.current(s)
    from ..design import whitepaper
    compact=bool(draft.get('readingMode'))
    d=vg.scene(s,art,book=='strategy')
    if compact:
        from ..design import study_art
        art=study_art.prepare(art,book,d)
    d['readingMode']=compact
    d['views']=art.get('views',{})
    if 'pagePlans' in art:
        d.update(pagePlans=art['pagePlans'],pageProofs={},sheetOps={})
    if d['views'] or 'pagePlans' in d:
        from ..design import evidence_figure
        evidence_figure.positions(s,d)
    d['region']=s.get('region','')
    d['subject']=re.split(r'[。；\n]',s.get('products') or '',maxsplit=1)[0].strip()
    art['reportStyle']='whitepaper' if compact else s.get('reportStyle','whitepaper')
    if art['reportStyle']=='whitepaper':whitepaper.prepare(art,d)
    elif art.get('plates'):
        from ..design.industry_plate import variants
        art.update(edition=next(iter(art['plates'])),candidates=variants(art,d))
    checked(d['first'] and len(d['first'])==r['first'],'首答范围变化，请更新研究')
    d['omitted']=any(m.get('fieldDesign',{}).get('omitted') for m in s['manifests'])
    d['propertyStudy']=bool(spatial)
    d['exceptions']=claim_audit.open_excerpts(s,d) if d['propertyStudy'] or any(
        a['choice'] and a['hit'] and a['role']=='待核' for a in d['first']) else []
    local=dict(s,bycode={c:s['answers'][k] for k,c in vg.publication.codes(s).items()})
    if compact:d['bycode']=local['bycode']
    day=stamp[:10].replace('-','.')
    b=Issue(s['brand'],title,evidence_title(d,text),day,'GEO   /   '+day,title)
    b.d=d
    b.proof_capture=preview
    b.folio_plans=bool(art.get('wholeBook')) and 'pagePlans' in d
    b.full_design=not compact and (b.folio_plans or hasattr(preview,'folios'))
    b.article_ops={};b.back_matter={}
    b.critic=draft.get('visualVerdict',{})
    if art.get('plates') and draft.get('reusePlate'):
        b.preferredPlate=draft['art'].get('edition')
        b.critic=dict(b.critic,adjustments={b.preferredPlate:draft['art'].get('adjustment','keep')})
    b.otherEdition=next((x['coverEdition'] for x in s.get('readings',[]) if x.get('coverEdition') and x.get('standard')!=title and x.get('research')==r.get('id')),None)
    if b.critic.get('concern') in ('contrast','hierarchy','density'):
        d['muted']=mix(d['muted'],'111827',.30)
        d['ink']=mix(d['ink'],'090F19',.18)
    d['readingSpace']=b.critic.get('concern')=='density'
    d['interpretations']=text.get('interpretations',{})
    d['scopeSummary']=proof.get('scopeAudit',{}).get('summary',{})
    rows=text['sections']
    quality_charts=[]
    text_pages=[]
    if 'chartShare' in cfg:d['chartShare']=cfg['chartShare']
    focus=cfg['pages']
    def compose():
        preflight.cover_candidates(b,d,art)
        opening(b,text,r)
        if d['exceptions']:exception_page(b)
        if d.get('whitepaper'):
            whitepaper.detail_page(b,d)
            if focus>=12:whitepaper.pair_page(b,d)
        strategy=d['plan'] and bool(text.get('agenda')) and bool(text.get('pilot'))
        from . import strategy_pages as sp
        if d['plan']:roadmap(b,text)
        if strategy:
            d['investmentAgenda']=text['agenda']
            sp.priorities(b,s,text)
            sp.controls(b,text)
            sp.dossier(b,s,text,audit)
        else:
            case.field_notes(b,s,text,audit)
            comparison(b,text)
            field_layout.pair_page(b,s)
            case.evidence_page(b,s,audit)
            field_layout.checks(b,audit)
        # Place a chart next to its argument, never substitute another research axis.
        picks=[k for k in art['charts'] if k in r['keys'] and (k!='special' or d['pairs'])]
        if compact:
            # One embedded figure per research axis, respecting the soft page target.
            count=int(len(rows)*cfg.get('chartShare',25)/100+.5)
            eligible=[k for k in r['keys'] if k!='special' or d['pairs']]
            picks=list(dict.fromkeys(picks+eligible))[:count]
        else:
            picks=chart_budget(picks,len(rows),focus,cfg.get('chartShare'))
        quality_charts[:]=[] if compact else picks
        tags={item['key']:item['name'] for item in r['findings']}
        shown=set()
        for i,row in enumerate(rows):
            k=row['key']
            chart=k in picks and k not in shown
            if chart:
                if not compact:chart_page(b,r,k)
                shown.add(k)
            size=sum(len(row[k]) for k in ('body','contrast','next'))
            start=len(b.pages)
            if compact:
                from . import reading
                before=b.fig
                reading.chapter(b,row,tags[k],i,chart=chart)
                if chart and b.fig>before:quality_charts.append(k)
            else:
                chapter(b,local,row,tags[k],i,size<710)
            text_pages.append(len(b.pages)-start)
            page_key=row.get('sheetKey',k)
            if b.full_design:
                for j,(_,ops) in enumerate(b.pages[start:]):b.article_ops[id(ops)]=page_key if not j else None
            if 'pagePlans' in d:d['sheetOps'][page_key]=b.pages[start][1]
        if not d['plan']:roadmap(b,text)
        field_layout.pilot(b,text)
        if strategy:sp.acceptance(b,s,text)
        decisions(b,s,text,r)
        appendix(b,d)
        return b
    from ..reports import assurance
    from . import preflight
    html,pdf=f.publish(compose)
    html,pdf,visual=preflight.publish(b,pdf,html)
    if 'pagePlans' in d:
        for k,ops in d.pop('sheetOps').items():
            d['pageProofs'][k]['page']=next(i for i,(_,items) in enumerate(b.pages,1) if items is ops)
        visual['pageProofs']=d['pageProofs']
    evidence=assurance.status(s)
    pins=list(dict.fromkeys([r['id']]+[v['id'] for v in r.get('adopted',{}).values()]+
        ([(r.get('reference') or {}).get('id')] if r.get('reference') else [])))
    pins=[k for k in pins if k in s.get('blackboard',{}).get('versions',{})]
    issues=assurance.evaluate(s,r,text,book) if r.get('workbenchVersion') else []
    checked(not issues,'成品核对未通过，'+ '、'.join(issues))
    from ..design.visual_review import page_checks
    quality=dict(charts=quality_charts,aesthetics=page_checks(b,visual,b.critic,art.get('edition')),editorial=case.VERSION,industry=case.sectors(s),choice=draft.get('plan',{}).get('choice',{}),sourceDepth=case.evidence_summary(audit),coverTitle=b.subtitle,coverProofs=art.get('proofs',[]),regression=issues,pilot=text.get('pilot'),version=assurance.REV,visual=visual,evidence=evidence,checksHash=digest(audit['rows']),
                 chosen=art.get('edition',''),candidates=art.get('candidates',{}),checks=len(audit['rows']))
    if 'chartShare' in cfg:
        n=len(quality_charts)
        quality['balance']=dict(target=cfg['chartShare'],text=sum(text_pages),charts=n,
                                actual=round(100*n/max(1,sum(text_pages)+(0 if compact else n)),1))
        if compact:quality['balance']['embedded']=True
    return dict(quality=quality,pinned=pins,composition='report-4a',sourceAudit=audit,fieldDesign=s['manifests'][-1].get('fieldDesign'),delivery=cfg,title=title,at=stamp,research=r,article=text,
                artwork=art,proof=proof,stats=dict(first=r['first'],valid=r['valid'],repeat=r['repeat']),
                evidence=dict(r['examples'],**text['evidence']),pages=len(b.pages),figures=b.fig),html,pdf
