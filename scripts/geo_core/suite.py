"""Project-scoped research batches and append-only verification records."""
import json
import re
import threading
from datetime import date, datetime, timedelta
from copy import deepcopy
from . import mission, publication, research5, study
from .study import now, checked, digest


def line(b,k,n=180,required=False):
    v=b.get(k,'')
    checked(isinstance(v,str) and len(v)<=n and (not required or v.strip()),'请检查字段或长度 · '+k)
    return v.strip()


def iso(b,k):
    return date.fromisoformat(line(b,k,10,True)).isoformat()


def rows(c,s,ids=None):
    for sid,body in c.execute('SELECT id,body FROM stages WHERE project=? ORDER BY rowid DESC',(s['project'],)):
        if ids is None or sid in ids:
            yield json.loads(body)


def label(t):
    return t.get('taskName') or t['brand']+' · '+str(research5.day(t['at']))+' · '+t['id'][-4:]


def present(s):
    for a in s['answers'].values():
        queries=[]
        for item in a.get('trace') or []:
            args=item.get('args') if isinstance(item,dict) else None
            if not isinstance(args,dict):
                continue
            q=args.get('queries') or args.get('query') or []
            queries.extend(x for x in (q if isinstance(q,list) else [q]) if isinstance(x,str))
        a['queries']=list(dict.fromkeys(queries))
        for ref,source in zip(a['sources5'],(r for r in a['refs'] if r.get('url','').startswith(('http://','https://')))):
            ref.update(title=source.get('title',''),start=source.get('start',-1))


def project(c,s):
    batches=[]
    for t in rows(c,s):
        codes=publication.codes(t)
        answers=[]
        for key,a in t['answers'].items():
            r={k:a.get(k) for k in ('id','parent','question','qid','label','kind','at','model','mode','provider','searchMode','reviewed','truncated','quote','reason','other','sha','geo')}
            r.update(stage=t['id'],code=codes[key],literal=study.named(s,a['answer']),urls=[x['url'] for x in a['refs'] if x.get('url')])
            answers.append(r)
        batches.append(dict(id=t['id'],name=label(t),group=t['engagement'],date=t.get('taskDate') or str(research5.day(t['at'])),
            at=t['at'],brand=t['brand'],goal=t['goal'],region=t.get('region',''),origin=t.get('originStage'),status=t['status'],
            pool=[{k:q.get(k) for k in ('id','text','phase','origin','intent')} for q in t['pool']],
            records=[x for x in t.get('ledger',[]) if x['op'] in ('bank','cluster','external','decision','site','metric','work','evidence','binding','online')],
            journal=[x for x in t.get('journal',[]) if x['kind'] in ('signal','action','audit','publish','site','metric')],
            answers=answers,expected=sum(j['kind']=='collect' and not j.get('replaced') for j in t['cells'])))
    return dict(ok=True,batches=batches)


def scope(t,b):
    for key,n in [('region',80),('store',100),('matter',300),('counter',400),('taskName',100),('goal',500),('exclude',300)]:
        if key in b:
            t[key]=line(b,key,n,key in ('goal','taskName'))
    if 'aliases' in b:
        t['aliases']=list(dict.fromkeys(filter(None,map(str.strip,re.split('[,，、\n]',line(b,'aliases',300))))))
    if b.get('taskDate'):
        t['taskDate']=iso(b,'taskDate')


def fork(w,p,s,b):
    t=w.new(p,s['project'],dict(brand=s['brand'],goal=s['goal'],files=[]))
    for k in ('region','store','matter','counter','aliases','exclude','writer','judge','engagement','models','brief','lines','gaps','signals'):
        if k in s:
            t[k]=deepcopy(s[k])
    scope(t,b)
    t.update(originStage=s['id'],originRev=s['rev'],taskName=line(b,'taskName',100,True))
    src=s.get('sourceCopies') or ([dict(name=s['source'],text=s['material'],sha=s['sourceHash'])] if s.get('source') else [])
    names=b.get('copies',[x['name'] for x in src])
    checked(isinstance(names,list) and set(names)<={x['name'] for x in src},'资料快照不存在')
    docs=[x for x in src if x['name'] in names]
    material='\n\n'.join('材料 '+str(i+1)+'\n'+r['text'] for i,r in enumerate(docs))
    t.update(sourceCopies=docs,source=docs[0]['name'] if docs else '',material=material,sourceHash=digest(material))
    if len(docs)!=len(src):
        t.update(brief='',lines=[],gaps=[])
    if b['op']=='fork' and any(t.get(k)!=s.get(k) for k in ('region','store','matter','goal','counter','aliases')):
        t.update(brief='',lines=[],gaps=[])
    t['ledger']=[deepcopy(x) for x in s.get('ledger',[]) if x['op']=='decision']
    t['journal']=[dict(x,inherited=s['id']) for x in s.get('journal',[]) if x['kind']=='fact']
    if b['op']=='batch':
        checked(not s.get('questionSkill') or s['questionSkill'].get('review'),'请先完成选题复核或修订范围')
        for k in ('pool','raw','questionSkill','count','version'):
            if k in s:
                t[k]=deepcopy(s[k])
    return t


def pick(items,key,field='id'):
    return checked(next((r for r in items if r.get(field)==key),None),'记录不存在，请刷新')


def revise(w,s,b):
    m=pick(s['manifests'],b['manifest'])
    checked(not s['answers'] and not any(x.get('started') for x in s['manifests']),'请先新建批次')
    active=[q for q in s['pool'] if q['id'] not in m.get('excluded',[])]
    checked(digest(active)==m['poolHash'],'候选已变，请重新预演')
    r=deepcopy(m)
    if b['op']=='swap':
        old=pick(r['rows'],b['old'])
        q=pick(active,b['new'])
        checked(not old.get('base') and not any(x['id']==q['id'] for x in r['rows']),'基准不可替换或题目重复')
        r['rows'][r['rows'].index(old)]=dict(q,base=False,diagnostic=True,prob=None,why='人工替换 '+old['id'],hash=digest(q['text']))
        r['batches']=[[q['id'] if k==old['id'] else k for k in batch] for batch in m['batches']]
        if s.get('questionSkill'):
            r['coverage']=w.qs.coverage(s,active,r['rows'])
    r.update(id=w.uid('plan'),at=now(),revision=s['rev']+1,previous=m['id'],arkSearch=study.ark_search(m))
    r['hash']=digest([r['rows'],r['models'],r['seed'],r['arkSearch']])
    s['manifests'].append(r)


def make_brief(c,s,b,r):
    ids=b.get('batches')
    checked(isinstance(ids,list) and s['id'] in ids and len(ids)<=40,'请选择含当前批次的范围')
    stages=list(rows(c,s,ids))
    checked(len(stages)==len(ids) and all(t['brand']==s['brand'] for t in stages),'批次无效或研究对象不同')
    start,end=iso(b,'start'),iso(b,'end')
    checked(start<=end,'起止日期颠倒')
    ev=[]
    tasks=[]
    missing=0
    for t in stages:
        codes=publication.codes(t)
        for k,a in t['answers'].items():
            if not start<=str(research5.day(a['at']))<=end or a['kind']=='follow':
                continue
            ev.append(dict(stage=t['id'],batch=label(t),code=codes[k],**{n:a.get(n) for n in ('id','label','question','model','at','quote','sha','kind','reviewed','searchMode','truncated')}))
        if start<=t.get('taskDate',str(research5.day(t['at'])))<=end:
            missing+=sum(x['kind']=='collect' and not x.get('replaced') and x['id'] not in t['answers'] for x in t['cells'])
        history=t.get('ledger',[])
        for x in t.get('journal',[]):
            if x['kind']=='action' and str(research5.day(x['at']))<=end:
                status=next((y['status'] for y in reversed(history) if y.get('target')==x['id'] and y['op']=='work' and str(research5.day(y['at']))<=end),'待办')
                tasks.append(dict(text=x['text'],status=status,batch=label(t)))
    main=pick(ev,b['answer'])
    if b.get('counter'):
        other=pick(ev,b['counter'])
        checked(main!=other and main['question']==other['question'],'反例必须来自同一问题的另一条原答')
    facts=research5.active_facts(s).values()
    used=[dict(code=f['code'],name=f['name'],excerpt=f['text']) for f in facts if f['code'] in b.get('facts',[])]
    checked(not set(b.get('facts') or [])-{x['code'] for x in used},'引用的事实已变更')
    for x in used:
        marker='['+x['code']+']'
        x['paragraphs']=[i for i,line in enumerate(b['text'].splitlines(),1) if marker in line]
    r.update(start=start,end=end,missing=missing,evidence=ev,tasks=tasks,answer=main['id'],counter=b.get('counter',''),facts=used,
             title=line(b,'title',120,True),text=line(b,'text',8000,True),public=line(b,'public',4000),batches=ids)
    r['seal']=digest(r)


def change(w,c,p,s,b):
    w.guard_wave(s)
    checked(s.get('mission',{}).get('state') not in mission.LIVE,'请先将工作台任务交还人工')
    op=b['op']
    if op=='batch' and b.get('sourceStage'):
        return w.sampling.copy_batch(w,c,p,s,b)
    if op in ('fork','batch'):
        return fork(w,p,s,b)
    if s.get('mission',{}).get('state')=='plan':
        s['mission'].update(state='released',reason='业务页已修改，请重新拟定计划')
    hist=s.setdefault('ledger',[])
    checked(len(hist)<5000,'请另建批次')
    r=dict(id=w.uid('entry'),op=op,at=now())
    journal=s.get('journal',[])
    answers=s['answers']
    def save():
        hist.append(r)
        return s
    if op in ('swap','restore'):
        revise(w,s,b)
        return s
    if op=='budget':
        task=pick([x for x in hist if x['op']=='task'],b['target'])
        r.update(target=task['id'],budget=int(b['budget']),reason=line(b,'reason',400,True))
        checked(0<=r['budget']<=180,'请求上限无效')
    elif op=='models':
        checked(b['writer'] in s['models'] and b['judge'] in s['models'] and b['writer']!=b['judge'],'请选择不同的模型')
        s.update(writer=b['writer'],judge=b['judge'])
        r.update(writer=b['writer'],judge=b['judge'])
    elif op=='scope':
        checked(not s['cells'] and not s['answers'] and not s['raw'],'已执行，请另存为修订版')
        scope(s,b)
        r.update(region=s.get('region',''),goal=s['goal'])
    elif op=='decision':
        checked(any(x['channel']==b['source'] and b['text'] in x['items'] for x in s['signals']),'信号不存在')
        r.update(text=b['text'],source=b['source'],status=line(b,'status',12,True),reason=line(b,'reason',300,True))
    elif op=='reuse':
        checked(not answers and not s['manifests'],'已预演，请新建批次')
        t=w.get(c,b['source'],s['project'])
        keys=b['keys']
        checked(isinstance(keys,list) and 0<len(keys)<=100,'请选择 1–100 题')
        for k in keys:
            x=pick(t['pool']+[v for v in t.get('ledger',[]) if v['op']=='bank'],k)
            if any(q['text']==x['text'] for q in s['pool']):
                continue
            key='P'+str(len(s['pool'])+1)
            s['pool'].append(dict(id=key,text=x['text'],origin='顾问',named=study.named(s,x['text']),phase=x.get('phase') or '待核',
                intent=x.get('cluster') or x.get('intent') or '待核',score=1,why='题库复用',members=[key],sourceStage=t['id'],sourceKey=k))
        r.update(keys=keys,source=t['id'])
    elif op in ('bank','external','site','metric'):
        values=b.get('rows')
        checked(isinstance(values,list) and 0<len(values)<=300 and len(hist)+len(values)<=5000,'一次导入 1–300 行')
        for x in values:
            y=dict(id=w.uid('entry'),at=now(),op=op,date=iso(x,'date'))
            if op=='bank':
                y.update(text=line(x,'text',200,True),source=line(x,'source',80,True),cluster=line(x,'cluster',60),count=int(x.get('count') or 1))
                checked(0<y['count']<=1000000,'样本量无效')
            elif op=='external':
                q=pick(s['pool'],x['qid'])
                checked(x['client'] in ('App','Web'),'请标记采集端')
                y.update(qid=q['id'],question=q['text'],model=line(x,'model',120,True),client=x['client'],auth=line(x,'auth',200,True),text=line(x,'text',60000,True))
            else:
                if op=='site':
                    y.update(source=line(x,'source',80,True),url=line(x,'url',1600,True))
                    checked(w.urlsplit(y['url']).scheme in ('http','https') and w.urlsplit(y['url']).hostname,'网址无效')
                    fields=['visits','bots','leads']
                else:
                    pub=pick([v for v in journal if v['kind']=='publish'],x['publication'])
                    checked(y['date']>=pub['date'],'早于上线日期')
                    y.update(publication=pub['id'],version=pub['version'])
                    fields=['views','clicks','leads','plays','complete']
                for field in fields:
                    y[field]=int(x[field])
                    checked(0<=y[field]<10**12,'数量无效')
                keys=['date','publication'] if op=='metric' else ['date','source','url']
                existing=hist if op=='metric' else hist+[dict(j,op='site') for j in journal if j['kind']=='site']
                checked(not any(v['op']==op and all(v[k]==y[k] for k in keys) for v in existing),'同一天的同一来源已录入，请勿重复汇总')
                if op=='metric':
                    checked(y['clicks']<=y['views'] and y['complete']<=y['plays'],'点击或完播数异常')
            checked(not any(all(v.get(k)==val for k,val in y.items() if k not in ('id','at')) for v in hist),'重复行，请核对')
            hist.append(y)
        return s
    elif op=='cluster':
        pick(s['pool']+[x for x in hist if x['op']=='bank'],b['target'])
        r.update(target=b['target'],cluster=line(b,'cluster',60,True))
    elif op=='geo':
        a=answers[b['answer']]
        r.update(answer=a['id'],geo=line(b,'geo',80,True),store=line(b,'store',100),reason=line(b,'reason',400,True))
        a.update(geo=r['geo'],store=r['store'])
    elif op=='entity':
        r.update(name=line(b,'name',80,True),aliases=line(b,'aliases',300),reason=line(b,'reason',300,True))
    elif op=='evidence':
        a=answers[b['answer']]
        checked(any(x.get('url')==b['url'] for x in a['refs']),'链接不在原答中')
        r.update(answer=a['id'],url=b['url'],group=line(b,'group',180,True),org=line(b,'org',180,True),
                 claim=line(b,'claim',400,True),end=iso(b,'end'))
    elif op=='work':
        target=pick([x for x in journal if x['kind']=='action']+[x for x in hist if x['op'] in ('brief','task','binding')],b['target'])
        r.update(target=target['id'],owner=line(b,'owner',60,True),status=line(b,'status',20,True),text=line(b,'text',1200,True))
        if b.get('work'):
            item=pick([x for x in w.G.media_load(p)['items'] if x.get('stage')==s['id']],b['work'])
            checked(b['version']==item['version'],'请刷新作品版本')
            r.update(work=item['id'],version=item['version'],title=item['title'],snapshot=item['prompt'])
    elif op=='task':
        r.update(title=line(b,'title',120,True),text=line(b,'text',2000,True),steps=line(b,'steps',300,True),budget=int(b['budget']))
        checked(0<=r['budget']<=180,'请求上限无效')
    elif op=='online':
        pub=pick([x for x in journal if x['kind']=='publish'],b['target'])
        r.update(target=pub['id'],status=line(b,'status',20,True),end=iso(b,'end'),time=line(b,'time',16,True),reason=line(b,'reason',300,True))
        checked(datetime.fromisoformat(r['time']).date().isoformat()==pub['date']<=r['end'],'请核对上线时间和有效期')
        if b.get('check')=='yes':
            w.authorize(s,dict(action='page',calls=1),[w.make('pageCheck',target=pub['id'],url=pub['url'],model='网页回查',needle=line(b,'needle',200,True))])
    elif op=='page':
        obj=pick([x for x in journal if x['kind'] in ('site','publish')]+[x for x in hist if x['op']=='site'],b['target'])
        w.authorize(s,dict(action='page',calls=1),[w.make('pageCheck',target=obj['id'],url=obj['url'],model='网页回查',needle=line(b,'needle',200,True))])
        return s
    elif op=='binding':
        item=pick([x for x in w.G.media_load(p)['items'] if x.get('stage')==s['id']],b['work'])
        checked(item['version']==b.get('version'),'请刷新作品版本')
        fact=pick(research5.active_facts(s).values(),b['fact'],'code')
        scene=int(b.get('scene') or 0)
        checked(0<=scene<=len(item.get('scenes',[])),'镜头不存在')
        part=item['scenes'][scene-1] if scene else item['prompt']
        excerpt=line(b,'excerpt',500,True)
        checked(excerpt in (json.dumps(part,ensure_ascii=False) if scene else part) or b['part']=='图片标注','片段不在当前版本内')
        r.update(work=item['id'],version=item['version'],title=item['title'],scene=scene,part=line(b,'part',30,True),excerpt=excerpt,fact=fact['code'],snapshot=part)
    elif op=='attach':
        t=w.get(c,b['source'],s['project'])
        a=t['answers'][b['answer']]
        r.update(source=t['id'],answer=a['id'],title=a['question'],excerpt=(a.get('quote') or a['answer'])[:420],code='R'+str(len(hist)+1),sha=a['sha'])
    elif op=='brief':
        make_brief(c,s,b,r)
    elif op=='schedule':
        plan=pick([x for x in journal if x['kind']=='plan'],b['target'])
        a=answers.get(b.get('answer'))
        checked(b.get('status') in ('停用','自动','提醒'),'计划状态无效')
        if b['status']=='自动':
            checked(a and a['kind']=='collect' and a['qid']==plan['qid'] and s['mode']=='live','自动监测需要本题的正式首答')
        r.update(target=plan['id'],answer=a['id'] if a and a['qid']==plan['qid'] else '',date=iso(b,'date'),end=iso(b,'end'),interval=int(b['interval']),limit=int(b['limit']),
                 used=0,status=line(b,'status',20,True),text=line(b,'text',300,True))
        checked(r['date']<=r['end'] and 1<=r['interval']<=365 and 1<=r['limit']<=30,'检查日期、间隔和次数上限')
        if r['status']=='自动':
            checked(b.get('armed') is True and r['date']>=str(research5.day(now())),'请确认新授权与起始日')
        s.setdefault('schedules',{})[plan['id']]=dict(r)
    else:
        raise ValueError('不支持的操作')
    return save()


def tick(w):
    today=research5.day(now())
    with w.db() as c:
        ids=[sid for sid, in c.execute("SELECT id FROM stages WHERE json_extract(body,'$.schedules') IS NOT NULL")]
    if not ids:
        return
    projects={w.marker(p) for p in w.G.PROJECTS.iterdir() if p.is_dir() and not p.is_symlink()}
    for sid in ids:
        with w.db(True) as c:
            s=w.get(c,sid)
            if s['project'] not in projects or s['status'] in w.ACTIVE or s.get('mission',{}).get('state') in mission.LIVE:
                continue
            for plan in s['schedules'].values():
                if plan['status']!='自动' or plan['date']>str(today) and plan['end']>=str(today):
                    continue
                if plan['end']<str(today) or plan['used']>=plan['limit']:
                    plan.update(status='结束')
                else:
                    a=s['answers'][plan['answer']]
                    prev=sum(x['kind']=='repeat' and x.get('parent')==a['id'] for x in s['answers'].values())
                    job=w.make('repeat',model=a['model'],text=a['question'],qid=a['qid'],parent=a['id'],previous=prev,plan=plan['id'])
                    try:
                        w.authorize(s,dict(action='schedule',calls=1),[job])
                    except ValueError as ex:
                        plan.update(status='停用',error=str(ex))
                    else:
                        plan.update(used=plan['used']+1,date=str(today+timedelta(days=plan['interval'])))
                        if plan['used']>=plan['limit'] or plan['date']>plan['end']:
                            plan['status']='结束'
                s['rev']+=1
                w.save(c,s,'监测 · '+plan['status'])
                break
        if s['status']=='queued':
            w.kick(sid)


def start(w):
    def loop():
        while True:
            try:
                tick(w)
            except Exception:
                w.G.log.exception('monitor tick')
            threading.Event().wait(60)
    threading.Thread(target=loop,name='geo-monitor',daemon=True).start()


TEMPLATES={
    'bank':'date,source,count,cluster,text',
    'external':'date,client,model,qid,auth,text',
    'site':'date,source,url,bots,visits,leads',
    'metric':'date,publication,views,clicks,leads,plays,complete',
}


def markdown(entry,public):
    if public:
        text=re.sub(r'https?://\S+|[\w.+-]+@[\w.-]+|\b1[3-9]\d{9}\b|(?:obs|stage|job|entry)-[\w-]+','[已隐藏]',entry['public'],flags=re.I)
        return text
    ev=entry['evidence']
    pending=sum(not a['reviewed'] or a['truncated'] or a['label'] in ('待复核','主体待核') for a in ev)
    lines=['## '+entry['title'],'',f"{entry['start']} — {entry['end']} · {len(ev)} 答 · 漏测 {entry['missing']} · 未核定或截断 {pending}。不同平台、检索链路与不同轮次分别列示，不直接合算变化率。",'',entry['text'],'','### 行动进度']
    lines.extend('- '+x['status']+' · '+x['batch']+' · '+x['text'] for x in entry['tasks'])
    lines.extend(['','### 事实依据'])
    for x in entry['facts']:
        location=' · 结论第 '+ '、'.join(map(str,x['paragraphs']))+' 行' if x.get('paragraphs') else ''
        lines.append('- '+x['code']+' '+x['excerpt']+location)
    for q in dict.fromkeys(a['question'] for a in ev):
        lines.extend(['','### '+q,''])
        for a in ev:
            if a['question']!=q:
                continue
            prefix='反例 · ' if a['id']==entry['counter'] else '主证据 · ' if a['id']==entry['answer'] else ''
            lines.extend(['**'+prefix+' · '.join(str(a.get(k) or '未知') for k in ('batch','code','model','at','kind','searchMode','label'))+'**','',a['quote'] or '无摘录',''])
    lines.append('快照 '+entry['seal'])
    return '\n'.join(lines)


def attachment(h,body,ctype,name):
    from urllib.parse import quote
    suffix=name.rsplit('.',1)[-1]
    checked(suffix in ('md','csv','json'),'不支持的导出格式')
    h.send_response(200)
    h._headers({'Content-Type':ctype+'; charset=utf-8','Content-Length':str(len(body)),
                'Content-Disposition':"attachment; filename*=UTF-8''"+quote(name)+"; filename=geo-export."+suffix,
                'Cache-Control':'private, no-store'})
    h.end_headers()
    h.wfile.write(body)


def download(w,h,c,s,name,qs):
    # Use authenticated HTTP attachments, including in an Android WebView.
    val=lambda key:qs.get(key,[''])[0]
    if name=='template':
        return attachment(h,('\ufeff'+TEMPLATES[val('kind')]+'\r\n').encode(),'text/csv','导入模板.csv')
    if name in ('internal','public'):
        entry=pick([x for x in s.get('ledger',[]) if x['op']=='brief'],val('id'))
        text=markdown(entry,name=='public')
        if val('preview')=='1':
            return h._json(200,dict(ok=True,text=text))
        checked(text,'未填写对外摘要')
        return attachment(h,text.encode(),'text/markdown',('对外摘要' if name=='public' else '研究简报')+'.md')
    if name=='questions':
        out={k:s[k] for k in ('raw','pool','manifests')}
    elif name=='batches':
        ids=val('ids').split(',')
        checked(1<=len(ids)<=40 and s['id'] in ids,'请选择含当前批次的 1–40 批')
        out=[]
        for t in rows(c,s,ids):
            codes=publication.codes(t)
            out.append(dict(id=t['id'],name=label(t),brand=t['brand'],date=t.get('taskDate') or str(research5.day(t['at'])),
                            pool=t['pool'],answers=[dict(a,code=codes[k]) for k,a in t['answers'].items()]))
        checked(len(out)==len(ids),'样本超出本项目范围')
    else:
        raise FileNotFoundError
    return attachment(h,json.dumps(out,ensure_ascii=False,indent=2).encode(),'application/json',('原始记录' if name=='batches' else '仿真题单')+'.json')
