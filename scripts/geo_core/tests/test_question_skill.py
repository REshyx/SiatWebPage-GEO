"""Isolated stage + worker + mission tests, no paid calls."""
from unittest import TestCase
from unittest.mock import patch
import logging
from .. import workspace as w, study
from ..questions import question_skill as qs
from . import test_mission


class QuestionStudy(TestCase):
    setUp=test_mission.MissionTests.setUp
    load=test_mission.MissionTests.load
    cmd=test_mission.MissionTests.cmd
    plan=test_mission.MissionTests.plan
    approve=test_mission.MissionTests.approve

    def work(self,bad=False,n=5):
        self.g.log=logging.getLogger('skill.tests')
        def ask(g,model,prompt,limit,temp,log):
            step=log.get('step')
            if not step: # mission discover
                return dict(brief='测试',lines=[],gaps=[])
            if step=='scope':
                return dict(brief='品类',hypothesis='假设',test='反例',unknown='未知')
            if step=='generate':
                self.assertIn('品类',prompt)
                self.assertNotIn('假设',prompt)
                return {'Q%02d'%i:model+str(i) for i in range(1,n+1)}
            if step=='classify':
                return {k:['询价',k,'阶段',0 if k=='D01' else 2,'理由']
                        for k in [a+'%02d'%i for a in 'DQB' for i in range(1,n+1)]}
            checks=[dict(target='比较',ids=['Q01'],why='已有'),dict(target='渠道',ids=[],why='无')]
            if step=='audit':
                return dict(summary='范围',checks=checks,reject=[],add=[dict(text='哪里买',intent='渠道',why='缺口')])
            self.assertEqual(step,'review')
            checks[1]['ids']=['R01']
            return dict(strategy='补渠道',limit='仅模拟',keep=['R99' if bad else 'R01'],
                        reject=[dict(id='B01',why='业务外')],priority=[dict(id='R01',why='补渠道')],checks=checks)
        with patch.object(study,'ask',side_effect=ask):
            w.drain(self.sid)
        return self.load()

    def test_authorize_and_retry(self):
        self.cmd('edit',brief='简述')
        for mode in ['bad',qs.MODE]:
            with self.assertRaises(ValueError):
                self.cmd('questions',questionMode=mode,count=5,calls=4)
        self.assertFalse(self.load()['cells'])
        self.cmd('questions',questionMode=qs.MODE,count=5,calls=7)
        s=self.work(bad=True)
        failed = s['cells'][-1]['attempt']
        self.assertEqual(s['cells'][-1]['agent']['id'], 'questions.review')
        self.assertEqual([j['state'] for j in s['cells']],['done']*6+['failed'])
        with self.assertRaises(ValueError):
            self.cmd('preview',base=6,diagnostic=1)
        self.cmd('retry',ids=[s['cells'][-1]['id']],calls=1)
        s=self.work()
        import json
        with w.db() as c:
            attempts = {key: json.loads(value) for key,value in c.execute(
                'SELECT id, detail FROM attempts WHERE project_id=?', (self.sid,))}
        last = s['cells'][-1]['attempt']
        self.assertNotEqual(failed, last)
        self.assertEqual(len(attempts), 8)
        for attempt in (failed, last):
            self.assertEqual(attempts[attempt]['agent']['id'], 'questions.review')
            self.assertEqual(attempts[attempt]['skillHash'], s['questionSkill']['hash'])
        self.assertEqual(len(s['raw']),15)
        self.assertEqual(len(s['pool']),16)
        self.assertEqual(qs.excluded(s),{'D01','B01'})
        self.assertNotIn('prompts',w.view(self.p,'')['stage']['questionSkill'])
        self.cmd('preview',base=6,diagnostic=1,seed=8)
        m=self.load()['manifests'][-1]
        self.assertEqual(m['coverage'][1]['selected'],['R01'])
        self.assertFalse(any(x['id']=='R01' and x['base'] for x in m['rows']))
        self.cmd('preview',base=6,diagnostic=1,seed=8,excluded=['R01'])
        m2=self.load()['manifests'][-1]
        self.assertFalse(m2['coverage'][1]['candidates'])
        self.assertEqual(*[[r['id'] for r in x['rows'] if r['base']] for x in (m,m2)])

        self.cmd('preview',base=6,diagnostic=1,restore=['B01'])
        self.assertEqual(self.load()['manifests'][-1]['excluded'],['D01'])
        with self.assertRaises(ValueError):
            self.cmd('preview',base=6,diagnostic=1,restore=['B01'],excluded=['B01'])

    def test_spread(self):
        pool=[dict(id=i,text=i,origin='模拟',intent='测试',named=False,score=1,why='理由') for i in 'abc']
        review=dict(priority=pool,checks=[dict(target='选择',ids=['a','b']),dict(target='保障',ids=['c'])])
        s=dict(questionSkill=dict(review=review))
        for spread,expected in [(False,'ab'),(True,'ac')]:
            picked=qs.select(s,pool,1,2,55,spread)
            self.assertEqual({x['id'] for x in picked if x['diagnostic']},set(expected))

    def test_mission_budget_and_stop(self):
        self.assertEqual(self.plan(questionMode=qs.MODE,web=False)['cap'],58)
        self.approve(questionMode=qs.MODE,web=False,hold=True,cap=58)
        s=self.work(n=24)
        self.assertEqual(s['mission']['state'],'sample',[(j['kind'],j.get('error')) for j in s['cells']])
        self.assertEqual(len(s['cells']),8)
        self.assertEqual(len(s['raw']),72)
        self.assertFalse(s['answers'])
        self.assertEqual(s['manifests'][-1]['skillHash'],s['questionSkill']['hash'])

    def test_invented_links_do_not_count(self):
        item=qs.matches(dict(target='找店',ids=['Q01','Z00','B01','Q01'],why='核实'),{'Q01','B01'},{'Q01'})
        self.assertEqual(item['ids'],['Q01'])
        self.assertIn('忽略 1',item['why'])

    def test_original(self):
        self.cmd('edit',brief='简述')
        self.cmd('questions',count=5,calls=4)
        s=self.load()
        self.assertNotIn('questionSkill',s)
        self.assertEqual([j['kind'] for j in s['cells']],['generate']*3+['classify'])
