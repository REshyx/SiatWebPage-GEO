"""One scheduled position per (batch, row, model). Attempts and observations are separate."""
from ..study import digest, checked


def models(m,qid):
    return m.get('matrix',{}).get(qid,m['models'])


def protocol(m,model,alternate=''):
    return alternate or (m.get('qwenSearch','light') if model.startswith('qwen/') else
                         m.get('arkSearch','web_search') if model.startswith('ark/') else 'native')


def annotate(s):
    by={m['id']:m for m in s['manifests']}
    for a in s['answers'].values():
        m=by.get(a.get('batchId'))
        if m:
            a.setdefault('protocol',protocol(m,a['model'],a.get('alternate')))
            a.setdefault('rowKey',m['id']+'/'+a['qid'])
            a.setdefault('purpose',m.get('purpose','initial'))


def schedule(s,selected,platforms,start='',end=''):
    out=[]
    for m in s['manifests']:
        if selected.get(m['id'])!='primary' or not m.get('started'):
            continue
        # Day ranges refer to the wave, so a response after midnight stays with its request.
        day=m['started'][:10]
        if start and day<start or end and day>end:
            continue
        for q in m['rows']:
            for model in models(m,q['id']):
                if model in platforms:
                    out.append([m['id'],q['id'],model])
    return out


def jobs(s):
    sel=s.get('_scope')
    if not sel:
        return s['cells']
    positions={tuple(x) for x in sel.get('positions',[])}
    return [j for j in s['cells'] if
            (j.get('manifest'),j.get('qid'),j.get('model')) in positions or j['id'] in s['answers']]


def complete(s,m):
    return m.get('started') and m.get('purpose')!='supplement' and m['calls']>0 and len({
        (a['qid'],a['model']) for a in s['answers'].values()
        if a['kind']=='collect' and a['batchId']==m['id']})==m['calls']


def batches(s):
    from ..reports.publication import codes
    keys=codes(s)
    for m in reversed(s['manifests']):
        mid=m['id']
        answers={k:a for k,a in s['answers'].items() if a.get('batchId')==mid}
        cells=[j for j in s['cells'] if j.get('manifest')==mid or j['id'] in answers]
        yield dict(s,id=mid,taskName=m.get('name') or '仿真题单',taskGroup=m.get('taskGroup',''),
                   taskDate=m.get('taskDate',''),at=m.get('started',m['at']),pool=m['rows'],
                   raw=m.get('sourcePool',{}).get('raw',[]),originStage=m.get('originManifest'),
                   cells=cells,answers=answers,manifests=[m],_codes=keys,
                   journal=s.get('journal',[]) if m is s['manifests'][-1] else [],
                   status='done' if len([a for a in answers.values() if a['kind']=='collect'])==m['calls']
                   else 'partial' if m.get('started') else 'draft')


def compare(s,base,other):
    """Match actual observations without assigning a synthetic parent."""
    keys=('question','model','provider','mode','searchMode','protocol','alternate','judge','truncated')
    rows=[]
    for left in base:
        a=s['answers'][left]
        candidates=[b for b in other if s['answers'][b]['kind'] in ('collect','repeat') and
                    s['answers'][b]['question']==a['question'] and s['answers'][b]['model']==a['model']]
        if not candidates:
            rows.append(dict(left=left,right='',diff=['无同题同平台原答']))
        for k in candidates:
            b=s['answers'][k]
            diff=[x for x in keys if a.get(x)!=b.get(x)]
            if a.get('truncated') or b.get('truncated'):
                diff.append('原答截断')
            rows.append(dict(left=left,right=k,diff=diff,dates=[a['at'],b['at']]))
    return rows

