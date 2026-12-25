"""Integration tests for the independent art pass and its data-bound drawing language."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from ..reports import feature
from ..layout import folio
from ..design import graphics as gr, marks
from .. import workspace as w
from .test_edition import DeliveryTests as _Fixture


class GraphicTests(TestCase):
    setUp=_Fixture.setUp
    palette=['284B48','AD6B50','5D7586','715869']

    def test_final_job_uses_one_call(self):
        api=SimpleNamespace(G=SimpleNamespace(DEFAULT_PLATFORMS=['deepseek/d']),make=w.make,authorize=w.authorize)
        b=dict(edition=self.e['id'],calls=4,action='edFeature',design=True,graphics=True)
        with patch.object(folio,'available',return_value=True):
            with self.assertRaises(ValueError):
                feature.start(api,None,self.s,b)
            feature.start(api,None,self.s,dict(b,calls=5))
        jobs=self.s['cells']
        self.assertEqual([x['kind'] for x in jobs],[*feature.STEPS,'edGraphics'])
        self.assertEqual(jobs[-1]['afterWrite'],jobs[-2]['id'])
        feature.merge(w,self.c,self.s,jobs[-2],(dict(edition=self.e['id'],at='2026-12-12',pages=1,figures=1),'html',b'pdf'))
        self.assertEqual(jobs[-1]['sourceReport'],self.s['readings'][0]['id'])

    def test_expression_boundaries(self):
        for expr in ('a.b','1**12','globals()','open(1)','0/0','[1]','1e99','__import__("os")','1+'*200+'1'):
            with self.subTest(expr=expr), self.assertRaises((ValueError,KeyError,SyntaxError,ZeroDivisionError)):
                marks.expression(expr)({})
        self.assertAlmostEqual(marks.expression('max(0,sin(90)*a)')({'a':.5}),.5)

    def test_shared_paths_and_independent_recovery(self):
        r=[gr.row('答','',dict(a=a,b=.2),color=i) for i,a in enumerate([.1,.8])]
        chart=dict(width=120,height=50,shared=True,guide='上下两条轨迹',layers=[
            ['row','path','C','10+90*z','10+i*20+3*sin(180*z)','2+a*z'],
            ['row','dot','ink','10+b*90','10+i*20',2]])
        sets={k:dict(fields='a b',rows=r) for k in ('links','repeat','summary')}
        art=dict(headline='?',palette=self.palette,figures=dict(links=chart,repeat=dict(chart,layers=[[499,'dot','C',0,1,2]])))
        out,errors=gr.prepare(sets,art)
        self.assertEqual(set(errors),{'repeat','summary'})
        self.assertEqual(len(out['links']['scene']['ops'][0]),4)
        self.assertEqual(out['links']['scene']['ops'][0][0][0],'poly')
        self.assertEqual(out['links']['scene']['ops'][0][1][1],self.palette[1])

    def test_reject_unbound_markers(self):
        rows=[gr.row('答','',dict(a=.2),[dict(p=.12)])]
        with self.assertRaises(ValueError):
            marks.compile_scene(dict(guide='品牌位置',layers=[['row','dot','C','a*90',20,5]]),rows,self.palette,True)


del _Fixture

class TrackTests(TestCase):
    def test_trace_uses_offsets_and_moves_close_pins(self):
        rows=[gr.row('答','',dict(a=1,k=i,g=0),[dict(p=.25),dict(p=.251)]) for i in range(2)]
        scene=marks.compile_scene(dict(guide='轨迹上的字面位置',layers=[
            ['row','trace','C','20+300*z','50+50*k+g','4*a']]),rows,GraphicTests.palette,True)
        pins=[a for k,c,a in scene['ops'][0] if k=='dot' and c==marks.NAMED['ink']]
        self.assertEqual(len(pins),4)
        self.assertAlmostEqual(pins[0][0],95)
        self.assertAlmostEqual(abs(pins[1][1]-pins[0][1]),8)
        self.assertAlmostEqual(pins[2][1],100)


    def test_phase_shift_does_not_hide_a_track(self):
        rows=[gr.row('答','',dict(a=1,k=i,g=0),[dict(p=.1)]) for i in range(3)]
        scene=marks.compile_scene(dict(guide='轨道与位置',layers=[
            ['row','trace','C','180+118*sin(360*z+k*20)','180-118*cos(360*z+k*20)','4*a']
            ]),rows,GraphicTests.palette,True)
        self.assertTrue(scene['separated'])
        self.assertEqual(len(set(line[0][1] for _,line,_ in scene['traces'])),3)
        self.assertEqual(sum(k=='dot' and c==marks.NAMED['ink'] for k,c,_ in scene['ops'][0]),3)
