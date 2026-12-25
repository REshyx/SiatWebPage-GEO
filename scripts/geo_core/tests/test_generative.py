import unittest
from ..design import cover_field as field, generative as gen, plot_geometry
from ..layout import folio
from ..design import whitepaper
from ..layout import studio_layout
from ..design import vector_plate
from .test_whitepaper import sample


def recipe(fn='orbit',mode='base',**opts):
    return dict(layers=[dict(dict(fn=fn,colors=[0,1,2]),**opts)],data=dict(mode=mode))


class Algorithms(unittest.TestCase):
    def test_bounded_dispatch(self):
        for opts in (dict(fn='__init__'),dict(fn='shell'),dict(count=1000),dict(count=True),
                dict(box=[1,-1,-1,2]),dict(phase=float('inf')),dict(wave=-.1),dict(colors=[7]),
                dict(colors=[]),dict(strength=float('nan')),dict(command='download')):
            with self.assertRaises(ValueError):
                field.validate(recipe(**opts))

    def test_index_strings_only(self):
        valid=field.validate(recipe(colors=['2','0','5']))
        self.assertEqual(valid['layers'][0]['colors'],[2,0,5])
        for c in ['06','','-2',False,'1 + 2',1.5]:
            with self.assertRaises(ValueError):field.validate(recipe(colors=[c]))

    def test_transforms_and_mixed_layers(self):
        a=recipe('arcade','seam',box=[2,2,300,150],turn=23,count=9,focus=.75)
        a['layers']+=[dict(x='200*t',y='15*u',colors=[2,3],fill=.55,lines=10)]
        valid=field.validate(a)
        rows,mode,path,pts=field.position(valid,42)
        self.assertEqual(len(rows),2)
        self.assertEqual(len(pts),42)
        self.assertGreaterEqual(vector_plate.distance(pts),9.5)
        self.assertEqual(field.position(valid,42)[-1],pts)
        self.assertNotEqual(gen.geometry(valid['layers'][0],.5)[0],
                            gen.geometry(dict(valid['layers'][0],focus=.15),.5)[0])

    def test_algorithm_bounds(self):
        for name in gen.COUNTS:
            for count in [2,24]:
                spec=field.validate(recipe(name,'seam',count=count,turn=-19,depth=1,phase=34))
                rows,mode,path,pts=field.position(spec,42)
                self.assertGreaterEqual(vector_plate.distance(pts),9.5)
                self.assertEqual(len(pts),42)
                for x,y in pts:self.assertTrue(34<x<555 and 175<y<570,name)
        for fn,n in [('orbit',95),('ridge',88)]:
            self.assertEqual(len(field.mesh(field.validate(recipe(fn)))[0][0]),n)

    def test_mpl_measures(self):
        pts=[(11,70),(21,70),(31,70)]
        h=[0,15,40]
        shapes=plot_geometry.baseline(pts,h,'base')
        self.assertEqual([70-min(y for x,y in s) for s in shapes],h)
        path=plot_geometry.baseline(pts,h,'step')[0]
        self.assertEqual(path[1:-1:2],[(6,70),(16,55),(26,30)])
        self.assertEqual(path[-1],(36,70))

    @unittest.skipUnless(folio.available(),'requires report typefaces')
    def test_pdf_html_and_link_counts(self):
        for i,fn in enumerate(gen.COUNTS):
            art,d=sample(36,False)
            mode=['rim','step','base','seam'][i%4]
            item=field.validate(recipe(fn,mode))
            art.update(plates={'a':dict(item,subject='业务示意',name='验证')},plateOrder=['a'],projection='vector')
            whitepaper.prepare(art,d)
            b=studio_layout.Issue('示例','洞察','数据校样','2026','GEO','研究')
            b.d=d
            def compose():
                whitepaper.cover(b,d,art)
                return b
            html,pdf=folio.publish(compose)
            self.assertEqual(len(b.map_links),len(d['groups']))
            for (x,y,r,t),qid in b.map_links:
                self.assertTrue(0<x<r<595 and 160<y<t<580,fn)
            self.assertIn('polygon',html)
            self.assertTrue(pdf.startswith(b'%PDF'))
