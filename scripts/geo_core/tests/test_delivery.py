"""Synthetic commissions. No provider traffic or production data."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch
from .. import workspace as w
from ..reports import delivery
from ..research import research_tasks
from ..layout import strategy_layout, folio
from .. import study
from .test_evidence_store import dataset
from .test_specialist import fixture


class Unified(TestCase):
    def setUp(self):
        self.s=dataset()
        self.s.update(labs=[],editions=[],supplements=[],sourceHash='demo')
        g=SimpleNamespace(DEFAULT_PLATFORMS=self.s['models'])
        for obj,key,value in [(w,'G',g),(w.vl,'default',lambda *args:'off')]:
            p=patch.object(obj,key,value)
            p.start()
            self.addCleanup(p.stop)

    def cmd(self,action='deliveryBuild',**kw):
        s=self.s
        b=dict(action=action,writer=s['models'][0],judge=s['models'][1],pages=20,focus='谁会推荐？',
               kind='strategy',confirmed=True,calls=0,retrieval='off')
        w.change(None,None,s,dict(b,**kw))

    def test_settings_and_local_combination(self):
        s=self.s
        base=study.digest(s['answers'])
        for pages in (True,5,61,12.5):
            with self.assertRaises(ValueError):
                self.cmd('deliverySave',pages=pages)
        for pages,count in [(8,2),(18,4),(32,6)]:
            self.cmd('deliveryResearch',pages=pages,module='combine')
            self.assertEqual(len(s['researchRuns'][-1]['keys']),count)
        self.assertEqual(base,study.digest(s['answers']))
        self.assertEqual(s['grants'],[])
        plans=research_tasks.plans(s)
        self.assertTrue(plans['probe']['levels'][2]['items'])
        self.assertNotIn('readings',s)
        with self.assertRaises(ValueError):
            self.cmd('deliveryResearch',module='probe',run='old',text='选择哪一家？',model=s['models'][0],calls=1)
        self.cmd('deliveryResearch',module='probe',run=s['researchRuns'][-1]['id'],text='选择哪一家？',model=s['models'][0],calls=1)
        self.assertEqual(s['cells'][-1]['origin'],'交付中心')

    def test_task_is_bounded(self):
        with self.assertRaises(ValueError):
            self.cmd('deliveryResearch',module='combine',mode='analyse',pages=32,calls=2)
        self.cmd('deliveryResearch',module='combine',mode='analyse',pages=32,calls=12)
        self.assertEqual([j['kind'] for j in self.s['cells'][-12:]],['geoPlan','geoAnalyse']*6)

    def test_program_cannot_publish_or_replace_a_preset(self):
        self.cmd('researchTask',module='roles+evidence',keys=['strategy'],mode='local',books=['insight'])
        self.assertEqual(self.s['researchRuns'][-1]['keys'],['roles','evidence'])
        self.assertFalse(self.s.get('readings'))
        with self.assertRaises(ValueError):
            self.cmd('researchTask',module='unknown')

    def test_new_lab_is_only_a_preview(self):
        self.s=fixture()
        self.s.update(status='done',goal='本地服务')
        self.cmd('deliveryResearch',module='revisit',pages=18)
        self.assertEqual(len(self.s['labs'][0]['plan']['selected']),3)
        self.assertFalse(self.s['cells'] or self.s['grants'])

    def test_draft(self):
        self.s['manifests']=[dict(rows=self.s['pool'],models=self.s['models'],hash='session')]
        for a in self.s['answers'].values():
            a.update(at='2026-12-24',reviewed=True)
        self.cmd(kind='edition',offline=True,topics=['identity'],mode='first')
        self.assertEqual(self.s['editions'][0]['spec']['delivery']['pages'],20)
        self.assertFalse(self.s['grants'])

    def test_immutable_volume(self):
        s=self.s
        self.cmd('deliveryResearch',module='combine')
        r=deepcopy(s['researchRuns'][0])
        with patch.object(folio,'available',return_value=True):
            self.cmd(kind='volumes',books=['strategy'],run=r['id'],calls=4)
        self.assertEqual(s['researchRuns'][0],r)
        self.assertEqual([j['model'] for j in s['cells'][-5:-1]],[s['models'][0]]*3+[s['models'][1]])
        self.assertEqual(s['cells'][-1]['kind'],'geoPrint')

    def strategy(self,pages):
        with patch.object(folio,'available',return_value=True):
            self.cmd('deliveryResearch',module='combine')
            self.cmd(pages=pages,calls=16,run=self.s['researchRuns'][0]['id'])
        return next(iter(self.s['pressDrafts'].values()))

    def test_model_and_audit(self):
        d=self.strategy(18)
        self.assertTrue(d['input']['combination']['id'])
        for j in self.s['cells']:
            if j['kind'].startswith('press') and not j.get('local'):
                self.assertEqual(j['model'],self.s['models'][int(j['kind'] in ('pressProof','pressPolish'))])

    @skipUnless(folio.available(),'需要中文排版组件')
    def test_real_page_budget(self):
        d=self.strategy(18)
        d['editor']={k:'本轮先核验经营主体和业务边界。' for k in
            'title decision case alternative pilot identity competition source repeat stop business guard'.split()}
        d['editor']['art']='orbit'
        d['chapters']={t:{k:'请核对原答和服务条件。' for k in
            'title lead finding counter action test'.split()} for t in d['topics']}
        d['plan']=dict(queries=[])
        pages=[]
        for target,level in [(8,0),(18,1),(32,2)]:
            d['delivery']=dict(pages=target,level=level)
            snap,html,pdf=strategy_layout.render(self.s,d)
            self.assertTrue(pdf.startswith(b'%PDF'))
            pages.append(snap['pages'])
        self.assertLess(pages[0],pages[1])
        self.assertLess(pages[1],pages[2])
