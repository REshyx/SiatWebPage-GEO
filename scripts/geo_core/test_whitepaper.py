import unittest
from . import whitepaper as wp, folio, studio_layout, preflight, test_v6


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
    def test_group_and_pair_denominators(self):
        art,d=sample(5,True)
        self.assertEqual([x[1:] for x in wp.category(d)],[(2,6),(2,6),(1,3)])
        self.assertEqual(len(wp.paired(d)),5)
        d['groups'][0].pop(0)
        self.assertEqual(len(wp.paired(d)),4)
        self.assertEqual(art['coverBackground'],'FFFFFF')

    def test_observations_use_only_each_questions_actual_answers(self):
        from . import industry_plate as plate
        art,d=sample(2,False)
        d['groups'][0].pop(1)
        self.assertEqual(plate.observations(d),(1,[('0',1,1),('1',18,0)]))
        d['plan']=True
        self.assertEqual(plate.observations(d),(1,[('0',0,1),('1',1,1)]))
        art['identity']['cue']=True
        self.assertEqual(next(iter(plate.variants(art,d))),'terrace')
        d['plan']=False
        self.assertEqual(next(iter(plate.variants(art,d))),'court')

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
