"""Synthetic data and stubbed requests only."""
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ..evidence import vl_search as vl
from .. import study, workspace as w
from ..research import research_flow as flow
from .test_evidence_store import dataset
from ..evidence.evidence_store import Store


def provider(url,key,b,timeout):
    inp=b['input']
    if b['model']==vl.EMBED:
        out=dict(embeddings=[dict(index=i,embedding=[2]+[0]*(vl.DIM-1))
                             for i in reversed(range(len(inp['contents'])))])
    else:
        out=dict(results=[dict(index=i,relevance_score=i/20) for i in range(len(inp['documents']))])
    return dict(output=out,usage=dict(total_tokens=100))


class Search(unittest.TestCase):
    def setUp(self):
        self.s=dataset()
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        for p in [patch.object(w,'G',SimpleNamespace(provider_post=provider,DASHSCOPE_KEY='test',DASHSCOPE_MODEL_BASE='stub')),
                  patch.object(w,'db',return_value=self.c)]:
            p.start()
            self.addCleanup(p.stop)

    def complete(self,j):
        self.assertFalse(flow.blocked(self.s,j))
        w.merge(self.c,self.s,j,w.execute(self.s,j,{}))
        j['state']='done'

    def index(self):
        s=self.s
        w.change(self.c,None,s,dict(action='geoIndex',calls=1))
        self.complete(s['cells'][-1])
        s['status']='done'
        self.assertEqual(vl.status(self.c,w.G,s)['indexed'],25)
        self.assertFalse(vl.cache(self.c,'other',vl.documents(s)))
        self.assertEqual(vl.status(self.c,w.G,s)['batches'],0)
        self.assertFalse(vl.cache(self.c,s['id'],{'E01':'文案变化'}))

    def test_queue(self):
        s=self.s
        self.index()
        b=dict(action='geoSearch',method='rerank',query='取衣',scope=dict(where=dict(kind='collect',platform='豆包')),calls=2)
        with self.assertRaises(ValueError):
            w.change(self.c,None,s,dict(b,calls=1))
        w.change(self.c,None,s,b)
        a,z=s['cells'][-2:]
        self.assertTrue(flow.blocked(s,z))
        self.complete(a)
        self.assertEqual(vl.remaining(s['geoSearch'],'rerank'),['geoRerank'])
        self.assertEqual(vl.remaining(s['geoSearch'],'dense'),['geoVector'])
        self.complete(z)
        r=s['geoSearch']['retrieval']
        self.assertEqual(r['fees'],[.00007,.00005])
        self.assertEqual(r['size'],8)
        self.assertEqual(r['final'],r['pool'][::-1])

    def test_default_cold_resume(self):
        s=self.s
        b=dict(action='geoRun',mode='analyse',keys=['behavior'],calls=5)
        with self.assertRaises(ValueError):
            w.change(self.c,None,s,dict(b,calls=4))
        w.change(self.c,None,s,b)
        ix,a,v,r,end=s['cells'][-5:]
        self.assertEqual([j['kind'] for j in [ix,a,v,r,end]],['geoIndex','geoPlan','geoVector','geoRerank','geoAnalyse'])
        self.assertTrue(flow.blocked(s,a))
        self.complete(ix)
        for j in (a,v,r,end):
            j['state']='blocked'
        s['status']='done'
        w.change(self.c,None,s,dict(action='geoResume',run=a['run'],calls=4))
        self.assertEqual(s['cells'][-4]['kind'],'geoPlan')
        self.assertEqual(s['cells'][-2]['kind'],'geoRerank')

    def test_paid_plan(self):
        s=self.s
        self.index()
        b=dict(action='geoRun',mode='analyse',keys=['behavior'],calls=4,retrieval='rerank')
        w.change(self.c,None,s,b)
        a,v,r,end=s['cells'][-4:]
        self.assertTrue(flow.blocked(s,v))
        with patch.object(study,'ask',return_value=dict(plans=[dict(key='behavior',hypothesis='核对选店理由',semanticQuery='取衣',queries=[dict(op='read',code='E01')])])):
            self.complete(a)
        self.complete(v)
        self.assertTrue(flow.blocked(s,end))
        self.complete(r)
        with patch.object(study,'ask',return_value=dict(notes=[dict(key='behavior',finding='选店',counter='待核',action='实地核验',refs=['E01'])])):
            self.complete(end)
        cov=flow.latest(s,end['run'])['coverage'][0]
        self.assertEqual(cov['retrieval']['query'],'取衣')
        self.assertEqual(cov['retrieval']['size'],24)

    def test_editor(self):
        s=self.s
        self.index()
        w.change(self.c,None,s,dict(action='geoRun',mode='local',keys=['behavior'],calls=0))
        run=s['researchRuns'][0]['id']
        with patch.object(flow.folio,'available',return_value=True):
            w.change(self.c,None,s,dict(action='deliveryBuild',kind='volumes',writer=s['models'][0],judge=s['models'][-1],
                                        pages=20,confirmed=True,retrieval='rerank',run=run,books=['insight'],calls=6))
        a,v,r,end=s['cells'][-7:-3]
        self.assertEqual(end['kind'],'geoWrite')
        with patch.object(study,'ask',return_value=dict(editorial=dict(reader='读者',thesis='调查需求',visual='取衣过程',order=['behavior'],aims={'behavior':'如何决策'}),plans=[dict(key='insight',hypothesis='核对需求',semanticQuery='取衣',queries=[dict(op='read',code='E01')])])):
            self.complete(a)
        self.complete(v)
        self.assertTrue(flow.blocked(s,end))
        self.complete(r)
        self.assertFalse(flow.blocked(s,end))
        with patch('geo_core.reports.research_book.write',return_value={}) as write:
            w.execute(s,end,{})
        self.assertEqual(write.call_args.args[-1]['retrieval']['method'],'rerank')

    def test_scope(self):
        s=self.s
        s['answers']['obs-0'].update(at='2026-10-01T16:00:00Z',reason='工作台复核',refs=[dict(domain='EX.org')])
        s['pool'][0]['phase']='决策'
        with Store(s) as db:
            q=dict(op='aggregate',where=dict(annotation='人工',phase='决策'),domain='ex.org',
                   since='2026-10-02',until='2026-10-02',group=['month','phase'])
            self.assertEqual(db.query(q)['total'],1)
            with self.assertRaises(ValueError):
                db.query(dict(q,since='2026-10-03'))
            spec=dict(op='search',where=dict(kind='collect'),terms=['上门','取送'],match='all',near=2,exclude=['不清楚'])
            self.assertEqual(db.query(spec)['total'],4)
            self.assertEqual(db.query(dict(spec,near=1))['total'],0)
            self.assertEqual(db.query(dict(spec,pattern='云.很'))['regexCount'],4)
            with self.assertRaises(ValueError):
                db.query(dict(spec,pattern='('))
        with self.assertRaises(ValueError):
            vl.selection(s,dict(where=dict(kind='probe')))

    def test_invalid_response(self):
        with self.assertRaises(ValueError):
            vl.item(dict(image='https://example.org/not-allowed'))
        with patch.object(w.G,'provider_post',return_value=dict(output=dict(embeddings=[dict(index=0,embedding=[0])]))):
            with self.assertRaises(ValueError):
                vl.embed(w.G,['text'],{})
