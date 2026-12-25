"""Offline brand/desk contracts. Never call external services in tests."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ..research import brand_research as b
from .. import workspace as w
from ..research import inquiry
from ..workbench import director
from ..research import research_agents
from .test_evidence_store import dataset
from ..study import digest

class BrandResearch(unittest.TestCase):
    def setUp(self):
        self.s=s=dataset()
        s.update(raw=[])
        s['answers']['obs-0']['refs']=[dict(url='https://a.example/x?utm_source=feed&id=22',title='云端门店',
                                           start=0,via='native',depth='cited')]
        self.g=SimpleNamespace(DEFAULT_PLATFORMS=['deepseek/test'],SEARCH_CHAIN=['test'],engine_ready=lambda x:True)
        self.g.web_search=lambda *a,**kw:([dict(title='云端门店',url='https://a.example/x?id=22',snippet='摘要'),
                                         dict(title='附近水果',url='https://a.example/y')],'test',[],[])
        p=patch.object(w,'G',self.g)
        p.start()
        self.addCleanup(p.stop)
        self.base=inquiry.fingerprint(s)

    def launch(self,**kw):
        w.change(None,None,self.s,dict(action='brandStudy',**kw))

    def test_catalog(self):
        self.launch(queries=['云端'],pages=1,ai=True,calls=3,confirmed=True)
        s=self.s
        self.assertEqual(b.menu(s),[])
        with patch.object(b.specialist,'read_page',return_value=dict(status='已读取',text='关注云端')), \
             patch.object(b.study,'ask',return_value=dict(notes=[dict(topic='判断',text='A1 见提及',next='核对',refs=['W01']),
                 dict(refs=['W97'])])):
            for j in s['cells'][-3:]:
                w.merge(None,s,j,w.execute(s,j,{}))
                j['state']='done'
        d=b.view(s)['study']
        self.assertEqual(d['summary']['mentions'],1)
        self.assertEqual(len(d['assets']),1)
        self.assertEqual(d['assets'][0]['cited'],['E01'])
        self.assertEqual(d['notes'][0]['refs'],['W01','A1'])
        self.assertEqual(d['stats']['choice']['total'],12)
        self.assertEqual(inquiry.fingerprint(s),self.base)
        b.review(w,s,dict(source='brand',target='evidence',version=d['id'],ref='W01',status='第三方',text='来源',reason='企业信息页'))
        self.assertIn('W01',b.reference(s,b.latest(s)[0]['id'])['decision']['proof'])

    def test_approval(self):
        for args in [dict(calls=0,queries=['品牌']),dict(calls=1,ai=True),
                     dict(calls=0,seeds=['javascript:alert()']),dict(calls=0,pages=11)]:
            with self.assertRaises(ValueError):
                self.launch(**args)
        self.assertFalse(self.s.get('brandStudies'))
        self.assertEqual(b.link('https://user:pwd@host.example/x'),'')
        self.assertEqual(b.link('https://host.example:1234'),'')

    def test_first_study_before_sample(self):
        s=self.s
        s.update(cells=[],answers={},pool=[])
        self.launch(calls=1,queries=['云端'],confirmed=True)
        self.assertTrue(director.fresh(s))
        self.assertEqual(b.view(s)['stats']['all']['total'],0)

    def test_decision_history_and_explicit_ref(self):
        s=self.s
        args=dict(action='researchDecision',source='behavior',target='recall',code='E01',text='选题',reason='对照题',status='单列对照')
        w.change(None,None,s,args)
        x=b.latest(s)[0]
        self.assertEqual(b.reference(s,x['id'])['scope']['exploratory']['choice']['total'],9)
        self.assertEqual(inquiry.fingerprint(s),self.base)
        w.change(None,None,s,dict(action='geoRun',mode='local',keys=['recall'],calls=0,reference=x['id']))
        r=s['researchRuns'][-1]
        self.assertEqual(research_agents.outline(s,r,r['keys'])['reference']['id'],x['id'])
        self.assertEqual(r['first'],24)
        old=digest(r)
        w.change(None,None,s,dict(args,parent=x['id'],status='恢复纳入'))
        self.assertEqual(len(s['researchDecisions']),2)
        self.assertEqual(len(b.latest(s)),1)
        self.assertEqual(old,digest(r))
        with self.assertRaises(ValueError):
            b.reference(s,x['id'])
        with self.assertRaises(ValueError):
            w.change(None,None,s,dict(args,code='E999'))
        w.change(None,None,s,dict(args,status='角色改判',role='候选'))
        self.assertEqual(s['answers']['obs-0']['label'],'待复核')
        self.assertEqual(inquiry.fingerprint(s),self.base)

    def test_preliminary_survey_and_prior(self):
        s=self.s
        answers=s['answers']
        s['answers']={}
        self.launch(calls=0)
        s['answers']=answers
        self.assertEqual(b.reference(s,b.menu(s)[0]['id'])['stats']['all']['total'],0)
        w.change(None,None,s,dict(action='geoRun',mode='local',keys=['behavior'],calls=0))
        key=s['researchRuns'][-1]['id']
        self.launch(calls=0,prior=key)
        self.assertEqual(b.view(s)['study']['prior']['id'],key)
        self.assertFalse(s['researchRuns'][-1].get('reference'))

    def test_inline_reference_scope(self):
        refs=['E02']
        args=dict(finding='E01同题',action='复核',counter='仍待核')
        research_agents.checked_prose(args,{'E01':{},'E02':{}},refs)
        self.assertEqual(refs,['E02','E01'])
        for text in ('E99推断','比例25','E01有9条','E01%'):
            with self.assertRaises(ValueError):
                research_agents.checked_prose(dict(args,finding=text),{'E01':{}},[])

    def test_stale_and_cross_stage(self):
        self.launch(calls=0)
        key=b.menu(self.s)[0]['id']
        with self.assertRaises(ValueError):
            b.reference(dataset(),key)
        self.s['brand']='其他主体'
        self.assertEqual(b.menu(self.s),[])
        self.assertTrue(b.view(self.s)['study']['old'])
        with self.assertRaises(ValueError):
            b.reference(self.s,key)
