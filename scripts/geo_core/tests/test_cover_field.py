"""Publication surface grammar and final selection regressions."""
import unittest
from types import SimpleNamespace
from ..design import cover_field as field, vector_plate as vp
from ..reports import report_pipeline as pp
from ..layout import studio_layout
from ..design import whitepaper
from ..layout import preflight
from ..design import visual_review
from ..layout import folio
from .test_whitepaper import sample


def specimen(mode='seam',**kw):
    layer=dict(x='160*t',y='92*u+18*sin(360*t+90*u)',colors=[0,1,3],lines=10,fill=.62)
    layer.update(kw)
    return dict(name='实验',subject='曲面试样',rationale='测试纹理',layers=[layer],data=dict(mode=mode,layer=0,u=.6))


class SurfaceTest(unittest.TestCase):
    def test_only_bounded_arithmetic(self):
        for changes in (dict(x='open(1)'),dict(x='t**2'),dict(y='sin(t)+other'),dict(lines=100000),
                        dict(fill=float('nan')),dict(colors=[6]),dict(x='1/(u-.5)'),dict(x='1')):
            with self.assertRaises(ValueError):field.validate(specimen(**changes))
        with self.assertRaises(ValueError):field.validate(specimen('made-up'))
        with self.assertRaises(ValueError):field.validate(dict(specimen(),layers=specimen()['layers']*7))

    def test_ramp_matches_facet_budget(self):
        for n in (9,40):
            colors=[i%4 for i in range(n)]
            self.assertEqual(field.validate(specimen(colors=colors))['layers'][0]['colors'],colors)
        with self.assertRaises(ValueError):
            field.validate(specimen(colors=[0]*41))

    def test_data_spacing_and_fallback(self):
        for mode in ('base','seam','rim'):
            layers,kind,path,pts=field.position(field.validate(specimen(mode)),42)
            self.assertGreaterEqual(vp.distance(pts),9.5)
            self.assertTrue(all(45<x<550 and 180<y<565 for x,y in pts))
            self.assertEqual(len(pts),42)
        narrow=field.validate(specimen(x='10*t'))
        self.assertNotEqual(field.position(narrow,42)[1],'seam')

    def test_review_knows_commission_but_not_solution(self):
        s=dict(brand='例名',brief='例名是一家剧场。',products='演出')
        draft=dict(plan=dict(editorial=dict(reader='剧场经理',visual='幕布')),
                   art=dict(plates=dict(a=dict(rationale='舞台'))))
        ctx=str(visual_review.business_context(s,draft))
        self.assertIn('剧场',ctx)
        for term in ('例名','幕布','舞台'):
            self.assertNotIn(term,ctx)

    def test_draft_and_review_depth(self):
        from ..reports.research_book import chapter_depth
        row=dict(body='甲'*124,contrast='乙'*124,next='丙'*102)
        for stage in ('初稿','审校后'):
            chapter_depth(row,stage)
            for bad in (dict(body='甲'*103),dict(contrast='乙'*64,body='甲'*210)):
                with self.assertRaisesRegex(ValueError,stage):
                    chapter_depth(dict(row,**bad),stage)

    def test_distinct_plan_questions(self):
        bad=dict(reader='客户',thesis='待检验',visual='弯折',order=['a','b'],aims={'a':'同一问','b':'同一问'})
        with self.assertRaisesRegex(ValueError,'独立'):pp.editorial(bad,['a','b'],22)

    def test_visual_score_records_sample(self):
        grade=dict(clarity=8,contrast=8,balance=8,identity=9,mean=8.25)
        report=visual_review.page_checks(SimpleNamespace(pages=[('封面',[]),('分析',[])]),
            dict(sparse=[],rendered=2),dict(scores=dict(a=grade),state='reviewed',distinguished=True,
            concern='density',assessment='02 表头较密'),'a')
        self.assertEqual(report['needsReview'],[2])

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_filled_vectors_and_question_targets(self):
        proposals=[specimen('rim'),specimen('base',x='200*t'),specimen(x='240*t')]
        obj=dict(palette=['134632','905517','0E385A','8A6473'],plates=proposals)
        with self.assertRaises(ValueError):vp.validate(dict(obj,plates=proposals[:1]*3),dict(chapters={}))
        art,d=sample(31,True)
        art.update(vp.validate(obj,dict(chapters={})))
        whitepaper.prepare(art,d)
        def compose():
            b=studio_layout.Issue('实验','报告','测试','2026')
            b.d=d
            for key in art['plates']:
                whitepaper.cover(b,d,dict(art,edition=key))
                self.assertEqual([q for _,q in b.map_links],[str(i) for i in range(31)])
                if art['plates'][key]['data']['mode']=='base':
                    labels=[x[3] for x in b.pages[-2][1] if x[0]=='text']
                    self.assertIn('31',labels)
                    self.assertNotIn('30',labels)
                    self.assertIn('0',labels)
                    self.assertTrue(any(v.endswith(' 个') for v in labels))
                self.assertGreater(len({x[2] for x in b.pages[-2][1] if x[0]=='poly'}),10)
            return b
        folio.publish(compose)
