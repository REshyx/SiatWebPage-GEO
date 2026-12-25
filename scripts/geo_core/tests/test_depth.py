from unittest import TestCase
from ..reports import depth, feature
from ..layout import folio


class ReadingTests(TestCase):
    def test_candidate_count_does_not_change_real_coverage(self):
        pack=dict(evidence={'a':dict(batch='首答',qid='Q1'),'b':dict(batch='复测',qid='Q1')},
            charts={'query':dict(topic='query',source=dict(questions=[dict(id='Q1'),dict(id='Q2')])),
                    'repeat':dict(topic='repeat',source=dict(matches=[dict(comparable=False)]))})
        self.assertEqual(depth.coverage(pack),dict(questions=1,first=1,later=1,pairs=1,candidates=2,comparable=0))

    def test_repeat_is_never_merged_with_first_answer(self):
        a=dict(batch='首答',qid='Q1',model='M',question='哪家合适',excerpt='看清保管期限。',full=False,label='未现',records=0)
        b=dict(a,batch='复测',full=True,excerpt='乙的答复不同。')
        d=dict(brand='乙',reading=True,answers={'a':a,'b':b},cases=[dict(ids=['a'])],repeats=[])
        self.assertEqual(list(feature.inputs(d)['answers']),['a'])
        rows=dict(repeat={},summary={},test={})
        depth.counts(d,rows)
        depth.overview(d,rows)
        self.assertIn('均未写出',rows['summary']['finding'])
        self.assertIn('看清保管期限',rows['repeat']['pairs'][0])
        self.assertIn('乙的答复不同',rows['repeat']['pairs'][0])
        self.assertNotIn('乙的答复不同',rows['summary']['body'])

    def test_domains_obey_answer_provenance(self):
        a=dict(batch='首答',qid='Q1',model='A',question='哪家',records=5,domains=1,main=[('a.test',5)],full=False)
        b=dict(a,model='B',records=2,domains=2,main=[('b.test',1)])
        later=dict(a,batch='复测',records=9,main=[('c.test',9)])
        d=dict(answers=dict(a=a,b=b,c=later),brand='甲',cases=[])
        rows=dict(links=dict(body='c.test',detail='c.test'),summary={})
        depth.counts(d,rows)
        self.assertIn('a.test',rows['links']['finding'])
        self.assertIn('b.test',rows['links']['body'])
        self.assertNotIn('c.test',str(rows))

    def test_palette_is_local(self):
        with self.assertRaises(ValueError):
            depth.theme('invalid')
        book=folio.Book('样例','标题','副题','日期')
        book.page('章节')
        book.theme='plum'
        book.rect(0,0,10,10,folio.FOREST)
        depth.apply(book)
        self.assertEqual(book.operations[0][-1],depth.THEMES['plum'][0])
        self.assertNotEqual(book.operations[0][-1],folio.FOREST)
