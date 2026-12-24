"""Rendered outputs cite a frozen scope. Follow-up requests never enqueue calls."""
from .study import checked, digest, dump, now, short
from . import publication, folio, cover, suite

ROUTES={'资料':'docs','判读':'answer','重算':'blackboard','观测':'sample','复测':'answer'}


def catalog(c,s):
    items=[dict(id=k,title=t or '提问洞察',kind='报告') for k,t in c.execute(
        "SELECT id,json_extract(snapshot,'$.title') FROM reports WHERE project_id=? ORDER BY rowid DESC",(s['id'],))]
    items.extend(dict(id=k,title=t,kind='监测') for k,t in c.execute(
        'SELECT id,title FROM geo_frames WHERE project_id=? ORDER BY rowid DESC',(s['id'],)))
    return items


def list_for(w,c,p,s):
    items=catalog(c,s)
    if hasattr(w.G,'media_load'):
        items.extend(dict(id=x['id'],title=x.get('title') or x['id'],kind='作品',version=x.get('version'))
                     for x in w.G.media_load(p)['items'] if x.get('stage')==s['id'])
    return items


def feedback(w,c,p,s,b):
    if b['action']=='resolveGap':
        item=checked(next((x for x in s.get('requests',[]) if x['id']==b.get('id')),None),'未找到缺口')
        checked(item['state']=='待核对','此条已经完成')
        item.update(state='已复核',resolution=suite.line(b,'reason',500,True),by=s['_actor'],atReview=now())
        return
    source=checked(next((x for x in list_for(w,c,p,s) if x['id']==b.get('source')),None),'请指定本项目的成果')
    text=suite.line(b,'text',300,True)
    checked(b.get('reason') in ROUTES,'请选择缺口类型')
    token=suite.line(b,'keyword',80) or text
    found=[x['name'] for x in s.get('sourceCopies',[]) if token in x['text']]
    codes=publication.codes(s)
    evidence=[codes[k] for k,x in s['answers'].items() if token in x['question'] or token in x['answer']]
    item=dict(id=w.uid('gap'),at=now(),creator=s['_actor'],source=source,reason=b['reason'],text=text,
              state='待核对',route=ROUTES[b['reason']],files=found,codes=evidence,keyword=token,
              profile=s['profileRev'],heads=s.get('blackboard',{}).get('heads',{}).copy())
    s.setdefault('requests',[]).append(item)


def register(c,s):
    ledger=s.setdefault('outputRefs',{})
    versions=s.get('blackboard',{}).get('versions',{})
    for x in catalog(c,s):
        if x['id'] in ledger:
            continue
        sel=s.get('_scope') or {}
        refs=dict(scope=sel.get('id',''),profile=s['profileRev'],answers={k:r['sha'] for k,r in s['answers'].items()},
                  marks={k:digest([r.get('label'),r.get('quote')]) for k,r in s['answers'].items()})
        if x['kind']=='报告':
            import json
            snap=json.loads(c.execute('SELECT snapshot FROM reports WHERE project_id=? AND id=?',(s['project'],x['id'])).fetchone()[0])
            refs['research']=[k for k in versions if k in dump(snap)]
            sections=(snap.get('article') or {}).get('sections',[]) if isinstance(snap.get('article'),dict) else []
            sections=snap.get('chapters') or sections
            if isinstance(sections,dict):
                sections=sections.values()
            refs['chapters']=[dict(title=row.get('title',''),codes=row.get('refs',[])) for row in sections if isinstance(row,dict)]
        ledger[x['id']]=refs


def data(s):
    codes=publication.codes(s)
    topics={x['id']:x['intent'] for x in s['manifests'][-1]['rows']}
    return {codes[k]:dict(code=codes[k],id=k,qid=a['qid'],model=a['model'],topic=topics[a['qid']],
            question=a['question'],refs=len(a['refs']),hit=s['brand'] in a['answer'],repeat=False)
            for k,a in s['answers'].items() if a['kind']=='collect'}


def groups(s,rows):
    grouped={}
    for r in rows.values():
        g=grouped.setdefault(r['qid'],dict(label=r['question'],tracks=[]))
        g['tracks'].append(cover.track(r['code'],short(r['model']),s['answers'][r['id']]['answer'],s['brand']))
    return list(grouped.values())[:4]


def front(b,art,rows,panels):
    f=folio
    color=art['palette']
    b.page('')
    b.rect(f.L,44,f.SPAN,1.5,color[0])
    b.label(f.L,60,'GEO    /    '+b.date,10,color[0],True)
    b.label(f.L,92,f.shorten(b.brand,f.SPAN,17,True),17,color[1],True)
    b.label(f.L,125,b.title,30,f.INK,True)
    b.label(f.L,170,f.shorten(b.subtitle,f.SPAN,14),14,f.GRAY)
    maximum=max(t['size'] for p in panels for t in p['tracks'])
    for i,p in enumerate(panels):
        y=226+102*i
        b.label(f.L,y,f.shorten(p['label'],f.SPAN,12,True),12,f.INK,True)
        for j,t in enumerate(p['tracks']):
            line=y+27+18*j
            x=f.L+106
            width=332*t['size']/maximum
            b.label(f.L,line-5,t['code']+'   '+t['model'],9,f.GRAY)
            b.rect(x,line,332,3,f.LINE)
            b.rect(x,line,width,3,color[i])
            for pos in t['hits']:
                b.arc(x+pos*332/maximum,line+1,3,3,0,6.283,f.INK)
            b.label(f.R,line-5,str(t['size']),9,f.GRAY,False,'right')
    b.y=648
    b.note('节选前 %d 道有回答的原问。条长对应首答字数，圆点标出品牌全名出现位置。'%len(panels))
    b.rect(f.L,704,f.SPAN,1,f.LINE)
    for i,(key,val) in enumerate([('实收首答',len(rows)),('出现全名',sum(x['hit'] for x in rows.values())),
                                  ('含链接记录',sum(bool(x['refs']) for x in rows.values()))]):
        b.label(f.L+i*160,725,str(val),20,color[0],True)
        b.label(f.L+i*160,756,key,10,f.GRAY)


def affected(s):
    codes=publication.codes(s)
    by={d.get('report'):d for d in s.get('pressDrafts',{}).values() if d.get('report')}
    results=[]
    for item in s['outputCatalog']:
        if item['kind']!='报告':
            continue
        key=item['id']
        baseline=s.get('outputRefs',{}).get(key,{})
        changed=[codes[k] for k,v in baseline.get('marks',{}).items() if k in codes and
                 digest([s['answers'][k].get('label'),s['answers'][k].get('quote')])!=v]
        if not changed:
            continue
        topics=baseline.get('chapters') or [dict(title=row['title'],codes=row['refs']) for row in by.get(key,{}).get('chapters',{}).values()]
        seal=digest([(codes[k],a.get('quote'),a.get('label')) for k,a in s['answers'].items() if codes[k] in changed])
        if any(r['id']==key and r['seal']==seal for r in s.get('rechecks',[])):
            continue
        results.append(dict(item,codes=changed,seal=seal,chapters=[row['title'] for row in topics if set(row['codes'])&set(changed)]))
    return results
