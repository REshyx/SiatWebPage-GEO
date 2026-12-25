"""Evidence safety and a complete synthetic article without network calls."""
from unittest import TestCase, skipUnless
from unittest.mock import patch
from ..reports import feature as ft
from ..layout import feature_layout, folio


class ArticleTests(TestCase):
    def test_reject_mismatched_page_or_total(self):
        pages={'H1p1':'共 9 条采集记录','H1p2':'咨询型 6 条，评估型 3 条。','H2p2':'咨询型 4 条，评估型 5 条。'}
        v=dict(title='样本意图',page='H1p2',items=[['咨询型',6],['评估型',3]],total=9)
        self.assertEqual(ft.distributions(pages,[v]),[v])
        for patch_ in [dict(page='H2p2'),dict(total=8),dict(items=[['咨询型',5],['评估型',4]]),dict(page='H1p1')]:
            self.assertFalse(ft.distributions(pages,[dict(v,**patch_)]))

    def test_recover_multiple_histories(self):
        pages={'H1p1':'共 9 条采集记录','H1p2':'咨询型 4 条，评估型 3 条，交易型 2 条。',
               'H2p2':'去重来源总数为 8，来源类型以新媒体 3 条为主，网站 5 条。'}
        self.assertEqual([x['total'] for x in ft.distributions(pages,[])],[9,8])

    def test_only_verified_text(self):
        d=dict(brand='甲',samples=[],answers=dict(E01=dict(qid='D01',batch='首答',question='找谁',excerpt='应该看看乙',quote='',headings=[])),pages={})
        with patch.object(ft,'ask',return_value=dict(cases=[dict(qid='D01',name='选择',terms=['应该','臆造'])],
                                                    quotes={'E01':'并不存在的模型回答文字'})):
            out=ft.inspect(None,'',d,{})
        self.assertEqual(out['cases'][0]['terms'],['应该'])
        self.assertEqual(out['answers']['E01']['extract'],'应该看看乙')
        self.assertEqual(ft.clean('衣服👕'), '衣服')

    @skipUnless(folio.available(),'可选排版组件')
    def test_empty_histories_and_uncomparable_repeat(self):
        a=dict(model='模型',qid='D01',batch='首答',question='如何选择',excerpt='核对地址',quote='',label='未提及',
               records=0,domains=0,at=ft.now(),full=False,search='未确认',headings=[])
        d=dict(brand='甲',business='',samples=[],answers={'E01':a},pages={},docs={},questions=[],
               repeats=[dict(rows=[['可比',0,1]],limit='无法判断')])
        with patch.object(ft,'ask',return_value={}):
            ft.inspect(None,'',d,{})
        row={k:'研究' for k in ft.FIELDS}
        left,right=ft.plan(d)
        raw={k:dict(row,rows=[['核实','依据','检查']]*3) for k in [*left,*right]}
        with patch.object(ft,'ask',return_value=dict(summary=row)):
            rows,changes=ft.edit(None,'',d,raw,{})
        self.assertIn('没有可用',rows['repeat']['lead'])
        e=dict(id='ed-test',pack=dict(evidence={},charts={}))
        snap,html,pdf=feature_layout.render(d,e,rows,changes)
        self.assertEqual(snap['pages'],html.count('<svg '))
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertNotIn('历史报告展示的搜索词',html)
