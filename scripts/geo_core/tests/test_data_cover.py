"""First-answer cover metrics, data-dependent geometry and PDF navigation."""
import unittest
from ..design import data_cover, report_colors, visual_review
from ..layout import folio, preflight, studio_layout
from .test_whitepaper import sample


class CoverData(unittest.TestCase):
    def test_platform_order_missing_and_observed_denominator(self):
        _, d = sample(3, False)
        d['groups'][0].pop(1)
        d['groups'][0].reverse()
        step, bins, split = data_cover.observations(d)
        self.assertEqual((step, split), (1, True))
        self.assertEqual(bins[0]['dots'], [True, None, False])
        self.assertEqual((bins[0]['share'], bins[0]['size']), (.5, 1))
        d['plan'] = True
        bins = data_cover.observations(d)[1]
        self.assertEqual(bins[0]['size'], 0)
        self.assertEqual(bins[2]['size'], 2)
        self.assertEqual(bins[2]['dots'], [True, False, False])

    def test_consecutive_grouping_last_partial_and_aggregate(self):
        _, d = sample(43, False)
        d['platforms'] += ['甲', '乙', '丙']
        step, bins, split = data_cover.observations(d)
        self.assertEqual((step, len(bins), split), (2, 22, False))
        self.assertEqual([q['qid'] for q in bins], list(map(str, range(0,43,2))))
        self.assertEqual((bins[-1]['index'], bins[-1]['last']), (43, 43))
        self.assertEqual(bins[0]['dots'], [True])
        self.assertAlmostEqual(bins[0]['share'], 1/6)

    def test_smoothed_edge_reacts_to_means_and_is_flat_for_constant_data(self):
        for circular in (True, False):
            def profile(values):
                return data_cover._profile([dict(size=x) for x in values],
                                           list(range(len(values))), .72, circular)
            self.assertEqual(profile([0]), [.5])
            self.assertEqual(profile([0]*9), [.5]*9)
            curve = profile([0,0,100,0,0,0,0,0,0])
            self.assertEqual(curve.index(max(curve)), 2)
            self.assertGreater(curve[1], curve[0])
            self.assertEqual(curve, profile([0,0,100,0,0,0,0,0,0]))

    @unittest.skipUnless(folio.available(), 'requires server typography')
    def test_three_vectors_with_internal_links_and_contrast(self):
        colors = dict(colors=['214D57','BD531E','827045','324450'], papers=['FAF6EE','172D38'])
        for mode, n, plan in [('orbit',42,False), ('ridge',85,True), ('tide',1,False)]:
            with self.subTest(mode=mode):
                art, d = sample(n, plan)
                art.update(edition='a', plates={'a':dict(projection=mode)},
                           coverColors=report_colors.cover_colors(colors, plan))
                if mode == 'ridge':
                    d['groups'][0].pop()
                    d['first'] = sum(d['groups'], [])
                def compose():
                    b = studio_layout.Issue('场馆','研究','候选与证据','2026.12')
                    b.d = d
                    data_cover.draw(b,d,art)
                    self.assertEqual(b.cover_mode,mode)
                    ids = [q['qid'] for q in data_cover.observations(d)[1]]
                    self.assertEqual([qid for box,qid in b.map_links], ids)
                    self.assertTrue(all(0<=l<r<=folio.W and 0<=y<bottom<=folio.H
                                        for (l,y,r,bottom),qid in b.map_links))
                    studio_layout.appendix(b,d)
                    self.doc = b
                    return b
                html,pdf = folio.publish(compose)
                self.assertEqual(preflight.audit_pages(self.doc,pdf)['issues'], [])
                cover = self.doc.pages[0][1]
                self.assertGreaterEqual(min(visual_review.label_contrast(cover)), 4.5)
                links = [op[-1] for op in cover if op[0]=='link']
                self.assertEqual(links, [page for box,page in self.doc.cover_targets])
                content = html.split('</svg>')[0]
                self.assertIn('图中共 %d 份首答'%len(d['first']), content)
                self.assertIn('随答域名数' if plan else '首答字数', content)
                if n>42:
                    self.assertIn('每组最多 3 题',content)
                    self.assertIn('分组最高',content)
