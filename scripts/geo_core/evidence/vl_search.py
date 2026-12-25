"""Bailian retrieval. One provider request per job. Versioned, private per-stage document cache."""
from collections import Counter
from math import sqrt,log,isfinite
from time import perf_counter
import re
import struct
import base64
from ..study import checked,digest
from ..reports.publication import codes

EMBED='qwen3-vl-embedding'
RANK='qwen3-vl-rerank'
DIM=1024
TOP=20
INSTRUCTION='Given a Chinese search query, retrieve relevant answers that address the intent, including synonyms and contrasting opinions.'
SCHEMA="""CREATE TABLE IF NOT EXISTS geo_vectors(
 project_id TEXT NOT NULL, fingerprint TEXT NOT NULL, vector BLOB NOT NULL, PRIMARY KEY(project_id,fingerprint))"""
PATH={EMBED:'embeddings/multimodal-embedding/multimodal-embedding',RANK:'rerank/text-rerank/text-rerank'}


def request(g,model,data,params,audit):
    checked(g.DASHSCOPE_KEY,'请配置百炼密钥')
    url=g.DASHSCOPE_MODEL_BASE+'/api/v1/services/'+PATH[model]
    start=perf_counter()
    try:
        r=g.provider_post(url,g.DASHSCOPE_KEY,dict(model=model,input=data,parameters=params),timeout=75)
    except Exception as e:
        status=re.match(r'HTTP \d{3}',str(e))
        raise ValueError('百炼请求失败 '+(status.group() if status else type(e).__name__)) from None
    finally:
        audit['ms']=round(1000*(perf_counter()-start),2)
    usage=r.get('usage',{})
    tokens=int(usage.get('total_tokens',usage.get('input_tokens',0)))
    images=int(usage.get('image_tokens',0))
    audit.update(model=model,usage=usage,requestId=r.get('request_id',''),tokens=tokens,
                 yuan=round(((tokens-images)*0.7+images*1.8 if model==EMBED else tokens*0.5)/1e6,8))
    return checked(r.get('output'),'百炼未返回结果')


def item(value):
    if isinstance(value,dict):
        checked(set(value)=={'image'} and isinstance(value['image'],str) and
                value['image'].startswith(('data:image/jpeg;base64,','data:image/png;base64,','data:image/webp;base64,')),
                '只支持本地图片内容')
        return value
    checked(isinstance(value,str) and value.strip(),'空文本')
    return {'text':value}


def embed(g,values,audit,query=False):
    checked(1<=len(values)<=20,'向量批次大小不符')
    params={'dimension':DIM}
    if query:
        params['instruct']=INSTRUCTION
    result=request(g,EMBED,dict(contents=[item(t) for t in values]),params,audit)
    rows=sorted(result.get('embeddings',[]),key=lambda r:r['index'])
    checked([x['index'] for x in rows]==list(range(len(values))),'向量顺序或条数不符')
    out=[]
    for row in rows:
        v=row['embedding']
        norm=sqrt(sum(x*x for x in v))
        checked(len(v)==DIM and isfinite(norm) and norm>0,'向量维度或长度异常')
        out.append([x/norm for x in v])
    return out


def rerank(g,query,docs,order,audit):
    pool=order[:TOP]
    checked(pool and len(set(pool))==len(pool),'候选为空或重复')
    result=request(g,RANK,dict(query=item(query),documents=[item(docs[k][:3600] if isinstance(docs[k],str) else docs[k])
                                                           for k in pool]),dict(top_n=len(pool),return_documents=False),audit)
    rows=result.get('results',[])
    checked(sorted(x['index'] for x in rows)==list(range(len(pool))) and all(isfinite(x['relevance_score']) for x in rows),
            '重排结果与候选不符')
    return [pool[x['index']] for x in sorted(rows,key=lambda x:-x['relevance_score'])]


def documents(s):
    return {code:s['answers'][k]['answer'] for k,code in codes(s).items()
            if s['answers'][k]['kind'] in ('collect','repeat')}


def fingerprint(t):
    return digest([EMBED,DIM,'body-v1',t])


def cache(c,sid,docs):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='geo_vectors'").fetchone():
        return {}
    found={}
    for k,t in docs.items():
        row=c.execute('SELECT vector FROM geo_vectors WHERE project_id=? AND fingerprint=?',(sid,fingerprint(t))).fetchone()
        if row and len(row[0])==4*DIM:
            found[k]=row[0]
    return found


def save(c,sid,docs,vectors):
    checked(len(docs)==len(vectors),'向量未收齐')
    c.execute(SCHEMA)
    c.executemany('INSERT OR REPLACE INTO geo_vectors VALUES (?,?,?)',
                  [(sid,fingerprint(t),struct.pack('<%df'%DIM,*v)) for t,v in zip(docs,vectors)])


def batches(docs,existing):
    result=[]
    group=[]
    size=0
    seen=set()
    for k,t in docs.items():
        if k in existing or t in seen:
            continue
        seen.add(t)
        checked(0<len(t)<=12000,'单条超出向量预算，请先分段')
        if len(group)>=20 or size+len(t)>13500:
            result.append(group)
            group=[]
            size=0
        group.append(k)
        size+=len(t)
    if group:
        result.append(group)
    return result


def grams(t):
    # Chinese character bigrams plus alphanumeric words, no external dictionary.
    for w in re.findall(r'[\u3400-\u9fff]+|[a-z0-9]+',t.casefold()):
        if len(w)==1 or w.isascii():
            yield w
        else:
            for i in range(len(w)-1):
                yield w[i:i+2]


class Corpus:
    def __init__(self,docs,blobs):
        checked(docs and docs.keys()<=blobs.keys(),'请先更新委托的向量索引')
        self.docs=docs
        self.vectors={k:struct.unpack('<%df'%DIM,blobs[k]) for k in docs}
        self.tf={k:Counter(grams(t)) for k,t in docs.items()}
        self.df=Counter(term for counts in self.tf.values() for term in counts)
        lengths={k:sum(v.values()) for k,v in self.tf.items()}
        avg=max(1,sum(lengths.values())/len(lengths))
        self.penalty={k:1.2*(.25+.75*n/avg) for k,n in lengths.items()}

    def lexical(self,query):
        weights={t:log((len(self.docs)+1)/(self.df[t]+.5)) for t in set(grams(query))}
        score={k:sum(w*2.2*tf[t]/(tf[t]+self.penalty[k]) for t,w in weights.items() if t in tf)
               for k,tf in self.tf.items()}
        return sorted((k for k in score if score[k]>0),key=lambda k:(-score[k],k))

    def dense(self,vector):
        checked(len(vector)==DIM,'查询向量不符')
        return sorted(self.docs,key=lambda k:(-sum(x*y for x,y in zip(vector,self.vectors[k])),k))


def fuse(lexical,dense):
    score=Counter()
    for order in (lexical,dense):
        for n,k in enumerate(order[:40],1):
            score[k]+=1/(20+n)
    return sorted(score,key=lambda k:(-score[k],k))


JOBS=('geoIndex','geoVector','geoRerank')


# Only standard launches need a reservation before the answers exist.
INDEX_RESERVE=24


def default(g,s):
    return 'rerank' if s['mode']=='live' and getattr(g,'DASHSCOPE_KEY','') else 'off'


def index_jobs(w,c,s):
    docs=documents(s)
    return [w.make('geoIndex',codes=group,model=EMBED,seal=digest([docs[x] for x in group]))
            for group in batches(docs,cache(c,s['id'],docs))]


def status(c,g,s):
    docs=documents(s)
    existing=cache(c,s['id'],docs)
    warning=''
    try:
        cost=len(batches(docs,existing))
    except ValueError as e:
        warning=str(e)
        cost=0
    return dict(total=len(docs),indexed=len(existing),batches=cost,warning=warning,
                enabled=default(g,s)!='off',default='off' if warning else default(g,s),reserve=INDEX_RESERVE)


def remaining(plan,mode):
    if mode=='off':
        return []
    checked(mode in ('dense','hybrid','rerank'),'检索模式无效')
    state=plan.get('retrieval',{})
    if state.get('method')!=mode:
        state={}
    if state.get('final'):
        return []
    return ([] if state.get('pool') else ['geoVector'])+(['geoRerank'] if mode=='rerank' else [])


def jobs(w,plan,mode,**kw):
    return [w.make(k,model=RANK if k=='geoRerank' else EMBED,method=mode,**kw) for k in remaining(plan,mode)]


def selection(s,spec):
    from .evidence_store import Store
    checked(isinstance(spec,dict) and set(spec)<={'where','since','until','domain'},'语义检索只接受结构化条件')
    checked(isinstance(spec.get('where'),dict),'请选择检索范围')
    kind=spec['where'].get('kind')
    checked(kind in ('collect','repeat'),'请单独选择首答或复测')
    result=[]
    with Store(s) as store:
        while True:
            page=store.query(dict(spec,op='index',offset=len(result),limit=24))
            result.extend(x['code'] for x in page['rows'])
            if len(result)>=page['total']:
                break
    return checked(result,'筛选后没有可用原答')


def image_query(g,p,name):
    checked(isinstance(name,str) and name and g.source_kind(name)=='image','请从当前项目选择图片')
    f=g.source_file(p,name)
    checked(f.is_file() and f.stat().st_size<=8*1024*1024,'图片不存在或超过 8MB')
    raw=f.read_bytes()
    mime=('png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'jpeg' if raw.startswith(b'\xff\xd8\xff')
          else 'webp' if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP' else '')
    checked(mime,'图片格式限 PNG、JPEG、WebP')
    return {'image':'data:image/'+mime+';base64,'+base64.b64encode(raw).decode()}


def change(w,c,s,b,project=None):
    checked(getattr(w.G,'DASHSCOPE_KEY','') and s['mode']=='live','百炼不可用')
    docs=documents(s)
    if b['action']=='geoIndex':
        tasks=index_jobs(w,c,s)
    else:
        existing=cache(c,s['id'],docs)
        image=b.get('image')
        if image:
            checked(project and w.marker(project)==s['project'],'项目已变化')
            img=image_query(w.G,project,image)
        q='图片 · '+image if image else b.get('query')
        checked(isinstance(q,str) and 1<=len(q.strip())<=200,'请输入不超过两百字的检索问题')
        mode=b.get('method')
        checked(not image or mode in ('dense','rerank'),'图片请选择向量检索或重排')
        selected=selection(s,b.get('scope',{}))
        checked(set(selected)<=existing.keys(),'请先更新索引')
        key=w.uid('search')
        tasks=jobs(w,{},mode,search=key)
        s['geoSearch']=dict(id=key,method=mode,semanticQuery=q.strip(),codes=selected,scope=b['scope'],
                            seal=digest([docs[x] for x in selected]))
        if image:
            s['geoSearch'].update(image=image,projectName=project.name,imageHash=digest(img))
    checked(tasks and type(b.get('calls'))==int and len(tasks)==b.get('calls'),'检索范围已变化，请刷新确认次数')
    w.authorize(s,b,tasks)


def plan_for(s,j):
    if j.get('press'):
        return s.get('pressDrafts',{}).get(j['press'],{}).get('plan',{})
    if j.get('search'):
        x=s.get('geoSearch',{})
        return x if x.get('id')==j['search'] else {}
    if 'book' in j:
        return s.get('geoDrafts',{}).get(j['run']+j['book'],{}).get('plan',{})
    return s.get('geoPending',{}).get(j['run'],{}).get('plans',{}).get(j['slot'],{})


def blocked(s,j):
    if j['kind']=='geoIndex':
        return False
    p=plan_for(s,j)
    return not p or (j['kind']=='geoRerank' and not p.get('retrieval',{}).get('pool'))


def execute(w,s,j,audit):
    docs=documents(s)
    if j['kind']=='geoIndex':
        texts=[docs[x] for x in j['codes']]
        checked(digest(texts)==j['seal'],'原答发生变化')
        return embed(w.G,texts,audit)
    p=plan_for(s,j)
    if j.get('search'):
        checked(digest([docs[x] for x in p['codes']])==p['seal'],'检索范围变化')
        docs={k:docs[k] for k in p['codes']}
    else:
        from ..research.inquiry import fingerprint as stamp
        checked(stamp(s)==p['hash'],'研究资料变化，请重新运行')
        docs={code:docs[code] for k,code in codes(s).items() if s['answers'][k]['kind']=='collect'}
    q=p.get('semanticQuery') or next(iter(p['plans'].values()))['hypothesis'][:160]
    if p.get('image'):
        project=w.G.project_dir(p['projectName'])
        checked(w.marker(project)==s['project'],'项目范围已变化')
        q=image_query(w.G,project,p['image'])
        checked(digest(q)==p['imageHash'],'图片已变化')
    if j['kind']=='geoVector':
        with w.db() as c:
            corpus=Corpus(docs,cache(c,s['id'],docs))
        vector=embed(w.G,[q],audit,True)[0]
        dense=corpus.dense(vector)
        order=dense if p.get('image') or j['method']=='dense' else fuse(corpus.lexical(q),dense)
        result=dict(method=j['method'],image=bool(p.get('image')),query=p.get('semanticQuery') or q,size=len(docs),pool=order[:TOP],fees=[audit['yuan']],latency=[audit['ms']])
        if j['method']!='rerank':
            result['final']=order[:10]
        return result
    old=p['retrieval']
    ranked=rerank(w.G,q,docs,old['pool'],audit)
    return dict(old,final=ranked[:10],fees=old['fees']+[audit['yuan']],latency=old['latency']+[audit['ms']])


def merge(c,s,j,result):
    if j['kind']=='geoIndex':
        docs=documents(s)
        save(c,s['id'],[docs[x] for x in j['codes']],result)
    else:
        plan_for(s,j)['retrieval']=result
