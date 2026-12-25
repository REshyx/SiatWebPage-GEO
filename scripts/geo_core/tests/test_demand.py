"""Offline question insight contracts."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from .. import workspace as w
from ..research import demand as dm, inquiry, research_flow as flow
from .test_evidence_store import dataset

class Demand(unittest.TestCase):
    def setUp(self):
        self.s=s=dataset()
        s.update(project='x',raw=[],rev=1,version='test',manifests=[dict(rows=deepcopy(s['pool']),models=s['models'])])
        stub=patch.object(w,'G',SimpleNamespace(DEFAULT_PLATFORMS=['deepseek/test'],RESEARCH_MAX_RUNS=40))
        stub.start()
        self.addCleanup(stub.stop)

    def change(self,a,**kw):
        return w.change(None,None,self.s,dict(action=a,**kw))

    def freeze(self):
        self.change('demandStudy',calls=0)
        return self.s['demandRuns'][-1]

    def test_observed(self):
        s=self.s
        s['answers']['obs-0']['truncated']=True
        before=inquiry.fingerprint(s)
        self.change('demandLog',rows=[dict(text=t,source=src,date='2026-11-01',count=n) for t,n,src in [
            (s['pool'][0]['text'],4,'客服'),('还没选店',3,'客服'),('还没选店',9,'门店')]])
        d=self.freeze()
        g,f=dm.table(d)
        self.assertEqual([v['total'] for v in f],[7,9])
        self.assertEqual(f[0]['groups']['D01'],4)
        self.assertEqual(f[0]['unmatched'],3)
        self.assertEqual(sum(x['valid'] for x in g),23)
        self.assertEqual(sum(x['missing'] for x in g),1)
        self.change('demandBind',id=s['demandLog'][1]['id'],qid='S0')
        self.assertFalse(dm.menu(s))
        self.assertEqual(dm.table(self.freeze())[1][0]['unmatched'],0)
        self.assertEqual(inquiry.fingerprint(s),before)
        with self.assertRaises(ValueError):
            dm.reference(s,d['id'])

    def test_clean(self):
        x=dict(text='一次洗鞋？',date='2026-01-03',source='门店',count=3)
        self.change('demandLog',rows=[x])
        for bad in [dict(text='一次洗鞋'),dict(text='电话 13'+'0'*9),dict(count=-1),dict(qid='no')]:
            with self.assertRaises(ValueError):
                self.change('demandLog',rows=[dict(x,**bad)])

    def test_revision_and_reference(self):
        s=self.s
        old=inquiry.fingerprint(s)
        d=self.freeze()
        self.change('demandRevise',version=d['id'],group='D02',qid='S0',use='比较',reason='业务负责人复核')
        rev=s['demandRuns'][-1]
        self.assertNotEqual(d['rows'][0]['group'],rev['rows'][0]['group'])
        self.assertEqual(inquiry.fingerprint(s),old)
        self.change('geoRun',mode='local',keys=['behavior'],reference=rev['id'],referenceGroup='D02',calls=0)
        self.assertEqual(s['researchRuns'][-1]['reference']['focusGroup']['ids'],['S0','S1'])
        self.assertFalse(s['researchRuns'][-1]['reference']['samples'])

    def test_refresh(self):
        d=self.freeze()
        self.change('demandLog',rows=[dict(text='夜间取送',source='客服',date='2026-11-01',count=4,qid='S0')])
        self.change('demandRefresh',version=d['id'])
        rev=self.s['demandRuns'][-1]
        self.assertEqual(rev['groups'],d['groups'])
        self.assertEqual(dm.table(rev)[1][0]['total'],4)
        self.assertFalse(d['records'])
        self.s['pool'][0]['text']='新题'
        with self.assertRaises(ValueError):
            self.change('demandRefresh',version=d['id'])

    def test_agents(self):
        s=self.s
        s['pool'][0]['text']='除了云端，还可选什么？'
        with self.assertRaises(ValueError):
            self.change('demandStudy',calls=2)
        self.change('demandStudy',calls=2,confirmed=True)
        self.assertFalse(dm.menu(s))
        result=dict(groups=[dict(business='取送',trigger='洗鞋',audience='居民',condition='按时',reason='待核',ids=['S0','S0','X'])],
                    uses={'S0':'开放选择'})
        audit=dict(proposals=[dict(text=t,why='遗漏',group='D01') for t in ['有夜间取送吗？','有夜间取送吗',s['pool'][0]['text']]],repairs={'S1':'D01'})
        with patch.object(dm.study,'ask',side_effect=[result,audit]):
            for j in s['cells'][-2:]:
                w.merge(None,s,j,w.execute(s,j,{}))
                j['state']='done'
        d=s['demandRuns'][0]
        self.assertEqual(len(d['proposals']),1)
        self.assertEqual(d['rows'][0]['use'],'排除性对照')
        self.assertEqual(d['rows'][1]['group'],'D01')
        self.assertEqual(sum(len(g['ids']) for g in dm.table(d)[0]),8)
        self.assertEqual(len(dm.menu(s)),1)

    def test_draft(self):
        s=self.s
        d=self.freeze()
        b=dict(version=d['id'],title='补采',items=[dict(source='q/S0',text='郑州夜里能取件吗？',why='观察时段')],expected=1,models=['ark/a'])
        base=deepcopy(s['manifests'])
        child=dict(mode='live',id='new',version='test',rev=0,models=s['models'],taskName='补采',cells=[],status='ready',grants=[])
        with patch.object(dm.suite,'fork',return_value=child),patch.object(w,'save'):
            with self.assertRaises(ValueError):
                dm.handoff(w,None,None,s,dict(b,expected=3))
            t=dm.handoff(w,None,None,s,b)
        self.assertEqual(s['manifests'],base)
        self.assertEqual(t['cells'],[])
        self.assertTrue(dm.menu(s))
        w.change(None,None,t,dict(action='start',manifest=t['manifests'][0]['id'],calls=1))
        self.assertEqual(len(t['cells']),1)
        self.assertEqual(t['cells'][0]['text'],b['items'][0]['text'])
        self.assertNotIn('why',t['cells'][0])
