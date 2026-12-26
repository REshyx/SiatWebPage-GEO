"""Contract for authorised batch review and reflow beyond the chapter body."""
import unittest
from unittest.mock import patch
from ..design import page_design as pd,portfolio,notation
from ..layout import folio as f,free_page as fp,whole_book as wb,studio_layout as sl,preflight
from .test_free_page import example,layout


class Batch(unittest.TestCase):
    def test_only_the_authorised_batch_is_read(self):
        log={'proofHashes':['one','two']}
        def read(msg,images,meta):
            self.assertEqual(images,[b'first',b'second'])
            self.assertIn('first book',msg)
            return dict(memory='以本册证据为准',findings=[dict(evidence='Example',judgment='Keep')],directions={'x':'confidential'})
        with patch.object(portfolio,'boards',side_effect=[[b'first'],[b'second']]):
            res=portfolio.review(read,[('first book',b'1',[1],1,.6),('second book',b'2',[2],1,.6)],log)
        self.assertEqual(set(portfolio.entry(res,log)),{'source','sheets','memory'})
        self.assertNotIn('confidential',str(portfolio.entry(res,log)))
        with self.assertRaises(ValueError):portfolio.study_batch(None,[],{})

    def test_long_volume_alone_is_not_a_portfolio(self):
        with patch.object(portfolio,'boards',return_value=[b'a',b'b']):
            with self.assertRaises(ValueError):
                portfolio.review(None,[('one',b'pdf',range(1,25),4,.65)],{})

    def test_only_experience_reaches_the_next_study(self):
        from ..design import design_loop
        with patch.object(portfolio,'experience',return_value='上一轮匿名经验'),\
             patch.object(portfolio,'boards',return_value=[b'print']),\
             patch.object(design_loop,'ask',return_value=dict(memory='下一轮经验',findings=[{}])) as ask:
            portfolio.study_batch(None,[(b'%PDF-a',7),(b'%PDF-b',9)],{})
            self.assertIn('上一轮匿名经验',ask.call_args.args[1])
            self.assertNotIn('%PDF-',ask.call_args.args[1])
            self.assertEqual('portfolioReview',ask.call_args.args[3])

    def test_shorthand_binds_live_observations(self):
        d,row=example()
        sheet=pd.chapter(d,row)
        draft=dict(ops=[['T','section.copy.body'],['T','={name}',0,'i*10',88,9,10,'ink','L']])
        fixed=notation.normalize(draft,sheet)
        self.assertEqual(fixed['ops'][0][1],'body')
        self.assertEqual(fixed['ops'][1][0],'each')
        self.assertEqual(draft['ops'][0][1],'section.copy.body')

@unittest.skipUnless(f.available(),'requires server typography')
class WholeBook(unittest.TestCase):
    def make(self,plans):
        d,row=example()
        d['pagePlans']=plans or {}
        self.capture=wb.Capture()
        def compose():
            b=sl.Issue('样本','跨页研究','范围','2026')
            b.full_design=True;b.folio_plans=bool(plans);b.article_ops={};b.back_matter={}
            b.d=d;b.proof_capture=self.capture;b.map_links=[]
            b.page('')
            b.label(60,80,'长册整页回归检查',26)
            b.page('阅读目录')
            b.section_start('专项','数据与行动')
            b.para('原始结论应逐字保留。')
            b.rect(57,320,220,60,'194536')
            b.label(62,334,'实测图的编号',11,'FFFFFF')
            b.plot_ops=b.operations
            b.plot_links=[((60,322,210,370),d['groups'][0][0]['qid'])]
            b.y=440
            b.para('需要查证，不能扩大解释。')
            sl.chapter(b,{},row,'解读',1,True)
            b.article_ops[id(b.operations)]='k'
            sl.appendix(b,d)
            self.b=b
            return b
        html,pdf=f.publish(compose)
        return html,pdf,wb.extend(pd.brief('样本',d,{'k':pd.chapter(d,row)}),self.capture)

    def test_toc_appendix_and_special_preserve_all_links(self):
        _,_,book=self.make(None)
        self.assertEqual(len(book['order']),4)
        self.assertNotIn('_assets',str(wb.public(book)))
        plans={}
        for k,s in book['sheets'].items():
            if k=='k':
                plans[k]=layout(s);continue
            ops=[['T',key,0,10+i*48,480,11,16,'ink','L'] for i,key in enumerate(s['copy'])]
            if 'items' in s:
                ops.append(['each','items',[['T','='+'   '.join('{'+field+'}' for field in s['required']),
                        0,'300+i*72',480,10,16,'primary','L']]])
            for j,id_ in enumerate(s.get('figures',{})):
                ops.append(['F',id_,10,400+90*j,s['figures'][id_]['w']])
            plans[k]=dict(ops=ops,fit=False)
        html,pdf,_=self.make(plans)
        checks=self.b.d['pageProofs']
        self.assertEqual(len(checks),4)
        self.assertTrue(all(x['designed'] for x in checks.values()),checks)
        self.assertTrue(all(t in html for t in ('实测图的编号','E00','原始结论应逐字保留。')))
        self.assertFalse(preflight.audit_pages(self.b,pdf)['issues'])
        self.assertEqual({op[-1] for op in self.b.pages[1][1] if op[0]=='link'},{2,3,4,5})
        bar=next(op for op in self.b.pages[2][1] if op[0]=='box' and op[5]=='194536')
        self.assertIn(('link',bar[1]+3,bar[2]+2,bar[1]+153,bar[2]+50,5),self.b.pages[2][1])
        self.assertEqual(self.b.pages[2][1][-1][-1],2)
        self.assertEqual(sum(op[0]=='link' for op in self.b.pages[2][1]),2)
        plans['@toc_1']['ops'].pop()
        _,_,_=self.make(plans)
        self.assertFalse(self.b.d['pageProofs']['@toc_1']['designed'])
        self.assertTrue(self.b.d['pageProofs']['@appendix_1']['designed'])
