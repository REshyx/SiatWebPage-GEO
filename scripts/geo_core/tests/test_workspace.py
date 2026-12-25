"""No network or real projects. Run with python3 -B -m unittest geo_core.tests.test_workspace."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from ..layout import folio
from .. import workspace as w, study as f
from ..reports import publication as pub


class TestStage(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr,w,'G',w.G)
        self.g=SimpleNamespace(PROJECTS=Path(self.tmp.name)/'projects',RESEARCH_MAX_RUNS=40,
                              DEFAULT_PLATFORMS=['qwen/q','ark/a','deepseek/d'],jsonl_rows=lambda _:[],list_sources=lambda _:[])
        self.p=self.g.PROJECTS/'测试'
        self.p.mkdir(parents=True)
        self.stub=patch.object(w,'kick')
        self.stub.start()
        self.addCleanup(self.stub.stop)
        w.recover(self.g)
        self.b=dict(action='create',key='initial',brand='示例品牌')
        self.res=w.command(self.p,self.b)
        self.sid=self.res['stage']

    def load(self):
        with w.db() as c:
            return w.get(c,self.sid)

    def cmd(self,action,**kw):
        return w.command(self.p,dict(key=w.uid('request'),stage=self.sid,rev=self.load()['rev'],action=action,**kw))

    def pool(self):
        return [dict(id=str(i),origin='模拟',intent='主题'+str(i%5),named=i%2==0,score=i%4,
                     text='原文'+str(i),members=[str(i)]) for i in range(24)]

    def plan(self):
        s=self.load()
        s['pool']=self.pool()
        with w.db(True) as c:
            w.save(c,s,'test')
        self.cmd('preview',seed=19,base=15,diagnostic=0,excluded=['22','23'])
        return self.load()['manifests'][-1]

    def test_research_and_delivery_commands(self):
        from .test_evidence_store import dataset
        s=self.load()
        for name,value in dataset().items():
            if name not in ('id','models','sourceCopies'):
                s[name]=value
        for q in s['pool']:
            q.update(score=1,origin='模拟',members=[q['id']])
        for a in s['answers'].values():
            a.update(trace=[],at='2026-12-24')
        with w.db(True) as c:
            w.save(c,s,'test')
        for action in ('geoRun','geoReport','labPublish','strategyBook'):
            with self.assertRaisesRegex(ValueError,'交付中心'):
                self.cmd(action,books=['insight'])
        self.cmd('researchTask',module='roles+evidence',calls=0,confirmed=True)
        self.assertEqual(self.load()['researchRuns'][0]['keys'],['roles','evidence'])
        cfg=dict(kind='strategy',writer=s['models'][0],judge=s['models'][1],focus='选购',pages=32)
        self.cmd('deliverySave',options=dict(hold=True,frame=''),**cfg)
        v=w.view(self.p,self.sid)['stage']
        self.assertTrue(v['deliveryOptions']['hold'])
        self.assertEqual(v['delivery']['level'],2)
        self.assertEqual(v['researchHistory'][0]['origin'],'专项研究')
        self.cmd('deliveryResearch',module='combine',calls=0,confirmed=True,**cfg)
        v=w.view(self.p,self.sid)['stage']
        self.assertEqual(len(v['inquiry']['runs']),2)
        self.assertFalse(v['grants'])
        self.assertEqual(v['researchHistory'][-1]['origin'],'交付中心')
        with patch.object(w.press.folio,'available',return_value=True):
            self.cmd('deliveryBuild',confirmed=True,calls=16,run=v['inquiry']['runs'][0]['id'],**cfg)
        self.assertEqual(self.load()['cells'][-1]['kind'],'pressPrint')

    def test_fork_revision_preserves_original(self):
        self.g.list_sources=lambda p:[dict(name='范围')]
        self.g.source_text=lambda p,n:'存档摘录'
        self.cmd('documents',files=['范围'])
        self.plan()
        before=self.load()
        child=self.cmd('suite',op='batch',taskName='复采批次',taskDate='2026-12-22')
        with w.db() as c:
            copy=w.get(c,child['stage'])
        self.assertEqual(copy['engagement'],before['engagement'])
        self.assertEqual(copy['material'],before['material'])
        self.assertEqual(copy['pool'],before['pool'])
        self.assertFalse(copy['manifests'])
        child=self.cmd('suite',op='fork',taskName='修订',copies=[],region='郑州')
        with w.db() as c:
            v=w.get(c,child['stage'])
        self.assertFalse(v['material'])
        self.assertFalse(v['pool'])
        self.assertEqual(before,self.load())

    def test_pool_import_is_atomic_and_local(self):
        row=dict(date='2026-12-23',text='真实原问',count='2',source='到访记录')
        with self.assertRaises(ValueError):
            self.cmd('suite',op='bank',rows=[row,row])
        self.assertNotIn('ledger',self.load())
        self.cmd('suite',op='bank',rows=[row])
        key=self.load()['ledger'][0]['id']
        self.cmd('suite',op='reuse',source=self.sid,keys=[key])
        self.assertEqual(self.load()['pool'][0]['text'],row['text'])
        with self.assertRaises(FileNotFoundError):
            self.cmd('suite',op='reuse',source='unknown',keys=[key])
        with self.assertRaises(ValueError):
            self.cmd('suite',op='external',rows=[dict(row,client='App',model='M',auth='',qid='P1')])

    def test_passive_monitor_rejects_old_scheduler(self):
        self.assertIsNone(w.suite.start(w))
        with self.assertRaisesRegex(ValueError,'快照'):
            self.cmd('suite',op='schedule',armed=True,status='自动')
        self.assertFalse(self.load()['cells'])
        self.assertNotIn('schedules',self.load())

    def test_draft_validation_never_blocks_question_records(self):
        self.plan()
        s=self.load()
        s['editions']=[dict(id='incompatible',pack={},series='v',number=1,spec={},
                            at=f.now(),parent='',report=None,review=None,chapters=[])]
        with w.db(True) as c:
            w.save(c,s,'test')
        with patch.object(w.ed,'audit',side_effect=ValueError('old length limit')):
            page=w.view(self.p,self.sid)['stage']
        self.assertEqual(page['unavailableEditions'],['incompatible'])
        self.assertEqual(page['pool'],s['pool'])
        self.assertEqual(self.load()['editions'],s['editions'])

    def test_copy_design_is_not_a_dispatch(self):
        self.plan()
        self.cmd('preview',seed=24,base=3,diagnostic=2,models=self.load()['models'],qwenSearch='auto')
        original=self.load()
        m=original['manifests'][-1]
        args=dict(op='batch',sourceStage=self.sid,manifest=m['id'],taskGroup='基线',
                  taskName='第二组',taskDate='2026-12-23',models=m['models'][:2],arkSearch='web_search')
        res=self.cmd('suite',**args)
        with w.db() as c:
            new=w.get(c,res['stage'])
            listing=w.sampling.index(w,c,new)['batches']
        self.assertEqual(len(listing),2)
        self.assertEqual(listing[0]['task'],'基线')
        draft=new['manifests'][0]
        self.assertEqual(m['qwenSearch'],'auto')
        self.assertEqual(draft['qwenSearch'],'medium')
        self.assertIn('medium',draft['scope'])
        self.assertEqual({x['qwenSearch'] for x in listing},{'medium','auto'})
        self.assertEqual(draft['rows'],m['rows'])
        self.assertEqual(draft['calls'],len(m['rows'])*2)
        self.assertEqual(new['grants']+new['cells'],[])
        self.assertFalse(new['answers'])
        self.assertNotIn('started',draft)
        fixed=[r['id'] for r in m['rows'] if r['base']]
        for bad in ([fixed[0]],['missing'],['4','4']):
            with self.assertRaises(ValueError):
                self.cmd('suite',**args,strategy='手动',diagnosticIds=bad)
        k=next(x['id'] for x in original['pool'] if x['id'] not in fixed)
        other=self.cmd('suite',**args,strategy='手动',diagnosticIds=[k],qwenSearch='low')
        with w.db() as c:
            copy=w.get(c,other['stage'])
        selected=copy['manifests'][0]
        self.assertEqual(selected['qwenSearch'],'low')
        self.assertIn('low',selected['scope'])
        self.assertEqual([x['id'] for x in selected['rows']],fixed+[k])
        self.assertEqual(selected['calls'],8)
        self.assertEqual(original,self.load())
        with self.assertRaises(FileNotFoundError):
            self.cmd('suite',**dict(args,sourceStage='missing'))
        self.sid=other['stage']
        self.cmd('start',manifest=selected['id'],calls=8)
        self.assertEqual(len(self.load()['cells']),8)

    def test_documents_are_scoped_and_frozen(self):
        raw={'甲':'甲业务\n电话 12345678','乙':'乙服务','丙':'未授权'}
        self.g.list_sources=lambda p:[dict(name=n) for n in raw]
        self.g.source_text=lambda p,n:raw[n]
        self.cmd('documents',files=['甲','乙'])
        snap=self.load()
        self.assertEqual([v['text'] for v in snap['sourceCopies']],['甲业务','乙服务'])
        self.assertNotIn('未授权',snap['material'])
        raw['甲']='后改文本'
        public=w.view(self.p,self.sid)['stage']
        self.assertNotIn('sourceCopies',public)
        self.assertNotIn('material',public)
        self.assertEqual([v['name'] for v in public['attachments']],['甲','乙'])
        self.plan()
        with self.assertRaises(ValueError):
            self.cmd('documents',files=[])
        self.assertEqual(self.load()['material'],snap['material'])

    def test_invalid_documents_do_not_change_assignment(self):
        self.g.list_sources=lambda p:[dict(name='排队',status='pending'),dict(name='空白')]
        self.g.source_text=lambda p,n:''
        before=self.load()
        for names in [['其他'],['排队'],['空白'],['空白','空白'],list('一二三四五六七八九')]:
            with self.assertRaises(ValueError):
                self.cmd('documents',files=names)
        self.assertEqual(before,self.load())

    def test_idempotence_and_scope(self):
        self.assertEqual(w.command(self.p,self.b),self.res)
        with self.assertRaises(w.Conflict):
            w.command(self.p,dict(self.b,brand='其他'))
        p2=self.g.PROJECTS/'另一项目'
        p2.mkdir()
        w.command(p2,self.b)
        with self.assertRaises(FileNotFoundError):
            w.view(p2,self.sid)
        with self.assertRaises(w.Conflict):
            w.command(self.p,dict(stage=self.sid,rev=0,key='x',action='discover',calls=1))

    def test_partition_budget(self):
        m=self.plan()
        self.assertEqual([len(q)*3 for q in m['batches']],[39,6])
        for n in [39,40,41,44]:
            with self.assertRaises(ValueError):
                self.cmd('start',manifest=m['id'],calls=n)
            self.assertFalse(self.load()['cells'])
        self.cmd('start',manifest=m['id'],calls=45)
        self.assertEqual(len(self.load()['cells']),45)
        self.cmd('pause')
        w.recover(self.g)
        self.assertEqual(self.load()['status'],'paused')
        self.cmd('prioritize',qid=m['rows'][1]['id'])
        self.assertEqual(self.load()['cells'][0]['qid'],m['rows'][1]['id'])
        self.cmd('cancel')
        self.assertTrue(all(x['state']=='cancelled' for x in self.load()['cells']))

    def test_race(self):
        m=self.plan()
        def competing(i):
            try:
                w.command(self.p,dict(stage=self.sid,rev=2,action='start',manifest=m['id'],calls=45,key=str(i)))
                return True
            except w.Conflict:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(competing,range(2))),1)
        self.assertEqual(len(self.load()['grants']),1)

    def test_recovery(self):
        self.cmd('discover',calls=1)
        w.recover(self.g)
        self.assertEqual(self.load()['status'],'queued')
        s=self.load()
        j=s['cells'][0]
        j.update(state='running',attempt='abc')
        s['status']='running'
        with w.db(True) as c:
            w.save(c,s,'sent')
        w.recover(self.g)
        self.assertEqual(self.load()['status'],'unknown')
        with self.assertRaises(ValueError):
            self.cmd('resume')
        self.cmd('resolve')
        self.cmd('resume')
        self.assertEqual(self.load()['cells'][0]['state'],'failed')

    def test_rolling_pause_and_boundary(self):
        from threading import Event
        import os
        started,release,refilled=Event(),Event(),Event()
        s=self.load()
        s['cells']=[w.make('collect',model=m,qid=str(q),batch=int(q>=3),grant='g',manifest='m')
                    for q in range(5) for m in ['qwen/q','ark/a']]
        s['status']='queued'
        with w.db(True) as c:
            w.save(c,s,'rolling')
        def run(stage,j,log):
            if j['qid']=='0' and j['model']=='ark/a':
                started.set()
                release.wait(8)
            if j['qid']=='2':
                refilled.set()
            return dict(id=j['id'])
        with patch.dict(os.environ,GEO_V3_GROUPS='2'),patch.object(w,'execute',side_effect=run) as execute,patch.object(w,'merge'):
            with ThreadPoolExecutor(1) as pool:
                future=pool.submit(w.drain,self.sid)
                try:
                    self.assertTrue(started.wait(4) and refilled.wait(4))
                    with w.db(True) as c:
                        live=w.get(c,self.sid)
                        w.change(c,self.p,live,dict(action='pause'))
                        w.save(c,live,'pause')
                finally:
                    release.set()
                future.result()
            self.assertEqual(execute.call_count,6)
            self.assertEqual(self.load()['status'],'paused')
            self.cmd('resume')
            w.drain(self.sid)
            self.assertEqual(execute.call_count,10)
            self.assertEqual(len(set(j['attempt'] for j in self.load()['cells'])),10)
            self.assertEqual(self.load()['status'],'done')

    def test_commit_once(self):
        self.cmd('discover',calls=1)
        with patch.object(w,'execute',return_value=dict(brief='已确认')) as task:
            w.drain(self.sid)
            w.recover(self.g)
            w.drain(self.sid)
            self.assertEqual(task.call_count,1)
        self.assertEqual(self.load()['brief'],'已确认')

    def test_exclusion_and_full_coverage(self):
        m=self.plan()
        self.assertFalse({'22','23'}&{x['id'] for x in m['rows']})
        self.assertEqual(m['rows'],w.preview(self.load(),dict(seed=19,base=15,diagnostic=0,excluded=['22','23']))['rows'])
        with self.assertRaises(ValueError):
            w.preview(self.load(),dict(selected=[]))
        with self.assertRaises(ValueError):
            f.groups(dict(raw=[dict(id='Q01')]),[[1,'主题','Q01','了解',3,'原因']])

    def test_search_choice_sealed_and_legacy(self):
        m=self.plan()
        self.assertEqual(m['arkSearch'],'web_search')
        self.assertEqual(m['qwenSearch'],'medium')
        self.assertIn('medium',m['scope'])
        s=self.load()
        with self.assertRaises(ValueError):
            w.preview(s,dict(arkSearch='bogus'))
        plan=s['manifests'][-1]
        plan['arkSearch']='ai_search'
        with self.assertRaisesRegex(ValueError,'清单不一致'):
            w.change(None,self.p,s,dict(action='start',manifest=m['id'],calls=m['calls']))
        plan['arkSearch']='web_search'
        plan['qwenSearch']='light'
        with self.assertRaisesRegex(ValueError,'清单不一致'):
            w.change(None,self.p,s,dict(action='start',manifest=m['id'],calls=m['calls']))
        del plan['qwenSearch']
        del plan['arkSearch']
        plan['hash']=f.digest([plan['rows'],plan['models'],plan['seed']])
        w.change(None,self.p,s,dict(action='start',manifest=m['id'],calls=m['calls']))
        self.assertEqual(len(s['cells']),m['calls'])

    def test_no_private_context(self):
        m=self.plan()
        self.g.research_native=lambda model,q,mode,config:dict(answer=q,trace=[],native='mock')
        self.g.research_citations=lambda x,r:[]
        s=self.load()
        s.update(brief='机密',material='机密')
        j=w.make('collect',model='qwen/q',qid='x',text=m['rows'][0]['text'])
        r=f.answer(self.g,s,j,{})
        self.assertEqual(r['answer'],j['text'])
        self.assertEqual(r['searchMode'],'unconfirmed')

    def test_fact_scope_and_offline_report(self):
        m=self.plan()
        s=self.load()
        q=m['rows'][0]
        r=dict(id='k',qid=q['id'],kind='collect',question=q['text'],model='qwen/q',answer='示例品牌的答复',
               reviewed=True,label='提及',quote='示例品牌',sha=f.digest('示例品牌的答复'),mode='native',searchMode='native')
        s['answers']={'k':r,'next':dict(r,id='next',kind='follow',parent='k')}
        stats,ev=pub.facts(s)
        self.assertEqual(len(ev),2)
        self.assertEqual(stats[0]['n'],1)
        with patch.object(folio,'available',return_value=False),patch.object(pub.papers,'pdf',return_value=None),patch.object(pub,'ask') as spy:
            snap,html,pdf=pub.compose(s,None)
            self.assertFalse(spy.called)
            self.assertIn('示例品牌',html)
            self.assertIsNone(pdf)
        r['quote']='错误证据'
        with self.assertRaises(ValueError):
            pub.facts(s)


    def test_entities_string_and_list(self):
        for value in ('甲店、乙店、丙店、甲店、品牌、错名', ['甲店','乙店','丙店','甲店','品牌','错名']):
            self.assertEqual(f.entities('品牌','品牌和甲店、乙店、丙店',value),['甲店','乙店','丙店'])
