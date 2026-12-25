"""The design agent cannot add an answer, change a measurement or rewrite a page."""
from types import SimpleNamespace
from unittest import TestCase,skipUnless
from unittest.mock import patch
from ..design import cover
from ..reports import feature
from ..layout import feature_layout, folio
from .. import workspace as w
from .test_edition import DeliveryTests as _Fixture


class CoverTests(TestCase):
    setUp=_Fixture.setUp

    def set_data(self):
        self.data=feature.collect(w,None,self.s,self.e,[])
        by=feature.groups(self.data)
        self.data.update(cases=[dict(qid=q,ids=ids,name='附近门店',terms=[]) for q,ids in by.items()],series=[])
        for r in self.data['answers'].values():
            r['extract']=r['excerpt']
        self.groups=cover.measure(self.s,self.e,self.data)
        self.obj=dict(form='rotor',scale='characters',mark='dot',palette='ink',headline='品牌在何处出现？',
                      focus=self.groups[0]['qid'],groups=[dict(qid=r['qid'],label='附近门店') for r in self.groups])

    def test_agent_never_sets_quantities(self):
        self.set_data()
        self.obj['groups'][0].update(tracks=[dict(hits=[1]*55)])
        out=cover.validate(self.obj,self.groups)
        self.assertEqual(out['form'],'bars')
        self.assertEqual(out['groups'][0]['tracks'][0]['hits'],[0])
        for obj in [dict(self.obj,headline='100%推荐'),dict(self.obj,groups=self.obj['groups'][:-1]),
                    dict(self.obj,form='svg'),dict(self.obj,focus='new')]:
            with self.assertRaises(ValueError):
                cover.validate(obj,self.groups)

    def test_mismatch_stops_measurement(self):
        self.set_data()
        first=next(iter(self.data['answers'].values()))
        first['full']=not first['full']
        with self.assertRaises(ValueError):
            cover.measure(self.s,self.e,self.data)
        self.assertEqual(cover.track('x','y','a.b a.b aab','a.b')['hits'],[0,4])

    def test_last_job_and_budget(self):
        api=SimpleNamespace(G=SimpleNamespace(DEFAULT_PLATFORMS=['qwen/q','deepseek/d']),make=w.make,authorize=w.authorize)
        b=dict(edition=self.e['id'],calls=4,action='edFeature',design=True)
        with patch.object(folio,'available',return_value=True):
            with self.assertRaises(ValueError):
                feature.start(api,None,self.s,b)
            feature.start(api,None,self.s,dict(b,calls=5))
        jobs=self.s['cells']
        self.assertEqual([x['kind'] for x in jobs],[*feature.STEPS,'edCover'])
        self.assertEqual(jobs[-1]['model'],'deepseek/d')
        self.assertEqual(jobs[-1]['afterWrite'],jobs[-2]['id'])
        feature.merge(w,self.c,self.s,jobs[-2],(dict(edition=self.e['id'],at='2026-12-12',pages=1,figures=1),'html',b'pdf'))
        self.assertEqual(jobs[-1]['sourceReport'],self.s['readings'][0]['id'])

    @skipUnless(folio.available(),'可选中文排版组件')
    def test_replay_and_links(self):
        self.set_data()
        d=self.data
        row={k:'观察' for k in feature.FIELDS}
        left,right=feature.plan(d)
        rows={k:dict(row,rows=[['条件','凭据','核验']]*3) for k in ['summary',*left,*right]}
        snap,html,_=feature_layout.render(d,self.e,rows,[],cover.default(self.groups))
        for form in ['loom','rotor']:
            spec=dict(cover.default(self.groups[:3]),form=form)
            updated,pdf,b=feature_layout.typeset(d,self.e,rows,snap['at'],spec)
            self.assertEqual(html.split('<svg id="p2"')[1],updated.split('<svg id="p2"')[1])
            self.assertTrue(pdf.startswith(b'%PDF'))
            self.assertEqual([op[-1] for op in b.pages[0][1] if op[0]=='link'],[4,5,6])
            with self.assertRaises(ValueError):
                cover.source(self.c,self.s,'foreign',self.e['id'])


del _Fixture
