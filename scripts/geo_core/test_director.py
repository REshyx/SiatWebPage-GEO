import unittest
from unittest.mock import patch
from types import SimpleNamespace
from . import standard as st,workspace as w,director as d,artdesk
from .study import digest


class StandardCommission(unittest.TestCase):
    def setUp(self):
        self.s=dict(id='example',rev=0,brand='示例品牌',mode='live',status='ready',models=['deepseek/a','qwen/b','ark/c'],
                    answers={},cells=[],manifests=[],grants=[],raw=[],pool=[])
        self.g=SimpleNamespace(RESEARCH_MAX_RUNS=40)
        self.test_data={'topics':[dict(name='场景'+str(i),rows=[['求推荐' if j==0 else '了解',
                       ('设备有哪些选择' if not j else '示例品牌的产品怎么用')+str(10*i+j)] for j in range(5)]) for i in range(8)]}

    def launch(self):
        s=self.s
        with patch.object(w,'G',self.g),patch.object(d,'ask',return_value=self.test_data),patch.object(w.feature.folio,'available',return_value=True):
            rows=d.propose(self.g,s,dict(model=s['models'][0]),{})
            self.assertFalse(s['manifests'])
            s['cells'].append(dict(kind='stdQuestions',state='done'))
            st.freeze(w,s,dict(queries=rows))
            args=dict(action='standardLaunch',calls=163,confirmed=False,manifest=s['manifests'][0]['id'])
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
        d.advance(w,s)

    def test_waves(self):
        self.launch()
        self.finish()
        self.finish()
        s=self.s
        self.assertEqual([r['reserved'] for r in s['grants']],[120,24,19])
        self.assertEqual(s['cells'][-1]['kind'],'stdPublish')
        self.assertTrue(d.blocked(s,s['cells'][-1]))
        for book in ('insight','strategy'):
            groups,sets=artdesk.datasets(s,st.records(s),book)
            self.assertEqual(len(groups),4)
            self.assertEqual(len(sets['topics']['rows']),8)
        draft=s['standardDraft']
        draft['articles']['场景0']={}
        self.assertEqual(st.pending(draft),18)

    def test_stop(self):
        self.launch()
        self.s['cells'][-1]['state']='failed'
        self.finish()
        self.assertEqual(self.s['standardFlow']['phase'],'stopped')
        self.assertEqual(len(self.s['grants']),1)
