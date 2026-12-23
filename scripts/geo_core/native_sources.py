"""Read only the public tool envelope. Never retain reasoning, request headers or raw provider bodies."""
import hashlib
import re
from urllib.parse import urlsplit

DS='deepseek_server_tool'
QW='dashscope_responses_web_search'
APP='doubao_app.ai_search'
WEB='ark_web_search_options'

def domains(text):
    return sorted(set(x.lower().removeprefix('www.') for x in re.findall(
        r'(?i)\bprefer:([a-z0-9.-]+\.[a-z]{2,})',text)))

def items(x):
    return [t for t in x if isinstance(t,dict)] if isinstance(x,list) else []

def obj(x):
    return x if isinstance(x,dict) else {}

def strings(x):
    return [x] if isinstance(x,str) and x else [t for t in x if isinstance(t,str) and t] if isinstance(x,list) else []

def counts(data):
    # Intent counters and billable requests have different meanings.
    paths=('tool_usage.web_search.num_requests','tool_usage.web_search.count',
           'usage.tool_usage.web_search','usage.tool_usage.doubao_app',
           'usage.tool_usage_details.doubao_app.ai_search','usage.server_tool_use.tool_search',
           'usage.server_tool_use.tool_fetch','usage.web_search_requests','usage.tools.web_search.count',
           'usage.tools.web_search.num_requests','usage.tool_usage.web_search.num_requests')
    out={}
    for path in paths:
        value=data
        for k in path.split('.'):
            value=obj(value).get(k)
        if type(value)==int and value>=0:
            out[path]=value
    return out

def diagnosis(provider,payload,data,query,trace,refs,omitted,types):
    prompt=payload.get('input')
    if not isinstance(prompt,str):
        prompt='\n'.join(str(m.get('content','')) for m in items(payload.get('messages')))
    submitted=domains(prompt)
    returned=sorted({h for step in trace for q in step['args']['queries'] for h in domains(q)})
    usage=counts(data)
    success=sum(t['ok'] for t in trace)
    cited=sum(r['depth']=='cited' for r in refs)
    retrieved=sum(bool(r.get('retrieval')) for r in refs)
    located=sum(bool(r.get('spans')) for r in refs)
    requested=any(n for k,n in usage.items() if k.endswith(('num_requests','tool_search','web_search_requests','.web_search')))
    status=('有检索轨迹' if success else '仅有检索候选' if retrieved else '仅有搜索计次' if requested else
            '仅有平台引用' if cited else '调用未完成' if trace else '未见搜索记录')
    return dict(version=1,provider=provider,requestModel=payload.get('model',''),responseModel=data.get('model',''),
        inputHash=hashlib.sha256(prompt.encode()).hexdigest(),unchanged=query==prompt,
        tools=[x.get('type') for x in items(payload.get('tools'))],
        effort=obj(payload.get('reasoning')).get('effort',''),
        returnedEffort=obj(data.get('reasoning')).get('effort',''),
        thinking=(obj(payload.get('reasoning')).get('effort') or ('关闭' if payload.get('enable_thinking') is False or obj(payload.get('thinking')).get('type')=='disabled'
                  else '开启' if payload.get('enable_thinking') is True or obj(payload.get('thinking')).get('type')=='enabled' else '平台默认')),
        toolChoice=payload.get('tool_choice','平台默认'),status=status,outputTypes=sorted(types),
        completed=success,failed=len(trace)-success,counts=usage,cited=cited,retrieved=retrieved,located=located,
        spans=sum(len(x.get('spans',[])) for x in refs),omitted=omitted,
        inputPrefer=submitted,returnedPrefer=returned,providerPrefer=sorted(set(returned)-set(submitted)))

def parse(provider,payload,data,query):
    text_parts,steps,annotations,candidates=[],[],[],[]
    length=0
    types=set()
    omitted=0
    empty=0
    def process_text(t,ann=None):
        nonlocal length
        if not isinstance(t,str) or not t:
            return
        offset=length+bool(text_parts)
        text_parts.append(t)
        length=offset+len(t)
        for a in items(ann):
            if a.get('type') not in (None,'url_citation'):
                continue
            c=obj(a.get('url_citation')) or a
            annotations.append((c,offset,len(t)))

    def record(action,step,kind,sources):
        calls=strings(action.get('queries')) or strings(action.get('query'))
        status=step.get('status','completed')
        ok=status in ('completed','success','succeeded')
        sources=items(sources)
        args=dict(queries=calls,results=len(sources))
        if isinstance(action.get('url'),str):
            args['url']=action['url']
        steps.append(dict(name=kind,op=action.get('type','search'),status=status,ok=ok,ms=0,args=args,
                         summary=(' / '.join(calls) or str(action.get('url','')))[:200]))
        if ok:
            for n,source in enumerate(sources,1):
                candidates.append((source,len(steps),n))

    truncated=data.get('status')=='incomplete'
    if provider==DS:
        choice=(items(data.get('choices')) or [{}])[0]
        msg=obj(choice.get('message'))
        process_text(msg.get('content'),msg.get('annotations'))
        truncated=choice.get('finish_reason')=='length'
        types.add('message')
        for turn in items(msg.get('server_tool_calls')):
            for call in items(turn.get('calls')):
                action=obj(call.get('action'))
                types.add('server_tool_calls')
                record(action,call,call.get('type','web_search'),call.get('sources') or action.get('sources'))
    else:
        for part in items(data.get('output')):
            kind=part.get('type')
            if kind=='doubao_app_call' and provider==APP and part.get('feature')=='ai_search':
                if part.get('status')!='completed':
                    raise RuntimeError('豆包助手联网调用未完成，请核对调用记录')
                for block in items(part.get('blocks')):
                    typ=block.get('type')
                    if typ=='output_text':
                        types.add(typ)
                        process_text(block.get('text'),block.get('annotations'))
                    elif typ=='search':
                        types.add(typ)
                        cards=[obj(row.get('text_card')) or row for row in items(block.get('results'))]
                        record(block,block,APP,cards)
            elif kind=='web_search_call' and provider!=APP:
                types.add(kind)
                action=obj(part.get('action'))
                record(action,part,'web_search',action.get('sources') or part.get('sources'))
            elif kind=='message' and provider!=APP:
                types.add(kind)
                for block in items(part.get('content')):
                    if block.get('type') in (None,'output_text','text'):
                        process_text(block.get('text'),block.get('annotations'))
    raw='\n'.join(text_parts)
    answer=raw.strip()
    shift=len(raw)-len(raw.lstrip())
    if provider==APP and (not answer or data.get('status') not in ('completed','incomplete')):
        raise RuntimeError('豆包助手未返回有效的 ai_search 回答，未切换搜索渠道')

    index={}
    def source(row):
        nonlocal omitted,empty
        u=str(row.get('url') or '').strip()
        if not u:
            empty+=1
            return None
        try:
            if len(u)>4096 or not u.startswith(('https://','http://')) or not urlsplit(u).hostname or re.search(r'[\s\\\x00-\x1f]',u):
                raise ValueError()
        except ValueError:
            omitted+=1
            return None
        if len(index)>=500 and u not in index:
            omitted+=1
            return None
        result=index.setdefault(u,dict(url=u,title='',depth='retrieved',start=-1))
        if not result['title']:
            result['title']=str(row.get('title') or '')[:180]
        return result

    # Always admit annotations first; a URL can be searched, cited repeatedly and printed.
    for row,offset,size in annotations:
        z=source(row)
        if z is None:
            continue
        z['depth']='cited'
        a,b=row.get('start_index'),row.get('end_index')
        if type(a)!=int or not 0<=a<size:
            continue
        start=offset+a-shift
        if b is None:
            if z['start']<0 and 0<=start<len(answer):
                z['start']=start
            continue
        if type(b)!=int or not a<b<=size:
            continue
        span=[max(start,0),min(len(answer),offset+b-shift)]
        if span[0]<span[1] and span not in z.setdefault('spans',[]):
            z['spans'].append(span)
            z['start']=z['spans'][0][0]
    for row,step,rank in candidates:
        z=source(row)
        if z is not None:
            z.setdefault('retrieval',[]).append([step,rank])
            if row.get('snippet') and not z.get('snippet'):
                z['snippet']=str(row['snippet'])[:240]
    refs=list(index.values())
    obs=diagnosis(provider,payload,data,query,steps,refs,omitted,types)
    obs['emptyCards']=empty
    return dict(answer=answer,trace=steps,toolCalls=len(steps),nativeCitations=refs,usage=data.get('usage') or {},
                truncated=truncated,numbers={},searched=[],fetched=[],reads=[],native=provider,observation=obs)
