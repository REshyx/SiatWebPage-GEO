"""One brief, one approval, one report. External providers are never called."""
from unittest import TestCase
from unittest.mock import patch
from ..workbench import briefing
from . import test_complete
from .. import workspace as w
from ..design import book_graphics
from ..reports import book_review
from ..research import research_flow


class Publishing(TestCase):
    setUp=test_complete.Complete.setUp
    read=test_complete.Complete.read
    create=test_complete.Complete.create
    cmd=test_complete.Complete.cmd
    start=test_complete.Complete.start
    wave=test_complete.Complete.wave
    view=test_complete.Complete.view
    step=test_complete.Complete.step

    def test_excerpt_strips_unsupported_stars(self):
        self.assertEqual(book_graphics.clean('⭐ 原问'), ' 原问')

    def test_projection_follows_described_motion(self):
        for motif,request,want in [('层叠的地貌','orbit','flow'),('滚筒与折返','flow','orbit'),('抽象肌理','flow','flow')]:
            art=dict(projection=request,motif=motif)
            self.assertEqual(book_graphics.composition(art,True)['projection'],want)
            self.assertEqual(art['projection'],request)

    def test_intent(self):
        self.assertEqual(briefing.requested('帮我生成提问洞察报告'),['insight'])
        self.assertEqual(briefing.requested('只出提问洞察报告'),['insight'])
        self.assertEqual(briefing.requested('请制作一份 GEO 总体策略报告。'),['strategy'])
        for text in ('你怎么生成提问洞察报告？','先别生成策略报告','只读，不生成策略报告','查看已有的用户搜索洞察报告'):
            self.assertEqual(briefing.requested(text),[])

    def test_no_data(self):
        self.assertIsNone(briefing.direct(w,self.p,'不采集，请生成提问洞察报告','chat','mock',''))
        self.assertEqual(self.read()['cells'],[])

    @patch('geo_core.layout.folio.available',return_value=True)
    def test_fresh_scope_and_budget(self,_):
        self.wave()
        briefing.direct(w,self.p,'生成提问洞察报告','chat','mock','')
        plan=self.view()['plans'][-1]
        self.assertEqual(plan['state'],'待确认')
        self.assertEqual(plan['preview']['calls'],17)
        self.assertEqual(plan['preview']['publication']['books'],['insight'])
        self.step(0)
        s=self.read()
        jobs=[j for j in s['cells'] if j.get('grant')==s['taskId']]
        self.assertEqual([j['kind'] for j in jobs],['geoPlan','geoAnalyse']*6+['geoSynthesis','geoEditor','geoWrite','geoArt','geoProof','geoPrint'])
        self.assertEqual({j['book'] for j in jobs if 'book' in j},{'insight'})
        self.assertEqual(s['grants'][-1]['cap'],17)
        self.assertTrue(s['grants'][-1]['selection'])

    def test_one_plan_for_two_volumes(self):
        self.wave()
        briefing.direct(w,self.p,'生成一份提问洞察报告和一份总体策略报告','chat','mock','')
        plan=self.view()['plans'][-1]
        self.assertEqual(len(plan['steps']),1)
        self.assertEqual(plan['steps'][0]['books'],['insight','strategy'])
        self.assertEqual(plan['chain'],[])
        self.assertEqual(plan['preview']['publication']['books'],['insight','strategy'])
        self.assertEqual(plan['preview']['calls'],21)

    def test_choice(self):
        self.assertFalse(book_graphics.choice(dict(text='哪家比较好',named=True)))
        self.assertFalse(book_graphics.choice(dict(text='除了某店，哪家比较好',named=False)))
        self.assertFalse(book_graphics.choice(dict(text='参数中哪些值得看',named=False)))
        self.assertTrue(book_graphics.choice(dict(text='推荐几款',named=False)))
        self.assertTrue(book_graphics.choice(dict(text='附近有什么牌子',named=False)))

    def test_no_publish_before_review(self):
        s=dict(v6=True,answers={'A':dict(kind='collect')},researchRuns=[dict(id='test')],
               geoDrafts={'teststrategy':dict(plan={'ready':True},text={'ready':True},art={'ready':True})})
        self.assertTrue(research_flow.blocked(s,dict(kind='geoPrint',book='strategy',run='test')))
        self.assertEqual(research_flow.book_cost(s,'test','strategy'),1)
        s['geoDrafts']['teststrategy']['proof']={'after':'hash'}
        self.assertFalse(research_flow.blocked(s,dict(kind='geoPrint',book='strategy',run='test')))
        self.assertEqual(research_flow.book_cost(s,'test','strategy'),0)

    def test_combined_chapter_preserves_every_sentence(self):
        text=('首答给出一个不同的选择。'*24+'只有复测中出现了这项条件。'*12+
              '品牌负责人先交付页面，再复测。'*10)
        parts=book_review.paragraphs(text)
        self.assertEqual(''.join(parts.values()),text)
        self.assertTrue(all(x.endswith('。') and 65<=len(x)<=480 for x in parts.values()))

    def test_header_matrix_does_not_count_exclusions(self):
        self.assertEqual(book_review.contrast(dict(manifests=[dict(rows=[dict(id='X',text='不考虑甲，哪家比较好？',intent='购买')])],answers={})),{})
