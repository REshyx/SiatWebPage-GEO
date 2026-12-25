"""Regression scenarios for project-based operation. Disposable providers and storage."""
from unittest import TestCase
from unittest.mock import patch
from . import test_v6
from .. import workspace as w
from ..reports import publication, outputs
from ..layout import folio
from ..evidence import evidence_scope as scope

class Complete(TestCase):
    setUp=test_v6.Project.setUp
    read=test_v6.Project.read
    create=test_v6.Project.create
    cmd=test_v6.Project.cmd
    start=test_v6.Project.start

    def visible(self):
        s=self.read()
        scope.request(s,getattr(self,'selection',''))
        scope.focus(s)
        return s

    def view(self):
        return w.view(self.p,'',selection=getattr(self,'selection',''))['workspace']

    def wave(self,qs=None,**kw):
        self.cmd('manual',texts=qs or ['哪家有门店？'],models=self.models,**kw)
        self.cmd('start',**self.start())
        w.drain(self.p.name)
        return self.read()['manifests'][-1]['id']

    def test_grid(self):
        a=self.wave()
        real=self.g.research_native
        def ask(model,q,*args):
            if '失败' in q:raise ValueError('预置失败')
            return real(model,q,*args)
        with patch.object(self.g,'research_native',ask):
            b=self.wave(['失败题目一','成功题目二'])
        self.assertEqual(self.view()['evidenceScope']['batches'],{a:'primary'})
        self.assertEqual(w.monitor.frame(self.visible())['quality']['failed'],0)
        self.cmd('selectEvidence',batches={b:'primary'},platforms=self.models)
        self.assertEqual(self.visible()['manifests'][0]['calls'],2)
        self.assertEqual(self.view()['evidenceScope']['counts']['primary']['missing'],1)
        with w.db() as c:
            for rows in [w.suite.project(c,self.read()),w.sampling.index(w,c,self.read())]:
                self.assertEqual(len(rows['batches']),2)

    def test_no_auto_supplement(self):
        self.wave(purpose='supplement')
        self.assertFalse(self.visible()['answers'])
        with self.assertRaises(ValueError):
            self.cmd('report',offline=True,calls=0)

    def test_protocol(self):
        a=self.wave(qwenSearch='light')
        b=self.wave(qwenSearch='medium')
        c=self.wave(qwenSearch='medium')
        self.cmd('selectEvidence',batches={x:'primary' for x in (a,b,c)})
        rows,ev=publication.facts(self.visible())
        self.assertEqual(sorted((r['n'],r['q']) for r in rows),[(1,1),(2,1)])
        self.cmd('report',offline=True,calls=0)

    def test_review_recovery(self):
        a=self.wave()
        b=self.wave()
        with patch.object(w,'execute',side_effect=ValueError('错误')):
            for m in (a,b):
                self.cmd('selectEvidence',batches={m:'primary'})
                self.cmd('review',calls=1)
                w.drain(self.p.name)
        j=next(x for x in self.read()['cells'] if x['kind']=='review')
        self.assertFalse(j.get('replaced'))
        self.cmd('retry',ids=[j['id']],calls=1)

    def test_detailed_books(self):
        if not folio.available(): self.skipTest('server font')
        from ..reports import research_book as rb, report_pipeline as pipe
        from ..design import vector_plate
        from .. import study
        from .test_whitepaper import GenerativePlate
        self.wave()
        s=self.visible()
        for key in ('behavior','roles','special','evidence'):
            row=dict(key=key,name='复核',title='主题',summary='内容',limit='仅供观测',table=[])
            r=dict(id='test',keys=[key],findings=[row],valid=0,first=1,repeat=0,gaps=[],focus='观察',examples={},notes=[])
            r.update(hash='hash',seal='seal')
            text=dict(synthesis=dict(title='判断',argument='观察',rival='反例',test='核对',refs=[]),evidence={},title='标题',basis='研究',lead='说明',close='回查',
                      sections=[dict(key=key,title='正文',body='测试',refs=[next(iter(publication.codes(s).values()))],contrast='核对',next='待查')])
            for book in ('insight','strategy'):
                for pages in (6,12):
                    brief=dict(thesis='判断',order=[key])
                    art=vector_plate.validate(GenerativePlate().specs(),dict(chapters={}))
                    art.update(charts=[key],briefHash=study.digest(brief))
                    draft=dict(text=text,art=art,version=pipe.VERSION,at='2026-12-25',proof=dict(after=study.digest(text)),
                        plan=dict(hash='hash',editorial=brief),route=dict(vision=''),trace={},delivery=dict(pages=pages))
                    snap,html,pdf=rb.render(s,r,book,draft)
                    self.assertTrue(pdf.startswith(b'%PDF'))
                    self.assertEqual(snap['pipeline']['version'],pipe.VERSION)
                    self.assertIn('附录',html)
                    self.assertIn('阅读目录',html)
                    self.assertGreaterEqual(snap['pages'],6)


    def test_annotations_and_heads(self):
        a=self.wave(['同名品牌怎么样？'])
        b=self.wave()
        def select(mid,**kw):
            self.cmd('selectEvidence',batches={mid:'primary'},**kw)
            return self.selection
        def adopt():
            self.cmd('demandStudy',calls=0)
            version=self.read()['demandRuns'][-1]['id']
            self.cmd('boardDecide',version=version,op='adopt',reason='测试复核')
            return version
        first=select(a,business='城东')
        x=adopt()
        self.cmd('boardDecide',op='lock',version=x,reason='保留')
        other=select(b,business='全市')
        y=adopt()
        self.cmd('selectEvidence',use=first)
        self.assertEqual(self.visible()['blackboard']['heads']['behavior'],x)
        key=next(iter(self.visible()['answers']))
        self.cmd('label',id=key,quote='同名品牌',label='提及')
        self.assertFalse(self.visible()['answers'][key]['reviewed'])
        self.assertTrue(self.view()['evidenceScope']['changes']['marks'])
        latest=select(a,business='城东')
        self.assertNotEqual(first,latest)
        self.assertTrue(self.visible()['answers'][key]['reviewed'])
        self.assertTrue(self.visible()['blackboard']['locks']['behavior'])
        self.assertNotEqual(latest,select(a,business='城东',platforms=self.models))
        self.cmd('selectEvidence',use=other)
        self.assertEqual(self.visible()['blackboard']['heads']['behavior'],y)
        self.cmd('profile',profileRev=1,brand='新品牌',files=[])
        self.cmd('selectEvidence',use=first)
        self.assertEqual(self.visible()['brand'],'同名')
        self.cmd('report',offline=True,calls=0)
        self.assertEqual(self.read()['brand'],'新品牌')
        self.assertTrue(self.read()['answers'][key]['reviewed'])
        self.assertIn('品牌或授权资料有新版',self.view()['affected'][0]['reasons'])


    def test_drafts_filters_and_clone(self):
        self.cmd('manual',texts=['可以上门吗？'],models=self.models)
        first=self.start()
        self.cmd('manual',texts=['怎么预约？'],models=self.models)
        last=self.start()
        self.cmd('start',**first)
        w.drain(self.p.name)
        self.cmd('profile',brand='甲',profileRev=1,files=[])
        with self.assertRaises(ValueError):
            self.cmd('start',**last)
        old=self.read()['manifests'][0]
        q=old['rows'][0]['id']
        self.cmd('matrix',manifest=old['id'],matrix={q:self.g.DEFAULT_PLATFORMS[:2]},qwenSearch='light',purpose='recollect')
        m=self.read()['manifests'][-1]
        self.assertEqual((m['qwenSearch'],m['calls'],m['purpose']),('light',2,'recollect'))
        self.cmd('start',**self.start())
        w.drain(self.p.name)
        self.assertEqual(len(self.read()['answers']),3)
        ids=list(self.read()['answers'])[1:]
        self.cmd('repeatSet',ids=ids,previous={k:0 for k in ids},calls=2,confirmed=True)
        w.drain(self.p.name)
        self.assertEqual(sum(x['kind']=='repeat' for x in self.read()['answers'].values()),2)

    def test_pool_history(self):
        a=self.wave(['甲区取件怎么预约？','哪家店比较近？'],origin='真实采集')
        b=self.wave(['哪家店比较近？','怎样查看进度？'],purpose='supplement')
        frame=self.cmd('framePreview',frames=[a,b])['frame']
        self.assertEqual((frame['seen'],frame['unique'],frame['eligible']),(4,3,2))
        self.cmd('frameSample',frames=[a,b],frameHash=frame['hash'],seed=9,models=self.models,base=2,diagnostic=1,repeat=1)
        m=self.read()['manifests'][-1]
        self.assertEqual(m['calls'],3)
        self.assertEqual(len(m['repeatRows']),1)
        self.assertFalse(any(q['base'] and q['supplement'] for q in m['rows']))
        self.assertEqual(sum(len(x['sources']) for x in m['frame']['rows']),4)


    def propose(self,steps,**kw):
        return w.ps.planner.propose(w,self.p,dict(goal='怎么选洗衣机？',steps=steps,**kw),'chat','mock','怎么选洗衣机？',getattr(self,'selection',''))

    def step(self,i,chain=False):
        x=self.view()['plans'][-1]
        return self.cmd('runStep',plan=x['id'],position=i,hash=x['preview']['hash'],confirmed=True,chain=x['chain'] if chain else [])

    def test_chain_with_recovery(self):
        p=self.propose(['manual','start','countEvidence','demandStudy','competeStudy','sourceStudy','snapshotCreate','report'],texts=['怎么选洗衣机？'],use='求推荐')
        self.step(0)
        first=self.read()['manifests'][-1]['id']
        self.cmd('manual',texts=['另一位同事的工作？'],models=self.models)
        self.step(1)
        w.drain(self.p.name)
        self.assertEqual(set(x['batchId'] for x in self.read()['answers'].values()),{first})
        self.step(2,True)
        s=self.read()
        self.assertEqual(s['plans'][-1]['state'],'已完成')
        self.assertEqual(len(s['reports']),1)
        self.assertEqual(len(s['competitions']),1)
        self.assertEqual(len(s['demandRuns']),1)
        self.assertEqual(len(self.view()['outputCatalog']),2)

    def test_plan_integrity(self):
        self.wave()
        p=self.propose(['review','publishBooks'])
        old=self.view()['plans'][-1]['preview']
        self.wave(['哪家店上门？'])
        self.assertNotEqual(self.view()['plans'][-1]['preview']['hash'],old['hash'])
        with self.assertRaises(ValueError):self.cmd('runStep',position=0,plan=p['id'],hash=old['hash'],confirmed=True)
        for n in (0,1):
            with self.assertRaises(ValueError):
                self.cmd('continuePlan',plan=p['id'],position=n,reason='没有执行')
            self.cmd('continuePlan',plan=p['id'],position=n,reason='尚未执行',skip=True)
        self.assertEqual(self.read()['plans'][-1]['state'],'结束 · 有跳过项')

    def test_extra_actions(self):
        self.models=self.g.DEFAULT_PLATFORMS
        self.wave(['怎么选择洗衣机？','同名靠谱吗？','有线下门店吗？'],use='求推荐')
        self.propose(['brandStudy','competeStudy','researchTask','strategyRun','special','publishBooks'])
        for n in range(6):
            self.step(n)
        s=self.read()
        self.assertTrue(s['labs'])
        self.assertEqual(s['plans'][-1]['state'],'执行中')
        self.assertEqual([x['kind'] for x in s['cells'][-5:]],['geoEditor','geoWrite','geoArt','geoProof','geoPrint'])

    def test_limit(self):
        with patch.dict('os.environ',{'GEO_V3_STAGE_CALLS':'1'}):
            with patch.object(self.g,'research_native',side_effect=ValueError('失败')):
                self.wave()
            with self.assertRaises(ValueError):
                self.cmd('retry',ids=[self.read()['cells'][0]['id']],calls=1)

    def test_gap(self):
        a=self.wave()
        b=self.wave(['乙区能否办理？'])
        self.cmd('selectEvidence',batches={a:'primary',b:'control'})
        self.cmd('report',offline=True,calls=0)
        source=self.read()['reports'][0]['id']
        self.cmd('requestGap',source=source,reason='观测',section='一',text='乙区')
        item=self.view()['requests'][-1]
        hit=item['hits'][0]
        self.assertEqual(hit['role'],'对照')
        with self.assertRaises(ValueError):self.cmd('resolveGap',id=item['id'],decision='verified',proof=hit['id'],seal=hit['seal'],reason='观察')
        self.wave(['乙区有哪些新店？'],purpose='supplement')
        self.cmd('refreshGap',id=item['id'])
        hit=self.view()['requests'][-1]['hits'][-1]
        self.cmd('resolveGap',id=item['id'],decision='verified',proof=hit['id'],seal=hit['seal'],reason='核对新增原答，未推断覆盖所有地区')
        self.assertEqual(self.read()['requests'][-1]['proof']['code'],'E03')


class Production(TestCase):
    def test_content_and_pack(self):
        import importlib, tempfile, zipfile, io
        from pathlib import Path
        from ..studio import content
        g=importlib.import_module('geo-api')
        with tempfile.TemporaryDirectory() as td, patch.object(g,'V6',True),patch.object(g,'PROJECTS',Path(td)/'projects'),patch.object(w,'G',g):
            g.PROJECTS.mkdir()
            w.recover(g)
            p=g.project_dir(g.create_project('图文交接')['id'])
            doc=g.save_source(p,'说明.md','公开的产品说明')['name']
            w.command(p,dict(action='profile',key='file',profileRev=1,rev=1,brand='示范',files=[doc]))
            g.save_source_upload(p,'原图.jpg',b'jpeg',media_only=True)
            g.save_source_upload(p,'片段.mp4',b'mp4',media_only=True)
            img,vid=sorted(content.uploads(g,p).values(),key=lambda r:r['kind'])
            with w.db() as c:s=w.get(c,p.name)
            def make(k,prompt,**kw):
                return content.mutate(g,p,s,dict(action='save',kind=k,title='测试',prompt=prompt,refs=['D1'],**kw))['item']
            copy=make('copy','公开产品说明',pictures=[img['id']])
            with zipfile.ZipFile(io.BytesIO(content.package(g,p,s,copy))) as z:
                self.assertEqual(z.read('images/1.jpg'),b'jpeg')
            self.assertTrue(make('video','样片',ref=img['id'])['ref'])
            self.assertTrue(make('image','素材参考',ref=img['id'])['ref'])
            self.assertTrue(make('script','5｜产品示意｜无｜示意')['scenes'])
            proposal=w.ps.planner.propose(w,p,dict(goal='补充资料',steps=['content']),'chat','mock','整理')
            v=w.view(p,'')['workspace']
            w.command(p,dict(action='runStep',key='create',confirmed=True,rev=v['rev'],plan=proposal['id'],
                            position=0,hash=v['plans'][-1]['preview']['hash']))
            v=w.view(p,'')['workspace']
            self.assertEqual(len(v['outputCatalog']),5)
            self.assertEqual(v['plans'][-1]['state'],'已完成')


class Verification(TestCase):
    setUp=Complete.setUp
    wave=Complete.wave
    cmd=Complete.cmd
    read=Complete.read
    start=Complete.start
    create=Complete.create
    def test_citation_local(self):
        from ..reports.research_book import paragraph
        ctx={'E01':{'quote':'石头 P30 作为候选'},'E02':{'question':'另一题'} }
        def check(t):
            return paragraph(dict(body=t,refs=['E01']),'body','第一章',ctx)
        self.assertEqual(check(['型号','P30']),'型号P30')
        self.assertIn('P30',check('石头 P30 是候选〔E01〕'))
        for v in ('另一题〔E02〕','石头 P31','提及率90%','99份','https://example.org','E999','P3'):
            with self.assertRaisesRegex(ValueError,'第一章'):check(v)

    def test_search(self):
        self.wave()
        s=self.read()
        with w.db() as c:
            def lookup(q):return outputs.project_find(w,c,self.p,s,q)
            self.assertEqual(lookup(''),[])
            for a in s['answers'].values():
                a['trace']=['唯一检索记录']
                a['answer']='这是本项目内的唯一回答'
                break
            for q in ('唯一回答','唯一检索记录'):
                self.assertEqual([x[0] for x in lookup(q)],['ref:'+a['id']])
            self.assertEqual(lookup('另一个项目'),[])


    def test_unrelated_experiment(self):
        from ..research import inquiry, specialist
        self.wave()
        s=self.read()
        h=inquiry.fingerprint(s)
        s['labs']=[{'plan':{'id':'unrelated'}}]
        with patch.object(specialist,'fingerprint',return_value='plan'):
            match=inquiry.matcher(s)
            self.assertTrue(match(dict(hash=h,keys=['roles','evidence'])))
            self.assertFalse(match(dict(hash=h,keys=['roles','special'])))
            s['brand']='更新'
            self.assertFalse(inquiry.matcher(s)(dict(hash=h,keys=['roles'])))


    def test_book_prompt_keys(self):
        from ..reports import research_book as rb
        with patch.object(rb.agents,'pack',return_value=({}, {}, {})),patch.object(rb.agents,'budgeted',side_effect=RuntimeError('capture')) as ask:
            with self.assertRaisesRegex(RuntimeError,'capture'):
                rb.write(None,{},dict(keys=['roles','evidence']),dict(book='strategy'),{}, {})
            prompt=ask.call_args.args[3]
            self.assertIn('"keys":["roles","evidence"]',prompt)
            self.assertNotIn('"所选方向键"',prompt)


    def test_volume_citations(self):
        from ..reports.research_book import citations
        seen={f'E{i:02}':{} for i in range(1,6)}
        self.assertEqual(citations(dict(refs=list(seen)),seen,'总编',True),list(seen))
        for refs in (list(seen),['E99'],['Q01'],[],['E01',{}]):
            with self.assertRaises(ValueError):citations(dict(refs=refs),seen,'章节')


    def test_reflow_uses_original(self):
        from ..research import research_flow as rf
        from ..reports import research_book as rb
        a=self.wave()
        self.cmd('selectEvidence',batches={a:'primary'})
        original=self.selection
        self.cmd('researchTask',module='roles+evidence',mode='local',calls=0,confirmed=True,focus='对比')
        with w.db(True) as c:
            s=w.get(c,self.p.name)
            scope.request(s,original)
            scope.focus(s)
            r=s['researchRuns'][-1]
            snap=dict(layout=rf.pipe.LAYOUT,title=rf.VOLUMES['strategy'],research=r,article={},delivery={},artwork={},proof={},at='today',pages=8,figures=1,
                      pipeline=dict(version=rf.pipe.VERSION,issued='today',plan={},models={},trace={},book='strategy',state='通过'))
            rf.merge(w,c,s,dict(kind='geoPrint',run=r['id'],book='strategy'),(snap,'TEST',b'OLD'))
            key=s['readings'][0]['id']
            w.save(c,s,'test')
        other=self.wave(['第二批？'])
        self.cmd('selectEvidence',batches={other:'primary'})
        with patch.object(rf.pipe.Engine,'render',return_value=(snap,'NEW',b'NEW')) as render:
            self.cmd('deliveryReflow',id=key,confirmed=True,calls=0)
            self.assertEqual(render.call_args.args[1]['id'],r['id'])
        s=self.read()
        self.assertEqual(len(s['readings']),2)
        self.assertEqual(s['outputRefs'][s['readings'][0]['id']]['scope'],original)
        with w.db() as c:self.assertEqual(c.execute('SELECT pdf FROM reports WHERE id=?',(key,)).fetchone()[0],b'OLD')


    def test_material_impact(self):
        from ..study import digest
        old=dict(brand='甲',profileRev=1,sourceHash='v1')
        s=dict(brand='甲',profileRev=2,_profiles={1:old},sourceCopies=[dict(name='A',text='same'),dict(name='B',text='updated')])
        frozen=dict(profile=1)
        affected=lambda name:outputs.profile_changed(s,dict(kind='作品',materials={name:digest('same')}),frozen)
        self.assertFalse(affected('A'))
        self.assertTrue(affected('B'))
        self.assertTrue(affected('missing'))
        self.assertFalse(outputs.profile_changed(s,dict(kind='监测'),frozen))
        s['brand']='乙'
        self.assertTrue(outputs.profile_changed(s,dict(kind='监测'),frozen))
        self.assertTrue(affected('A'))

