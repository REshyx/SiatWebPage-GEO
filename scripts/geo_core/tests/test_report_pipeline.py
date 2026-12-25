"""Four-role production contract, with no network or customer inputs."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ..reports import report_pipeline as rp
from .. import workspace as w, study
from ..research import research_flow as rf


def sample():
    return dict(reader='投资人',thesis='能核实哪些依据',visual='从工艺呈现',order=['roles','recall'],
                aims={'roles':'谁是备选','recall':'是否点名'})


class Contract(unittest.TestCase):
    def setUp(self):
        self.g=SimpleNamespace(VISION_MODEL='camera',vision_ready=lambda:True,model_route=lambda x: {})
        self.w=SimpleNamespace(G=self.g,make=w.make)
        self.s=dict(models=[rp.FLASH,'second'],researchRuns=[{'id':'r'}],cells=[])
        self.cfg=dict(writer='second',judge=rp.FLASH,retrieval='off',pages=22)
        self.jobs=rp.enqueue(self.w,self.s,'r','insight',self.cfg)
        self.d=self.s['geoDrafts']['rinsight']

    def test_max_text_and_image_route(self):
        from ..reports import delivery
        cfg=delivery.settings(self.s,dict(pages=22,kind='volumes'))
        self.assertEqual(cfg['writer'],cfg['judge'])
        calls=[]
        self.g.model_route=lambda x:dict(base='base',key='key',model='deepseek-flash')
        def post(url,key,payload,**kw):
            calls.append(payload)
            return dict(choices=[dict(message=dict(content='{}',reasoning_content='private'))])
        self.g.provider_post=post
        for role in rp.AGENTS:
            log=dict(pipeline=rp.VERSION,role=role)
            study.ask(self.g,rp.FLASH,'report',1500,.3,log)
            self.assertNotIn('private',str(log))
        rp.request(self.g,dict(messages=[],max_tokens=1400),{})
        rp.request(self.g,dict(messages=[],max_tokens=12000),dict(role='review',phase='chapterReview'))
        self.assertEqual(calls[-1]['max_tokens'],131072)
        self.assertEqual(calls[-2]['max_tokens'],65536)
        for body in calls:
            self.assertEqual(body['reasoning_effort'],'max')
            self.assertEqual(body['thinking']['type'],'enabled')
            self.assertGreaterEqual(body['max_tokens'],49152)
            self.assertNotIn('temperature',body)
        study.ask(self.g,rp.FLASH,'sample',1500,.3,{})
        self.assertEqual(calls[-1]['thinking']['type'],'disabled')

    def test_agent_contract(self):
        self.assertEqual(set(rp.AGENTS),{'editor','content','design','review'})
        self.assertEqual([x['role'] for x in self.jobs],['editor','content','design','review','design','design','review'])
        self.assertEqual([x['model'] for x in self.jobs],[rp.FLASH,'second']+[rp.FLASH]*5)
        self.assertEqual(len(self.jobs),rf.book_cost(self.s,'r','insight',True))
        editor,writer,art,proof,revise,compare,vision=self.jobs
        self.assertTrue(rp.blocked(self.s,art))
        rp.accept(self.s,editor,dict(editorial=sample()))
        self.assertFalse(rp.blocked(self.s,writer))
        self.assertFalse(rp.blocked(self.s,art))
        self.assertTrue(rp.blocked(self.s,proof))
        rp.accept(self.s,writer,dict(title='标题'))
        self.assertTrue(rp.blocked(self.s,proof))
        rp.accept(self.s,art,dict(plates={'x':{}}))
        self.assertFalse(rp.blocked(self.s,proof))
        self.assertTrue(rp.blocked(self.s,vision))
        rp.accept(self.s,proof,dict(text={'title':'修订'},proof=dict(after='sealed')))
        self.assertFalse(rp.blocked(self.s,revise))
        self.assertTrue(rp.blocked(self.s,compare))
        rp.accept(self.s,revise,dict(art={'draft':2}))
        self.assertTrue(rp.blocked(self.s,vision))
        self.assertFalse(rp.blocked(self.s,compare))
        pending=rp.enqueue(self.w,self.s,'r','insight',self.cfg)
        self.assertEqual([x['kind'] for x in pending],['geoCompare','geoTaste'])
        rp.accept(self.s,compare,dict(art={'draft':3},audit={'selected':['x']}))
        self.assertEqual(self.d['art']['draft'],3)
        self.assertFalse(rp.blocked(self.s,vision))
        print_job=dict(vision,kind='geoPrint')
        self.assertTrue(rp.blocked(self.s,print_job))
        jobs=rp.enqueue(self.w,self.s,'r','insight',self.cfg)
        self.assertEqual([x['kind'] for x in jobs],['geoTaste'])
        rp.accept(self.s,vision,dict(state='reviewed'))
        self.assertFalse(rp.blocked(self.s,print_job))
        self.assertEqual(rp.remaining(self.d,True),[])
        self.assertEqual(self.d['trace']['proof']['role'],'review')

    def test_unavailable_vision_never_billed(self):
        self.s['models']=['second']
        self.g.vision_ready=lambda:False
        jobs=rp.enqueue(self.w,self.s,'r','strategy',self.cfg)
        self.assertEqual(len(jobs),4)
        self.assertEqual(len(self.s['geoDrafts']),2)
        self.assertFalse(self.s['geoDrafts']['rstrategy']['route']['vision'])

    def test_tamper_and_legacy_are_rejected(self):
        with self.assertRaises(ValueError):rp.restore(dict(layout='research-v2'))
        with self.assertRaises(ValueError):rp.editorial(dict(sample(),order=['recall']*2),['recall','roles'],22)
        self.d.update(plan=dict(hash='r',editorial=sample()),art=dict(plates={'a':1},briefHash='other'))
        with self.assertRaisesRegex(ValueError,'设计稿'):rp.Engine.render(self.s,dict(hash='r'),'insight',self.d)
        self.d.update(text={},proof=dict(after='changed'))
        self.d['art']['briefHash']=study.digest(sample())
        with self.assertRaisesRegex(ValueError,'正文'):rp.Engine.render(self.s,dict(hash='r'),'insight',self.d)

    def test_design_falls_back_to_editor_order_without_an_extra_call(self):
        from ..design import vector_plate as vp
        from .test_cover_field import specimen
        from .test_design_subject import definition
        response=dict(commission=definition(),palette=['224433','985223','436678','179976'],
                      plates=[specimen(x='%d*t'%n) for n in (160,180,200)])
        j=dict(editorial=sample(),book='insight',model=rp.FLASH)
        s=dict(answers={},brand='新品牌',brief='纸张制备')
        with patch.object(study,'ask',return_value=response) as ask:
            a=vp.design(None,s,j,{k:[v,[]] for k,v in sample()['aims'].items()},{})
        self.assertEqual(a['charts'],sample()['order'])
        self.assertEqual(a['chartSource'],'editor')
        self.assertEqual(ask.call_count,1)
        self.assertNotIn(sample()['thesis'],ask.call_args.args[2])
        self.assertIn(sample()['visual'],ask.call_args.args[2])

    def test_shared_brief_drives_design_without_copy(self):
        self.d['plan']=dict(editorial=sample())
        with patch('geo_core.design.vector_plate.design',return_value={'charts':['roles']}) as design:
            out=rp.execute(self.g,self.s,dict(seal='s'),self.jobs[2],{})
        self.assertEqual(design.call_args.args[2]['editorial'],sample())
        self.assertEqual(out['briefHash'],study.digest(sample()))
        self.assertNotIn('text',self.d)
