"""Freeze observation IDs for each analysis. A selection never edits its underlying evidence."""
from copy import deepcopy
from ..study import dump, digest, checked, now, named
from ..reports import publication
from ..capture import positions

ROLES=('primary','control','supplement')
SCOPED=('planCopy','researchTask','strategyRun','snapshotCreate','geoRun','geoProbe','geoResume','geoIndex','geoSearch',
        'report','brandStudy','researchDecision','review','demandHandoff')


def scoped(action):
    return action in SCOPED or action.startswith(('board','delivery','lab','ed','demand','recall','source','compete','strategy','press','feature')) and action!='label'


def define(s,b):
    selected=b.get('batches',{})
    valid={m['id'] for m in s['manifests'] if m.get('started')}
    checked(isinstance(selected,dict) and set(selected)<=valid and set(selected.values())<=set(ROLES),'请核对所选批次')
    models=b.get('platforms',s['models'])
    checked(isinstance(models,list) and set(models)<=set(s['models']),'请选择项目平台')
    start,end=b.get('since',''),b.get('until','')
    checked(all(isinstance(x,str) and len(x)<=10 for x in (start,end)),'核对起止时间')
    checked(not start or not end or start<=end,'日期顺序无效')
    days={m['id']:m['started'][:10] for m in s['manifests'] if m.get('started')}
    grid=positions.schedule(s,selected,models,start,end)
    groups={k:[] for k in ROLES}
    for k,a in s['answers'].items():
        day=days.get(a.get('batchId'),a['at'][:10])
        role=selected.get(a.get('batchId'))
        if role and a['model'] in models and (not start or day>=start) and (not end or day<=end):
            groups[role].append(k)
    checked(any(s['answers'][k]['kind']=='collect' for k in groups['primary']),'主样本至少需一份首答')
    source=next(m for m in s['manifests'] if selected.get(m['id'])=='primary')
    profile=source.get('profileRev',s['profileRev']) if b.get('originalProfile') else s['profileRev']
    label=str(b.get('business') or '').strip()[:100]
    name=str(b.get('name') or '研究范围').strip()[:80]
    enterprise=s.get('_profiles',{}).get(profile,s)
    business=digest([enterprise['brand'],label or [selected,sorted(models),start,end]])[:24]
    members=[k for role in ROLES for k in groups[role]]
    annotations={k:s['_annotationIndex'][k] for k in members}
    protocols={k:s['answers'][k].get('protocol') for k in members}
    seal=digest([selected,groups,grid,sorted(models),start,end,business,profile,annotations,protocols,name])
    return dict(id='scope-'+seal[:24],seal=seal,at=now(),name=name,profile=profile,originalProfile=bool(b.get('originalProfile')),
                business=label,businessKey=business,annotations=annotations,protocols=protocols,
                groups=groups,positions=grid,batches=selected,platforms=models,since=start,until=end)


def select(c,s,b):
    row=define(s,b) if not b.get('use') else next((x for x in s.get('selections',[]) if x['id']==b['use']),None)
    checked(row,'范围不存在')
    if not any(x['id']==row['id'] for x in s.setdefault('selections',[])):
        s['selections'].append(row)
        c.execute('INSERT INTO selections VALUES(?,?,?,?)',(s['id'],row['id'],row['at'],dump(row)))
    s['activeScope']=row['id']


def request(s,key):
    if key:
        checked(any(x['id']==key for x in s.get('selections',[])),'证据范围不属于本项目')
    s['activeScope']=key or ''


def current(s):
    if s.get('activeScope'):
        saved=next((x for x in s.get('selections',[]) if x['id']==s['activeScope']),None)
        if saved:
            return saved
        grant=next((g for g in reversed(s['grants']) if g.get('selection')==s['activeScope']),{})
        ids=grant.get('evidence',[])
        if ids:
            batches={s['answers'][k]['batchId']:'primary' for k in ids}
            candidate=define(s,dict(batches=batches))
            checked(candidate['id']==s['activeScope'] and candidate['groups']['primary']==ids,'需核对任务样本，不能自动扩大研究范围')
            return candidate
        raise ValueError('任务所用的证据范围不可用')
    last=next((m for m in reversed(s['manifests']) if positions.complete(s,m)),None)
    if last:
        return define(s,dict(name='最近一次主采集',originalProfile=True,batches={last['id']:'primary'}))


def changes(s,sel):
    marks=[k for k,v in sel.get('annotations',{}).items() if s['_annotationIndex'].get(k)!=v]
    return dict(marks=marks,profile=sel.get('profile',s['profileRev'])!=s['profileRev'],
                additions=[k for k,v in s['answers'].items() if v.get('batchId') in sel['batches'] and
                           k not in sel.get('annotations',{}) and v['model'] in sel['platforms']])


def snapshot(s,sel,k):
    from ..project_store import MARKS
    a=s['answers'][k]
    n=sel.get('annotations',{}).get(k)
    if n is None:
        return dict(a)
    marks=s['_annotations'].get(k+'/'+str(n))
    checked(marks is not None,'缺少判读版本，不能替换为当前判读')
    return dict({f:v for f,v in a.items() if f not in MARKS},**deepcopy(marks))


def board_scope(s,sel):
    key=(sel or {}).get('businessKey') or (sel or {}).get('id') or 'profile-'+str(s['profileRev'])
    s['_business']=key
    b=s.get('blackboard')
    if b:
        if not b.get('branch') and not b.get('branches'):
            b['branch']=key
        if b.get('branch')!=key:
            for field in ('heads','locks','gates'):
                b[field]=dict(b.get('branches',{}).get(key,{}).get(field,{}))
            b['branch']=key


def counts(s,sel):
    result={}
    for role,ids in sel['groups'].items():
        rows=[snapshot(s,sel,k) for k in ids]
        first=[a for a in rows if a['kind']=='collect']
        result[role]=dict(first=len(first),cited=sum(bool(a['refs']) for a in first),
                          reviewed=sum(a['reviewed'] for a in first),other=len(rows)-len(first))
    if sel.get('positions'):
        row=result['primary']
        row['planned']=len(sel['positions'])
        row['missing']=row['planned']-row['first']
    return result


def focus(s):
    if not s.get('v6') or '_original' in s:
        return
    sel=current(s)
    board_scope(s,sel)
    if not sel:
        if s['answers']:
            s['_original']={k:s[k] for k in ('answers','manifests','pool')}
            s.update(answers={},manifests=[])
        return
    s['_original']={k:s[k] for k in ('answers','manifests','pool')}
    s['_codes']=publication.codes(s)
    s['_scope']=sel
    s['answers']={k:snapshot(s,sel,k) for k in sel['groups']['primary']}
    profile=sel.get('profile',s['profileRev'])
    if profile!=s['profileRev']:
        old=checked(s.get('_profiles',{}).get(profile),'找不到历史品牌版本')
        s['_original'].update({k:s.get(k) for k in old})
        s.update({k:deepcopy(v) if v is not None else ([] if k in ('aliases','sourceCopies') else '') for k,v in old.items()})
        if 'material' in s:
            s['_original']['material']=s['material']
            s['material']='\n'.join(x['text'] for x in s.get('sourceCopies',[]))
        s['profileRev']=profile
    batches=[m for m in s['manifests'] if sel['batches'].get(m['id'])=='primary']
    grid=sel.get('positions') or positions.schedule(s,sel['batches'],sel['platforms'],sel.get('since',''),sel.get('until',''))
    allowed={(mid,qid) for mid,qid,_ in grid}
    rows=[]
    by={}
    for m in batches:
        for q in m['rows']:
            if (m['id'],q['id']) not in allowed:
                continue
            # A new simulation can reuse a short label. Keep each wave distinct.
            key=q['id'] if len(batches)==1 else m['id'][-8:]+'-'+q['id']
            by[(m['id'],q['id'])]=key
            row=dict(q,id=key)
            if m.get('profileRev')!=s['profileRev']:
                row['named']=named(s,q['text'])
            rows.append(row)
    if len(batches)>1:
        s['answers']={k:dict(a,qid=by[(a['batchId'],a['qid'])]) for k,a in s['answers'].items()}
    s['manifests']=[dict(batches[-1],id=sel['id'],rows=rows,models=list(dict.fromkeys(x[2] for x in grid)),
                         calls=len(grid),inputs=list(sel['groups']['primary']))]
    frozen=s['manifests'][0]
    universe=frozen.pop('sourcePool',None)
    if len(batches)>1:
        frozen.update(simulation=None,mixed=True)
    elif frozen.get('simulation'):
        if universe is None and frozen.get('poolRevision')==s['working']:
            universe={k:s[k] for k in ('raw','pool','signals')}
        s['_sourcePool']=universe or {}
    if sel.get('since') or sel.get('until') or set(sel.get('platforms',s['models']))!=set(s['models']):
        frozen.update(filtered=True)
    for key in ('qwenSearch','arkSearch'):
        if len({m.get(key) for m in batches})>1:
            frozen[key]='mixed'
    frozen['matrix']={}
    for mid,qid,model in grid:
        frozen['matrix'].setdefault(by[mid,qid],[]).append(model)
    s['pool']=rows


def restore(s):
    if '_original' not in s:
        return
    old=s.pop('_original')
    for k,a in s['answers'].items():
        from ..project_store import MARKS
        n=s.get('_scope',{}).get('annotations',{}).get(k)
        if n and n!=s.get('_annotationIndex',{}).get(k):
            continue
        for f in MARKS:
            if f in a:
                old['answers'][k][f]=a[f]
            else:
                old['answers'][k].pop(f,None)
    old['manifests'].extend(s['manifests'][1:])
    s.update(old)
    s.pop('_codes',None)
    s.pop('_scope',None)
    s.pop('_sourcePool',None)


def register(s):
    if not s.get('v6'):
        return
    sel=s.get('_scope')
    b=s.get('blackboard')
    if b and s.get('_business'):
        b['branch']=s['_business']
        b.setdefault('branches',{})[s['_business']]={k:deepcopy(b[k]) for k in ('heads','locks','gates')}
    for v in s.get('blackboard',{}).get('versions',{}).values():
        if 'inputs' not in v:
            v['inputs']=dict(profile=s['profileRev'],business=s.get('_business'),annotations=(sel or {}).get('annotations',{}),scope=sel['id'] if sel else '',method=v['method'],
                             answers={k:a['sha'] for k,a in s['answers'].items()},dependencies=v.get('refs',{}))


def select_for_comparison(item,m):
    sel=define(item,dict(batches={m['id']:'primary'}))
    item.update(activeScope=sel['id'],selections=[sel])
    focus(item)
