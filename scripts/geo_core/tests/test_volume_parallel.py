import unittest
from unittest.mock import patch
from .. import workspace as w,study
from ..reports import book_review, delivery
from ..layout import studio_layout as layout
from ..design import page_design as pd
from .test_free_page import example

class ParallelBooks(unittest.TestCase):
    def test_dispatch(self):
        def step(book,k):
            return dict(book=book,kind=k,planId='p',grant='g',run='r',state='queued')
        q=[step(b,k) for b in ('a','b') for k in w.rf.pipe.JOBS if k!='geoPrint']
        s=dict(v6=True,cells=q,geoDrafts={'ra':{},'rb':{}},researchRuns=[dict(id='r')])
        def batch():
            queued=w.next_queue(s)
            return [(j['book'],j['kind']) for j in w.volume_batch(s,queued,queued[0])]
        self.assertEqual(batch(),[('a','geoEditor'),('b','geoEditor')])
        for j in q:
            if j['kind']=='geoEditor':j.update(state='running' if j['book']=='a' else 'done')
        s['geoDrafts']['rb']['plan']=True
        self.assertEqual(batch(),[('b','geoWrite')])
        q[0].update(state='done')
        s['geoDrafts']['ra']['plan']=True
        self.assertEqual(batch(),[('a','geoWrite'),('a','geoArt'),('b','geoWrite')])
        q[2]['checkpoint']=True
        self.assertEqual(batch(),[('a','geoWrite')])
        q[2].update(checkpoint=False,grant='other')
        self.assertEqual(batch(),[('a','geoWrite')])
        s.update(v6=False)
        self.assertFalse(batch())

    def test_distinct_pages(self):
        d,row=example()
        rows=[dict(row,sheetKey='chapter'+i,title=i) for i in ('A','B')]
        with patch.object(pd,'scene_for_print',return_value=d):
            book=pd.proposal(dict(brand='品牌'),{},rows,False)
        self.assertEqual(book['order'],['chapterA','chapterB'])
        self.assertEqual(book['sheets']['chapterA']['copy']['title'],'A')

    def test_target(self):
        s=dict(models=['mock'],v6=True)
        b=dict(kind='volumes',pages=25,writer='mock',judge='mock')
        self.assertEqual(delivery.settings(s,b)['chartShare'],25)
        for x in (-1,True,51,'20'):
            with self.assertRaises(ValueError):delivery.settings(s,dict(b,chartShare=x))
        for x,n in ((0,0),(25,3),(50,5)):
            self.assertEqual(len(layout.chart_budget(list('aabcde'),8,25,x)),n)

    def test_repair(self):
        text=[dict(refs=['other']) for _ in range(2)]+[dict(refs=['C'])]
        packet=dict(verified={},text=text,book='insight',brand='品牌',evidence={'C':'保留证据','other':'无关证据'})
        old=dict(checks=[dict(index=i,edits={'title':str(i)}) for i in range(3)],agenda='保留')
        prior=dict(raw=study.dump(old),shortSections={'2':{'title':'原稿'}})
        edits={k:'内容。'*50 for k in ('body','contrast','next')}
        log={}
        with patch.object(study,'ask',return_value=dict(checks=[dict(index=2,edits=edits)])) as ask:
            result=book_review.repair_review(None,dict(model='m'),log,packet,prior)
        self.assertNotIn('无关证据',ask.call_args.args[2])
        self.assertEqual(result['checks'][:2],old['checks'][:2])
        self.assertEqual(result['checks'][2]['edits'],dict(edits,title='2'))
        self.assertEqual(result['agenda'],'保留')
