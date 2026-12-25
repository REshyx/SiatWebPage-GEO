"""Team-only studies and sales. Only reviewed, public aggregates can cross this boundary."""
import hashlib
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from . import workspace as w
from .agents import routes
from .study import ask, checked, digest, dump, now, signal

SCHEMA="""
CREATE TABLE IF NOT EXISTS team_identity (id TEXT PRIMARY KEY,subject TEXT,spec TEXT);
CREATE TABLE IF NOT EXISTS team_sessions (token TEXT PRIMARY KEY,owner TEXT,kind TEXT,expires INTEGER);
CREATE TABLE IF NOT EXISTS team_board (id INTEGER PRIMARY KEY,body TEXT);
CREATE TABLE IF NOT EXISTS team_ops (actor TEXT,key TEXT,sha TEXT,PRIMARY KEY(actor,key));
CREATE TABLE IF NOT EXISTS team_audit (at TEXT,actor TEXT,action TEXT,ref TEXT);
"""
ROLES=('admin','research','sales','reader')
CHANNELS=('百度','360')
ORIGIN=os.environ.get('GEO_ORIGIN','https://localhost').rstrip('/')
COOKIE='__Secure-geoTeam'
wake=threading.Event()


def empty():
    return dict(rev=0,paused=True,budget={},topics=[],leads=[],drafts=[],bindings=[],history=[])


def load(c):
    row=c.execute('SELECT body FROM team_board WHERE id=1').fetchone()
    return json.loads(row[0]) if row else empty()


def save(c,s,actor,op,ref=''):
    s['rev']+=1
    c.execute('INSERT OR REPLACE INTO team_board VALUES(1,?)',(dump(s),))
    c.execute('INSERT INTO team_audit VALUES(?,?,?,?)',(now(),actor,op,ref))


def token():
    return secrets.token_urlsafe(40)


def key(value):
    return hashlib.sha256(value.encode()).hexdigest()


def issue(c,subject,role,projects):
    # Trusted host CLI only. Re-issuing an identity invalidates existing sessions on ACL change.
    checked(role in ROLES and re.fullmatch(r'[\w.-]{1,48}',subject),'身份参数无效')
    spec=dump(dict(role=role,projects=projects))
    row=c.execute('SELECT id,spec FROM team_identity WHERE subject=?',(subject,)).fetchone()
    uid=row[0] if row else w.uid('user')
    if row and row[1]!=spec:
        c.execute('DELETE FROM team_sessions WHERE owner=?',(uid,))
    c.execute('INSERT OR REPLACE INTO team_identity VALUES(?,?,?)',(uid,subject,spec))
    c.execute('DELETE FROM team_sessions WHERE expires<=?',(int(time.time()),))
    ticket=token()
    c.execute('INSERT INTO team_sessions VALUES(?,?,?,?)',(key(ticket),uid,'ticket',int(time.time())+90))
    c.execute('INSERT INTO team_audit VALUES(?,?,?,?)',(now(),subject,'issue',role))
    return ticket


def identify(c,secret,kind='session'):
    row=c.execute('SELECT u.id,u.subject,u.spec FROM team_sessions t JOIN team_identity u ON u.id=t.owner '
                  'WHERE t.token=? AND t.kind=? AND t.expires>?',(key(secret),kind,int(time.time()))).fetchone()
    if not row:
        raise PermissionError('需要团队登录')
    return dict(id=row[0],name=row[1],**json.loads(row[2]))


def exchange(c,ticket,binding=""):
    user=identify(c,ticket,'ticket')
    c.execute('DELETE FROM team_sessions WHERE token=?',(key(ticket),))
    sid=token()
    c.execute('INSERT INTO team_sessions VALUES(?,?,?,?)',(key(sid+binding),user['id'],'session',int(time.time())+28800))
    return sid


def allowed(user,*roles):
    if user['role'] not in ('admin',*roles):
        raise PermissionError('当前身份无此权限')


def get(items,k):
    return checked(next((x for x in items if x['id']==k),None),'记录不存在')


def text(v,n=60):
    checked(isinstance(v,str) and 0<len(v.strip())<=n,'请核对输入，限 '+str(n)+' 字')
    return v.strip()


def public(v):
    v=text(v,36)
    checked(bool(re.fullmatch(r'[\w· （）-]+',v)) and not re.search(r'\d{6}',v),'公开词请仅用行业、地域或品牌名称')
    return v


def bound():
    # Ops supplies an audited upper bound per light-model request, in fen; never inferred from usage.
    value=os.getenv('GEO_TEAM_MAX_REQUEST_FEN','')
    return int(value) if value.isdigit() and 0<int(value)<=100000 else None


def ttl(hours):
    return (datetime.now(timezone.utc)+timedelta(hours=hours)).isoformat(timespec='seconds')


def propose(s,user,b,parent=None):
    area,industry,seed=[public(b[k]) for k in ('area','industry','seed')]
    kind=b.get('kind','signal')
    checked(kind in ('signal','suggest','compare'),'类型无效')
    title=text(b.get('question') or area+industry+'的公开联想中出现了哪些需求？',240)
    if kind=='signal':
        checked(seed in (area+industry,industry) or b.get('public') is True,'请先确认公开搜索词')
    if parent:
        checked(not any(x['parent']==parent['id'] and x['tag']==tag and x['state']!='closed' for x in s['topics']),'已有复测，请从最近一组继续')
        checked(parent['state'] in ('draft','hold','done','closed','partial'),'执行中不可改写')
    tag=digest([area,industry,seed,kind,re.sub(r'[\W_]+','',title).casefold()])
    duplicate=next((x for x in s['topics'] if x['tag']==tag and x['state']!='closed'),None)
    checked(not duplicate or (parent and parent['tag']==tag),'已存在相同课题，请查历史记录或从原课题复测')
    if parent and parent['state'] in ('draft','hold'):
        checked(not parent['jobs'],'已派发的课题需要先收尾')
        parent['state']='closed'
    row=dict(id=w.uid('topic'),tag=tag,area=area,industry=industry,seed=seed,question=title,kind=kind,
        why=text(b.get('why') or '核实同一公开搜索词在不同平台的联想是否一致。',320),
        at=now(),author=user['name'],pin=False,state='draft',jobs=[],parent=parent['id'] if parent else '',
        group=2 if kind=='signal' else 3 if kind=='compare' else 1,shared=False)
    s['topics'].append(row)
    return row


def counters(s):
    budget=s['budget']
    jobs=[j for t in s['topics'] for j in t['jobs'] if j['grant']==budget.get('id') and j['state']!='cancelled']
    return dict(calls=len(jobs),running=sum(j['state']=='running' for j in jobs),
                fen=sum(j['cap'] for j in jobs),unknown=sum(j['state']=='unknown' for j in jobs))


def scope(t,b):
    return bool(b and b['until']>now() and t['area']==b['area'] and t['industry']==b['industry'] and
                t['seed'] in b['seeds'] and t['kind'] in b['kinds'])


def reason(s,t):
    b=s['budget']
    if s['paused'] or os.getenv('GEO_V3_EXEC','on')!='on':
        return '已暂停团队派发'
    if not scope(t,b):
        return '超出授权范围或授权过期'
    if t['kind']!='signal' and (not bound() or b['rate']!=bound() or b['models']!=list(w.G.DEFAULT_PLATFORMS)):
        return '模型费用上界未核定或执行条件已变化'
    if t['jobs']:
        if any(j['grant']!=b['id'] for j in t['jobs']):
            return '旧授权未完成组，需人工复核'
        return ''
    spent=counters(s)
    size=t['group']
    if size>b['each'] or spent['calls']+size>b['calls']:
        return '剩余额度不足整组'
    if t['kind']!='signal' and spent['fen']+bound()*size>b['fen']:
        return '金额不足整组'
    return ''


def reserve(s,t):
    b=s['budget']
    names=CHANNELS if t['kind']=='signal' else b['models'][:t['group']]
    checked(len(names)==t['group'],'对照模型组不完整')
    t['jobs']=[dict(id=w.uid('unit'),name=n,grant=b['id'],state='reserved',cap=0 if t['kind']=='signal' else b['rate']) for n in names]


def claim(s):
    for t in sorted(s['topics'],key=lambda a:(not a['pin'],a['at'])):
        if t['state']!='queued' or reason(s,t):
            continue
        if not t['jobs']:
            reserve(s,t)
        j=next((x for x in t['jobs'] if x['state']=='reserved'),None)
        if j:
            j.update(state='running',at=now())
            return t,j
    return None


def execute(t,j,log):
    if t['kind']=='signal':
        r=signal(j['name'],t['seed'])
        checked(r.get('sha256') and not r.get('error'),'渠道未返回可校验联想')
        r['items']=[x for x in r['items'] if not re.search(r'\d{6}|@|https?://',x)]
        return r
    checked(bound() and j['cap']==bound(),'费用条件变化')
    if t['kind']=='suggest':
        log['agent'] = routes.identity('team.suggest')
        prompt='提出一个能通过同题三模型比较的具体消费者问题。返回 {"question":"一句自然原问","why":"为什么值得核验、什么结果会改变判断及停止条件"}。不虚构需求。行业背景：'+dump([t['area'],t['industry'],t['seed'],t['question']])
        x=ask(w.G,j['name'],prompt,550,0.3,log)
        return dict(question=text(x['question'],240),why=text(x['why'],320))
    x=ask(w.G,j['name'],'以消费者问答方式回答以下原问，不联网，不确定时说明。只返回 {"answer":"答复"}。\n'+t['question'],1200,0.2,log)
    return dict(answer=text(x['answer'],5000))


def outcome(t):
    rows=[j['result'] for j in t['jobs'] if j['state']=='done']
    out=dict(n=len(rows),total=t['group'],common=[],proposal='',risk='仅本次样本，不能推断行业热度或市场份额。')
    if t['kind']=='signal':
        sets=[set(x['items']) for x in rows]
        values=sorted(set().union(*sets))
        common=sorted(set.intersection(*sets)) if len(sets)==2 else []
        out.update(common=common,items=values,delta=sorted(set(values)-set(common)),
              summary='有效渠道 %s / 2，去重联想 %s 条，跨渠道重现 %s 条。'%(len(rows),len(values),len(common)) if len(rows)==2 else '未收齐两家渠道，不能判断跨渠道重现。')
        if common:
            out['proposal']='围绕“'+common[0]+'”，消费者能否从不同回答中确认同一服务对象？'
    elif t['kind']=='suggest':
        out.update(summary='已生成待审课题' if rows else '无有效提案',proposal=rows[0]['question'] if rows else '')
    else:
        out['summary']='非联网同题对照，有效 %s / 3。需逐条核对对象与措辞。'%len(rows)
    return out


def complete(t):
    if not any(x['state'] in ('reserved','running') for x in t['jobs']):
        t.update(ended=now(),state='done' if all(x['state']=='done' for x in t['jobs']) else 'partial')
        t['result']=outcome(t)
        t['seal']=digest([t['tag'],t['jobs'],t['result']])


def next_study(s,t):
    # One bounded chain. Never read any lead, project, or private source.
    if t['kind']=='compare' or t['jobs'][0]['grant']!=s['budget']['id']:
        return
    if t['kind']=='signal':
        if not t['result']['items']:
            return
        q='核验公开联想是否与本行业的消费者需求直接相关，并拟一个可对照的问题。'+dump(t['result']['items'])[:175]
        why='公开联想已完成，筛除同名、设备与无关行业。只拟一道题。'
    else:
        q=t['result']['proposal']
        why=t['jobs'][0]['result']['why']
        if not q or re.search(r'@|https?://|\d{6}',q):
            return
    try:
        child=propose(s,dict(name='研究助手'),dict(area=t['area'],industry=t['industry'],seed=t['seed'],
             kind='suggest' if t['kind']=='signal' else 'compare',question=q,why=why))
    except ValueError:
        return
    child.update(parent=t['id'],state='queued')


def dispatch():
    with w.db(True,team=True) as c:
        s=load(c)
        pair=claim(s)
        if not pair:
            return False
        t,j=pair
        save(c,s,'队列','dispatch',j['id'])
    log={}
    try:
        r=execute(t,j,log)
        patch=dict(state='done',result=r)
    except Exception as ex:
        patch=dict(state='failed',error=type(ex).__name__)
    with w.db(True,team=True) as c:
        s=load(c)
        t=get(s['topics'],t['id'])
        unit=get(t['jobs'],j['id'])
        if unit['state']=='running':
            unit.update(**patch,ended=now(),usage=log.get('usage'))
            if 'agent' in log:
                unit['agent'] = log['agent']
            complete(t)
            if t['state']=='done' and s['budget'].get('auto') and scope(t,s['budget']):
                next_study(s,t)
            save(c,s,'队列','settle',j['id'])
    return True


def worker():
    while True:
        wake.wait()
        wake.clear()
        try:
            while dispatch():
                pass
        except Exception:
            w.G.log.exception('team queue suspended')


def recover():
    with w.db(True,team=True) as c:
        c.executescript(SCHEMA)
        s=load(c)
        changed=False
        for t in s['topics']:
            for j in t['jobs']:
                if j['state']=='running':
                    j.update(state='unknown',ended=now())
                    t['state']='hold'
                    s['paused']=changed=True
                    complete(t)
        if changed:
            save(c,s,'队列','recovery')
    threading.Thread(target=worker,daemon=True,name='team').start()
    wake.set()


def shared(s,tid):
    t=get(s['topics'],tid)
    checked(t['shared'] and t['state']=='done' and t['kind']=='signal' and
            t['seal']==digest([t['tag'],t['jobs'],t['result']]),'只可使用已审核且完整的公开对照')
    return t


def repeated(s,t):
    old=next((x for x in s['topics'] if x['id']==t['parent'] and x['state']=='done' and x['tag']==t['tag']),None)
    if not old or t['kind']!='signal' or t['state']!='done':
        return {}
    prev={j['name']:set(j['result']['items']) for j in old['jobs']}
    return {j['name']:sorted(prev.get(j['name'],set()).intersection(j['result']['items'])) for j in t['jobs']}


def published(t):
    return dict(id=t['id'],area=t['area'],industry=t['industry'],seed=t['seed'],at=t['ended'],
                summary=t['result']['summary'],common=t['reviewedWords'],stable=t['stable'],seal=t['seal'])


def target(c,user,b):
    name=text(b['project'])
    marker=w.marker(w.G.project_dir(name))
    if not marker or marker not in user['projects']:
        raise PermissionError('未授权此项目')
    if w.six():
        with w.db() as live:
            return w.get(live,marker)
    return w.get(c,b['stage'],marker)


def change(c,s,u,b):
    op=b['action']
    if op in ('grant','pause','resume','publish','withdraw','attach','draft'):
        allowed(u)
    elif op in ('nominate','sale'):
        allowed(u,'sales')
    else:
        allowed(u,'research')
    if op=='grant':
        calls,each,fen,hours=[int(b[k]) for k in ('calls','each','fen','hours')]
        checked(1<=each<=calls<=120 and 0<=fen<=100000 and 1<=hours<=720,'请核对授权额度、单题次数及有效期')
        seeds=list(dict.fromkeys(public(x) for x in b['seeds']))
        checked(1<=len(seeds)<=12,'请选择 1–12 个公开词')
        kinds=['signal']+(['suggest','compare'] if b.get('paid') is True and bound() and fen>0 else [])
        old=s['budget']
        new=dict(area=public(b['area']),industry=public(b['industry']),seeds=seeds,kinds=kinds,
                 calls=calls,each=each,fen=fen,auto=b.get('auto') is True and 'suggest' in kinds,until=ttl(hours),rate=bound(),models=list(w.G.DEFAULT_PLATFORMS))
        if old:
            if b.get('renew') is True:
                checked(s['paused'] and not any(j['state'] in ('reserved','running') for t in s['topics'] for j in t['jobs']),'换期前暂停并结束在途组')
                for t in s['topics']:
                    if t['state']=='queued':
                        t['state']='hold'
            else:
                used=counters(s)
                checked(calls>=used['calls'] and fen>=used['fen'],'新额度低于已有承诺，请先暂停')
                checked(all(scope(t,new) and each>=t['group'] for t in s['topics'] if any(j['state'] in ('reserved','running') for j in t['jobs'])),'调整后无法覆盖已预留的整组')
            s['history'].append(old)
        new.update(id=old['id'] if old and b.get('renew') is not True else w.uid('grant'),actor=u['name'],at=now())
        s['budget']=new
        return new['id']
    if op in ('pause','resume'):
        checked(op=='pause' or (s['budget'] and s['budget']['until']>now()),'请先设置有效授权')
        s['paused']=op=='pause'
        return ''
    if op=='propose':
        return propose(s,u,b,get(s['topics'],b['parent']) if b.get('parent') else None)['id']
    if op in ('sale','draft'):
        l=get(s['leads'],b['id'])
        if op=='sale':
            checked(b['status'] in ('候选','暂缓','排除','售前','成交待交接'),'商机状态无效')
            l.update(status=b['status'],note=text(b['note'],700) if b.get('note') else '',owner=u['name'],updated=now())
            return l['id']
        rehearsal=b.get('rehearsal') is True
        checked(l['status']=='成交待交接' or (rehearsal and l['status']=='售前' and l['goal'].startswith('【内部测试】')),'尚未确认成交')
        checked(not any(d['source']==l['id'] for d in s['drafts']),'已有交接草稿')
        refs=[published(shared(s,k)) for k in l['refs']]
        d=dict(id=w.uid('draft'),rehearsal=rehearsal,source=l['id'],brand=l['brand'],goal=l['goal'],refs=refs,at=now())
        s['drafts'].append(d)
        return d['id']
    t=get(s['topics'],b['id'])
    if op=='attach':
        t=shared(s,t['id'])
        stage=target(c,u,b)
        checked(not any(v['stage']==stage['id'] and v['topic']==t['id'] for v in s['bindings']),'已在此委托挂接')
        s['bindings'].append(dict(stage=stage['id'],project=stage['project'],topic=t['id'],seal=t['seal'],at=now()))
    elif op=='nominate':
        t=shared(s,t['id'])
        checked(t['stable'],'尚无审核过的跨渠道重现或同源复测')
        brand=public(b['brand'])
        checked(brand==t['seed'] and brand not in (t['industry'],t['area']+t['industry']),'请使用已核验的具名公开词')
        goal=text(b['goal'],240)
        tag=digest([t['area'],t['industry'],brand,re.sub(r'[\W_]+','',goal)])
        l=next((x for x in s['leads'] if x['tag']==tag),None)
        if not l:
            l=dict(id=w.uid('lead'),brand=brand,area=t['area'],industry=t['industry'],goal=goal,tag=tag,refs=[],
                note='',owner=u['name'],status='候选',at=now())
            s['leads'].append(l)
        checked(t['id'] not in l['refs'],'此依据已在商机中')
        l['refs'].append(t['id'])
        return l['id']
    elif op=='publish':
        checked(t['kind']=='signal' and t['state']=='done' and t['result']['items'] and b.get('reviewed') is True,'仅限已检查脱敏的完整公开结果')
        selected=b['selected']
        checked(not t.get('retired') and not t['shared'] and isinstance(selected,list) and selected and set(selected)<=set(t['result']['items']),'请勾选与研究主题直接相关的公开联想')
        same=set(t['result']['common'])
        for words in repeated(s,t).values():
            same.update(words)
        t.update(shared=True,reviewer=u['name'],reviewAt=now(),reviewedWords=sorted(set(selected)),stable=sorted(same.intersection(selected)))
    elif op=='withdraw':
        t['shared']=False
        t['retired']=True
        s['bindings']=[x for x in s['bindings'] if x['topic']!=t['id']]
    elif op=='pin':
        t['pin']=not t['pin']
    elif op=='queue':
        checked(t['state'] in ('hold','draft'),'当前状态不可排队')
        checked(not any(x['state']=='unknown' for x in t['jobs']),'有结果未明的请求，请先核对')
        t['state']='queued'
    elif op=='hold':
        checked(t['state'] in ('draft','queued'),'当前状态不可暂缓')
        t['state']='hold'
    elif op=='close':
        checked(t['state'] in ('draft','hold','queued') and not any(j['state']=='running' for j in t['jobs']),'请等待在途结果')
        for j in t['jobs']:
            if j['state']=='reserved':
                j.update(state='cancelled',cap=0)
        t['state']='closed'
    else:
        raise ValueError('无效操作')
    return t['id']


def view(c,s,u,scope_request):
    public_rows={t['id']:published(t) for t in s['topics'] if t['shared']}
    out=dict(user=dict(name=u['name'],role=u['role']),rev=s['rev'],library=list(public_rows.values()))
    if u['role'] in ('admin','research'):
        out.update(budget=s['budget'],paused=s['paused'],spent=counters(s),rate=bound(),topics=s['topics'])
        for t in out['topics']:
            t['repeated']=repeated(s,t)
            if t['state']=='queued':
                t['reason']=reason(s,t)
            for j in t['jobs']:
                j.get('result',{}).pop('raw',None)
    if u['role'] in ('admin','sales'):
        out['leads']=s['leads']
    if u['role']=='admin':
        out['audit']=[dict(at=a,user=b,op=d,ref=e) for a,b,d,e in c.execute('SELECT * FROM team_audit ORDER BY rowid DESC LIMIT 50')]
        out['drafts']=[d for d in s['drafts'] if all(x['id'] in public_rows for x in d['refs'])]
    if scope_request and u['role'] in ('admin','research'):
        stage=target(c,u,scope_request)
        out['context']=dict(stage=stage['id'],brand=stage['brand'],refs=[public_rows[x['topic']] for x in s['bindings']
                    if x['stage']==stage['id'] and x['topic'] in public_rows and x['seal']==public_rows[x['topic']]['seal']])
    return out


def command(c,u,b):
    s=load(c)
    k=text(b['key'],80)
    row=c.execute('SELECT sha FROM team_ops WHERE actor=? AND key=?',(u['id'],k)).fetchone()
    if row:
        checked(row[0]==digest(b),'操作键冲突')
        return
    checked(b['rev']==s['rev'],'数据已更新，请刷新后操作')
    ref=change(c,s,u,b)
    save(c,s,u['name'],b['action'],ref)
    c.execute('INSERT INTO team_ops VALUES(?,?,?)',(u['id'],k,digest(b)))


def http(h,parts,body=None):
    def send(status,payload,cookie=None):
        raw=dump(payload).encode()
        h.send_response(status)
        h.send_header('Content-Type','application/json; charset=utf-8')
        h.send_header('Content-Length',str(len(raw)))
        h.send_header('Cache-Control','no-store, private')
        if cookie is not None:
            h.send_header('Set-Cookie',COOKIE+'='+cookie+'; Path=/geo/api/office; Max-Age='+('28800' if cookie else '0')+'; Secure; HttpOnly; SameSite=Strict')
        h.end_headers()
        h.wfile.write(raw)
    try:
        if body is None or not isinstance(body,dict) or parts!=['office'] or h.headers.get('Origin')!=ORIGIN or h.headers.get('X-GEO-Office')!='1':
            raise PermissionError('请通过工作台登录')
        jar=SimpleCookie(h.headers.get('Cookie',''))
        binding=h.session.hex()
        secret=jar[COOKIE].value+binding if COOKIE in jar else ''
        op=body['action']
        cookie=None
        data={}
        with w.db(op!='read',team=True) as c:
            if op=='login':
                cookie=exchange(c,text(body['ticket'],100),binding)
            elif op=='logout':
                c.execute('DELETE FROM team_sessions WHERE token=?',(key(secret),))
                cookie=''
            else:
                u=identify(c,secret)
                if op=='read':
                    data=view(c,load(c),u,body.get('context'))
                else:
                    command(c,u,body)
        if op not in ('login','read','logout'):
            wake.set()
        return send(200,dict(ok=True,**data),cookie)
    except PermissionError as e:
        return send(403,dict(ok=False,error=str(e)))
    except (ValueError,KeyError,TypeError,FileNotFoundError,OverflowError) as e:
        return send(400,dict(ok=False,error=str(e) if type(e) is ValueError else '请核对参数与访问范围'))
