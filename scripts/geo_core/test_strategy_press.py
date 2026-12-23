"""Exercise delivery with no provider calls or production data."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from . import workspace as w, strategy_press as press, study
from .test_evidence_store import dataset


class Delivery(TestCase):
    def setUp(self):
        self.s=dataset()
        for obj,name,value in [(w,'G',SimpleNamespace(DEFAULT_PLATFORMS=['deepseek/test'])),
                               (press.folio,'available',lambda:True),(press.vl,'default',lambda g,s:'off')]:
            p=patch.object(obj,name,value)
            p.start()
            self.addCleanup(p.stop)

    def runbook(self,**kw):
        press.change(w,None,self.s,dict(dict(action='strategyBook',confirmed=True,calls=10),**kw))
        return list(self.s['pressDrafts'].values())[-1]

    def test_raw_only(self):
        s=self.s
        original=study.digest(s['answers'])
        d=self.runbook(draftOnly=True)
        self.assertEqual(len(d['rows']),25)
        self.assertFalse(d['version'] or d['frame'])
        self.assertEqual([j['kind'] for j in s['cells'][-10:]],['pressPlan']+['pressRead']*8+['pressEdit'])
        self.assertEqual(s['grants'][-1]['reserved'],10)
        pres=deepcopy(s)
        press.present(pres)
        self.assertNotIn('pressDrafts',pres)
        self.assertEqual(pres['pressTopics'],8)
        self.assertEqual(study.digest(s['answers']),original)

    def test_snapshot_scope(self):
        frame=dict(rows=[dict(code='E01',qid='S1',kind='collect',platform='豆包',full=True,bound=[],diff=[],answer='完整内容')],marks={})
        before=deepcopy(frame)
        qs=[dict(op='monitor',mode='rows',qid='S1'),dict(op='monitor',mode='rows',qid='S3'),
            dict(op='questions',qid='S2'),dict(op='compare',code='E01'),dict(op='sql')]
        a=press.read_tools(self.s,{},dict(queries=qs),frame)
        self.assertIn('完整内容',a[0]['result'])
        self.assertEqual(a[1]['result'],'[]')
        self.assertIn('S2',a[2]['result'])
        self.assertIn('E01',a[3]['result'])
        self.assertIn('error',a[4])
        self.assertEqual(before,frame)
        self.assertIn('error',press.read_tools(self.s,{},dict(queries=qs[:1]),None)[0])

    def test_approval_and_budget(self):
        with self.assertRaises(ValueError):
            self.runbook(calls=9)
        with self.assertRaises(ValueError):
            self.runbook(confirmed=False)
        self.assertEqual(self.s['grants'],[])

    def test_local_new_edition_and_stale_rejection(self):
        d=self.runbook(draftOnly=True)
        d.update(editor=dict(title='原稿'),chapters={k:{} for k in d['topics']})
        edition=self.runbook(action='pressPublish',draft=d['id'],edits=dict(title='校订'),calls=0)
        self.assertEqual(d['editor']['title'],'原稿')
        self.assertEqual(edition['parent'],d['id'])
        self.assertEqual(self.s['cells'][-1]['kind'],'pressPrint')
        self.assertTrue(self.s['cells'][-1]['local'])
        self.assertEqual(len(self.s['grants']),1)
        with self.assertRaises(ValueError):
            self.runbook(action='pressPublish',draft=d['id'],edits=dict(title='越界〔E888〕'),calls=0)
        self.s['answers']['obs-0']['answer']='数据已换'
        with self.assertRaises(ValueError):
            self.runbook(action='pressPublish',draft=d['id'],calls=0)
