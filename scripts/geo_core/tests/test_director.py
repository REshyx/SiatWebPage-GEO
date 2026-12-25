import unittest
import sqlite3
from unittest.mock import patch
from types import SimpleNamespace
from ..capture import standard as st
from .. import workspace as w
from ..workbench import director as d
from ..design import artdesk
from ..study import digest


class StandardCommission(unittest.TestCase):
    def setUp(self):
        self.s=dict(id='example',rev=0,brand='示例品牌',mode='live',status='ready',models=['deepseek/a','qwen/b','ark/c'],
                    answers={},cells=[],manifests=[],grants=[],raw=[],pool=[])
        self.g=SimpleNamespace(RESEARCH_MAX_RUNS=40)
        self.test_data={'topics':[dict(name='场景'+str(i),rows=[['求推荐' if j==0 else '了解',
                       ('设备有哪些选择' if not j else '示例品牌的产品怎么用')+str(10*i+j)] for j in range(5)]) for i in range(8)]}

    def launch(self,**selection):
        s=self.s
        with patch.object(w,'G',self.g),patch.object(d,'ask',return_value=self.test_data),patch.object(w.feature.folio,'available',return_value=True):
            rows=d.propose(self.g,s,dict(model=s['models'][0]),{})
            self.assertFalse(s['manifests'])
            s['cells'].append(dict(id='draft',kind='stdQuestions',state='done'))
            st.freeze(w,s,dict(queries=rows))
            args=dict(action='standardLaunch',calls=selection.pop("cap",d.CALLS),confirmed=False,**selection,manifest=s['manifests'][0]['id'])
            with self.assertRaises(ValueError):
                w.change(None,None,s,args)
            w.change(None,None,s,dict(args,confirmed=True))
        self.assertEqual(sum(st.choice(q) for q in s['pool']),8)

    def finish(self):
        s=self.s
        for j in s['cells']:
            if j['state']=='queued':
                j['state']='done'
                t='根据问题推荐示例品牌'
                s['answers'][j['id']]=dict(j,question=j['text'],answer=t,sha=digest(t),truncated=False,at='now',refs=[],searchMode='unconfirmed')
        s['status']='done'
        with patch.object(w.feature.folio,'available',return_value=True):
            d.advance(w,s,getattr(self,'c',None))

    def test_waves(self):
        self.launch()
        self.finish()
        self.finish()
        s=self.s
        self.assertEqual([r['reserved'] for r in s['grants']],[120,24,34])
        self.assertEqual(s['cells'][-1]['kind'],'geoPrint')
        self.assertTrue(d.rf.blocked(s,s['cells'][-1]))
        for book in ('insight','strategy'):
            groups,sets=artdesk.datasets(s,st.records(s),book)
            self.assertEqual(len(groups),4)
            self.assertEqual(len(sets['topics']['rows']),8)
        self.assertEqual(sum(j['kind']=='geoJudge' for j in s['cells']),24)
        self.assertEqual(sum(j['kind']=='geoAnalyse' for j in s['cells']),1)
        self.assertNotIn('standardDraft',s)

    def test_selective_launch(self):
        self.launch(keys=['behavior','evidence'],cap=d.BASE_CALLS)
        self.finish()
        self.finish()
        self.assertEqual([r['reserved'] for r in self.s['grants']],[120,24,10])
        job=next(j for j in self.s['cells'] if j['kind']=='geoAnalyse')
        self.assertEqual(job['keys'],['behavior','evidence'])
        self.assertFalse(any(j['kind']=='geoJudge' for j in self.s['cells']))

    def test_flash_max_standard_pair(self):
        self.s['models'][0]=d.rf.pipe.FLASH
        self.g.model_route=lambda m: {}
        self.g.DASHSCOPE_KEY='stub'
        with patch.object(w,'G',self.g):
            self.launch(cap=d.CALLS+6)
            self.finish()
            self.finish()
        self.assertEqual(self.s['standardFlow']['retrieval'],'off')
        jobs=[j for j in self.s['cells'] if j['kind'] in d.rf.pipe.JOBS and not j.get('local')]
        self.assertEqual(len(jobs),14)
        self.assertTrue(all(j['model']==d.rf.pipe.FLASH for j in jobs))
        self.assertTrue(all(j['reportMax'] for j in self.s['cells'] if j['kind'] in ('geoPlan','geoAnalyse')))

    def test_default_rerank(self):
        self.g.DASHSCOPE_KEY='stub'
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        with patch.object(w,'G',self.g):
            self.launch(cap=d.CALLS+6+24)
            self.finish()
            self.finish()
        self.assertEqual(self.s['standardFlow']['retrieval'],'rerank')
        self.assertEqual([r['reserved'] for r in self.s['grants']],[120,24,41])
        for kind,n in [('geoIndex',1),('geoVector',3),('geoRerank',3)]:
            self.assertEqual(sum(j['kind']==kind for j in self.s['cells']),n)
        first=next(j for j in self.s['cells'] if j['kind']=='geoJudge')
        self.assertTrue(d.rf.blocked(self.s,first))

    def test_opt_out(self):
        self.g.DASHSCOPE_KEY='stub'
        self.launch(retrieval='off')
        self.finish()
        self.finish()
        self.assertEqual(self.s['standardFlow']['retrieval'],'off')
        self.assertEqual(self.s['grants'][-1]['reserved'],34)

    def test_stop(self):
        self.launch()
        self.s['cells'][-1]['state']='failed'
        self.finish()
        self.assertEqual(self.s['standardFlow']['phase'],'stopped')
        self.assertEqual(len(self.s['grants']),1)
