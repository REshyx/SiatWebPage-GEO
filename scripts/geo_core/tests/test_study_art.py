"""The data edition has no free-layout calls, and reflow never reuses stale drawing instructions."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ..reports import report_pipeline as pipe
from ..design import study_art
from ..layout import preflight,folio
from ..research import research_flow
from .. import workspace as w


def scene(series):
    return dict(plan=False,platforms=['P'],groups=[
        [dict(qid=i,name='P',hit=hit,length=n,topic='渠道')] for i,(n,hit) in enumerate(series)])


class DataEdition(unittest.TestCase):
    def test_cost_matches_jobs_and_resumes(self):
        s=dict(v6=True,models=[pipe.FLASH],cells=[],researchRuns=[dict(id='r')])
        g=SimpleNamespace(model_route=lambda _:True)
        cfg=dict(writer=pipe.FLASH,judge=pipe.FLASH,retrieval='off',pages=22,chartShare=25)
        self.assertEqual(pipe.options(g,s)['iterationCalls'],0)
        self.assertEqual(research_flow.book_cost(s,'r','insight',pipe.FLASH),5)
        jobs=pipe.enqueue(SimpleNamespace(G=g,make=w.make),s,'r','insight',cfg)
        self.assertEqual([x['kind'] for x in jobs],['geoEditor','geoWrite','geoArt','geoProof','geoTaste'])
        draft=s['geoDrafts']['rinsight']
        draft.update(plan={'editorial':{}},art={'charts':[]},text={'title':'测试'},proof={'after':'done'})
        self.assertFalse(pipe.blocked(s,jobs[-1]))
        self.assertEqual(research_flow.book_cost(s,'r','insight',pipe.FLASH),1)
        self.assertTrue(pipe.blocked(s,dict(jobs[-1],kind='geoPrint')))
        draft['visualVerdict']=dict(state='reviewed')
        self.assertFalse(pipe.blocked(s,dict(jobs[-1],kind='geoPrint')))
        s.update(reportStyle='brand')
        self.assertEqual(pipe.options(g,s)['iterationCalls'],2)
        self.assertEqual(research_flow.book_cost(s,'r','strategy',pipe.FLASH),7)

    def test_reflow_removes_page_geometry_without_changing_input(self):
        old=dict(pagePlans={'x':[]},wholeBook=True,plates={'old':{}},charts=['roles','evidence'])
        for key,series in [('orbit',[(8,1),(8,1),(8,0),(8,0)]),
                           ('ridge',[(7,0),(9,0),(1,0),(1,0)]),
                           ('tide',[(7,0)]*8)]:
            art=study_art.prepare(old,'strategy',scene(series))
            self.assertEqual(art['plateOrder'][0],key)
            self.assertEqual(set(art['plates']),set(study_art.NAMES))
            self.assertEqual(art['charts'][0],'evidence')
            self.assertNotIn('pagePlans',art)
            self.assertNotIn('wholeBook',art)
        self.assertEqual(old['plates'],{'old':{}})

    def test_designer_may_rank_only_real_charts_and_projections(self):
        brief=dict(order=['roles','evidence'])
        job=dict(model=pipe.FLASH,book='insight',editorial=brief)
        with patch('geo_core.design.book_graphics.scene',return_value=scene([(7,1)])),patch.object(
                study_art,'ask',return_value=dict(order=['tide','junk','tide'],charts=['evidence','foo','evidence'],pagePlans='no')) as ask:
            art=study_art.design(None,dict(brand='X'),job,{})
        self.assertEqual(art['charts'],['evidence','roles'])
        self.assertEqual(art['plateOrder'],['tide','orbit','ridge'])
        self.assertNotIn('pagePlans',art)
        self.assertIn('首答字符数',ask.call_args.args[2])

    def test_previous_gap_ignored_footers_and_chart_geometry_counted(self):
        b=folio.Book('甲','乙','丙','本期')
        b.label(70,100,'判断',12)
        b.label(70,290,'解释',12)
        b.label(70,804,'页脚',10)
        self.assertEqual(preflight.inner_gap(b.operations),178)
        b.polygon([(57,128),(165,128),(165,265),(57,265)],'14302F')
        self.assertEqual(preflight.inner_gap(b.operations),25)
