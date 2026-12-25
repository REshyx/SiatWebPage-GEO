"""Rendered outputs cite a frozen scope. Follow-up requests never enqueue calls."""
from ..study import checked, digest, dump, now, short
from . import publication
from ..layout import folio
from ..design import cover
from ..workbench import suite

ROUTES={'资料':'docs','判读':'answer','重算':'blackboard','观测':'sample','复测':'answer'}


def catalog(c,s):
    items=[]
    for k,title,layout,edition,lab,parent in c.execute(
          "SELECT id,json_extract(snapshot,'$.title'),json_extract(snapshot,'$.layout'),"
          "json_extract(snapshot,'$.edition'),json_type(snapshot,'$.products'),json_extract(snapshot,'$.reflowOf') "
          "FROM reports WHERE project_id=? ORDER BY rowid DESC",(s['id'],)):
        from .report_pipeline import LAYOUT
        volume=layout==LAYOUT
        label=title or ('专项诊断' if lab else '综合报告' if edition else '提问洞察')
        if volume:label+=' · 研究分册'
        if parent:label+=' · 排版修订'
        items.append(dict(id=k,title=label,kind='报告',volume=volume,reflowOf=parent))
    items.extend(dict(id=k,title=t,kind='监测') for k,t in c.execute(
        'SELECT id,title FROM geo_frames WHERE project_id=? ORDER BY rowid DESC',(s['id'],)))
    return items


def list_for(w,c,p,s):
    items=catalog(c,s)
    if hasattr(w.G,'media_load'):
        items.extend(dict(id=x['id'],title=x.get('title') or x['id'],kind='作品',version=x.get('version'),scope=x.get('scopeId',''),profile=x.get('profileRev'),judgments=x.get('judgments',{}),
                          materials={r['title']:r.get('hash') for r in x.get('refs',[]) if r.get('type')=='用户提供'},
                          indirect=any(r.get('type') not in ('模型原答','用户提供') for r in x.get('refs',[])))
                     for x in w.G.media_load(p)['items'] if x.get('stage')==s['id'])
    return items


def inspect_gap(s,item):
    token=item['keyword'].casefold()
    codes=publication.codes(s)
    sel=next((x for x in s.get('selections',[]) if x['id']==item.get('scope')),None) or {}
    roles={k:role for role,ids in sel.get('groups',{}).items() for k in ids}
    found=[]
    for x in s.get('sourceCopies',[]):
        if token in (x['name']+' '+x['text']).casefold():
            found.append(dict(id='file/'+x['sha'],label=x['name'],type='资料',profile=s['profileRev']))
    for k,a in s['answers'].items():
        if token not in (a['question']+' '+a['answer']).casefold():
            continue
        role={'primary':'主样本','control':'对照','supplement':'补充'}.get(roles.get(k),'范围外')
        found.append(dict(id=k,code=codes[k],type=a['kind'],label=' · '.join([codes[k],role,short(a['model']),a['protocol'],
                     '已判读' if a['reviewed'] else '待判读','有引用' if a['refs'] else '无引用']),batch=a['batchId'],
                     role=role,hash=a['sha'],version=s['_annotationIndex'][k],reviewed=a['reviewed']))
    for key,v in s.get('blackboard',{}).get('versions',{}).items():
        if not (v.get('rejected') or v.get('withdrawn')) and v['state']=='已完成' and (
                token in v['summary'].casefold() or item['reason']=='重算'):
            found.append(dict(id=key,label=v['summary'][:90]+' · '+key[-6:],type='研究'))
    pending=[]
    for j in s['cells']:
        if j['kind']=='collect' and not j.get('replaced') and j['state']!='done' and token in j.get('text','').casefold():
            pending.append(dict(id=j['id'],model=j['model'],status=j['state'],manifest=j['manifest']))
    item.update(hits=found,files=[x['label'] for x in found if x['type']=='资料'],
                codes=[x['code'] for x in found if 'code' in x],pending=pending,checkedAt=now())
    if item['reason']=='资料':
        item['suggest']='核对原件' if item['files'] else '补充获准原件，模型回答不能用于企业证明'
    elif item['reason']=='重算':
        item['suggest']='复算相关研究，选择通过复核的新版'
    elif item['reason']=='复测':
        item['suggest']='先看相同题面与配置的复测，缺少时在原批次勾选复测'
        item['route']='sample'
    elif any(x.get('role')=='主样本' for x in found):
        item.update(suggest='先核对原答、引用和判读，无需重复采集',route='answer')
    elif pending:
        item.update(suggest='检查在途或失败位置，核对后只重试缺项',route='sample')
    else:
        item['suggest']='先检查对照及补充范围，缺观测再预演单题采集'


def feedback(w,c,p,s,b):
    if b['action'] in ('refreshGap','resolveGap'):
        item=checked(next((x for x in s.get('requests',[]) if x['id']==b.get('id')),None),'未找到缺口')
        checked(item['state']=='待核对','此条已经完成')
        token=suite.line(b,'keyword',80)
        if token:item['keyword']=token
        inspect_gap(s,item)
        if b['action']=='refreshGap':return
        reason=suite.line(b,'reason',500,True)
        limited=b.get('decision')=='limit'
        hit=next((x for x in item['hits'] if x['id']==b.get('proof')),None)
        if not limited:
            checked(hit and b.get('decision')=='verified' and b.get('seal')==digest(hit),'请选择复核依据，依据有变化时请重新查询')
            need=item['reason']
            ok={'资料':hit['type']=='资料','判读':hit.get('reviewed'),'重算':hit['type']=='研究',
                '复测':hit['type']=='repeat','观测':hit['type']=='collect'}
            checked(ok[need],'依据类型与缺口不一致，请核对后再确认')
            checked(hit.get('role')!='对照','对照不能直接填补主样本缺位，请先在相应研究中复核')
        item.update(state='已接受局限' if limited else '已复核',resolution=reason,proof=None if limited else hit,
                    by=s['_actor'],atReview=now())
        return
    source=checked(next((x for x in list_for(w,c,p,s) if x['id']==b.get('source')),None),'请指定本项目的成果')
    text=suite.line(b,'text',300,True)
    checked(b.get('reason') in ROUTES,'请选择缺口类型')
    token=suite.line(b,'keyword',80) or text
    refs=s.get('outputRefs',{}).get(source['id'],{})
    item=dict(id=w.uid('gap'),at=now(),creator=s['_actor'],source=source,reason=b['reason'],text=text,
              section=suite.line(b,'section',150),scope=refs.get('scope',source.get('scope','')),budget=0,
              state='待核对',route=ROUTES[b['reason']],keyword=token,
              profile=s['profileRev'],heads=s.get('blackboard',{}).get('heads',{}).copy())
    inspect_gap(s,item)
    item['initial']=[x['id'] for x in item['hits']]
    s.setdefault('requests',[]).append(item)


def register(c,s):
    ledger=s.setdefault('outputRefs',{})
    versions=s.get('blackboard',{}).get('versions',{})
    for x in catalog(c,s):
        if x['id'] in ledger:
            continue
        sel=s.get('_scope') or {}
        refs=dict(scope=sel.get('id',''),profile=s['profileRev'],business=sel.get('businessKey'),
                  annotations=sel.get('annotations',{}),sources={x['name']:x['sha'] for x in s.get('sourceCopies',[])},answers={k:r['sha'] for k,r in s['answers'].items()},
                  marks={k:digest([r.get('label'),r.get('quote')]) for k,r in s['answers'].items()})
        if x['kind']=='报告':
            import json
            snap=json.loads(c.execute('SELECT snapshot FROM reports WHERE project_id=? AND id=?',(s['project'],x['id'])).fetchone()[0])
            refs['research']=snap['pinned'] if 'pinned' in snap else [k for k in versions if k in dump(snap)]
            if snap.get('quality'):
                refs['researchBasis']=snap['research']['hash']
                refs['checks']=snap['quality']['checksHash']
            sections=(snap.get('article') or {}).get('sections',[]) if isinstance(snap.get('article'),dict) else []
            sections=snap.get('chapters') or sections
            if isinstance(sections,dict):
                sections=sections.values()
            refs['chapters']=[dict(title=row.get('title',''),codes=row.get('refs',[])) for row in sections if isinstance(row,dict)]
        ledger[x['id']]=refs


def data(s):
    codes=publication.codes(s)
    from collections import Counter
    qs={x['id']:x for x in s['manifests'][-1]['rows']}
    out={}
    for k,a in s['answers'].items():
        if a['kind']!='collect':
            continue
        q=qs[a['qid']]
        out[codes[k]]=dict(code=codes[k],id=k,qid=a['qid'],model=a['model'],topic=q['intent'],
            question=a['question'],refs=len(a['refs']),hit=s['brand'] in a['answer'],repeat=False,
            named=q['named'],task=q.get('task','指定'),trace=a['searchMode'] in ('native','ai_search'),
            protocol=a.get('protocol',''),hosts=dict(Counter(x['domain'] for x in a['refs'] if x.get('domain'))))
    return out


def chart(b,s,key,data,plan):
    from collections import Counter
    if key=='special':
        by={x['id']:x for x in data.values()}
        pairs=[]
        for a in s['answers'].values():
            if a['kind']!='repeat' or a.get('parent') not in by:
                continue
            x=by[a['parent']]
            parent=s['answers'][x['id']]
            if not x['trace'] or parent.get('truncated') or a.get('truncated') or any(
                a.get(k)!=parent.get(k) for k in ('question','model','mode','protocol','searchMode','provider','alternate','judge')):
                continue
            before=set(x['hosts'])
            after={r['domain'] for r in a['refs'] if r.get('domain')}
            if before or after:
                pairs.append((x['code']+' '+short(x['model']),len(before&after),len(before|after)))
        if pairs:
            b.bars('相同配置复测 · 两轮共同出现的域名',pairs[:10],'深色为交集，浅色为并集。仅列两轮检索均有轨迹的同题原答。')
        else:
            b.note('没有可比的同题、同平台、同档位检索配对，暂不判断变化。')
        return
    rows={}
    for x in data.values():
        label=x['topic']+' · '+short(x['model'])
        rows.setdefault(label,[]).append(x)
    points=[(k,sum(bool(x['refs'] if plan else x['hit']) for x in xs),len(xs)) for k,xs in rows.items()]
    if points:
        b.bars('各主题及平台 · '+('附链接' if plan else '出现品牌全名')+'的首答数',points[:10],
               '按实收首答计，节选前十组。未收到的回答不计为零。',spacing=20)


def audit(b,data):
    b.sub('检索与引用核对')
    rows=[]
    for model in dict.fromkeys(x['model'] for x in data.values()):
        group=[x for x in data.values() if x['model']==model]
        rows.append([short(model),len(group),sum(x['trace'] for x in group),sum(x['refs'] for x in group),
                     len({h for x in group for h in x['hosts']})])
    b.table(['平台','首答','有轨迹','链接','域名'],rows,[28,18,18,18,18])
    b.note('接口未给检索轨迹的首答不能推定为没有检索。链接与论点的对应关系需回查。')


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
    b.page('阅读目录')


def profile_changed(s,item,baseline):
    number=baseline.get('profile')
    if not number or number==s.get('profileRev'):
        return False
    old=s.get('_profiles',{}).get(number)
    if not old:return True
    if item['kind']=='监测':
        # The monitor reads brand identity and registered claims, never the entire folder.
        return any(old.get(k)!=s.get(k) for k in ('brand','aliases','region'))
    if item['kind']=='作品' and not item.get('indirect') and 'materials' in item:
        if any(old.get(k)!=s.get(k) for k in old if k not in ('profileRev','sourceHash','sourceCopies')):
            return True
        current={x['name']:digest(x['text']) for x in s.get('sourceCopies',[])}
        return any(current.get(name)!=sha for name,sha in item['materials'].items())
    return True


def affected(s):
    codes=publication.codes(s)
    by={d.get('report'):d for d in s.get('pressDrafts',{}).values() if d.get('report')}
    results=[]
    for item in s['outputCatalog']:
        key=item['id']
        baseline=s.get('outputRefs',{}).get(key,{})
        if item['kind']=='作品' and item.get('profile'):
            baseline=dict(profile=item['profile'],annotations=item.get('judgments',{}))
        changes=[]
        hard=[]
        changed=[codes[k] for k,v in baseline.get('marks',{}).items() if k in codes and
                 digest([s['answers'][k].get('label'),s['answers'][k].get('quote')])!=v]
        for k,n in baseline.get('annotations',{}).items():
            if k in codes and n!=s['_annotationIndex'].get(k) and codes[k] not in changed and (item['kind']=='作品' or k in baseline.get('answers',{})):
                changed.append(codes[k])
        for k,v in baseline.get('answers',{}).items():
            if k not in s['answers'] or digest(s['answers'][k]['answer'])!=v:
                hard.append('原答校验失败 '+codes.get(k,k))
        if baseline.get('checks') and s.get('answers'):
            from ..evidence.source_audit import current as audited
            subset={k:a for k,a in s['answers'].items() if k in baseline['answers']}
            rows=audited(dict(s,answers=subset,_codes=codes))['rows']
            if digest(rows)!=baseline['checks']:
                changes.append('原页核验已更新')
                changed.extend(v['code'] for v in rows if v['code'] not in changed)
        if profile_changed(s,item,baseline):
            changes.append('品牌或授权资料有新版')
        board=s.get('blackboard',{})
        heads=board.get('branches',{}).get(baseline.get('business'),board).get('heads',{})
        for vid in baseline.get('research',[]):
            rec=board.get('versions',{}).get(vid)
            if not rec or rec.get('withdrawn') or rec.get('rejected'):
                hard.append('引用已撤回 '+vid[-8:])
            elif heads.get(rec['module'],vid)!=vid:
                changes.append('采用版有更新 '+rec['summary'][:30])
        if changed:
            changes.append('判读变化')
        if not (changes or hard):
            continue
        topics=baseline.get('chapters') or [dict(title=row['title'],codes=row['refs']) for row in by.get(key,{}).get('chapters',{}).values()]
        edition=next((e for e in s.get('editions',[]) if (e.get('report') or {}).get('id')==key),None)
        if edition:
            topics=[dict(title=x['title'],codes=edition['pack']['charts'][x['key']].get('ids',[])) for x in edition['chapters']]
        seal=digest([key,changes,hard,s['profileRev'],[(codes[k],a.get('quote'),a.get('label')) for k,a in s['answers'].items() if codes[k] in changed]])
        if not hard and any(r['id']==key and r['seal']==seal for r in s.get('rechecks',[])):
            continue
        results.append(dict(item,reasons=hard+changes,blocked=bool(hard),codes=changed,seal=seal,chapters=[row['title'] for row in topics if set(row['codes'])&set(changed)]))
    return results

def valid(s,inputs):
    """New issuance must not use a withdrawn upstream version or corrupt original."""
    for a in s['answers'].values():
        checked(digest(a['answer'])==a['sha'] and (not a.get('quote') or a['quote'] in a['answer']),
                '原答或引句校验失败，请回查后再签发')
    versions=s.get('blackboard',{}).get('versions',{})
    seen=set()
    def check(vid):
        if vid not in versions or vid in seen:
            return
        seen.add(vid)
        rec=versions[vid]
        checked(not rec.get('withdrawn') and not rec.get('rejected'),'引用已撤回，请更换研究版本')
        for other in rec.get('refs',{}).values():
            if isinstance(other,str):
                check(other)
    payload=dump(inputs)
    for key in versions:
        if key in payload:
            check(key)


def project_find(w,c,p,s,query):
    """Search only a loaded project's approved material, observations and work."""
    key=query.strip().casefold()[:100]
    hits=[]
    if not key:return hits
    def add(route,kind,title,*fields):
        if len(hits)>=80:return
        for value in (title,)+fields:
            text=value if isinstance(value,str) else dump(value)
            i=text.casefold().find(key)
            if i<0:continue
            excerpt=' '.join(text[max(0,i-22):i+len(key)+35].split())
            hits.append([route,title[:72]+(' · '+excerpt if text!=title else ''),kind])
            return
    for item in list_for(w,c,p,s):
        kind=item['kind']
        route={'报告':'books','监测':'monitor','作品':'work:'+item['id']}[kind]
        add(route,kind,item['title'],item['id'])
    for x in s.get('sourceCopies',[]):
        add('docs','已授权资料',x['name'],x['text'])
    for v in s.get('blackboard',{}).get('versions',{}).values():
        add('blackboard','研究 · '+v['state'],v['summary'] or v['id'],v['id'])
    for m in s.get('manifests',[]):
        add('sample','题单',m.get('name') or m['id'],m['id'],*[q['text'] for q in m['rows']])
    codes=publication.codes(s)
    for k,a in s['answers'].items():
        if len(hits)>=80:break
        add('ref:'+k,'原答与检索',codes[k]+' '+a['question'],a['answer'],a.get('trace',[]),a.get('refs',[]))
    return hits

