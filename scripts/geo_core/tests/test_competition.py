"""Competition reads immutable source versions, never rewrites shared labels."""
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from .. import workspace as w
from ..research import competition as c, inquiry
from .. import study
from .test_evidence_store import dataset

class Competition(unittest.TestCase):
    def setUp(self):
        self.s=s=dataset()
        s.update(rev=1,raw=[],manifests=[dict(rows=deepcopy(s['pool']),models=s['models'])])
        for a in s['answers'].values():
            a['named']=s['pool'][int(a['qid'][1:])]['named']
        t='1. 飞鸟洗衣提供上门取送。\n首选飞鸟。\n不建议选择星星。'
        s['answers']['obs-0'].update(answer=t,sha=study.digest(t),refs=[dict(url='https://test.example.com/page')])
        stub=patch.object(w,'G',SimpleNamespace(RESEARCH_MAX_RUNS=40,DEFAULT_PLATFORMS=['deepseek/test']))
        stub.start()
        self.addCleanup(stub.stop)
        self.base=inquiry.fingerprint(s)
        self.change('competeStudy',calls=0)
        self.x=next(x for x in c.selected(self.d) if x['aid']=='obs-0')
        self.code=self.x['code']
        self.job=dict(kind='competeRead',codes=[self.code],compete=self.d['id'],model='deepseek/test')
        self.raw=dict(rows=[[self.code,[['飞鸟洗衣','首推','直接竞争',1,'取送'],['飞鸟','首推','直接竞争',2,'未说明'],
             ['星星','推荐','直接竞争',3,'价格'],['虚构','推荐','直接竞争',2,'错']]]])
        c.merge(s,self.job,c.parse(s,self.d,self.job,self.raw))

    @property
    def d(self):
        return self.s['competitions'][-1]

    def change(self,a,**kw):
        return w.change(None,None,self.s,dict(action=a,**kw))

    def test_scope(self):
        self.assertEqual(len(self.d['records']),24)
        self.assertEqual(c.scope(dict(scope='排除对照')),'排除对照')
        self.assertEqual(c.scope(dict(scope='点名',named=True,use='比较',task='比较')),'点名比较')
        self.assertEqual(len(c.selected(self.d)),12)
        self.assertNotIn('repeat',[x['aid'] for x in self.d['records']])
        self.assertEqual(c.plan(self.s)['calls'],1)
        with patch.object(c.study,'ask',return_value=self.raw):
            self.assertEqual(c.execute(None,self.s,self.job,None),self.d['labels'])

    def test_rank_and_alias(self):
        original=self.d
        rows=c.project(self.d)
        opts=next(x for x in rows if x['code']==self.code)['options']
        self.assertEqual({v['name']:v['role'] for v in opts},{'飞鸟洗衣':'候选','飞鸟':'首推','星星':'待核'})
        self.assertEqual(len(c.stats(rows)),2)
        self.change('competeEdit',version=self.d['id'],mode='alias',code=self.code,name='飞鸟洗衣',alias='飞鸟',why='同一品牌')
        z=c.stats(c.project(self.d))
        self.assertEqual(len(z),1)
        self.assertEqual((z[0]['count'],z[0]['primary']),(1,1))
        self.assertEqual(original['aliases'],{})
        self.change('geoRun',mode='local',keys=['roles'],calls=0,reference=self.d['id'])
        r=self.s['researchRuns'][-1]
        self.assertEqual(r['reference']['top'][0]['name'],'飞鸟')
        self.assertEqual(self.base,inquiry.fingerprint(self.s))

    def test_proof(self):
        slot=dict(index=0,code=self.code,name='飞鸟洗衣',keyword='取送')
        task=c.page_jobs(w,self.s,self.d,dict(slots=[slot]))[0]
        with patch.object(c.specialist,'read_page',return_value=dict(text='飞鸟洗衣提供上门取送',status='已读取',url='https://test.example.com/page')):
            page=c.verify(None,self.s,self.d,task)
        c.merge(self.s,task,page)
        b=dict(mode='check',name='飞鸟洗衣',code=self.code,claim='提供上门取送',page=page['id'],
             evidence='飞鸟洗衣提供上门取送',why='仅证明有承诺',verdict='部分支持')
        for kw in [dict(claim='不存在的优势'),dict(evidence='伪造的证据'),dict(page='unknown'),dict(name='飞鸟')]:
            with self.assertRaises(ValueError):
                c.edit(self.s,deepcopy(self.d),dict(b,**kw))
        self.change('competeEdit',version=self.d['id'],**b)
        self.assertEqual(c.reference(self.s,self.d['id'])['checks'][0]['result'],'部分支持')
        self.assertEqual(self.base,inquiry.fingerprint(self.s))

    def test_guard(self):
        b=dict(mode='mark',code=self.code,name='飞鸟洗衣',role='首推',kind='直接竞争',quote='飞鸟洗衣提供上门取送。',why='验证')
        for kw in [{},dict(name='云端'),dict(quote='首选飞鸟洗衣。')]:
            with self.assertRaises(ValueError):
                c.edit(self.s,deepcopy(self.d),dict(b,**kw))
        with self.assertRaises(ValueError):
            c.page_jobs(w,self.s,self.d,dict(slots=[dict(code=self.code,name='飞鸟',index=9)]))
        self.s['answers']['obs-0']['sha']='new'
        self.assertTrue(c.view(self.s)['stale'])
        with self.assertRaises(ValueError):
            c.reference(self.s,self.d['id'])

    def test_final_advice(self):
        peer=dict(name='飞鸟',initial='首推',source='模型',role='首推',quote='1. 飞鸟')
        self.assertEqual(c.classify(peer),'候选')
        self.assertEqual(c.recommendation(peer,'1. 飞鸟\n价格低，首选飞鸟。'),'价格低，首选飞鸟。')
        self.assertEqual(c.classify(dict(peer,quote='首选飞鸟或星星。')),'推荐')
        self.assertEqual(c.recommendation(peer,'囤货建议：价格高于星星和飞鸟。'),'')
        self.assertEqual(c.recommendation(peer,'不建议飞鸟。'),'')
        self.assertEqual(c.recommendation(dict(peer,source='人工'),'首选飞鸟。'),'')

    def test_credits(self):
        with self.assertRaises(ValueError):
            c.change(w,deepcopy(self.s),dict(action='competeResume',version=self.d['id'],confirmed=True,calls=4))
        self.change('competeResume',version=self.d['id'],calls=1,confirmed=True)
        self.assertTrue(c.busy(self.s,self.d))
        self.assertNotIn(self.code,self.s['cells'][-1]['codes'])
