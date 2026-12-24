"""Regression scenarios for project-based operation. Disposable providers and storage."""
from unittest import TestCase
from unittest.mock import patch
from . import test_v6, workspace as w, publication, outputs, folio
from . import evidence_scope as scope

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
        from . import research_book as rb
        self.wave()
        s=self.visible()
        for key in ('behavior','roles','special','evidence'):
            row=dict(key=key,name='复核',title='主题',summary='内容',limit='仅供观测',table=[])
            r=dict(id='test',keys=[key],findings=[row],valid=0,first=1,repeat=0,gaps=[],focus='观察',examples={},notes=[])
            text=dict(title='标题',basis='研究',lead='说明',close='回查',
                      sections=[dict(key=key,title='正文',body='测试',refs=[],contrast='核对',next='待查')])
            for book in ('insight','strategy'):
                for pages in (6,12):
                    draft=dict(text=text,art=dict(palette=['392842','413890','908641','509867']),delivery=dict(pages=pages))
                    snap,html,pdf=rb.render(s,r,book,draft)
                    self.assertTrue(pdf.startswith(b'%PDF'))
                    self.assertIn('原问与平台记录',html)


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

