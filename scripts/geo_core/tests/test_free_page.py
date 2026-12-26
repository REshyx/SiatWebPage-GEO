"""Page programs must preserve evidence, fail atomically and survive PDF/HTML printing."""
import unittest
from unittest.mock import patch
from .. import study
from ..design import page_design as pd, design_loop, vector_plate
from ..layout import free_page as fp, folio, studio_layout, preflight
from .test_atelier import program
from .test_whitepaper import sample


def example():
    _,d=sample(1,False)
    d.update(pageProofs={},pagePlans={},views={})
    for i,r in enumerate(d['first']):
        r.update(position=-1,repeat=False,model=r['name'],links=5+i,mentions=[],citations=[0])
        d['records'][r['code']]=r
    row=dict(key='k',title='哪条记录需要逐项复核',body='完整回答并非原始公告。',next='需要继续核对。',contrast='三份回答并列。',refs=list(d['records']))
    return d,row


def layout(sheet):
    ops=[['T',k,5,i*63,450,12,19,'ink','L'] for i,k in enumerate(sheet['copy'])]
    ops+=[['each','rows',[['B',5,'420+i*34','300*links/Xlinks',12,'primary'],
                          ['T','={name} {links}',328,'420+i*34',130,11,14,'ink','R']]]]
    return dict(ops=ops,intent='核对记录')


class PageDesign(unittest.TestCase):
    def test_data(self):
        d,row=example()
        sheet=pd.chapter(d,row)
        d['records'][row['refs'][0]]['links']=137
        piece=pd.chapter(d,row)
        self.assertEqual(5,sheet['rows'][0]['links'])
        self.assertEqual(137,piece['rows'][0]['links'])
        self.assertEqual(3,len(list(fp.bindings(sheet,d,'citations'))))
        self.assertRaises(ValueError,fp.caption,'^无法核实',sheet['copy'],{})
        self.assertRaises(ValueError,fp.caption,'={fake}',sheet['copy'],{})
        self.assertNotIn('data',pd.plans({'pages':{'k':dict(layout(sheet),data=100)}},{'order':['k']})['k'])

    def test_grid_arithmetic_is_versioned(self):
        d,_=example()
        sheet=dict(copy={},rows=[])
        design=dict(ops=[['B','mod(5,2)','floor(4/3)',10,10,'ink']])
        self.assertIsNone(fp.trial(design,sheet,d)[0])
        self.assertTrue(fp.trial(dict(design,mathVersion=2),sheet,d)[0])
        design['ops'][0][1]='mod(1,0)'
        self.assertIsNone(fp.trial(dict(design,mathVersion=2),sheet,d)[0])

    def test_invalid_drawings(self):
        d,_=example()
        for bad in [['B',0,0,500,20,'ink'],['L','foo(i)',30,0,90,1,'ink'],['A',30,30,20,2,1,1000,'line'],
                    ['each','rows',[['each','rows',[]]]],['T','free',0,0,60,10,12,'ink','L'],[],None]:
            ops,issues=fp.trial(dict(ops=[bad]),dict(copy={'a':'text'},rows=[{}]),d)
            self.assertIsNone(ops)
            self.assertTrue(issues)

    def test_long_answers_and_zero_width(self):
        d,row=example()
        sheet=pd.chapter(d,row)
        sheet['copy']={}
        sheet['rows'][1]['length']=4581
        ops=[['each','rows',[['B',0,'50*i','330*length/Xlength',4,'primary'],
                              ['T','={code}',0,20,0,10,13,'ink','L']]]]
        printed=fp.compose(dict(ops=ops),sheet,d)
        self.assertFalse(printed.errors)
        self.assertFalse(printed.labels)
        self.assertEqual(printed.b.operations[0][3],330)

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_print_and_reject_missing_or_overlapping_text(self):
        d,row=example()
        sheet=pd.chapter(d,row)
        draft=layout(sheet)
        d['pagePlans']['k']=draft
        def compose():
            b=studio_layout.Issue('样稿','研究','范围','2026')
            b.d=d
            b.page('')
            b.label(60,70,'印刷检查用的封面与目录',24)
            b.page('阅读目录')
            studio_layout.chapter(b,{},row,'实测',0,True)
            self.assertTrue(d['pageProofs']['k']['designed'])
            self.book=b
            return b
        html,pdf=folio.publish(compose)
        self.assertIn(row['body'],html)
        self.assertIn('DeepSeek 5',html)
        self.assertFalse(preflight.audit_pages(self.book,pdf)['issues'])
        from ..design import visual_review
        quality=visual_review.page_checks(self.book,dict(sparse=[],rendered=3,pageProofs={'k':dict(page=3,designed=False)}),{},'')
        self.assertIn(3,quality['needsReview'])
        self.assertEqual(len(pd.spreads(pdf,[3])),1)
        fit=fp.compose(dict(draft,fit=True),sheet,d)
        self.assertGreater(fit.b.operations[0][4],12)
        self.assertGreaterEqual(fit.links['body'][0][0],folio.L-1)
        for ops in [draft['ops'][1:],draft['ops']+[draft['ops'][1]],
                    draft['ops']+[['T','=冲突',5,0,200,12,15,'ink','L']]]:
            self.assertFalse(fp.trial(dict(ops=ops),sheet,d)[0])
            d['pagePlans']['k']=dict(ops=ops)
            before=len(self.book.pages)
            self.assertFalse(fp.place(self.book,row,'实测'))
            self.assertEqual(len(self.book.pages),before)

    def test_inner_proof_roundtrip(self):
        art=vector_plate.validate(program(),dict(chapters={'k':[]}))
        d,row=example()
        book=pd.brief('样稿',d,{'k':pd.chapter(d,row)})
        response=dict(plates=[dict(id=k,action='keep',observation='可读') for k in 'ABC'],pages={'k':layout(book['sheets']['k'])})
        log={'proofHashes':['hash']}
        with patch.object(design_loop,'ask',return_value=response) as call,patch.object(design_loop,'strip',return_value=b'cover'):
            rev=design_loop.revise(None,{'brand':'样稿'},art,[],log,book)
            self.assertIn(pd.PRACTICE,call.call_args.args[1])
        self.assertEqual(rev['art']['pagePlans']['k']['ops'],response['pages']['k']['ops'])
        self.assertNotIn('pagePlans',art)
        self.assertTrue(study.digest(rev['art']))

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_comparison_rejects_bad_second_draft_only(self):
        import hashlib
        d,row=example()
        art=vector_plate.validate(program(),dict(chapters={'k':[]}))
        book=pd.brief('样稿',d,{'k':pd.chapter(d,row)})
        digest=hashlib.sha256(b'cover').hexdigest()
        rev=design_loop.revision(art,dict(plates=[dict(id=k,action='keep',observation='可读') for k in 'ABC']),[digest])
        rev['art']['pagePlans']={'k':layout(book['sheets']['k'])}
        obj=dict(choices=[dict(id=k,take='Y',reason='层次完整') for k in 'ABC'],pages={'k':{'ops':[]}})
        log=dict(proofHashes=[digest,digest,'inside'])
        with patch.object(design_loop,'strip',return_value=b'cover'),patch.object(pd,'scene_for_print',return_value=d), \
                patch.object(pd,'spreads',return_value=[b'inside']),patch.object(design_loop,'ask',return_value=obj) as ask:
            result=design_loop.compare(None,{'brand':'样稿'},art,rev,[],[],log,proof=(book,{'k':{'page':3}},b'pdf'))
        self.assertEqual(ask.call_args.args[2][-1],b'inside')
        self.assertIn('k',result['audit']['rejected'])
        self.assertEqual(result['art']['pagePlans'],rev['art']['pagePlans'])
