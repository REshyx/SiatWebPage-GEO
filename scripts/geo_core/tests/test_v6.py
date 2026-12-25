"""V6 acceptance tests. External providers replaced by deterministic responses."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, Mock
from .. import workspace as w


class Project(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(setattr,w,'G',w.G)
        self.sent=[]
        def ask(model,q,mode,cfg):
            self.sent.append([model,q,cfg])
            return dict(answer='原文 '+q,native='fixture',trace=[dict(ok=True)])
        self.g=SimpleNamespace(V6=True,log=Mock(),PROJECTS=Path(temp.name)/'projects',RESEARCH_MAX_RUNS=40,
            DEFAULT_PLATFORMS=['qwen/q','ark/a','deepseek/d'],jsonl_rows=lambda _:[],list_sources=lambda _:[],
            research_native=ask,research_citations=lambda a,r:[])
        stub=patch.object(w,'kick')
        stub.start()
        self.addCleanup(stub.stop)
        w.recover(self.g)
        self.p=self.create()
        self.models=self.g.DEFAULT_PLATFORMS[:1]

    def create(self):
        p=self.g.PROJECTS/w.uid('p')
        p.mkdir(parents=True)
        (p/'meta.json').write_text('{}')
        w.ps.create(w,p,'同名')
        return p

    def read(self):
        with w.db() as c:
            return w.get(c,self.p.name)

    def cmd(self,action,**kw):
        result=w.command(self.p,dict(dict(action=action,rev=self.read()['rev'],key=w.uid('key'),selection=getattr(self,'selection','')),**kw))
        if action=='selectEvidence':
            self.selection=result['selection']
        return result

    def start(self):
        e=w.view(self.p,'')['workspace']['estimate']
        return dict(manifest=e['manifest'],confirmed=True,calls=e['calls'],seal=e['seal'])

    def one(self):
        self.cmd('manual',texts=['附近哪家店好？'],models=self.models)
        self.cmd('start',**self.start())
        w.drain(self.p.name)

    def test_chain(self):
        self.assertTrue(w.chat(self.p,question='开始研究'))
        q=dict(texts=['哪家店比较可靠？'],models=self.models)
        self.assertEqual(w.ps.preview(w,self.read(),dict(q,action='manual'))['calls'],1)
        self.cmd('manual',**q)
        args=self.start()
        self.assertEqual(self.sent,[])
        with self.assertRaises(ValueError):
            self.cmd('start',**dict(args,calls=2))
        self.assertEqual(self.cmd('start',**args),self.cmd('start',**args))
        w.drain(self.p.name)
        a=self.read()
        self.assertEqual(len(a['answers']),1,a['cells'])
        self.assertEqual(len(self.sent),1)
        self.cmd('countEvidence',ids=list(a['answers']))
        self.one()
        self.cmd('countEvidence',ids=list(self.read()['answers']))
        self.assertEqual([r['first'] for r in self.read()['counts']],[1,2])
        self.assertFalse(w.view(self.create(),'')['workspace']['answers'])
        self.assertTrue(w.chat(self.p))
        with w.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM tasks").fetchone()[0],2)
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='stages'").fetchone())


    def test_matrix(self):
        self.cmd('manual',texts=['哪家比较好'+str(i) for i in range(6)],models=self.g.DEFAULT_PLATFORMS[:2])
        self.cmd('start',**self.start())
        provider=self.g.research_native
        def ask(model,q,mode,cfg):
            if model=='ark/a' and q.endswith('1'):
                raise ValueError('模拟失败')
            return provider(model,q,mode,cfg)
        with patch.object(self.g,'research_native',ask):
            w.drain(self.p.name)
        s=self.read()
        self.assertEqual(len(s['answers']),11)
        m=s['manifests'][0]
        self.cmd('matrix',manifest=m['id'],matrix={m['rows'][0]['id']:self.models})
        self.assertEqual(self.start()['calls'],1)
        self.cmd('start',**self.start())
        w.drain(self.p.name)
        missing=[j['id'] for j in s['cells'] if j['state']=='failed']
        self.cmd('retry',ids=missing,calls=1)
        w.drain(self.p.name)
        self.cmd('repeat',id=next(iter(s['answers'])),calls=1)
        w.drain(self.p.name)
        a=self.read()
        self.assertEqual(len(a['answers']),14)
        self.assertEqual(sum(r['batchId']==m['id'] and r['kind']=='collect' for r in a['answers'].values()),12)
        self.assertEqual(sum(bool(j.get('retryOf')) for j in a['cells']),1)

    def test_sim(self):
        from .test_question_skill import QuestionStudy
        self.sid=self.p.name
        self.load=self.read
        self.cmd('questions',count=5,calls=7)
        s=QuestionStudy.work(self)
        cfg=w.simulation.initial(s)
        def base(plan):
            return [x['id'] for x in plan['rows'] if x['base']]
        def preview():
            return self.cmd('simPreview',config=cfg)['plan']
        original=base(preview())
        cfg['targets'][0]['weight']=8
        self.assertEqual(base(preview()),original)
        cfg.update(base=0,diagnostic=2,models=self.models)
        self.cmd('simSave',config=cfg,expected=preview()['simulationHash'])
        self.cmd('start',**self.start())
        w.drain(self.sid)
        cfg['seed']+=1
        self.cmd('simSave',config=cfg,expected=preview()['simulationHash'])
        self.assertEqual(len(self.read()['manifests']),2)
        selected=self.read()
        w.ps.scope.focus(selected)
        self.assertEqual(len(selected['_sourcePool']['raw']),15)
        self.assertEqual(len(selected['pool']),2)
        self.assertEqual(len(self.read()['answers']),2)
        self.cmd('simRefresh',part='audit',calls=2)
        QuestionStudy.work(self)
        self.assertEqual(self.read()['working'],2)
        self.assertEqual(len(self.read()['answers']),2)


    def test_simulation_after_other_batches(self):
        from .test_question_skill import QuestionStudy
        self.sid=self.p.name
        self.load=self.read
        self.cmd('questions',count=5,calls=7)
        cfg=w.simulation.initial(QuestionStudy.work(self))
        cfg.update(base=2,diagnostic=1,seed=17,locked=['Q01'])
        planned=self.cmd('simPreview',config=cfg)['plan']
        self.cmd('simSave',config=cfg,expected=planned['simulationHash'])
        first=self.read()['manifests'][-1]
        self.cmd('matrix',manifest=first['id'],matrix={first['rows'][0]['id']:self.models})
        self.assertEqual(w.simulation.current_plan(self.read())['id'],first['id'])
        self.cmd('manual',texts=['无关的手动补题？'],models=self.models,purpose='supplement')
        state=w.view(self.p,'')['workspace']
        self.assertEqual(state['simDefaults'],first['simulation'])
        self.assertEqual(self.cmd('simPreview',config=state['simDefaults'])['plan']['simulationHash'],first['simulationHash'])
        self.assertEqual(state['estimate']['calls'],1)
        self.cmd('simRefresh',part='audit',calls=2)
        s=QuestionStudy.work(self)
        self.assertEqual(s['simPrevious']['rows'],first['rows'])
        self.assertFalse(w.simulation.current_plan(s))

    def test_initial_review_pins_default_scope(self):
        self.one()
        self.cmd('review',calls=1)
        s=self.read()
        self.assertEqual(s['selections'][0]['id'],s['grants'][-1]['selection'])
        with patch.object(w.f,'ask',return_value={'rows':[[0,'未提及','','原答未提及',[],'结束','']]}):
            w.drain(self.p.name)
        self.assertEqual(self.read()['status'],'done')
        self.assertTrue(next(iter(self.read()['answers'].values()))['reviewed'])

    def test_open_and_named(self):
        self.cmd('manual',texts=['附近哪家店比较好？','同名到底好不好？'],models=self.models,use='求推荐')
        self.cmd('start',**self.start())
        w.drain(self.p.name)
        self.cmd('competeStudy',calls=0)
        rows=self.read()['competitions'][-1]['records']
        self.assertEqual(sum(r['scope']=='开放选购' for r in rows),1)

    def test_scope(self):
        self.one()
        self.one()
        self.one()
        a,b,c=[m['id'] for m in self.read()['manifests']]
        self.cmd('selectEvidence',batches={a:'primary',b:'control',c:'supplement'})
        self.cmd('demandStudy',calls=0)
        s=self.read()
        version=s['demandRuns'][0]['id']
        self.cmd('boardDecide',version=version,op='adopt',reason='初步采用')
        self.cmd('demandRefresh',version=version)
        other=self.read()['demandRuns'][-1]['id']
        self.cmd('boardDecide',version=other,op='adopt',reason='更新频数')
        self.cmd('boardDecide',version=version,op='adopt',reason='回到第一版')
        self.assertEqual(self.read()['blackboard']['heads']['behavior'],version)
        self.cmd('selectEvidence',batches={a:'primary',b:'primary'})
        self.cmd('demandStudy',calls=0)
        s=self.read()
        inputs=s['blackboard']['versions'][version]['inputs']
        self.assertEqual(len(inputs['answers']),1)
        self.assertEqual(len(s['demandRuns'][-1]['rows']),2)
        self.assertEqual(len(s['answers']),3)
        view=w.view(self.p,'',selection=self.selection)['workspace']
        self.assertEqual(view['evidenceScope']['counts']['primary']['first'],2)
        with self.assertRaises(ValueError):
            self.cmd('selectEvidence',batches={'foreign':'primary'})
        self.cmd('selectEvidence',use=inputs['scope'])
        s=self.read()
        w.ps.scope.request(s,self.selection)
        w.ps.scope.focus(s)
        self.assertEqual(len(s['answers']),1)
        self.assertEqual(len(w.board.view(s,'blackboard')['heads']),1)


    def test_delivery(self):
        self.one()
        self.cmd('snapshotCreate',title='项目快照',calls=0)
        self.cmd('report',offline=True,calls=0)
        view=w.view(self.p,'')['workspace']
        self.assertEqual(len(view['outputCatalog']),2)
        for item in view['outputCatalog']:
            for reason in ('观测','资料','判读'):
                self.cmd('requestGap',source=item['id'],reason=reason,text='附近哪家店',keyword='附近')
                gap=self.read()['requests'][-1]
                self.assertTrue(gap['codes'])
                with self.assertRaises(ValueError):
                    self.cmd('resolveGap',id=gap['id'],reason='没有依据')
                if reason=='观测':
                    hit=gap['hits'][0]
                    self.cmd('resolveGap',id=gap['id'],reason='已核对原文',decision='verified',proof=hit['id'],seal=w.digest(hit))
                else:
                    self.cmd('resolveGap',id=gap['id'],reason='样本不能证明该结论，保留限制',decision='limit')
        self.assertEqual(len(self.sent),1)
        self.assertEqual(len(self.read()['outputRefs']),2)
        self.cmd('label',id=next(iter(self.read()['answers'])),quote='',label='未提及')
        hit=w.view(self.p,'')['workspace']['affected'][0]
        self.assertEqual(hit['codes'],['E01'])
        self.cmd('recheckOutput',id=hit['id'],seal=hit['seal'],reason='原文复查，报告保留')
        pending=w.view(self.p,'')['workspace']['affected']
        self.assertEqual(len(pending),1)
        self.assertNotEqual(hit['kind'],pending[0]['kind'])
        self.cmd('recheckOutput',id=pending[0]['id'],seal=pending[0]['seal'],reason='独立核对')
        self.assertFalse(w.view(self.p,'')['workspace']['affected'])
        self.assertIn('scope',view['outputRefs'][view['reports'][0]['id']])


    def test_flexible_cover(self):
        from ..layout import folio
        from ..reports import outputs
        if not folio.available():
            self.skipTest('requires server font')
        self.one()
        self.cmd('manual',texts=['品牌怎么样？','能上门吗？'],models=self.g.DEFAULT_PLATFORMS)
        self.cmd('start',**self.start())
        w.drain(self.p.name)
        for m in self.read()['manifests']:
            s=self.read()
            w.ps.scope.select_for_comparison(s,m)
            rows=outputs.data(s)
            art=dict(palette=['392842','413890','908641','509867'])
            def compose():
                book=folio.Book('测试','洞察','标题','2026.12','GEO','记录')
                outputs.front(book,art,rows,outputs.groups(s,rows))
                book.section_start('研究','样本')
                book.para('观察')
                return book
            html,pdf=folio.publish(compose)
            self.assertIn('实收首答',html)
            self.assertTrue(pdf.startswith(b'%PDF'))


    def test_plan(self):
        a=dict(steps=['manual','start','countEvidence','demandStudy','recallStudy','sourceStudy','report'],goal='先看原问',texts=['能否上门？'])
        proposal=w.ps.planner.propose(w,self.p,a,'chat','mock','能否上门？')
        self.assertFalse(self.sent)
        for n,step in enumerate(a['steps']):
            view=w.view(self.p,'')['workspace']
            p=view['plans'][0]
            args=dict(position=n,plan=proposal['id'],hash=p['preview']['hash'],confirmed=True)
            if n==1:
                with self.assertRaises(ValueError):
                    self.cmd('runStep',**dict(args,confirmed=False))
                self.assertEqual(view['estimate']['calls'],p['preview']['calls'])
            self.cmd('runStep',**args)
            if step=='start':
                self.cmd('pause')
                w.drain(self.p.name)
                self.assertFalse(self.sent)
                self.cmd('resume')
                w.drain(self.p.name)
        self.assertEqual(self.read()['plans'][0]['state'],'已完成')
        self.assertEqual(len(self.sent),3)
        self.assertEqual(len(self.read()['reports']),1)
