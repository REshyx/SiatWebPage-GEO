import unittest
from unittest.mock import patch
from ..design import surface
from ..layout import folio
from ..reports import fieldbook
from ..capture import standard


class SurfaceTests(unittest.TestCase):
    brief=dict(brand='样例',chapters={'主题':['标题',['甲项','乙项']]})
    spec=dict(profile='0.7*sin(3*z+2*u)',grain='cos(360*z)',projection='orbit',
              palette=['224455','346576','B06A4F','666EAA'],chapters={'主题':['乙项','缺项']})

    def test_turns_and_print_bounds(self):
        art=surface.validate(self.spec,self.brief)
        self.assertEqual(art['turns'],['profile'])
        self.assertEqual(art['chapters']['主题'],['乙项'])
        self.assertFalse(art['fallback'])
        for mode in ('flow','orbit'):
            paths=surface.curves(dict(art,projection=mode),12)
            for line in paths:
                self.assertTrue(all(folio.L<=x<=folio.R and 190<y<550 for x,y,g in line))

    def test_unusable_profile_local_recovery(self):
        for bad in ('z/0','other(z)','0','1/(z-.5)','sin(360000*z)'):
            art=surface.validate(dict(self.spec,profile=bad),self.brief)
            self.assertIn('profile',art['fallback'])
            self.assertNotIn('grain',art['fallback'])

    def test_balanced_opportunities_and_link_counts(self):
        for n in (11,15,17,32,40):
            qs=[dict(id='S%02d'%k,text='哪个品牌好',task='求推荐',named=False) for k in range(n)]
            data={q['id']+k:dict(hit=q==qs[0],refs=23) for q in qs for k in 'ABC'}
            b=folio.Book('样例','报告','','')
            with patch.object(folio,'measure',side_effect=lambda t,z,b=False:len(t)*z):
                fieldbook.opportunities(b,qs,data,True)
            self.assertEqual(len(b.pages),(n+15)//16)
            labels=[op[3] for key,ops in b.pages for op in ops if op[0]=='text']
            self.assertEqual(labels.count('23'),n*3)
            self.assertFalse({'True','False'} & set(labels))

    def test_citation_stays_whole(self):
        with patch.object(folio,'measure',side_effect=lambda t,z,b=False:len(t)*z):
            rows=folio.lines('甲乙丙丁〔S15BR〕。',11,1)
            self.assertEqual(rows,['甲乙丙丁','〔S15BR〕。'])

    def test_no_mixing_editions(self):
        with patch.object(standard,'records',return_value={}),patch.object(standard,'plan',return_value=dict(hash='new')):
            with self.assertRaises(ValueError):
                fieldbook.reprint({},dict(manifest='old'),{})

    def test_cover_links_after_extra_contents_page(self):
        b=folio.Book('样例','报告','','')
        b.compact_contents=True
        with patch.object(folio,'measure',side_effect=lambda t,z,b=False:len(t)*z):
            b.cover('说明')
            for i in range(19):
                b.section_start('主题',str(i))
            b.cover_targets=[((30,20,80,32),3)]
            b.finish()
        self.assertEqual(b.pages[0][1][-1][-1],4)
        self.assertEqual(b.pages[3][0],'主题')
