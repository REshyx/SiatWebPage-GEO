"""Evidence-led strategy editions. The chart inputs are frozen with the editorial text."""
from math import sin,cos,tau,exp
from collections import Counter,defaultdict
from urllib.parse import urlparse
from . import folio as f
from .folio import L,R,SPAN,INK,GRAY,LINE
from ..study import now
from ..capture.standard import public_text

def mix(a,b,t):
    return ''.join('%02X'%round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t) for i in (0,2,4))

def dot(b,x,y,r,c):
    b.arc(x,y,r,r,0,tau,c)

def cover(b,groups,models,art):
    water=art=='water'
    bg,ink,hot,cold=('F5F5EC','123E43','B04B24','16797A') if water else ('0B2141','F7F7FA','FFAE65','49CFDA')
    b.page('')
    b.question_links=[]
    b.rect(0,0,f.W,f.H,bg)
    b.label(L,42,'G E O     /     S T R A T E G Y',10,ink,True)
    b.label(R,42,b.date,10,ink,True,'right')
    b.rect(L,67,SPAN,.6,ink)
    b.label(L,83,f.shorten(b.brand,SPAN,39,True),39,ink,True)
    b.label(L,144,b.title,19,ink)
    b.label(R,151,'%02d 题    /    %03d 份首答'%(len(groups),sum(map(len,groups.values()))),13,cold,True,'right')
    cols=list(groups.items())
    if water:
        for k in range(88):
            s=k/87
            pts=[]
            for i in range(201):
                z=i/200
                y=390+166*s-(1-s)**1.35*(
                    127*exp(-100*(z-.68)**2)+77*exp(-64*(z-.27)**2)+52*exp(-180*(z-.49)**2)+
                    17*sin(z*28+s*9)+8*sin(59*z+s*21)+4*sin(110*z+s*14))
                y+=21*sin(10*z+5*s)+7*cos(21*z-8*s)
                pts.append((z*f.W,y))
            b.polygon(pts+[(x,y+.7+1.1*s) for x,y in pts[::-1]],mix('8BB5A6',ink,s))
        dot(b,201,249,19,'D17642')
    else:
        for j in range(95):
            s=j/94
            pts=[]
            for i in range(241):
                a=tau*i/240
                r=61+127*s+(14+20*sin(s*3))*sin(3*a+4*s)+7*cos(5*a+4*s)
                pts.append((297+r*cos(a),430+.92*r*sin(a)))
            b.polygon(pts+[(x+1.2*(x-297)/180,y+1.2*(y-430)/180) for x,y in pts[::-1]],
                      mix('587DD9',cold,s) if j%12 else ink)
    for i,(q,rows) in enumerate(cols):
        a=i*tau/len(cols)-tau/4
        mark=sum(bool(r['cited']) for r in rows)/len(rows)
        if water:
            cx=L+5+(SPAN-10)*i/max(1,len(cols)-1)
            b.rect(cx-2.6,603-27*mark,5.2,27*mark,hot)
            b.question_links.append(((cx-5,603,cx+5,664),rows[0]['topic']))
        else:
            cx,cy=297+230*cos(a),430+230*sin(a)
            b.question_links.append(((cx-13,cy-13,cx+13,cy+13),rows[0]['topic']))
            if mark:
                b.arc(297,430,214,11*mark,a-tau*.36/len(cols),a+tau*.36/len(cols),hot)
        for j,m in enumerate(models):
            matches=[r for r in rows if r['model']==m]
            if not matches:
                continue
            x,y=(L+5+(SPAN-10)*i/max(1,len(cols)-1),634+j*12) if water else (
                297+(221+10*j)*cos(a),430+(221+10*j)*sin(a))
            dot(b,x,y,3.5 if any(r['full'] for r in matches) else 1.85,hot if any(r['full'] for r in matches) else cold)
        if i%(5 if len(cols)<=50 else 10)==0:
            x,y=(L+5+(SPAN-10)*i/max(1,len(cols)-1),612) if water else (297+260*cos(a),425+260*sin(a))
            b.label(x,y,q,8,ink,False,'center')
    b.label(L,697,f.shorten(b.subtitle,SPAN,18,True),18,ink,True)
    b.label(L,732,('短柱高度' if water else '橙色弧宽')+'表示该题首答中含正式引用的比例。点击题号附近的点阵进入专题。',9.5,ink)
    b.rect(L,753,SPAN,.6,ink)
    dot(b,L+4,779,3.5,hot)
    b.label(L+15,771,'首答出现全名',10,ink)
    dot(b,L+103,779,2,cold)
    b.label(L+113,771,'未出现',10,ink)
    b.label(R,771,('从上到下' if water else '从内到外')+'    '+'   /   '.join(models),10,ink,False,'right')
    b.page('阅读目录')

def section(b,tag,title,body):
    n,fig,entries=len(b.pages),b.fig,len(b.contents)
    for scale in (1,.96,.92,.88,.84):
        del b.pages[n:]
        del b.contents[entries:]
        b.fig=fig
        b.section_start(tag,title)
        def p(t,bold=False):
            b.para(t,(12.8 if bold else 11.7)*scale,(23 if bold else 21)*scale,INK if bold else f.TEXT,bold,12*scale)
        body(p,scale)
        if len(b.pages)==n+1 and b.y<790:
            break

def render(s,d):
    date=now()
    e=d['editor']
    b=f.Book(s['brand'],'GEO 总体策略报告',e['title'],date[:10].replace('-','.'),
             '策略研究    /    '+date[:10].replace('-','.'),'GEO 总体策略报告')
    b.compact_contents=True
    b.contents_limit=20
    first=[x for x in d['rows'] if x['kind']=='collect']
    repeats=[x for x in d['rows'] if x['kind']=='repeat']
    models=list(dict.fromkeys(x['model'] for x in first))
    questions=defaultdict(list)
    for x in sorted(first,key=lambda x:x['qid']):
        questions[x['qid']].append(x)
    groups=defaultdict(list)
    for x in first:
        groups[x['scope']].append(x)
    opened=groups['开放选购']
    valid=[x for x in opened if x['valid']]
    full=lambda rows:sum(bool(x['full']) for x in rows)
    rec=lambda rows:sum(x['valid'] and x['role']=='明确推荐' for x in rows)
    raw={x['code']:x for x in d['rows']}
    cfg=d.get('delivery',{})
    target=cfg.get('pages',999)
    inputs=d['input']
    frame=d['frame']
    plan=d['plan']
    paired=[(raw[x['parent']],x) for x in repeats if x['matched'] and x['parent'] in raw]
    good=[(x,y) for x,y in paired if x['valid'] and y['valid']]
    flips=[(x,y) for x,y in good if x['role']!=y['role']]
    accent='136C74' if e['art']=='water' else '245997'
    warm='A85329'
    from ..reports.strategy_editor import contrast,crosscheck,sensitivity
    def opener(p,z):
        p(e['decision'],True)
        for j,(a,v,n) in enumerate([('开放选购首答',len(opened),'份'),('出现品牌全名',full(opened),'份'),('明确推荐',rec(valid) if valid else '—','份')]):
            x=L+j*164
            b.rect(x,b.y,150,1,accent)
            b.label(x,b.y+8,str(v),26,accent,True)
            b.label(x,b.y+47,a+'  /  '+n,10,INK)
        b.y+=75
        b.note('共 %d 道题、%d 份首答。开放选购排除点名与明确排除品牌的题目，其中 %d 份可判定推荐角色。'%(len(questions),len(first),len(valid)))
        b.sub('哪一类问题值得先做')
        p(e['case'])
        if d.get('autoProof'):
            b.note(contrast(d))
        b.sub('会改变判断的反例')
        if d.get('verifiedEdition'):
            comparison=sensitivity(s['brand'],d)
            if comparison:
                p(comparison)
        p(e['alternative'])
        p(e['guard'])
    def identity(p,z):
        p(e['identity'],True)
        vals=[(k,full(v),len(v)) for k,v in groups.items() if v]
        b.bars('提问方式与品牌全名出现率',vals,'按首答逐份匹配品牌全名。简称、代词和承接用户点名另作语义判读。',share=True,hue=accent,spacing=27)
        v=inputs.get('brand')
        if v:
            b.sub('公开页面能确认到哪一步')
            p('品牌研究记录了 %(urls)d 个网址，分布于 %(domains)d 个域名。本轮尝试读取 %(attempted)d 页，读到 %(read)d 页正文，其中 %(mentions)d 页出现品牌名称。抽查优先处理与业务问题有关的页面，无法据此估计全网覆盖率。'%v)
            p('按网址看，'+ '、'.join('%s %d 条'%(k,n) for k,n in sorted(v['channels'].items(),key=lambda a:-a[1]))+'。同一段介绍被多个站点转载时，应追到最初发布者，再判断是否能作为独立佐证。')
        b.sub('建立一份可维护的品牌记录')
        p('把全称、常见简称、同名对象和业务边界分列。每项写明谁提供、何时核对、适用地区与失效条件。先让客服从一条具体订单倒查页面，找不到对应型号或网点时保留空值。同步修改对外页面、渠道介绍和客服答复，保留旧版用于定位过时回答。')
    def matrix(p,z):
        p('尚无可判定角色的开放选购首答，未标注的回答暂不计算推荐率。' if not valid else '在未指定品牌的选购题里，%d 份首答列为候选，%d 份明确推荐，%d 份尚待复核。逐行看同一问题，再判断差异来自平台还是场景。'%(sum(x['role']=='候选' for x in valid),rec(valid),len(opened)-len(valid)),True)
        ids=sorted({x['qid'] for x in opened})
        for base in range(0,len(ids),16):
            qs=ids[base:base+16]
            pitch=min(32,420/len(qs))
            y=b.figure('开放选购的逐题判读','浅灰表示未提及，橙色表示待核或负向，深色表示明确推荐。未点名品牌的题仍可能限定地区、产区或品类。',pitch*len(qs)+26)
            w=201/len(models)
            for j,m in enumerate(models):
                b.label(R-(len(models)-j-.5)*w,y,m,9,INK,True,'center')
            for i,q in enumerate(qs):
                yy=y+21+i*pitch
                b.label(L,yy+4,q,9,GRAY)
                b.label(L+30,yy+4,f.shorten(questions[q][0]['question'],242,9.5),9.5)
                for j,m in enumerate(models):
                    hits=[x for x in opened if x['model']==m and x['qid']==q]
                    if hits:
                        role=hits[0]['role'] if len(hits)==1 else '多份'
                        c={'明确推荐':accent,'未提及':'F2F3EF','候选':'BCDCD5','提及':'DBEBEE'}.get(role,'F8D9BE')
                        xx=R-(len(models)-j)*w
                        b.rect(xx,yy,w-3,pitch-3,c)
                        b.label(xx+w/2-2,yy+4,role,9,'FFFFFF' if c==accent else INK,True,'center')
        if not ids:
            p('本轮尚未确定开放选购样本。需要从真实采集的题单中核定用户任务、是否点名与品牌适用范围，再计算自然推荐。')
        elif not d['native'].get('recall'):
            b.note('本版依据采集记录初标，尚未绑定召回研究。缺少角色判读的记录保留待核。')
        else:
            b.note('表中采用本版绑定的召回研究判读。排除对照 %d 份，另有 %d 份点名回答，两组均不进入上表。'%(len(groups['排除对照']),len(groups['点名回答'])))
    def competition(p,z):
        p(e['competition'],True)
        peers=inputs.get('peers',[])
        if peers:
            y=b.figure('对照主体在开放选购中的位置','按竞争研究记录的名称分别统计，近似名称未强行合并。同答可出现多个主体。首位按名单排序计，首推按语义计。',26+len(peers)*23)
            for x,t in [(0,'名称'),(130,'出现答数'),(300,'涉及题数'),(363,'首位'),(412,'首推')]:
                b.label(L+x,y,t,9,GRAY,True)
            for i,v in enumerate(peers):
                yy=y+21+i*23
                b.label(L,yy,f.shorten(v['name'],125,10),10)
                b.rect(L+130,yy+4,125*v['count']/max(t['count'] for t in peers),6,accent)
                for j,k in enumerate(('count','questions','lead','primary')):
                    b.label(L+[266,316,371,420][j],yy,v[k],10,INK,True)
            a=max(peers,key=lambda x:x['lead'])
            b.sub('把首位和首推拆开')
            p('以%s为例，%d 次排在首位，其中是否明确优先选择要逐答核实。它在这组样本获判首推共 %d 次。可以先复读 %s，找出模型把名字放进名单时给出的具体理由，记录理由能否回到原始页面。'%(a['name'],a['lead'],a['primary'],'、'.join(a['examples'][:4])))
        p('对照时只保留相同地区、价格条件和用户任务。把竞争方给出的可验证信息逐项转成检查问题，再用自家材料作答。若双方都缺证，保留未知，避免用曝光次数给服务能力排序。')
    def sources(p,z):
        p(e['source'],True)
        y=b.figure('同一批首答中，平台接口留下了哪些记录','每格按有该记录的首答份数计。三列可能重叠，无法按先后相除得出转化率。正式引用仅计有网址的平台引用。',42+len(models)*43)
        for j,t in enumerate(['有检索词','有检索候选','有正式引用']):
            b.label(L+108+j*128,y,t,10,INK,True)
        for i,m in enumerate(models):
            part=[x for x in first if x['model']==m]
            yy=y+30+i*43
            b.label(L,yy,m,11,INK,True)
            for j,k in enumerate(('queries','retrieved','cited')):
                xx=L+108+j*128
                n=sum(bool(x[k]) for x in part)
                b.rect(xx,yy+6,74,5,LINE)
                b.rect(xx,yy+6,74*n/len(part),5,accent if j<2 else warm)
                b.label(xx+80,yy+1,'%d/%d'%(n,len(part)),9.4,INK,True)
        b.sub('读一次实际检索')
        for m in models:
            x=next((x for x in opened+first if x['model']==m and x['queries']),None)
            if x:
                p('%s  〔%s〕  %s。该答留下 %d 个候选网址、%d 个正式引用网址。'%(m,x['code'],x['queries'][0][:52],x['retrieved'],x['cited']))
        p('检索词由平台接口返回，可能含平台自动附加的站点偏好。候选页代表检索触达，正式引用代表回答指向页面。两者都还要核对页面内容是否支撑对应语句。缺少引用标记时，无法由接口反推用户端是否展示了链接。')
    def checks(p,z):
        cs=inputs.get('checks',[])
        if cs:
            p('这 %d 项逐句核验来自选定的信源研究。同一网址可以支持名称，却无法支持紧接着的评价。每一行只判断该页与该句的对应关系。'%len(cs),True)
            rows=[]
            for c in cs:
                rows.append([c['code']+'  '+('引用' if c['link']=='平台引用' else '候选'),c['subject']+' · '+c['claim'].replace('**',''),
                     c['level'],(urlparse(c['url']).hostname or '')+'  '+c.get('why','')])
            b.table(['原答','主体与待核原句','核验','原页与支持范围'],rows,[15,29,13,43],size=10*z,lead=14*z,pad=5*z)
        else:
            p('本次没有绑定逐句核验结果。以下摘取需要查阅页面的原题，供核验人员建立清单。',True)
            b.table(['原答','问题','平台','正式引用网址数'],[[x['code'],x['question'],x['model'],x['cited']] for x in first[:7]],[14,47,18,21])
        b.note('引用位置只提供核对入口。评价或承诺涉及多项条件时，分别保存原文、有效日期和适用对象。证据不足的字段维持待核。')
    def repeat(p,z):
        p('本轮有 %d 份复测，其中 %d 对满足采集条件匹配，双方角色均可判定的有 %d 对。可判定记录中 %d 对发生角色变化。'%(len(repeats),len(paired),len(good),len(flips)),True)
        if good:
            y=b.figure('同一问题、同一平台的角色变化','左侧为首答，右侧为复测。只展示可判定配对，线宽随配对数增加。角色相同仍可能出现理由、引用或价格变化。',188)
            counts=Counter((x['role'],r['role']) for x,r in good)
            sides=[]
            for j in [0,1]:
                v=Counter(t[j]['role'] for t in good)
                abc=sorted(v,key=lambda k:-v[k])
                side={}
                for u,k in enumerate(abc):
                    yy=y+84 if len(abc)==1 else y+12+u*154/(len(abc)-1)
                    side[k]=yy
                    b.label(L+3 if not j else R-3,yy-7,'%s    %d'%(k,v[k]),10,INK,True,'right' if j else 'left')
                sides.append(side)
            for (a,k),n in sorted(counts.items(),key=lambda p:-p[1]):
                h=1+7*n/max(counts.values())
                pts=[]
                for i in range(51):
                    t=i/50
                    pts.append((L+94+(SPAN-188)*t,sides[0][a]+(sides[1][k]-sides[0][a])*t*t*(3-2*t)))
                b.polygon([(x,y-h) for x,y in pts]+[(x,y+h) for x,y in pts[::-1]],'ABD2CF' if a==k else warm)
        if flips:
            b.table(['题号','平台','首答','复测'],[[v['qid'],v['model'],u['code']+'  '+u['role'],v['code']+'  '+v['role']] for u,v in flips],[13,22,32,33],size=10*z,lead=14*z,pad=5*z)
        p(e['repeat'])
        b.note('单次复测无法估算长期波动。下轮沿用原题，固定平台、检索设置与可比时间窗，单列采集条件变化及主体待核的样本。')
    def chapter(t,i):
        ch=d['chapters'][t]
        sample=[x for x in first if x['topic']==t]
        def body(p,z):
            p(ch['lead'],True)
            p(ch['finding'])
            if i%2==0 and sample:
                y=b.figure(t+'  /  首答中的全名与正式引用','左侧为出现全名的答数，橙色为含正式引用的答数，分母均为该平台本章首答。',len(models)*19)
                for j,m in enumerate(models):
                    part=[x for x in sample if x['model']==m]
                    yy=y+19*j
                    b.label(L,yy,m,9,INK,True)
                    for k,n in enumerate([full(part),sum(bool(x['cited']) for x in part)]):
                        xx=L+93+195*k
                        b.rect(xx,yy+4,133,6,LINE)
                        b.rect(xx,yy+4,133*n/max(1,len(part)),6,accent if k==0 else warm)
                        b.label(xx+141,yy,'%d / %d'%(n,len(part)),9,INK)
            else:
                b.sub('哪些线索会误导判断')
            p(ch['counter'])
            if d.get('verifiedEdition'):
                contrast_note=crosscheck(d,t)
                if contrast_note:
                    b.note(contrast_note)
            b.sub('建议交付与验证')
            p(ch['action'])
            p(ch['test'])
        section(b,'专题 %02d    %s'%(i+1,t),ch['title'],body)
    def panorama(p,z):
        p('同一主题可能同时包含主动选购和点名核实。先比较各主题提供的原始材料，再用开放选购矩阵判断推荐机会。',True)
        y=b.figure('各专题的全名出现、候选页面与平台引用','每行按本专题首答归一，数字为至少有一项记录的回答数。候选和引用可以同时出现在一份回答里。',29+30*len(d['topics']))
        for j,k in enumerate(('首答','出现全名','检索候选','正式引用')):
            b.label(L+[123,173,279,385][j],y,k,9,GRAY,True)
        data=[]
        for i,t in enumerate(d['topics']):
            part=[x for x in first if x['topic']==t]
            n=len(part)
            if not n:
                continue
            yy=y+24+i*30
            b.label(L,yy,f.shorten(t,119,10),10,INK)
            b.label(L+123,yy,n,10,INK,True)
            for j,k in enumerate(('full','retrieved','cited')):
                xx=L+173+j*106
                count=sum(bool(x[k]) for x in part)
                b.rect(xx,yy+5,64,5,LINE)
                b.rect(xx,yy+5,64*count/n,5,[accent,'679886',warm][j])
                b.label(xx+72,yy,count,10,INK,True)
            data.append((sum(x['retrieved']>0 and not x['cited'] for x in part),n,t))
        m,n,t=max(data)
        if m:
            b.sub('优先回查哪组材料')
            p('在“%s”的 %d 份首答中，有 %d 份返回了候选网址，但看不到正式引用。这类记录可以用来查平台如何检索。若要判断某句话是否有依据，应从原答中选一句具体断言，逐页比对主体、时间和适用范围。'%(t,n,m))
        p('各平台提供的观测字段不同。跨专题比较时还要控制点名题比例，避免将题单结构造成的高出现率当成品牌优势。下文逐章给出可实际交付的材料和复测条件。')
    def owners(p,z):
        p('下表按问题关联候选策略，列出每个专题建议优先接手的一组岗位。以同一份原答作交接依据，先核一件具体事项，再决定是否扩展到同类内容。',True)
        lines=[]
        for t in d['topics']:
            codes={x['code'] for x in first if x['topic']==t}
            group=[c for c in d['cards'] if codes.intersection(c['codes'])]
            if group:
                item=max(group,key=lambda c:len(codes.intersection(c['codes'])))
                ref=next(k for k in item['codes'] if k in codes)
                lines.append([t,item['owner'].replace('+','、'),item['condition'],ref+'  '+raw[ref]['question']])
        if lines:
            b.table(['专题','建议负责岗位','优先核对','可复问的原题'],lines,[18,21,27,34],size=10.3*z,lead=14*z,pad=6*z)
        b.note('每章选取与该专题首答重合数量最多的一项候选策略。多个专题可能需要同一岗位协同，表内职责为建议，尚待企业指派。')
        p('交接时同时提交现行页面、对应业务凭据与仍未解决的问题。若两端口径冲突，记录异议并指定下一次核对时间。只有完成核验的部分才进入试点。')
    def pilot(p,z):
        p(e['pilot'],True)
        b.sub('第一周    冻结基线，核对一条真实业务链')
        p('由业务负责人挑一条可追溯的交易或咨询，抹掉个人信息，逐项对照用户原话、客服答复、公开页面和实际履约记录。将有争议的句子分给能出具凭据的人。每条修改要有一位负责人、一个公开位置和一个复核日期。')
        b.sub('第二周    只改试点页，保留一组未改问题')
        p('把试点页写成独立可读的问答。首段说明适用条件，第二段列出可核字段与例外，末段给出查询或办理入口。用手机从搜索结果进入一次，再从客服入口进入一次，核对最终看到的主体、条件和日期是否一致。')
        p('第三周选一组需求相近、尚未改页的原题同步复问。两边均记录页面能否打开、检索候选中是否出现、正文是否引用、引用是否支持原句。若两组同时变化，先检查模型版本、渠道活动与时间差。')
        b.sub('第四周    复盘后决定复制或撤回')
        p(e['stop'])
        if d['cards']:
            b.note('本次审阅 %d 项候选策略。先做可追溯的最小试点，未经确认的项目保留为研究建议。'%len(d['cards']))
    def metrics(p,z):
        p(e['business'],True)
        b.table(['指标','复算方法','如何据此调整'],[
            ['自然入选','开放选购明确推荐答数除以可判定开放选购答数。另报待复核数。','同一题单按平台配对，分开检视点名与地区限定题。'],
            ['事实准确','逐句抽查可确认陈述，记录与凭证一致、冲突和未知的项数。','一致率与可核比例一起看，禁止删去未知项后宣称全对。'],
            ['有效引证','已核对且原页支持的引用条目除以逐条核过的引用数。','无引用时留空，另查候选页和直接访问情况。'],
            ['业务承接','在可归因的咨询中记录进入办理、完成交易及需二次解释的数量。','以同渠道同期数据作参照，分开促销和自然咨询。'],
            ['风险外溢','逐答记录错认主体、过期条件及无凭据承诺，列出影响与修复人。','高风险错误优先回退，保存错误句和原页面以便复盘。']
        ],[18,43,39],size=10.6*z,lead=16*z,pad=7*z)
        b.sub('怎样判定值得继续投入')
        p('建议按平台连续复测两轮。能打开证据页但始终不进候选时，检查网页标题、可访问性和实体名称。进入候选却未被正确使用时，检查条件是否在同一段落。回答已准确而咨询仍未改善时，回到购买或办理路径，优先修复实际障碍。')
        p('业务数据需要另行关联，本轮不推算新增收入。小样本仅列变化的原始份数，分母缺失时保留空白。')
    def audit(p,z):
        p('本报告使用 %d 道研究题、%d 份平台首答和 %d 份独立保存的复测回答。题单用于检验具体场景，不具有消费者随机抽样的代表性。'%(len(questions),len(first),len(repeats)),True)
        b.sub('总编如何回查原始记录')
        qs=Counter(x['query'].get('op') for x in plan['queries'] if not x.get('error'))
        names=dict(questions='题库',compare='同题比较',read='原答',web='联网轨迹',trace='网址',search='全文',monitor='监测',counterexamples='反例',aggregate='分组')
        p('本轮成功执行的只读查询包括'+('、'.join('%s %d 次'%(names.get(k,k),v) for k,v in qs.items()) or '无')+'。按题目分章复读采集内容，分别交叉检查判读、竞争名单和网页依据。长回答按章节预算节选，原始记录仍可按 E 编号回查。')
        selected=plan.get('retrieval',{}).get('final',[])
        if selected:
            p('总编追加检索的问题是“'+plan['semanticQuery']+'”。关键词与向量联合召回后重排，选取 '+'、'.join(selected)+' 作为复查材料。相似度只用于调阅顺序，统计仍按完整批次计算。')
        if frame:
            b.sub('监测快照与本报告的关系')
            p('选用“%(title)s”。快照保留 %(valid)d 份有效首答，其中 %(openChoice)d 份归入未点名选购，%(fullName)d 份出现全名。快照锁定当时的分类，正文按本版适用范围重新分组。两处重合记录只计一次。'%frame)
            excluded=groups['排除对照']
            if excluded:
                p('例如，题目“'+excluded[0]['question']+'”明确排除了相关范围。排除对照共 %d 份，从开放选购单独拆出，避免把遵守用户限制的回答计入推荐机会。'%len(excluded))
        b.sub('版本与阅读方法')
        p('S 编号对应问题，E 编号对应一次具体回答。相同题号下不同平台的答案分开保存。监测、原始采集和研究版本分别留档，可在交付中心核对本次查询与产物。模型接口能观察到的检索和引用范围各异，不能直接代表各消费端应用的展示。')
        if d.get('autoProof'):
            b.note('编校范围    %d 个专题逐一回查首答，按题号和平台核对证据。引用 %d 项上游研究成果。'%(len(d['proofs']),len(d['refs'])))
        if inputs.get('combination'):
            b.note('参考研究组合    '+inputs['combination']['id']+'。定向补问单独参考，不计入首答。')
        b.note('样本指纹    '+d['hash'][:16]+'        总编稿    '+d['id'][-10:]+'        策略    '+(d['version'][-10:] or '未绑定')+'\n')
    def compose():
        cover(b,questions,models,e['art'])
        # Reserve space for the conclusions and provenance, then allocate
        # optional diagnostics. A short edition still covers every topic.
        detail=max(0,target-6-len(d['topics']))
        for pos,(tag,title,fn) in enumerate([
            ('决策摘要',e['title'],opener),('品牌研究','哪些信息可以让用户认准品牌',identity),
            ('提问与召回','拿掉品牌名，还能进入选择吗',matrix),('竞争研究','谁占据了用户的备选名单',competition),
            ('信源路径','从发起检索到正文引用',sources),('逐句核验','打开原页，核对回答中的关键断言',checks),
            ('稳定性','再问一次，建议发生了什么变化',repeat)]):
            if pos>detail:
                continue
            section(b,tag,title,fn)
        if detail>=7:
            section(b,'专题对照','哪些场景有页面可查',panorama)
        chapters={}
        compact=target<6+len(d['topics'])
        if compact:
            b.section_start('专题要点','各场景的差异与验证建议')
        for i,t in enumerate(d['topics']):
            if compact:
                ch=d['chapters'][t]
                b.need(180)
                chapters[t]=len(b.pages)
                b.sub(t+'    '+ch['title'])
                b.para(ch['finding'])
                b.para(ch['action'])
                b.note(ch['counter'])
            else:
                chapter(t,i)
                chapters[t]=b.contents[-1][-1]
        b.cover_targets=[(box,chapters[t]) for box,t in b.question_links]
        if detail>=8 and d['cards']:
            section(b,'执行分工','按专题认领核验与复问任务',owners)
        section(b,'试点计划','四周内验证一项可执行的改变',pilot)
        if not compact:
            section(b,'业务验收','把模型表现与真实业务结果分开记录',metrics)
        else:
            b.sub('验收与边界')
            b.para(e['business'])
            b.note(e['guard'])
        if cfg and cfg['level']==2:
            for q,rows in questions.items():
                if len(b.pages)+1+(len(b.contents)//20)>=target:
                    break
                b.section_start('原答复查    '+q,rows[0]['question'][:36])
                b.note('按题号回看同题的平台首答。以下仅为原文节选，不能代替企业事实核验。')
                for row in rows:
                    b.sub(row['model']+'    '+row['code'])
                    b.para(public_text(s['answers'][row['aid']])[:260])
                    b.note('候选页面 %d，正式引用 %d。'%(row['retrieved'],row['cited']))
        section(b,'方法与版本','样本、监测与证据索引',audit)
        return b
    html,pdf=f.publish(compose)
    snap=dict(delivery=cfg,layout='strategy-v3' if d.get('verifiedEdition') else 'strategy-v2' if d.get('finalPass') else 'strategy-v1',title=b.title,at=date,pages=len(b.pages),figures=b.fig,evidence=raw,
              stats=dict(questions=len(questions),first=len(first),repeats=len(repeats),eligible=len(opened),
                         valid=len(valid),recommended=rec(valid),matched=len(good),changed=len(flips)),draft=d['id'],proofs=d.get('proofs',{}),manual=d.get('manual',False),
              version=d['version'],refs=d['refs'],plan=plan,frame=frame,editor=e,chapters=d['chapters'],input=inputs)
    return snap,html,pdf
