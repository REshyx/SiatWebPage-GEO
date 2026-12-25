"""Chapter generation, review and budget regressions without provider requests."""
from unittest import TestCase
from unittest.mock import patch
from ..reports import edition as ed
from . import test_edition as fixtures


class DeepReportTests(TestCase):
    setUp=fixtures.DeliveryTests.setUp
    change=fixtures.DeliveryTests.change

    def test_deep_order(self):
        self.change('edWrite',deep=True,calls=8)
        jobs=self.s['cells']
        self.assertEqual([j['kind'] for j in jobs],
                         ['edPlan','edSection','edSection','edWeave','edReview','edRevise','edWeave','edReview'])
        for j,parent in zip(jobs[1:],jobs):
            self.assertEqual(j['afterWrite'],parent['id'])
        self.assertTrue(jobs[-1]['recheck'])
        self.assertEqual(len(jobs),self.s['grants'][-1]['reserved'])

    def test_budget(self):
        with self.assertRaises(ValueError):
            self.change('edWrite',deep=True,calls=3)
        self.assertFalse(self.s['cells'])

    def test_counts_and_words(self):
        row=dict(self.e['chapters'][0],finding='两类问句的触发条件不同。',gap='下一轮保持同一题面。')
        self.change('edEdit',unit=row['key'],content=row)
        self.assertEqual(self.e['chapters'][0]['finding'],row['finding'])
        for bad in ('合计四份回答','新增30%','未核验的88AB'):
            with self.assertRaises(ValueError):
                self.change('edEdit',unit=row['key'],content=dict(row,finding=bad))
        self.assertEqual(ed.validate('title','核对88AB的归属',{'88AB'}),'核对88AB的归属')

    def test_incomplete_chapter_is_flagged(self):
        e=self.e
        j=dict(kind='edSection',keys=['identity'],edition=e['id'],model='model')
        with patch.object(ed,'ask',return_value={'chapters':[]}):
            result=ed.execute(None,self.s,j,{})
        ed.merge(self.s,j,result)
        self.assertIn('pending',e['chapters'][0])
        with patch.object(ed,'ask',return_value={'issues':[]}):
            e['review']=ed.review(None,e,'model',{})
        self.assertEqual(ed.revision_keys(e),{'identity'})
        self.change('edRepair',calls=3)
        self.assertEqual([j['kind'] for j in self.s['cells']],['edRevise','edWeave','edReview'])

    def test_no_issue_or_locked_chapter(self):
        e=self.e
        e['review']=dict(hash=ed.signature(e),issues=[])
        with self.assertRaises(ValueError):
            self.change('edRepair',calls=3)
        self.change('edLock',unit='identity')
        e['review']['issues']=[dict(key='identity',level='提示',note='细化')]
        self.assertFalse(ed.revision_keys(e))

    def test_evidence_scope(self):
        data=ed.materials(self.s,self.e,['mind_0'])
        self.assertEqual(set(data['answers']),{'E01'})
        self.assertIn('品牌服务',data['answers']['E01']['opening'])
        self.s['answers'][self.e['pack']['evidence']['E01']['id']]['answer']='修改'
        with self.assertRaises(ValueError):
            ed.materials(self.s,self.e,['mind_0'])
