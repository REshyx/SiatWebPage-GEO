"""Versioned short films. The media index is the single commit point for edits and jobs."""
import csv
from datetime import date
import io
from statistics import median
import re
import uuid
import zipfile
from urllib.parse import urlsplit

from ..study import checked, digest, now
from . import film, frames


def locate(data, sid, key, group='videoPlans'):
    for row in data.get(group, []):
        if row['stage'] == sid and row['id'] == key:
            return row
    raise FileNotFoundError


def current(data, sid, key, rev):
    from ..workspace import Conflict
    plan = locate(data, sid, key)
    if plan['rev'] != rev:
        raise Conflict('方案已更新，请重新载入或另存版本')
    return plan


def text(row, field, cap=160):
    from .content import safe_field
    return safe_field(row, field, cap)


def number(row, name, lo, hi, default=0):
    value = row.get(name, default)
    checked(type(value) in (int, float) and lo <= value <= hi, '请检查时长、起点和统计值')
    return round(value, 3)


def subset(row, field, choices, limit=16):
    keys = row.get(field, [])
    checked(isinstance(keys, list) and len(keys) <= limit and
            all(isinstance(k, str) and k in choices for k in keys), '引用或手法无效，请重新选择')
    return list(dict.fromkeys(keys))


def dependencies(row):
    if row.get('archived'):
        return set()
    keys = {row.get('asset'), row.get('source')}
    for sc in row.get('shots', []):
        keys.update(sc.get(k) for k in ('ref','ref2','ref3','start','end','clip'))
    return keys - {'', None}


def used(data, keys):
    return any(dependencies(x) & keys for group in ('videoPlans','videoRefs') for x in data.get(group, []))


def brief(plan):
    return {k: plan[k] for k in ('id','rev','title','updated','parent','family','frozen','actor')}


def summaries(data, sid):
    return sorted([brief(x) for x in data.get('videoPlans', []) if x['stage']==sid and not x.get('archived')],
                  key=lambda x:x['updated'], reverse=True)



def rank_references(data,sid):
    """Only compare observations with a common definition, age band and paid status."""
    rows=[dict(r) for r in data.get('videoRefs',[]) if r['stage']==sid]
    cohorts={}
    for row in rows:
        if row.get('interactions') is None:
            row['rankNote']='无互动数据'
            continue
        fields=['platform','industry','format','metric','observed','published']
        if not all(row.get(k) for k in fields) or row.get('paid','未知')=='未知':
            row['rankNote']='口径、日期或投流信息不全，不比较'
            continue
        age=(date.fromisoformat(row['observed'])-date.fromisoformat(row['published'])).days
        band='当日' if age==0 else '1–7 天' if age<=7 else '8–30 天' if age<=30 else '30 天以上'
        key=tuple(row.get(k) for k in fields[:-1])+(band,row['paid'],row.get('demo',False))
        cohorts.setdefault(key,[]).append(row)
    for key,group in cohorts.items():
        for row in group:
            n=len(group)
            value=row['interactions']
            higher=sum(x['interactions']>value for x in group)
            row['rankNote']=key[-3]+' · '+('同组不足 5 条，仅列原值' if n<5 else f'同组第 {higher+1} / {n}')
            row['percentile']=0 if n<5 else 1-higher/n
            if not row['author']:
                continue
            history=sorted([x for x in group if x is not row and x['author']==row['author']],
                           key=lambda x:x['published'],reverse=True)[:20]
            if len(history)>=5:
                mid=median(x['interactions'] for x in history)
                row['rankNote']+=f' · 账号基线 {value/mid:.2f} 倍' if mid else ' · 账号中位数为零，不可比'
    return rows


def import_csv(g,p,data,sid,raw):
    checked(isinstance(raw,str) and 0<len(raw)<=100000,'CSV 限 100 KB')
    reader=csv.DictReader(io.StringIO(raw.lstrip('\ufeff')))
    cols=dict(标题='title',网址='url',平台='platform',作者='author',行业='industry',类型='format',
              发布日期='published',统计日期='observed',互动量='interactions',指标口径='metric',
              数据出处='sourceNote',投流='paid',标签='tags',作品编号='externalId',备注='memo',示例='demo')
    checked({'标题','网址'}<=set(reader.fieldnames or []),'CSV 表头需包含标题、网址')
    rows=list(reader)
    checked(0<len(rows)<=100,'一次可导入 1–100 条网址')
    for i,x in enumerate(rows,2):
        try:
            b={v:(x.get(k) or '').strip() for k,v in cols.items()}
            b.update(interactions=int(b['interactions']) if b['interactions'] else None,demo=b['demo']=='是')
            reference(g,p,data,sid,b)
        except ValueError as exc:
            raise ValueError(f'第 {i} 行 · {exc}') from exc


def assert_rights(data,sid,asset,permission):
    for r in data.get('videoRefs',[]):
        if r['stage']==sid and r.get('asset')==asset:
            checked(r.get(permission) is True,'请先在标杆库确认此视频的'+('模型外发授权' if permission=='external' else '成片使用授权'))


def residuals(plan):
    words=[w.strip() for w in re.split('[，、,；;\\n]',plan['avoid']) if len(w.strip())>=2]
    for i,sc in enumerate(plan['shots'],1):
        for k,label in [('visual','画面'),('voiceover','口播'),('subtitle','字幕'),('fact','产品主张'),('adaptation','改拍说明')]:
            for word in words:
                if word.casefold() in sc[k].casefold():
                    yield f'第 {i} 镜{label}含禁用词「{word}」'

def reference(g, p, data, sid, b):
    from .content import uploads
    row = {k:text(b,k,limit) for k,limit in [('title',80),('platform',40),('tags',240),
            ('url',1000),('sourceNote',160),('asset',120),('observed',32),('published',32),('author',80)]}
    checked(row['title'] and (row['url'] or row['asset']), '请填写标题，并选视频或登记网址')
    for k in ('industry','format','metric','externalId','memo'):
        row[k]=text(b,k,400 if k=='memo' else 80)
    for k in ('demo','external','reusable','pinned'):
        row[k]=b.get(k) is True
    row['paid']=text(b,'paid',8) or '未知'
    checked(row['paid'] in ('是','否','未知'),'投流请填是、否或未知')
    for k in ('published','observed'):
        if row[k]:
            try:
                row[k]=date.fromisoformat(row[k]).isoformat()
            except ValueError:
                raise ValueError('日期请用 YYYY-MM-DD 格式')
    checked(not row['observed'] or row['published']<=row['observed'],'统计日不能早于发布日期')
    if row['url']:
        u = urlsplit(row['url'])
        checked(u.scheme in ('https','http') and u.hostname and not u.username, '仅可登记 HTTP / HTTPS 网址')
    if row['asset']:
        checked(film.media(g,p,sid,data,row['asset'],uploads(g,p))[0]['kind']=='video','请选择视频')
        checked(b.get('allowed') is True,'请确认拥有分析此素材的权限')
    row['interactions'] = None
    if b.get('interactions') is not None:
        checked(row['sourceNote'] and row['observed'], '请填写互动数据来源和统计日期')
        row['interactions'] = number(b,'interactions',0,10**12)
    old = locate(data,sid,b['id'],'videoRefs') if b.get('id') else None
    if old:
        checked(old['rev']==b.get('rev'),'记录已更改，请重新载入')
        checked(not old['asset'] or old['asset']==row['asset'],'请另存不同素材')
    refs = data.setdefault('videoRefs',[])
    checked(not any(x is not old and x['stage']==sid and
            (row['externalId'] and row['platform'] and row['platform']==x['platform'] and row['externalId']==x.get('externalId') or
             row['url'] and x['url']==row['url'] or row['asset'] and x['asset']==row['asset']) for x in refs),
            '本委托已登记该标杆，请编辑原记录')
    row['observations']=list(old.get('observations',[])) if old else []
    if row['interactions'] is not None:
        point={k:row[k] for k in ('platform','published','observed','metric','paid','interactions','sourceNote','demo')}
        if not row['observations'] or row['observations'][-1]!=point:
            row['observations'].append(point)
    row.update(allowed=bool(row['asset']),stage=sid,id=old['id'] if old else 'r'+uuid.uuid4().hex,
               rev=uuid.uuid4().hex,updated=now())
    if old:
        refs.remove(old)
    refs.insert(0,row)
    return row


def normalize(g, p, s, data, body, old):
    from . import content
    sid = s['id']
    val = body['plan']
    checked(isinstance(val,dict),'缺少方案')
    plan = {k:text(val,k,cap) for k,cap in [('title',80),('product',180),('audience',180),
        ('goal',600),('cta',240),('platform',40),('keep',400),('vary',300),('avoid',300),
        ('ratio',8),('job',64),('note',600),('origin',240),('mode',10),('voice',24)]}
    checked(plan['title'] and plan['product'],'请填写片名与产品主体')
    checked(plan['ratio'] in film.SIZES and plan['mode'] in ('mute','tts','original') and
            plan['voice'] in film.VOICES,'请检查画幅与声音设置')
    plan.update(burn=val.get('burn') is True,pace=val.get('pace') is True,
                speed=number(val,'speed',.85,1.15,1))
    checked(plan['speed'] in (.85,1,1.15),'请检查语速')
    files = content.uploads(g,p)
    markers = content.sources(s)
    if old and val.get('script') and val.get('script')==old.get('script') and val.get('scriptVersion')==old.get('scriptVersion'):
        plan.update(script=old['script'],scriptVersion=old['scriptVersion'])
        markers.update({k:r for k,r in old['evidence'].items() if k.startswith(('S','F'))})
    elif val.get('script'):
        draft = content.find(data,sid,val['script'])
        checked(draft['kind']=='script' and draft['version']==val.get('scriptVersion'),'来源分镜已改变，请重新导入')
        plan.update(script=draft['id'],scriptVersion=draft['version'])
        markers.update({r['code']:r for r in draft['refs'] if r['code'].startswith(('F','S'))})
    selected = subset(val,'refs',markers)
    plan['evidence'] = {k:markers[k] for k in selected}
    plan['refs'] = selected
    for key in selected:
        checked(val.get('evidence',{}).get(key,{}).get('hash')==markers[key]['hash'],
                '依据有变，请取消后重新选择 '+key)
    count = 0
    if plan['job']:
        job = film.job_for(data,sid,plan['job'])
        checked(job['status']=='done' and job['op'] in ('cut','analyze'),'拆解尚未完成')
        count = len(job['shots'])
        plan['source'] = job['config']['source']
        film.media(g,p,sid,data,plan['source'],files)
        ref=next((r for r in data.get('videoRefs',[]) if r['stage']==sid and r.get('asset')==plan['source']),None)
        if ref:
            plan['reference']={k:ref.get(k) for k in ('id','rev','title','platform','author','url','allowed','external','reusable')}
        plan['times']=[dict(start=x['start'],end=x['end']) for x in job['shots']]
    methods = subset(val,'methods',film.DIMENSIONS)
    checked(count or not methods,'请先选择拆解记录')
    plan['methods'] = methods
    plan['guidance'] = {k:checked(text(val['guidance'],k,1000),'请填写借鉴手法') for k in methods}
    rows = val['shots']
    checked(isinstance(rows,list) and 1<=len(rows)<=film.LIMIT,'一份方案需 1–12 镜')
    shots, ids = [], set()
    prev = {sc['id']:sc for sc in old['shots']} if old else {}
    for x in rows:
        checked(isinstance(x,dict),'分镜数据无效')
        key = text(x,'id',80)
        checked(re.fullmatch('[0-9a-zA-Z-]{8,80}',key) and key not in ids,'镜头编号重复或无效')
        ids.add(key)
        sc = dict(id=key,seconds=number(x,'seconds',.2,180),offset=number(x,'offset',0,179.99),
                  visual=text(x,'visual',1800),voiceover=text(x,'voiceover',180),subtitle=text(x,'subtitle',180),
                  adaptation=text(x,'adaptation',400),fact=text(x,'fact',300),
                  refs=subset(x,'refs',selected),methods=subset(x,'methods',methods))
        segments = x.get('segments',[])
        checked(isinstance(segments,list) and len(segments)<=count and
                all(type(i) is int and 0<=i<count for i in segments),'参考时段已变')
        sc['segments'] = sorted(set(segments))
        slot,_ = frames.normalize(g,p,sid,data,x,'slot')
        sc.update(slot)
        for k in ('start','end','clip'):
            sc[k]=text(x,k,120)
        if sc['start'] or sc['end']:
            frames.normalize(g,p,sid,data,dict(ref=sc['start'],endRef=sc['end']),'video')
        if sc['clip']:
            hit,_ = film.media(g,p,sid,data,sc['clip'],files)
            checked(hit['kind']=='video','请选择视频片段')
            assert_rights(data,sid,sc['clip'],'reusable')
        chosen = sc['clip'] or sc['start']
        checked(not chosen or chosen!=plan.get('source'),'当前标杆仅作拍法参考，不能直接作为成片画面')
        if not sc['clip']:
            sc['offset']=0
        # Immutable comparison key for selected imagery; caption-only changes are free.
        sc['imageKey'] = image_key(plan,sc)
        before = prev.get(key)
        if before and before['imageKey']!=sc['imageKey'] and chosen and chosen==(before['clip'] or before['start']):
            checked(x.get('rechecked') is True,'画面要求已变化，请重选或明确复核沿用的素材')
        sc['rev']=digest([sc['imageKey'],sc['start'],sc['end'],sc['clip'],sc['offset']])
        sc['approved'] = bool(chosen and x.get('approved') is True)
        shots.append(sc)
    checked(sum(sc['seconds'] for sc in shots)<=180.00001,'总片长不能超过 180 秒')
    plan['shots']=shots
    return plan


def image_key(plan,sc):
    return digest([plan[k] for k in ('product','ratio','keep','vary')]+
                  [sc[k] for k in ('visual','ref','ref2','role2','ref3','role3','adaptation')])


def issues(plan):
    reasons = list(residuals(plan))
    if not plan['goal']:
        reasons.append('请写明短片要回答的问题')
    used_methods=set()
    for i,sc in enumerate(plan['shots'],1):
        if not sc['visual']:
            reasons.append(f'第 {i} 镜缺画面描述')
        if sc['methods'] and (not sc['segments'] or not sc['adaptation']):
            reasons.append(f'第 {i} 镜请对应参考时段并说明改编方式')
        if sc['fact'] and not any(k.startswith(('D','F')) for k in sc['refs']):
            reasons.append(f'第 {i} 镜的产品主张缺资料或网页依据')
        used_methods.update(sc['methods'])
    for key in plan['methods']:
        if key not in used_methods:
            reasons.append('尚未分配到镜头 · '+film.DIMENSIONS[key])
    return reasons


def verify(plan):
    reasons=issues(plan)
    if reasons:
        raise ValueError(reasons[0])


def shot(plan,key):
    return checked(next((x for x in plan['shots'] if x['id']==key),None),'找不到对应镜头')


def render_config(data,s,b):
    plan = current(data,s['id'],b['planId'],b['planRev'])
    verify(plan)
    if b['op']=='render':
        for sc in plan['shots']:
            if sc['clip']:
                assert_rights(data,s['id'],sc['clip'],'reusable')
        checked(not plan['frozen'],'已交付版本请另做一版')
        checked(all(sc['approved'] for sc in plan['shots']),'请逐镜核对并确认画面和使用授权')
    return {**b, **{k:plan[k] for k in ('title','mode','voice','speed','ratio','burn','pace')},
            'parent':'','scenes':[dict(sc,asset=sc['clip'] or sc['start']) for sc in plan['shots']]}


def slot_review(data,sid,b):
    plan=current(data,sid,b['planId'],b['planRev'])
    sc=shot(plan,b['shotId'])
    idx=plan['shots'].index(sc)
    script=dict(plan,kind='script',version=plan['rev'],scenes=plan['shots'],frames={str(idx):sc})
    return script,dict(b,shotIndex=idx,rev=sc['rev'],version=plan['rev'])


def link_media(data,sid,b,row):
    if not b.get('planId'):
        return
    import os
    checked(os.getenv('GEO_VIDEO_PLANS','on')=='on','短片方案暂未开放')
    plan=locate(data,sid,b['planId'])
    checked(not plan.get('archived') and not plan['frozen'] and row['kind'] in ('image','video'),'请另做一版')
    verify(plan)
    sc=shot(plan,b['shotId'])
    inputs=[sc['imageKey'],sc['methods'],sc['segments'],sc['fact'],sc['refs'],plan['avoid'],plan['guidance']]
    if row['kind']=='video':
        inputs.extend([sc['start'],sc['end'],sc['seconds']])
    fingerprint=digest(inputs)
    if plan['rev']!=b['planRev']:
        checked(row.get('planInput')==fingerprint,'本镜要求有变，请重新起草')
    row.update(planInput=fingerprint,planId=plan['id'],planRev=plan['rev'],shotId=sc['id'],frameRole='end' if b.get('frameRole')=='end' else 'start')


def mutate(g,p,s,b,actor):
    sid=s['id']
    action=b['action']
    with g.MEDIA_LOCK:
        data=g.media_load(p)
        if action in ('import','unregister'):
            if action=='import':
                import_csv(g,p,data,sid,b.get('csv'))
            else:
                ref=locate(data,sid,b['id'],'videoRefs')
                checked(ref['rev']==b.get('rev'),'登记已改变，请刷新')
                checked(not ref.get('asset') or not any(ref['asset'] in dependencies(x) for x in data.get('videoPlans',[])),'仍有方案使用该标杆')
                checked(not ref.get('asset') or not any(
                    j['stage']==sid and j['status'] in film.ACTIVE and
                    (j['config'].get('source')==ref['asset'] or
                     any(sc['asset']==ref['asset'] for sc in j['config'].get('scenes',[])))
                    for j in data.get('films',[])), '制作中请保留登记，可直接修改授权')
                data['videoRefs'].remove(ref)
            g.media_save(p,data)
            return dict(ok=True,references=rank_references(data,sid))
        if action=='reference':
            rec=reference(g,p,data,sid,b['record'])
            g.media_save(p,data)
            return dict(ok=True,record=rec,references=rank_references(data,sid))
        checked(action in ('save','branch','preflight','archive'),'未知短片操作')
        rid=text(b,'request',80)
        checked(re.fullmatch('[0-9a-zA-Z-]{12,80}',rid),'缺少请求编号')
        signature=digest(b)
        plans=data.setdefault('videoPlans',[])
        replay=next((x for x in plans if x['stage']==sid and x.get('request')==rid),None)
        if replay:
            checked(replay['signature']==signature,'请求编号已使用')
            return dict(ok=True,plan=replay,issues=issues(replay))
        old=current(data,sid,b['id'],b.get('rev')) if b.get('id') else None
        if action=='archive':
            checked(old and not old['frozen'],'只能归档未交付的方案')
            checked(not any(x.get('parent')==old['id'] for x in plans),'请保留变体的母版')
            checked(not any(j.get('config',{}).get('planId')==old['id'] for j in data.get('films',[])),'已有制作记录，请保留方案')
            checked(not any(x.get('planId')==old['id'] for x in data['items']),'已有制作稿件，请保留方案')
            old.update(archived=True,rev=uuid.uuid4().hex)
            g.media_save(p,data)
            return dict(ok=True)
        if action=='branch':
            checked(old,'请选择母版')
        if old and action=='save':
            checked(not old.get('archived'),'已归档，请另做一版')
            checked(not old['frozen'],'已交付，请另存版本')
            checked(not any(j['status'] in film.ACTIVE and j['config'].get('planId')==old['id']
                            for j in data.get('films',[])),'制作中，请等待完成')
        plan=normalize(g,p,s,data,b,old)
        if action=='preflight':
            return dict(ok=True,issues=issues(plan))
        new=not old or action=='branch'
        key='p'+uuid.uuid4().hex if new else old['id']
        plan.update(id=key,stage=sid,rev=uuid.uuid4().hex,actor=actor,updated=now(),frozen=False,
                    family=old['family'] if old else key,parent=(old['id'] if new else old['parent']) if old else '',
                    request=rid,signature=signature)
        if old and not new:
            plans.remove(old)
        plans.insert(0,plan)
        g.media_save(p,data)
        return dict(ok=True,plan=plan,issues=issues(plan))


def delivery(g,p,sid,data,key):
    from .content import find
    item=find(data,sid,key)
    checked(item.get('origin')=='film' and item.get('file'),'请选已合成短片')
    job=film.job_for(data,sid,item['job'])
    checked(job['status']=='done' and job['output']==key,'成片记录无效')
    folder=film.job_dir(g,p,job['id'])
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        z.write(g.media_file_path(p,item['file']),'短片.mp4')
        if (folder/'captions.srt').stat().st_size:
            z.write(folder/'captions.srt','字幕.srt')
    return out.getvalue()


def serve(g,h,p,s,parts,body):
    sid=s['id']
    if body is not None:
        checked(len(parts)==5 and isinstance(body,dict) and h.headers.get('X-Geo-Action')=='consultant','请从工作台提交')
        return h._json(200,mutate(g,p,s,body,h.user['name']))
    data=g.media_load(p)
    if len(parts)==5:
        return h._json(200,dict(ok=True,plans=summaries(data,sid),
            references=rank_references(data,sid)))
    if len(parts)==7 and parts[6]=='delivery':
        return h._send_bytes(delivery(g,p,sid,data,parts[5]),'application/zip','客户交付.zip')
    checked(len(parts)==6,'无效路径')
    plan=locate(data,sid,parts[5])
    return h._json(200,dict(ok=True,plan=plan,issues=issues(plan)))
