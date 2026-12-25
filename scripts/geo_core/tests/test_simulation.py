"""Question simulator regression checks. Isolated SQLite, mocked model responses."""
from unittest import TestCase
from copy import deepcopy
from .. import workspace as w
from ..questions import simulation as sim
from . import test_question_skill


class Simulation(TestCase):
    load=test_question_skill.QuestionStudy.load
    cmd=test_question_skill.QuestionStudy.cmd
    work=test_question_skill.QuestionStudy.work

    def setUp(self):
        test_question_skill.QuestionStudy.setUp(self)
        self.cmd('edit',brief='简述')
        self.cmd('questions',questionMode='research-v1',count=5,calls=7)
        self.work()
        self.cfg=sim.initial(self.load())

    def preview(self):
        return self.cmd('simPreview',config=self.cfg)['plan']

    def save(self):
        return self.cmd('simSave',config=self.cfg,expected=self.preview()['simulationHash'])

    def test_save_immutability(self):
        original=self.load()
        m=self.preview()
        self.assertEqual(self.load(),original)
        self.assertEqual(m['calls'],24)
        self.cfg['targets'][0]['weight']=10
        self.assertEqual([r['id'] for r in m['rows'] if r['base']],
                         [r['id'] for r in self.preview()['rows'] if r['base']])
        with self.assertRaises(ValueError):
            self.cmd('simSave',config=self.cfg,expected=m['simulationHash'])
        self.save()
        self.save()
        self.assertEqual(len(self.load()['manifests']),1)
        self.assertEqual(len(self.load()['cells']),7)
        self.cfg['targets'][1]['must']=True
        self.save()
        self.assertEqual(self.load()['manifests'][0]['simulation']['targets'][1]['must'],False)
        m=self.load()['manifests'][-1]
        self.cmd('start',manifest=m['id'],calls=m['calls'])
        self.assertEqual(len(self.load()['cells']),31)
        self.cmd('cancel')
        before=self.load()
        self.cfg['seed']=77
        new=self.save()
        self.assertNotEqual(self.sid,new['stage'])
        self.assertEqual(self.load(),before)
        self.sid=new['stage']
        self.assertFalse(self.load()['cells'])
        self.assertNotIn('started',self.load()['manifests'][0])

    def test_locks_and_conflicts(self):
        self.cfg.update(locked=['R01'],diagnostic=0)
        with self.assertRaisesRegex(ValueError,'锁定'):
            self.preview()
        self.cfg.update(diagnostic=1)
        self.assertTrue(any(x['id']=='R01' and not x['base'] for x in self.preview()['rows']))
        self.cfg['targets'][0].update(must=True,ids=[])
        with self.assertRaisesRegex(ValueError,'必测目标缺题'):
            self.preview()
        self.cfg['targets'][0]['ids']=['R01']
        self.save()
        self.cfg['excluded'].append('R01')
        with self.assertRaisesRegex(ValueError,'锁定'):
            self.preview()

    def test_restore_and_add(self):
        before=deepcopy(self.cfg)
        self.cfg['added']=[dict(text='如何寄洗')]
        self.cfg['groups'].append(dict(id='H001',members=['H001'],intent='寄洗'))
        self.cfg['targets'].append(dict(target='寄洗',ids=['H001'],must=True,weight=4))
        self.save()
        self.assertTrue(self.load()['pool'][-1]['supplement'])
        self.cfg=before
        self.save()
        self.assertFalse(any(r['id']=='H001' for r in self.load()['pool']))
        self.assertEqual(w.view(self.p,self.sid)['stage']['simDefaults'],before)
        self.cfg['groups'][0]['members']=['invalid']
        with self.assertRaises(ValueError):
            self.preview()

    def test_refresh(self):
        self.cfg['locked']=['Q01']
        self.save()
        old=self.load()
        with self.assertRaises(ValueError):
            self.cmd('simRefresh',part='model',model=old['models'][0],calls=3)
        r=self.cmd('simRefresh',part='model',model=old['models'][0],calls=4)
        self.assertEqual(old,self.load())
        self.sid=r['stage']
        self.assertEqual([j['kind'] for j in self.load()['cells']],['generate','classify','qAudit','qReview'])
        updated=self.work()
        self.assertEqual(old['raw'],updated['raw'])
        self.assertIn('Q01',sim.initial(updated)['locked'])
        for part,calls in [('scope',3),('classify',3),('audit',2),('all',7)]:
            self.sid=self.cmd('simRefresh',part=part,calls=calls)['stage']
            self.assertEqual(len(self.load()['cells']),calls)
            self.assertTrue(self.work()['questionSkill']['review'])

    def test_grouping_and_restoration(self):
        a,b=self.cfg['groups'][1:3]
        origin=deepcopy(self.cfg)
        a['members'].extend(b['members'])
        a['id']=b['id']
        self.cfg['groups'].remove(b)
        self.save()
        self.assertEqual(self.load()['pool'][1]['members'],['D02','D03'])
        self.assertEqual(self.load()['pool'][1]['text'],self.load()['raw'][2]['text'])
        self.cfg=origin
        self.save()
        self.assertEqual(len(self.load()['pool']),16)
        self.cfg['groups'][0]['members'].extend(self.cfg['groups'].pop()['members'])
        with self.assertRaisesRegex(ValueError,'独立分组'):
            self.preview()

    def test_priority(self):
        p=[dict(id=i,origin='模拟',intent='同类',named=False,text=i,score=1,why='候选') for i in 'abcd']
        s=dict(pool=p,manifests=[],models=['m'])
        c=sim.initial(s)
        c.update(base=1,diagnostic=1)
        first=sim.choose(s,p,c)[0][0]['id']
        a,b,d=[k for k in 'abcd' if k!=first]
        c['targets']=[dict(target=k,ids=[k],weight=v,must=False) for k,v in [(a,1),(b,2),(d,9)]]
        self.assertEqual(sim.choose(s,p,c)[0][-1]['id'],d)
        c['targets'][0].update(must=True,ids=[a,b])
        c['targets'][1].update(must=True,ids=[b,d])
        self.assertEqual(sim.choose(s,p,c)[0][-1]['id'],b)


class ManagedStudy(TestCase):
    setUp=test_question_skill.QuestionStudy.setUp
    work=test_question_skill.QuestionStudy.work
    plan=test_question_skill.QuestionStudy.plan
    approve=test_question_skill.QuestionStudy.approve
    load=test_question_skill.QuestionStudy.load
    cmd=test_question_skill.QuestionStudy.cmd

    def test_pause_save_and_resume(self):
        self.plan(questionMode='research-v1',web=False)
        self.approve(questionMode='research-v1',sim53=True,web=False,hold=True,cap=58)
        s=self.work(n=24)
        self.assertEqual(s['mission']['state'],'sample',s['mission'].get('reason'))
        cfg=sim.initial(s)
        cfg['targets'][1]['must']=True
        cfg['diagnostic']+=1
        def apply():
            pre=self.cmd('simPreview',config=cfg)
            self.cmd('simSave',config=cfg,expected=pre['plan']['simulationHash'])
        with self.assertRaisesRegex(ValueError,'自动计划'):
            apply()
        cfg['diagnostic']-=1
        apply()
        new=self.load()
        self.assertEqual(len(new['cells']),8)
        self.assertEqual(new['mission']['manifest'],new['manifests'][-1]['id'])
        mid=new['mission']['id']
        with self.assertRaises(ValueError):
            self.cmd('missionContinue',mission=mid,manifest=s['mission']['manifest'],confirmed=True)
        self.cmd('missionContinue',mission=mid,manifest=new['mission']['manifest'],confirmed=True)
        self.assertEqual(len(self.load()['cells']),44)
