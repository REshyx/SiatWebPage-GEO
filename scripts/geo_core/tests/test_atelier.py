import json
import unittest
from unittest.mock import patch

from .. import study
from ..design import atelier, design_loop, evidence_figure, vector_plate, report_colors, whitepaper
from ..layout import folio, preflight, studio_layout
from .test_whitepaper import sample
from .test_design_subject import definition


def program():
    layers=[dict(mark='line',n=10,samples=20,colors=[0,3,4],let={'z':'10*t','a':'z*45'},
                 x='a',y='30*i+sin(a)*20+noise(i)+15*v')]
    return dict(commission=definition(),palette=['224433','985223','436678','179976'],
                plates=[dict(name='试印'+str(i),subject='样稿',layers=[dict(layers[0],n=i)]) for i in (6,8,12)],
                views=dict(key=[dict(field='links',mark='bar',values=[9999])]))


class Printmaking(unittest.TestCase):
    def test_dot_grid_preserves_extent_and_budget(self):
        spec=dict(mark='dot',n=2450,x='mod(i,49)',y='floor(i/49)',colors=[0])
        raw=dict(layers=[spec])
        item=atelier.normalize(raw)
        self.assertEqual(spec['n'],2450)
        self.assertEqual(atelier.normalize(item)['layers'],item['layers'])
        paths,box=atelier.geometry(item['layers'],0)
        self.assertEqual(len(paths),1800)
        self.assertEqual(box,(0,0,48,49))
        for layers in [[dict(spec,n=3201)],[spec,dict(spec,n=751)],[dict(spec,mark='line')]]:
            with self.assertRaises(ValueError):atelier.normalize(dict(layers=layers))

    def test_roundtrip_and_no_visual_examples(self):
        with patch.object(study,'ask',return_value=program()) as call:
            art=vector_plate.design(None,dict(answers={},brand='样稿'),dict(model='test',book='insight'),{'key':[]},{})
        for token in ('orbit','halo','rail','ridge','margin','山脊','扭转环','花卉'):
            self.assertNotIn(token,call.call_args.args[2])
        self.assertEqual(art['programVersion'],atelier.VERSION)
        self.assertEqual(art['views'],{'key':[dict(field='links',mark='bar')]})
        layers=design_loop.rows(art)[0]['layers']
        self.assertEqual(atelier.geometry(layers,0),atelier.geometry(json.loads(study.dump(layers)),0))
        self.assertNotEqual(atelier.geometry(layers,0),atelier.geometry(layers,1))
        rev=design_loop.revision(art,dict(plates=[dict(id=k,observation='留白',action='keep') for k in 'ABC']),['a'])
        self.assertEqual(art,rev['art'])

    def test_bad_cover_revision_preserves_other_proofs(self):
        obj=program()
        art=vector_plate.validate(obj,dict(chapters={}))
        proposals=[dict(row,id=k,action='revise',observation='检查') for row,k in zip(obj['plates'],'ABC')]
        proposals[0]['layers'][0]['n']=7
        proposals[1]['layers'][0]['y']='+'.join(['t']*40)
        proposals[2]['action']='keep'
        with self.assertRaises(ValueError):
            design_loop.revision(art,dict(plates=proposals),['hash'])
        rev=design_loop.revision(art,dict(plates=proposals,pages={'chapter':{'ops':[]}}),['hash'])
        self.assertEqual([x['layers'][0]['n'] for x in design_loop.rows(rev['art'])],[7,8,12])
        self.assertIn('表达式过长',rev['notes'][1]['rejected'])
        self.assertEqual(rev['proofHashes'],['hash'])
        self.assertEqual([n['action'] for n in rev['notes']],['revise','keep','keep'])

    def test_bounds_and_expressions(self):
        for bad in [dict(n=1801),dict(samples=321),dict(x='__import__(a)'),dict(y='1/(1-v)'),
                    dict(colors=[8]),dict(let={'a':'z','z':'a'}),dict(x='noise('),dict(mark='url')]:
            x=program()
            x['plates'][0]['layers'][0].update(bad)
            with self.assertRaises(ValueError):
                vector_plate.validate(x,dict(chapters={}))
        spec=program()['plates'][0]
        spec['layers'][0].update(n=900,samples=200)
        layers=atelier.normalize(spec)['layers']
        self.assertLessEqual(sum(r['n']*r['samples'] for r in layers),56000)

    def test_evidence_and_no_invented_values(self):
        d=dict(records={'E01':dict(length=5)})
        t=dict(start=2,via='native',depth='cited')
        s=dict(brand='甲',answers={'a':dict(answer='甲乙丙丁甲',refs=[t,t,dict(t,via='text',start=1),dict(t,start=-1)])},_codes={'a':'E01'})
        evidence_figure.positions(s,d)
        self.assertEqual(d['records']['E01']['mentions'],[0,4])
        self.assertEqual(d['records']['E01']['citations'],[2])
        option=dict(chapters={'a':dict(across=True,columns=[dict(field='mentions',mark='track',value=88),
                                                        dict(field='other',mark='bar')])})
        self.assertEqual(evidence_figure.typeset(option,dict(chapters={'a':[]}))['views'],
                         {'a':dict(across=True,columns=[dict(field='mentions',mark='track')])})

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_critic_order_is_not_overruled_by_proxy_for_new_art(self):
        art=report_colors.bind({},vector_plate.validate(program(),dict(chapters={})),False)
        _,d=sample(8,False)
        whitepaper.prepare(art,d)
        keys=art['plateOrder']
        art.update(coverData=dict(group='question',mark='cell'))
        def compose():
            b=studio_layout.Issue('品牌','研究报告','依据','2026')
            b.d=d
            b.critic=dict(order=keys[::-1],scores={
                k:dict(contrast=8,clarity=8,balance=8,identity=8,mean=8,subjectFit='incidental' if i==2 else 'core')
                for i,k in enumerate(keys)})
            preflight.cover_candidates(b,d,art)
            self.assertEqual(art['edition'],keys[-1])
            return b
        folio.publish(compose)

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_cover_and_chapter_links(self):
        art=vector_plate.validate(program(),dict(chapters={'key':[]}))
        s=dict(reportColors={'pinned':dict(colors=art['palette'],papers=['FFFAF0','152536'])})
        for n,plan in [(1,False),(43,True)]:
            unused,d=sample(n,plan)
            proof=report_colors.bind(s,art,plan)
            proof.update(coverData=dict(group='platform',mark='point'))
            whitepaper.prepare(proof,d)
            self.assertEqual(proof['coverBackground'],s['reportColors']['pinned']['papers'][int(plan)])
            def compose():
                b=studio_layout.Issue('品牌','研究报告','依据','2026')
                b.d=d
                preflight.cover_candidates(b,d,proof)
                self.assertEqual(len(b.map_links),1 if n==1 else 22)
                for x in d['first']:
                    x.update(repeat=False,model=x['name'],position=-1,mentions=[])
                    d['records'][x['code']]=x
                d['views']=dict(key=dict(across=plan,columns=[dict(field='mentions',mark='track'),dict(field='hit',mark='cell')]))
                row=dict(key='key',title='研究标题的内容及范围',body='观察',contrast='说明',next='核对',
                         refs=[x['code'] for x in d['groups'][0]])
                studio_layout.chapter(b,s,row,'实测',1,True)
                self.assertEqual(b.fig,1)
                studio_layout.appendix(b,d)
                return b
            html,pdf=folio.publish(compose)
            self.assertIn('全名位置',html)
            self.assertTrue(pdf.startswith(b'%PDF'))
