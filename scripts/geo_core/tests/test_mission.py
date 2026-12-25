"""Run the same transaction and durable worker with deterministic provider results."""
import unittest
from unittest.mock import patch
from .. import workspace as w
from . import test_workspace
from ..workbench import mission as m
from .. import study
from ..reports import edition


class MissionTests(unittest.TestCase):
    setUp=test_workspace.TestStage.setUp
    load=test_workspace.TestStage.load
    cmd=test_workspace.TestStage.cmd

    def plan(self,**kw):
        args=dict(brand='示例品牌',focus='发现品牌',**kw)
        return m.request(w,self.p,self.sid,args,'chat','owner','测试请求')

    def approve(self,**kw):
        body=dict(mission=self.load()['mission']['id'],cap=58,models=self.g.DEFAULT_PLATFORMS,
                  confirmed=True,focus='发现品牌',topics=list(m.TOPICS),web=True,base=9,diagnostic=3,hold=False)
        body.update(kw)
        return self.cmd('missionApprove',**body)

    def work(self,fail=None):
        def result(s,j,log):
            k=j['kind']
            if k==fail and (k!='generate' or j['model']==s['models'][1]):
                raise ValueError('未收齐')
            if k=='discover':
                return dict(brief='测试',lines=[],gaps=[])
            if k=='signal':
                return dict(channel=j['channel'],items=[])
            if k=='generate':
                return [j['model']+str(i) for i in range(24)]
            if k=='classify':
                return [dict(id=q['id'],origin='模拟',intent='主题',named=False,score=2,
                             text=q['text'],members=[q['id']]) for q in s['raw']]
            if k=='collect':
                return dict(id=j['id'],question=j['text'],kind=k,model=j['model'],qid=j['qid'],at=study.now(),
                    mode='native',answer='示例',label='待复核',reviewed=False,searchMode='unconfirmed',
                    sha=study.digest('示例'),trace=[],refs=[],quote='',other=[])
            if k=='review':
                return {i:dict(label='主体待核' if fail=='risk' else '未提及',reviewed=True,suggested='未提及') for i in j['ids']}
            if k=='edWrite':
                return s['editions'][-1]['chapters']
            if k=='edReview':
                return dict(hash=edition.signature(s['editions'][-1]),issues=[])
            raise AssertionError(k)
        import logging
        self.g.log=logging.getLogger('mission.tests')
        with patch.object(w,'execute',side_effect=result):
            w.drain(self.sid)
        return self.load()

    def test_limits_and_idempotence(self):
        first=self.plan()
        self.assertEqual(first['cap'],58)
        rev=self.load()['rev']
        self.plan()
        self.assertEqual(rev,self.load()['rev'])
        for change in [dict(confirmed=False),dict(cap=59),dict(models=[]),dict(base=19),dict(web=False)]:
            with self.assertRaises(ValueError):
                self.approve(**change)
        self.assertFalse(self.load()['cells'])
        self.approve(web=False,cap=55)
        with self.assertRaises(ValueError):
            self.approve()
        self.assertEqual(len(self.load()['cells']),1)
        self.cmd('pause')
        self.assertEqual(self.plan()['task'],'paused')
        self.cmd('resume')
        s=self.work()
        self.assertEqual(s['mission']['state'],'draft')
        self.assertTrue(s['editions'][-1]['review'])
        self.assertIsNone(s['editions'][-1]['report'])
        self.assertLessEqual(len(m.jobs(s)),55)
        self.assertFalse(any(j['kind']=='signal' for j in s['cells']))

    def test_stop_points_and_publish(self):
        self.plan(hold=True)
        mid=self.load()['mission']['id']
        self.approve(hold=True,arkSearch='ai_search')
        s=self.work()
        self.assertEqual(s['mission']['state'],'sample')
        self.assertEqual(s['manifests'][-1]['arkSearch'],'ai_search')
        with self.assertRaises(ValueError):
            self.cmd('start',manifest=s['mission']['manifest'],calls=50)
        removed=s['manifests'][-1]['rows'][0]['id']
        self.cmd('missionResample',mission=mid,removed=[removed])
        self.assertEqual(self.load()['manifests'][-1]['arkSearch'],'ai_search')
        with self.assertRaises(ValueError):
            self.cmd('missionContinue',mission=mid,confirmed=True,manifest=s['mission']['manifest'])
        self.assertNotIn(removed,[r['id'] for r in self.load()['manifests'][-1]['rows']])
        self.cmd('missionContinue',mission=mid,confirmed=True,manifest=self.load()['mission']['manifest'])
        s=self.work('risk')
        self.assertEqual(s['mission']['state'],'risk')
        self.assertNotIn('editions',s)
        self.cmd('missionContinue',mission=mid,confirmed=True)
        s=self.work()
        self.assertEqual(s['mission']['state'],'draft')
        e=s['editions'][-1]
        with self.assertRaises(ValueError):
            self.cmd('edPublish',edition=e['id'],confirmed=False)
        with patch.object(edition.papers,'pdf',return_value=b'%PDF'):
            self.cmd('edPublish',edition=e['id'],confirmed=True,signature=edition.signature(e),resolution='已核对')
        self.assertEqual(self.load()['mission']['state'],'frozen')
        self.assertEqual(self.plan()['route'],'reuse')
        sid=self.cmd('missionFork',mission=self.load()['mission']['id'])['stage']
        with w.db() as c:
            fresh=w.get(c,sid)
        self.assertFalse(fresh['answers'])
        self.assertNotEqual(sid,self.sid)
        self.assertEqual(fresh['mission']['route'],'new')

    def test_retry_only_missing(self):
        self.plan()
        self.approve()
        s=self.work('generate')
        self.assertEqual(s['mission']['state'],'blocked')
        self.assertEqual(m.retry_terms(s)['cap'],59)
        self.cmd('missionRetry',mission=s['mission']['id'],confirmed=True,trim=True,cap=55)
        s=self.work()
        self.assertEqual(s['mission']['state'],'draft')
        self.assertEqual(len(s['raw']),72)
        self.assertEqual(len([j for j in m.jobs(s) if j['kind']=='generate']),4)
        self.assertLessEqual(m.states(s)['used'],55)

    def test_unknown_does_not_replay(self):
        self.plan()
        self.approve()
        s=self.load()
        s['cells'][0].update(state='running',attempt='sent')
        s['status']='running'
        with w.db(True) as c:
            w.save(c,s,'interrupted')
        w.recover(self.g)
        self.assertEqual(self.load()['status'],'unknown')
        with self.assertRaises(ValueError):
            self.cmd('resume')
        self.cmd('resolve')
        self.cmd('missionRelease',mission=s['mission']['id'])
        self.assertEqual(m.states(self.load())['used'],1)

    def test_foreign_stage_or_brand(self):
        with self.assertRaises(ValueError):
            m.request(w,self.p,self.sid,dict(brand='其他'),'chat','owner','测试')
        self.plan()
        self.cmd('edit',brief='修改')
        with self.assertRaises(ValueError):
            self.approve()
