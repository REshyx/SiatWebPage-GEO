"""Layout contract including coverage of the optional print runtime."""
from unittest import TestCase,skipUnless
from unittest.mock import patch
from ..layout import folio
from ..reports import edition, publication, dossier
from .test_edition import DeliveryTests as _Delivery


class ReadingTests(TestCase):
    setUp=_Delivery.setUp

    def test_no_content_loss(self):
        with patch.object(folio,'measure',side_effect=lambda t,z,b=False:len(t)*z):
            b=folio.Book('名称','标题','介绍','2026')
            b.cover('范围')
            for i in range(33):
                b.section_start(str(i),'说明')
                b.para('这是一段正文。'*42)
            b.finish()
            self.assertEqual(sum(op[0]=='link' and op[-1]!=2 for _,ops in b.pages for op in ops),33)
            for i,(_,ops) in enumerate(b.pages):
                for op in ops:
                    if op[0]=='link':
                        self.assertTrue(1<=op[-1]<=len(b.pages))
                    if op[0]=='text':
                        self.assertLess(op[2]+op[4],folio.H)

    @skipUnless(folio.available(),'可选中文排版组件')
    def test_real_edition(self):
        before=edition.signature(self.e)
        snap,html,pdf=edition.render(self.s,self.e,True)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertIn('阅读目录',html)
        self.assertIn('附录',html)
        self.assertEqual(snap['audit']['hash'],before)
        self.assertEqual(edition.signature(self.e),before)

    @skipUnless(folio.available(),'可选中文排版组件')
    def test_escaping_and_links(self):
        def story():
            b=folio.Book('<img>','研究','摘要','2026')
            b.cover('证据')
            b.section_start('正文','样本')
            b.para('<script>alert(1)</script>')
            b.ring('图示',[('甲',3),('乙',1)],'样本')
            b.matrix('对照',['列'],[('甲',[('见全名',2)])],'凭据')
            return b
        html,pdf=folio.publish(story)
        self.assertNotIn('<script>',html)
        self.assertIn('75.0%',html)
        self.assertIn('href="#p3"',html)
        self.assertIn(b'/Outlines',pdf)


del _Delivery
