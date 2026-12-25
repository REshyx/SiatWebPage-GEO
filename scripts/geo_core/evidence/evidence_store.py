"""One read-only projection per stage snapshot. No SQL, file names or URLs from callers are executed."""
from collections import Counter
import sqlite3
from datetime import date, datetime, timezone, timedelta
from . import grep_tools
from ..research import inquiry
from ..reports import publication
from .. import study
from ..research import research_notes
from ..study import checked, digest, dump, short

FIELDS=('code','kind','qid','topic','task','platform','named','label','valid','literal','hit','truncated','linked','search','parent','day','month','phase','batch','stage','origin','channel','annotation','checkedFact','other')
FLAGS=('named','valid','literal','hit','truncated','linked')
OPS=('profile','index','filter','aggregate','search','read','trace','compare','counterexamples','material')


def spread(rows,limit):
    """Deterministic coverage first, then source order (which may itself express a priority)."""
    pool=list(rows)
    out=[]
    seen=Counter()
    weights=dict(platform=5,topic=5,named=2,kind=2,label=2,literal=2,linked=1,qid=1)
    while pool and len(out)<limit:
        def score(r):
            return sum(w/(1+seen[k,r[k]]) for k,w in weights.items())
        x=max(pool,key=score)
        pool.remove(x)
        seen.update((k,x[k]) for k in weights)
        out.append(x)
    return out


def window(text,needle,size):
    at=text.casefold().find(needle.casefold()) if needle else -1
    start=max(0,min(at-size//3,len(text)-size))
    return start,text[start:start+size]


class Store:
    def __init__(self,s):
        self.c=sqlite3.connect(':memory:')
        try:
            self._populate(s)
        except BaseException:
            self.c.close()
            raise

    def _populate(self,s):
        self.s=s
        self.answers={}
        self.rows={}
        self.parts={}
        self.questions={}
        codes=publication.codes(s)
        meta={q['id']:q for q in s.get('pool',[])}
        for m in s.get('manifests',[]):
            meta.update({q['id']:q for q in m['rows']})
        self.c.row_factory=sqlite3.Row
        self.c.execute('CREATE TABLE obs('+','.join(k+(' integer' if k in FLAGS else ' text') for k in FIELDS)+',question text,body text,links integer)')
        self.c.execute('CREATE INDEX by_question ON obs(qid,kind,platform)')
        self.c.execute('CREATE UNIQUE INDEX identity_code ON obs(code)')
        entries=[(code,s['answers'][k]) for k,code in codes.items()]
        entries.extend(('X%02d'%i,a) for i,a in enumerate(s.get('geoExtras',[]),1))
        for i,lab in enumerate(s.get('labs',[])+s.get('supplements',[]),1):
            for unit,obs in sorted(lab['obs'].items()):
                entries.append(('L%d-%s'%(i,unit),dict(obs,kind='lab',qid='L%d-%s'%(i,unit))))
        cells={j['id']:j for j in s['cells'] if 'id' in j}
        active={v['code'] for v in research_notes.active_facts(s).values()}
        audits={(x['answer'],x['fact']):x['result'] for x in s.get('journal',[]) if x['kind']=='audit' and x['fact'] in active}
        self.c.execute('CREATE TABLE sources(code text,domain text)')
        self.c.execute('CREATE INDEX host_source ON sources(domain,code)')
        for code,a in entries:
            text=a['answer']
            checked(a['sha']==digest(text),'回答摘要不一致')
            q=meta.get(a['qid'],{})
            valid=int(bool(inquiry.valid(a)))
            stamp=a.get('at','')
            day=''
            if stamp:
                try:
                    t=datetime.fromisoformat(stamp.replace('Z','+00:00'))
                    day=(t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(timezone(timedelta(hours=8))).date().isoformat()
                except ValueError:
                    pass
            audit={v for (k,_),v in audits.items() if k==a['id']}
            fact=next((v for v in ('有误','存疑','未覆盖','准确') if v in audit),'未核对')
            source='人工' if a.get('reason')=='工作台复核' else '模型' if a.get('judge') or a.get('suggested') else '已复核' if a.get('reviewed') else '未标注'
            batch=cells.get(a['id'],{}).get('batch')
            self.c.executemany('INSERT INTO sources VALUES(?,?)',[(code,d) for d in {str(x.get('domain','')).casefold() for x in a['refs'] if x.get('domain')}])
            row=dict(day=day,month=day[:7],phase=q.get('phase',''),origin=q.get('origin',''),stage=s.get('id',''),
                     batch=str(batch+1) if type(batch)==int else '',channel=a.get('provider',''),annotation=source,
                     checkedFact=fact,other='有' if a.get('other') else '无',code=code,kind=a['kind'],qid=a['qid'],topic=q.get('intent',''),task=q.get('task') or q.get('phase',''),
                     platform=short(a['model']),named=int(bool(q.get('named',study.named(s,a['question'])))),
                     label=a['label'] if valid else '不可判定',valid=valid,literal=int(s['brand'] in text),
                     hit=int(study.named(s,text)),truncated=int(bool(a.get('truncated'))),linked=int(bool(a['refs'])),
                     search=a.get('searchMode',''),parent=codes.get(a.get('parent'),''),question=a['question'],links=len(a['refs']))
            self.questions[row['qid']]=[row['topic'],row['task'],row['named'],row['question']]
            self.answers[code]=a
            self.rows[code]=row
            self.c.execute('INSERT INTO obs VALUES('+','.join('?' for _ in range(len(FIELDS)+3))+')',
                           [row[k] for k in FIELDS]+[a['question'],text,row['links']])
        self.c.execute('CREATE INDEX time_label ON obs(kind,day,label,platform)')
        self.c.execute('CREATE INDEX topic_task ON obs(topic,task,named)')
        try:
            self.c.execute("CREATE VIRTUAL TABLE ft USING fts5(body,question,tokenize='trigram')")
            self.c.execute('INSERT INTO ft(rowid,body,question) SELECT rowid,body,question FROM obs')
            self.fts=True
        except sqlite3.OperationalError:
            self.fts=False
        self.c.create_function('fold',1,lambda v:v.casefold())
        self.c.execute('PRAGMA query_only=ON')
        docs=s.get('sourceCopies') or ([dict(name=s['source'],text=s.get('material',''))] if s.get('source') else [])
        for i,d in enumerate(docs,1):
            self.parts['D'+str(i)]=(d['name'],d['text'])
        for x in research_notes.active_facts(s).values():
            self.parts[x['code']]=(x['name'],x['text']+' · '+x['source'])
        self.base=[x for x in self.rows.values() if x['kind'] in ('collect','repeat')]

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.c.close()

    def profile(self):
        def distribution(k):
            return dict(Counter(x[k] for x in self.base))
        return dict(counts=dict(Counter(x['kind'] for x in self.rows.values())),
                    questions=len({x['qid'] for x in self.base}),cross=self.query(dict(op='aggregate',group=['platform','named']))['groups'],
                    topics=distribution('topic'),platforms=distribution('platform'),roles=distribution('label'),
                    materials={k:v[0][:64] for k,v in self.parts.items()},engine='FTS5 trigram' if self.fts else 'substring')

    def index(self,cap=15500):
        # Code, platform and kind are always retained for every row. Reduce detail before dropping rows.
        rows=list(self.rows.values())
        q={k:[*v[:3],v[3][:100]] for k,v in self.questions.items()}
        for detail in (22,8,0):
            data=[]
            for r in rows:
                a=self.answers[r['code']]
                t=window(a['answer'],a.get('quote') or self.s['brand'],detail)[1]
                data.append([r[k] for k in ('code','qid','platform','kind','parent','label','literal','links','truncated')]+([t] if detail else []))
            obj=dict(questions=q,rows=data)
            if len(dump(obj))<=cap:
                return obj
        # Large stages keep a complete inventory. The question text remains readable by code.
        obj=dict(rows=[x[:4] for x in data],short=True)
        checked(len(dump(obj))<=cap,'索引超出上下文预算，请拆分委托')
        return obj

    def example(self,code,size=200,needle='',offset=None):
        r=self.rows[code]
        a=self.answers[code]
        text=a['answer']
        if offset is None:
            offset,t=window(text,needle or a.get('quote') or self.s['brand'],size)
        else:
            t=text[offset:offset+size]
        parent=self.answers.get(r['parent'])
        return dict(**r,quote=t,offset=offset,length=len(text),
                    comparable=bool(parent and research_notes.comparable(parent,a)),sha=a['sha'],id=a['id'])

    def coverage(self,ids):
        rows=[self.rows[k] for k in set(ids) if k in self.rows]
        def values(xs,k):
            return sorted({x[k] for x in xs})
        return dict(indexed=len(self.rows),base=len(self.base),seen=len(rows),questions=len(values(rows,'qid')),
                    platforms=dict(Counter(x['platform'] for x in rows)),kinds=dict(Counter(x['kind'] for x in rows)),
                    missing={k:sorted(set(values(self.base,k))-set(values(rows,k))) for k in ('topic','platform','named','kind','literal')},
                    unresolved=sum(not x['valid'] for x in rows))

    def sample(self,key,limit,seen=()):
        first=[x for x in self.base if x['kind']=='collect']
        if key=='special':
            out=[]
            pairs=[x for x in self.base if x['kind']=='repeat' and x['parent'] in self.rows]
            for r in spread(pairs,limit//2):
                out.extend([self.rows[r['parent']],r])
            return out or spread(first,limit)
        if key=='roles':
            first=sorted(first,key=lambda x:(x['named'],-len(self.answers[x['code']].get('other',[]))))
        if key=='evidence':
            first=sorted(first,key=lambda x:-x['links'])
        if key=='strategy':
            first=sorted(first,key=lambda x:x['label'] not in ('劝退','未提及'))
        if seen:
            # Use other questions before repeating a previously selected excerpt across agents.
            prior={self.rows[k]['qid'] for k in seen}
            first.sort(key=lambda r:(r['code'] in seen,r['qid'] in prior))
        return spread(first,limit)

    def query(self,spec):
        checked(isinstance(spec,dict) and set(spec)<={'op','where','group','term','terms','code','offset','limit','field','exclude','match','near','pattern','since','until','domain','context'},'查询参数无效')
        op=spec.get('op')
        checked(op in OPS,'未知查询操作')
        if op=='profile':
            return self.profile()
        offset=spec.get('offset',0)
        limit=spec.get('limit',6)
        checked(type(offset)==int and 0<=offset<=400000 and type(limit)==int and 1<=limit<=24,'分页范围无效')
        term=spec.get('term','')
        checked(isinstance(term,str) and len(term)<=80 and '\0' not in term,'查询词过长')
        term=term.strip()
        terms=spec.get('terms',[term] if term else [])
        checked(isinstance(terms,list) and len(terms)<=6 and all(isinstance(v,str) and v.strip() and len(v)<=80
                and '\0' not in v for v in terms) and not (term and 'terms' in spec),'最多提供六个非空检索词')
        terms=list(dict.fromkeys(v.strip() for v in terms))
        code=spec.get('code')
        if op=='material':
            checked(code in self.parts,'资料不在当前委托')
            name,text=self.parts[code]
            if term:
                offset=text.casefold().find(term.casefold())
                if offset<0:
                    return dict(code=code,found=False)
                offset=max(0,offset-120)
            return dict(code=code,name=name,offset=offset,text=text[offset:offset+1200],length=len(text))
        if op in ('read','trace','compare','counterexamples'):
            checked(isinstance(code,str) and code in self.rows,'编号不在当前委托')
            r=self.rows[code]
            if op=='read':
                return dict(rows=[self.example(code,4096,offset=offset)])
            if op=='trace':
                refs=self.answers[code]['refs']
                return dict(code=code,total=len(refs),links=[{k:x.get(k) for k in ('url','domain','title','via','depth','start')} for x in refs[offset:offset+limit]],
                            checks=[{k:x.get(k) for k in ('fact','result','text')} for x in self.s.get('journal',[])
                                    if x['kind']=='audit' and x['answer']==self.answers[code]['id']][-6:])
            checked(r in self.base,'补问与追问不进入基线比较')
            rows=[x for x in self.base if x['qid']==r['qid']]
            if op=='counterexamples':
                rows=[x for x in self.base if x['kind']==r['kind'] and x['named']==r['named'] and
                      (x['literal']!=r['literal'] or (x['valid'] and r['valid'] and x['label']!=r['label']))]
                rows.sort(key=lambda x:(x['qid']!=r['qid'],x['topic']!=r['topic'],x['platform']!=r['platform']))
            return dict(total=len(rows),rows=[self.example(x['code']) for x in rows[offset:offset+limit]])
        where=spec.get('where',{})
        checked(isinstance(where,dict) and set(where)<=set(FIELDS),'筛选字段无效')
        parts=[]
        args=[]
        for k,v in where.items():
            values=v if isinstance(v,list) else [v]
            checked(1<=len(values)<=100 and (k!='kind' or len(values)==1),'请分开查询首答和复测')
            for value in values:
                checked((k in FLAGS and type(value) in (int,bool) and value in (0,1)) or
                        (k not in FLAGS and isinstance(value,str) and len(value)<=180),'筛选值无效')
            parts.append(k+' IN ('+','.join('?' for _ in values)+')')
            args.extend(values)
        for k,expr in [('since','day>=?'),('until','day<=?')]:
            if spec.get(k):
                parts.append(expr+" AND day<>''")
                args.append(date.fromisoformat(spec[k]).isoformat())
        if spec.get('since') and spec.get('until'):
            checked(spec['since']<=spec['until'],'起始日期晚于截止日期')
        if spec.get('domain'):
            d=spec['domain']
            checked(isinstance(d,str) and len(d)<=200,'域名无效')
            parts.append('code IN (SELECT code FROM sources WHERE domain=?)')
            args.append(d.strip().casefold())
        if op=='aggregate' and 'kind' not in where:
            parts.append("kind='collect'")
        field=spec.get('field','body')
        checked(field in ('question','body'),'搜索范围无效')
        join=spec.get('match','any')
        checked(join in ('any','all'),'关键词模式无效')
        distance=spec.get('near')
        checked(distance is None or (type(distance)==int and 0<=distance<=2000 and len(terms)>1),'邻近匹配需要至少两个词，距离为 0 至 2000')
        negative=grep_tools.terms(spec.get('exclude',[]))
        for excluded in negative:
            parts.append('instr(fold('+field+'),?)=0')
            args.append(excluded)
        if op=='search':
            checked(terms or spec.get('pattern'),'请输入查询词')
        if terms:
            clauses=[]
            for word in terms:
                clause=''
                if self.fts and len(word)>=3 and all(ch.isascii() or '\u3400'<=ch<='\u9fff' for ch in word):
                    clause='rowid IN (SELECT rowid FROM ft WHERE ft MATCH ?) AND '
                    args.append(field+' : "'+word.replace('"','""')+'"')
                clauses.append('('+clause+'instr(fold('+field+'),?)>0)')
                args.append(word.casefold())
            parts.append('('+(' AND ' if join=='all' or distance is not None else ' OR ').join(clauses)+')')
        sql=' FROM obs'+(' WHERE '+' AND '.join(parts) if parts else '')
        pattern=spec.get('pattern')
        matches={}
        if pattern or distance is not None:
            subset=dict(self.c.execute('SELECT code,'+field+sql,args).fetchall())
            if distance is not None:
                for k,t in subset.items():
                    pos=grep_tools.near(t.casefold(),[w.casefold() for w in terms],distance)
                    if pos is not None:
                        matches[k]=[pos,1]
                subset={k:subset[k] for k in matches}
            if pattern:
                matches=grep_tools.regex_matches(pattern,subset)
            sql=' FROM obs WHERE code IN ('+(','.join('?' for _ in matches) or 'NULL')+')'
            args=list(matches)
        context=spec.get('context',240)
        checked(type(context)==int and 60<=context<=1200,'上下文长度应为 60 至 1200')

        total=self.c.execute('SELECT count(*)'+sql,args).fetchone()[0]
        if op=='aggregate':
            group=spec.get('group',['platform'])
            checked(isinstance(group,list) and 1<=len(group)<=3 and all(k in FIELDS for k in group)
                    and len(set(group))==len(group),'分组字段无效')
            cols=','.join(group)
            rows=self.c.execute('SELECT '+cols+',count(*) n,count(distinct qid) questions,sum(valid) judged,sum(literal) fullName,'
                "sum(case when valid and label='明确推荐' then 1 else 0 end) recommended"+sql+' GROUP BY '+cols+
                ' ORDER BY n DESC,'+cols+' LIMIT 40 OFFSET ?',args+[offset]).fetchall()
            groups=[dict(x) for x in rows]
            for row in groups:
                if not row['judged']:
                    row['recommended']=None
            included=sum(r['n'] for r in groups)
            return dict(kind=where.get('kind','collect'),total=total,groups=groups,excerpt=offset>0 or included<total)
        ids=[x[0] for x in self.c.execute('SELECT code'+sql+' ORDER BY rowid LIMIT ? OFFSET ?',args+[limit,offset])]
        def excerpt(k):
            text=(self.answers[k]['answer'] if field=='body' else self.rows[k]['question']).casefold()
            offsets=[text.find(w.casefold()) for w in terms if w.casefold() in text]
            pos=matches[k][0] if k in matches else min(offsets,default=-1)
            start=max(0,pos-context//3) if field=='body' and pos>=0 else None
            row=self.example(k,context,offset=start)
            row.update(position=pos,counts={w:text.count(w.casefold()) for w in terms})
            if pattern:
                row['regexCount']=matches[k][1]
            return row
        stats={}
        if terms:
            for w in terms:
                value=w.casefold()
                hits,docs=self.c.execute('SELECT sum((length(fold('+field+'))-length(replace(fold('+field+'),?,\'\')))/length(?)),sum(instr(fold('+field+'),?)>0)'+sql,[value,value,value]+args).fetchone()
                stats[w]=dict(count=hits or 0,documents=docs or 0)
        return dict(total=total,stats=stats,regexCount=sum(x[1] for x in matches.values()) if pattern else None,
                    rows=[self.rows[k] if op=='index' else excerpt(k) for k in ids])
