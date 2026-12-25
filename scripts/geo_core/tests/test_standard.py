import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ..capture import standard as st
from .. import workspace as w
from ..reports import fieldbook
from ..study import digest


class StandardStudy(unittest.TestCase):
    def setUp(self):
        self.s=dict(id='test',brand='样本',rev=0,models=['deepseek/a','qwen/b','ark/c'],answers={},cells=[],manifests=[])
        self.q=[dict(text=('样本和甲店哪个好' if n%5==1 else '本地选哪家')+str(n),intent='比较' if n%5==1 else '选店',
                     repeat=n%5==0,topic='组'+str(n//5)) for n in range(40)]

    def freeze(self):
        with patch.object(w,'G',SimpleNamespace(RESEARCH_MAX_RUNS=40)):
            st.freeze(w,self.s,dict(queries=self.q,arkSearch='ai_search'))
        self.m=self.s['manifests'][0]
        self.m['started']='now'

    def test_workspace_default_effort(self):
        self.freeze()
        self.assertEqual(self.m['qwenSearch'],'medium')
        self.assertIn('medium',self.m['scope'])

    def add(self,j):
        t='样本' if '样本' in j['text'] else '甲店'
        self.s['answers'][j['id']]=dict(j,question=j['text'],answer=t,sha=digest(t),truncated=False,at='now',refs=[],searchMode='unconfirmed')

    def collect(self):
        self.freeze()
        for row in self.m['rows']:
            for name in self.m['models']:
                self.add(w.make('collect',qid=row['id'],text=row['text'],model=name))

    def test_plan(self):
        self.freeze()
        self.assertEqual(self.m['calls'],120)
        self.assertEqual(list(map(len,self.m['batches'])),[13,13,13,1])
        self.m['rows'][0]['priority']=False
        with self.assertRaises(ValueError):
            st.plan(self.s)

    def test_dedup(self):
        self.q[-1]['text']=self.q[1]['text']+'？'
        with self.assertRaises(ValueError):
            self.freeze()

    def test_missing_priority(self):
        self.q[0]['repeat']=False
        with self.assertRaises(ValueError):
            self.freeze()

    def test_incomplete_and_bad_answer(self):
        self.collect()
        with self.assertRaises(ValueError):
            st.records(self.s)
        key=next(iter(self.s['answers']))
        self.s['answers'][key]['answer']='修改'
        with self.assertRaises(ValueError):
            st.repeat_jobs(w,self.s)
        del self.s['answers'][key]
        with self.assertRaises(ValueError):
            st.repeat_jobs(w,self.s)

    def test_split_and_match(self):
        self.collect()
        jobs=st.repeat_jobs(w,self.s)
        self.assertEqual(len(jobs),24)
        for j in jobs:
            self.add(j)
        data=st.records(self.s)
        n=st.stats(data)
        self.assertEqual(n['open'],[0,96])
        self.assertEqual(n['named'],[24,24])
        self.assertEqual(n['repeat'],[0,24])
        self.assertEqual(n['confirmed'],0)
        self.assertEqual(fieldbook.discovery(self.s,data,self.m['rows'])['terms'][1],['甲店',32,32,32,96])
        with self.assertRaises(ValueError):
            st.repeat_jobs(w,self.s)
        self.s['answers'][jobs[1]['id']]['parent']=jobs[0]['parent']
        with self.assertRaises(ValueError):
            st.records(self.s)

    def test_cross_topic_citation(self):
        for term in ['S09AR','S01D','S02']:
            with self.assertRaises(ValueError):
                st.verify({'body':term},'body',{'S01A'})
