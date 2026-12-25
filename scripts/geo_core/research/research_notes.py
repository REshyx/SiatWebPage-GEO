"""Append-only project research notes. Keep observations and frozen editions immutable."""
import uuid
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit
from ..study import checked, now, digest

FIELDS = {
    'fact': ('name','text','source'),
    'signal': ('qid','source','text','priority'),
    'audit': ('answer','fact','result','text'),
    'link': ('answer','url','origin','text'),
    'plan': ('qid','date','text','cadence'),
    'action': ('answer','text','date'),
    'publish': ('answer','work','url','date','text'),
    'site': ('date','url','source','bots','visits'),
    'metric': ('publication','date','views','clicks','leads'),
    'brief': ('period','name','text','answer','counter','decision'),
    'shot': ('work','scene','fact','text'),
}
OPTIONS = dict(priority=['高','中','低'],result=['准确','有误','存疑','未覆盖'],
               cadence=['单次','每周','每月'],period=['周报','月报','专项简报'])
NUMBERS = ['views','clicks','leads','bots','visits','scene']


def active_facts(s):
    return {x['name']:x for x in s.get('journal',[]) if x['kind']=='fact'}


def context(s):
    latest=[x for x in s.get('journal',[]) if x['kind'] in ('signal','audit','plan','action','shot','link')]
    tasks=[]
    for item in s.get('ledger',[]):
        if item['op'] in ('task','work','budget','entity','binding','online','schedule'):
            tasks.append({k:item[k] for k in ('id','op','title','steps','budget','target','owner','status','reason','text','work','version','scene','name','aliases','date','end') if k in item})
    return dict(facts=list(active_facts(s).values())[-12:],notes=latest[-8:],actions=tasks[-10:])


def comparable(a,b):
    return (a['kind']=='collect' and b['kind']=='repeat' and b.get('parent')==a['id']
            and all(a.get(k)==b.get(k) for k in ('question','qid','provider','model','mode','searchMode'))
            and all(x.get('reviewed') and x['label'] not in ('待复核','主体待核')
                    and not x.get('truncated') for x in (a,b)))


def present(s):
    answers=s['answers']
    for r in answers.values():
        r['sources5']=[dict(url=x['url'],domain=x.get('domain',''),via=x.get('via',''),
                           bound=x.get('start',-1)>=0 and x.get('via')!='text' and x.get('depth')=='cited',
                           depth=x.get('depth',''),candidate=bool(x.get('retrieval') or x.get('depth')=='retrieved'),
                           printed='textStart' in x or x.get('via')=='text',spans=x.get('spans',[]))
                       for x in r['refs'] if x.get('url','').startswith(('http://','https://'))]
        r['paired']=r.get('parent') in answers and comparable(answers[r['parent']],r)


def day(stamp):
    t=datetime.fromisoformat(stamp.replace('Z','+00:00'))
    if not t.tzinfo:
        t=t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone(timedelta(hours=8))).date()


def record(s,b,media):
    kind=b.get('kind')
    checked(isinstance(kind,str) and kind in FIELDS,'记录类型无效')
    rows=s.setdefault('journal',[])
    checked(len(rows)<1500,'当前委托记录已满，请另建委托')
    entry=dict(id=uuid.uuid4().hex,at=now(),kind=kind)
    for key in FIELDS[kind]:
        value=b.get(key,'')
        limit=1600 if key in ('url','text','decision') else 180
        checked(isinstance(value,str) and len(value)<=limit and (value.strip() or key=='counter'),'请检查必填字段或长度 · '+key)
        value=value.strip()
        if key in OPTIONS:
            checked(value in OPTIONS[key],'选项无效')
        if key in NUMBERS:
            checked(value.isascii() and value.isdigit() and len(value)<=12,'请输入非负整数')
            value=int(value)
        if key=='url':
            u=urlsplit(value)
            checked(u.scheme in ('http','https') and u.hostname and not u.username,'请填写完整网页地址')
        if key=='date':
            value=date.fromisoformat(value).isoformat()
        entry[key]=value
    if 'qid' in entry:
        checked(any(q['id']==entry['qid'] for q in s['pool']),'候选题不存在')
    answer=None
    if 'answer' in entry:
        answer=checked(s['answers'].get(entry['answer']),'请选本委托原答')
        if kind in ('action','publish'):
            checked(answer['kind']=='collect','请选择首答')
        entry['question']=answer['question']
        entry['label']=answer['label']
    if 'work' in entry:
        w=checked(next((x for x in media['items'] if x.get('stage')==s['id'] and x['id']==entry['work']),None),'未找到当前作品')
        checked(w['version']==b.get('version'),'作品已有新版本，请刷新')
        entry.update(version=w['version'],title=w['title'])
    if 'fact' in entry:
        checked(entry['fact'] in [x['code'] for x in active_facts(s).values()],'事实版本已变化')
    if kind=='plan':
        checked(any(x['kind']=='collect' and x['qid']==entry['qid'] for x in s['answers'].values()),'仅可监测已采集的原问')
    if kind=='fact':
        for k in ('region','store','aliases','matter','conflict','needle','wrong','start','end'):
            if b.get(k):
                entry[k]=checked(isinstance(b[k],str) and len(b[k])<=300 and b[k].strip(),'请检查事实范围')
        checked(date.fromisoformat(entry.get('start','0001-01-01'))<=date.fromisoformat(entry.get('end','9999-12-31')),'日期倒置')
        old=active_facts(s).get(entry['name'])
        entry.update(code='V'+str(max([int(x['code'][1:]) for x in rows if x['kind']=='fact']+[len(rows)])+1),previous=old['code'] if old else '')
    elif kind=='shot':
        checked(1<=entry['scene']<=len(w.get('scenes',[])),'镜号超出分镜范围')
        entry['snapshot']=w['scenes'][entry['scene']-1]
    elif kind=='link':
        checked(any(x.get('url')==entry['url'] for x in answer['refs']),'原答无该链接')
    elif kind=='metric':
        checked(any(x['id']==entry['publication'] and x['kind']=='publish' and x['date']<=entry['date'] for x in rows),'请核对上线记录与日期')
        checked(entry['clicks']<=entry['views'],'点击数超过曝光数')
    elif kind=='brief':
        end=day(entry['at'])
        start={'周报':end-timedelta(days=6),'月报':end.replace(day=1),'专项简报':day(s['at'])}[entry['period']]
        evidence=[answer]
        if entry['counter']:
            checked(entry['counter']!=answer['id'],'反例需与主证据不同')
            checked(s['answers'].get(entry['counter'],{}).get('question')==answer['question'],'请选择同一研究问题的另一份反例')
            evidence.append(checked(s['answers'].get(entry['counter']),'反例不存在'))
        entry['evidence']=[{k:x.get(k) for k in ('id','question','model','at','label','quote','sha')} for x in evidence]
        relevant=[x for x in s['answers'].values() if start<=day(x['at'])<=end and x['kind']=='collect']
        entry.update(start=str(start),end=str(end),total=len(relevant),reviewed=sum(bool(x['reviewed']) for x in relevant),
                     facts=[x['code'] for x in active_facts(s).values()])
        entry['seal']=digest(entry)
    rows.append(entry)
