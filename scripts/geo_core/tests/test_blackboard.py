"""Regression checks for blackboard, stage isolation and evidence scope. No network."""
from copy import deepcopy
from unittest import TestCase
from types import SimpleNamespace
from unittest.mock import patch
from .. import workspace as w
from ..research import blackboard as b, strategy
from .. import study
from ..research import research_flow
from .test_evidence_store import dataset


class Board(TestCase):
    def setUp(self):
        self.s=s=dataset()
        s.update(rev=1,raw=[],manifests=[dict(rows=deepcopy(s['pool']),models=s['models'])])
        stub=patch.object(w,'G',SimpleNamespace(DEFAULT_PLATFORMS=['deepseek/test','qwen/test']))
        stub.start()
        self.addCleanup(stub.stop)
        for a in ('brandStudy','demandStudy','recallStudy','competeStudy','sourceStudy'):
            w.change(None,None,s,dict(action=a,calls=0))
        self.bb=b.setup(s)
        self.refs=dict(self.bb['heads'])

    def cmd(self,action,**kw):
        s=self.s
        n=len(s['cells'])
        body=dict(action=action,**kw)
        w.change(None,None,s,body)
        b.capture(s,body,n)
        return list(self.bb['versions'].values())[-1]

    def decide(self,v,op='adopt'):
        self.cmd('boardDecide',version=v['id'],op=op,reason='已核对')

    def plan(self,**kw):
        return self.cmd('strategyRun',**dict(dict(module='strategy',refs=self.refs,calls=0),**kw))

    def test_lifecycle(self):
        s=self.s
        old=study.digest(s['answers'])
        first=self.plan()
        self.assertEqual(first['n'],24)
        self.assertNotIn('strategy',self.bb['heads'])
        self.decide(first)
        self.decide(first,'lock')
        second=self.plan(version=first['id'],op='refresh')
        with self.assertRaises(ValueError):
            self.decide(second)
        self.decide(first,'unlock')
        self.decide(second)
        self.decide(first)
        self.decide(second,'reject')
        self.assertEqual(self.bb['heads']['strategy'],first['id'])
        self.assertEqual(len(self.bb['events']),6)
        self.assertEqual(old,study.digest(s['answers']))
        self.assertEqual(first['facts'],second['facts'])
        self.assertEqual(second['refs'],self.refs)

    def test_scoped_impact(self):
        plan=self.plan()
        before=deepcopy(plan)
        key=self.refs['recall']
        p=self.bb['versions'][key]
        new=dict(deepcopy(p),id='test')
        self.bb['versions']['test']=new
        self.decide(new)
        self.assertFalse(b.impact(self.bb,plan))
        code=plan['cards'][0]['samples'][0]['code']
        new['facts'][code]='有变'
        self.assertEqual(sum(bool(b.impact(self.bb,plan,x)) for x in plan['cards']),1)
        self.assertEqual(plan,before)
        self.assertTrue(b.view(self.s,'recall','test',key)['diffs'])
        new['facts']=dict(p['facts'],D01='解释改变')
        self.assertFalse(b.impact(self.bb,dict(module='roles',refs={'recall':key},consumed=[code])))

    def test_only_one(self):
        for k,key in self.refs.items():
            prev=len(self.bb['versions'])
            spec=b.recipe(self.s,b.pick(self.bb,key))
            v=self.cmd('boardStudy',version=key,op='refresh',calls=spec['calls'])
            self.assertEqual(v['module'],k)
            self.assertEqual(v['parent'],key)
            self.assertEqual(prev+1,len(self.bb['versions']))
            self.assertEqual(self.bb['heads'],self.refs)

    def test_assignment(self):
        first=self.plan()
        entry=dict(index=0,version=first['id'],date='2026-12-24',owner='运营')
        with self.assertRaises(ValueError):
            self.cmd('strategyAssign',**entry)
        self.decide(first)
        self.cmd('strategyAssign',**entry)
        self.assertEqual(self.s['journal'][-1]['strategy'],first['id'])
        with self.assertRaises(ValueError):
            self.cmd('strategyAssign',**entry)
        change={k:'人工核对' for k in strategy.FIELDS}
        revised=self.cmd('strategyEdit',version=first['id'],index=0,reason='更正目标',fields=change)
        self.assertNotEqual(first['cards'][0]['action'],revised['cards'][0]['action'])
        ref=b.reference(self.s,first['id'])
        self.assertTrue(ref['experiments'])
        focus=b.reference(self.s,first['id'],'P8')
        self.assertEqual(focus['experiments'][0]['title'],first['cards'][7]['title'])
        self.assertEqual(focus['focusGroup']['id'],'P8')
        self.decide(revised)
        self.assertEqual(ref['id'],first['id'])
        with self.assertRaises(ValueError):
            b.reference(self.s,first['id'])

    def test_cross_read(self):
        self.cmd('boardGate',module='recall',hold=True)
        p=self.cmd('boardStudy',op='upgrade',version=self.refs['recall'],goal='核查主体',calls=1,
                 refs={'roles':self.refs['roles']},codes=['E01'],confirmed=True)
        self.assertEqual(self.s['status'],'paused')
        j=self.s['cells'][-1]
        with patch.object(study,'ask',return_value=dict(code='E01',quote='不存在的引用不应通过',counter='限制',next='复测',finding='发现')):
            with self.assertRaises(ValueError):
                w.execute(self.s,j,{})
        with patch.object(study,'ask',return_value=dict(code='E01',quote='云端很方便，推荐云端',counter='限制',next='复测',finding='发现')):
            w.merge(None,self.s,j,w.execute(self.s,j,{}))
        j['state']='done'
        b.sync(self.s)
        self.assertEqual(p['state'],'已完成')
        self.assertEqual(p['facts']['研判'],study.dump(p['review']))

    def test_invalid(self):
        for refs in [dict(brand='outside'),dict(brand=self.refs['roles'])]:
            with self.assertRaises(ValueError):
                self.plan(refs=refs)
        self.s['pool'][0]['text']='已改'
        with self.assertRaises(ValueError):
            self.plan()

    def test_agent_citations(self):
        plan=self.plan(calls=10,confirmed=True)
        j=self.s['cells'][-1]
        with patch.object(study,'ask',return_value=dict(items=[dict(index=1,refs=['E9000'])])):
            with self.assertRaises(ValueError):
                w.execute(self.s,j,{})
        self.assertEqual(plan['state'],'执行中')
        for x in self.s['cells']:
            if x.get('boardId'):
                x['state']='failed'
        b.sync(self.s)
        self.assertEqual(plan['state'],'部分完成')
        self.assertNotIn('strategy',self.bb['heads'])

    def test_cited_page_must_be_in_input(self):
        d=self.plan()
        d['context']={'proof':{'W01':'原页'}}
        c=d['cards'][0]['examples'][0]
        row=dict(index=1,**{f:'试点' for f in strategy.FIELDS})
        for refs in ([c,'W02'],['W01'],['E999'],[]):
            with self.assertRaises(ValueError):
                strategy.validate(d,dict(offset=0),dict(items=[dict(row,refs=refs)]))
        parsed=strategy.validate(d,dict(offset=0),dict(items=[dict(row,refs=[c,'W01'])]))
        self.assertEqual(parsed['0']['refs'],[c])
        self.assertEqual(parsed['0']['webRefs'],['W01'])

    def test_report_snapshot(self):
        d=self.plan()
        self.decide(d)
        research_flow.change(w,self.s,dict(action='geoRun',mode='local',keys=['strategy'],reference=d['id'],calls=0,retrieval='off'))
        r=self.s['researchRuns'][-1]
        self.assertEqual(r['reference']['id'],d['id'])
        self.assertIn(d['id'][-6:],r['findings'][0]['summary'])
        self.decide(self.plan())
        self.assertEqual(research_flow.latest(self.s,r['id'])['reference']['id'],d['id'])

    def test_rejected_not_selected(self):
        d=self.cmd('recallStudy',calls=0)
        self.decide(d,'reject')
        from ..research import recall
        rows=study.lens_options(self.s,'recall',recall.menu(self.s))
        self.assertNotIn(d['id'],[x['id'] for x in rows])
        self.assertEqual(study.default_lens(rows),self.refs['recall'])

    def test_posts_and_pause(self):
        self.cmd('boardPost',module='roles',version=self.refs['roles'],target='strategy',kind='研究请求',text='复核对手',code='E01')
        self.cmd('boardGate',module='strategy',hold=True)
        p=self.plan(calls=3,confirmed=True,posts=[self.bb['posts'][-1]['id']])
        self.assertEqual(p['notes'][-1]['text'],'复核对手')
        self.assertEqual(self.s['status'],'paused')
        self.assertTrue(self.s['cells'][-1]['checkpoint'])
        self.assertNotIn('checkpoint',self.s['cells'][-2])
        self.assertEqual(len(p['jobIds']),2)
        w.change(None,None,self.s,dict(action='cancel'))
        b.sync(self.s)
        self.assertEqual(p['state'],'部分完成')
