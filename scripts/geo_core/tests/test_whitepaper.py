import unittest
from ..design import whitepaper as wp
from ..layout import folio, studio_layout, preflight
from . import test_v6


def sample(n,plan):
    names=['DeepSeek','千问','豆包']
    groups=[[dict(qid=str(i),q='关于空间面积的问法',name=m,code='E%02d'%(3*i+j),
                  links=0,role='待核',named=i%3==2,choice=i%3==0,hit=(i+j)%5==0,bound=j==0,
                  length=(i*17+j)%350,hosts=set(range((i*j)%81))) for j,m in enumerate(names)]
            for i in range(n)]
    d=dict(records={},first=sum(groups,[]),groups=groups,platforms=names,plan=plan,fourth='903422')
    art=dict(reportStyle='whitepaper',projection='space',identity=dict(level=3),palette=['083222','952200','046831','903422'])
    wp.prepare(art,d)
    return art,d


class WhitePaper(unittest.TestCase):
    def test_search_note_distinguishes_unconfirmed_and_switched(self):
        note=studio_layout.search_note
        self.assertFalse(note([dict(code='E1',searchMode='native'),dict(code='E2')]))
        text=note([dict(code='E3',searchMode='ai_search',alternate=True),
                   dict(code='E4',searchMode='unconfirmed'),dict(code='E5',searchMode='ai_search_unconfirmed')])
        self.assertIn('E3 因服务异常切换',text)
        self.assertIn('E4、E5 未确认联网',text)
        self.assertIn('计入样本',text)
        self.assertIn('等 20 份',note([dict(code=str(i),searchMode='unconfirmed') for i in range(20)]))

    def test_group_and_pair_denominators(self):
        art,d=sample(5,True)
        self.assertEqual([x[1:] for x in wp.category(d)],[(2,6),(2,6),(1,3)])
        self.assertEqual(len(wp.paired(d)),5)
        d['groups'][0].pop(0)
        self.assertEqual(len(wp.paired(d)),4)
        self.assertEqual(art['coverBackground'],'FFFFFF')

    def test_observations_use_only_each_questions_actual_answers(self):
        from ..design import industry_plate as plate
        art,d=sample(2,False)
        d['groups'][0].pop(1)
        self.assertEqual(plate.observations(d),(1,[('0',1,1),('1',18,0)]))
        d['plan']=True
        self.assertEqual(plate.observations(d),(1,[('0',0,1),('1',1,1)]))
        variants=plate.variants(art,d)
        art['identity']['cue']=True
        d['plan']=False
        self.assertEqual(variants,plate.variants(art,d))

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_draw_all_proofs_and_links(self):
        for count,plan in [(1,False),(30,True),(90,False),(42,False)]:
            art,d=sample(count,plan)
            if count==30:art['identity']['cue']=True
            if count in (42,90):
                art.pop('identity')
                art['projection']='flow' if count==90 else 'orbit'
            wp.prepare(art,d)
            for choice in art['candidates']:
                def compose():
                    b=studio_layout.Issue('场馆','样本研究','候选与证据','2026','研究','样本')
                    b.d=d
                    b.critic={'scores':{choice:dict(contrast=9,clarity=9,balance=9,identity=9,mean=9)}}
                    preflight.cover_candidates(b,d,art)
                    self.assertEqual(art['edition'],choice)
                    self.assertFalse(any(x[0]=='box' and x[3]*x[4]>1000 for x in b.pages[0][1]))
                    self.assertEqual(len(b.map_links),count if count<=42 else 30)
                    wp.detail_page(b,d)
                    wp.pair_page(b,d)
                    studio_layout.appendix(b,d)
                    self.doc=b
                    return b
                html,pdf=folio.publish(compose)
                self.assertEqual(preflight.audit_pages(self.doc,pdf)['issues'],[])
                self.assertIn('生成式搜索研究白皮书',html)
                self.assertNotIn('累积分布',html.split('</svg>')[0])
                self.assertIn('累积分布',html)
                cover=self.doc.pages[0][1]
                self.assertEqual([x[-1] for x in cover if x[0]=='link'],
                                 [x[-1] for x in self.doc.plot_ops if x[0]=='link' and x[-1]!=2])


class Setting(unittest.TestCase):
    setUp=test_v6.Project.setUp
    create=test_v6.Project.create
    read=test_v6.Project.read
    cmd=test_v6.Project.cmd

    def test_layout_switch_keeps_evidence(self):
        before=self.read()
        self.assertEqual(before.get('reportStyle','whitepaper'),'whitepaper')
        for style in ('brand','whitepaper'):
            self.cmd('reportStyle',style=style)
            s=self.read()
            self.assertEqual(s['reportStyle'],style)
            for key in ['cells','grants','answers','profileRev']:
                self.assertEqual(before[key],s[key])
        with self.assertRaises(ValueError):self.cmd('reportStyle',style='unknown')

class GenerativePlate(unittest.TestCase):
    def specs(self):
        drawing=[['L',0,1,20,20,433,320],['A',1,1,230,150,100,100,0,111],['E',4,2,265,220,36,20],
                 ['T',8,8,1,250,160,12,1,['D',2,2,130,215]]]
        return dict(palette=['836346','066491','756321','661122'],plates=[
            dict(name=str(i),subject='任意形态',orbit=False,track=['L',0,1,211,100,221,102],
            drawing=drawing+[['C',i,1.4,50,57,71,230,300,80,376,284]]) for i in range(3)])

    def test_rejects_unbounded_or_non_vector_content(self):
        from ..design import vector_plate as vp
        for bad in [['script',1,1,2,3],['D',0,2,float('nan'),42],['E',1,2,1,1,7000,800],
                    ['T',40000,1,2,0,0,1,1,['D',0,2,10,12]],['L',0,1,2,3,4]]:
            obj=self.specs()
            obj['plates'][1]['drawing'].append(bad)
            with self.assertRaises(ValueError):vp.validate(obj,dict(chapters={}))

    def test_strands_interpolate_and_follow_the_data_path(self):
        from ..design import vector_plate as vp
        a=['C',0,.6,50,100,160,10,340,10,430,100]
        b=['C',1,.9,50,170,100,200,165,150,230,220,300,290,400,290,430,200]
        bundle=['B',16,a,b]
        strands=list(vp.expand(bundle))
        self.assertEqual(len(strands),16)
        self.assertEqual(strands[0][-1][0],(50,100))
        self.assertEqual(strands[-1][-1][-1],(430,200))
        obj=self.specs()
        for plate in obj['plates']:
            plate['drawing'].append(bundle)
            plate['track']=['L',0,1,45,180,400,180]
            self.assertFalse(vp.layout(plate,39)[-1])
        for bad in (['B',29,a,b],['B',7,a,['E',0,1,20,20,10,10]],['T',2,1,0,0,0,0,1,[bundle]]):
            with self.assertRaises(ValueError):list(vp.expand(bad))

    def test_model_supplies_geometry_and_short_path_gets_spacing(self):
        from ..design import vector_plate as vp, visual_review
        from ..layout import preflight
        scene=vp.validate(self.specs(),dict(chapters={}))
        self.assertEqual(len(scene['plates']),3)
        keys=list(scene['plates'])
        verdict=visual_review.apply_adjustments({},keys,'M|bold|space|thin')
        self.assertEqual(verdict['adjustments'][keys[1]],'space')
        text='A|9|9|8|9|图形清晰\nB|8|7|9|9|留白适当\nC|8|7|9|9|细节合理\nP|density|05|标记重叠需检查\nR|ABC\nM|keep|thin|bold'
        result=visual_review.ballots(text,keys)
        self.assertTrue(result['assessment'].startswith('05'))
        score=result['scores'][keys[0]]
        self.assertEqual(preflight.voted_score(8,score,0,False),
                         preflight.voted_score(8,dict(score,reason='品类与商品名',productMatch=True),0,False))
        for plate in scene['plates'].values():
            lines,path,pts,outside=vp.layout(plate,42)
            self.assertTrue(outside)
            self.assertGreater(vp.distance(pts),7.8)
            self.assertEqual(len(pts),42)
            self.assertTrue(all(0<x<folio.W and 170<y<575 for x,y in pts))

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_reflow_keeps_selected_design(self):
        from ..design import vector_plate as vp
        art,d=sample(30,True)
        art.update(vp.validate(self.specs(),dict(chapters={})))
        wp.prepare(art,d)
        def compose():
            b=studio_layout.Issue('品牌','研究报告','依据','2026')
            b.d=d
            b.preferredPlate=list(art['plates'])[2]
            preflight.cover_candidates(b,d,art)
            self.assertEqual(art['edition'],b.preferredPlate)
            self.assertEqual([qid for box,qid in b.map_links],[str(i) for i in range(30)])
            studio_layout.appendix(b,d)
            return b
        folio.publish(compose)
