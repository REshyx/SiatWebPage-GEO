from unittest import TestCase
from ..reports import business_case as bc
from ..design import visual_review as vr
from .. import study
from unittest.mock import patch
import json

class BlindReview(TestCase):
    def test_no_profile_leak(self):
        record=dict(criterion='公差范围',buyer='采购员',occasion='样件选择',unit='样件',record='验收单',basis='有资格')
        s=dict(brand='合成品牌',products='精密配件',sourceHash='a',region='',brief='试验')
        s['decisionContexts']=bc.sector(dict(industry=[record,record]),s)
        s['contextProfile']=bc.digest([s.get(k) for k in ('brand','products','sourceHash','region','brief')])
        self.assertEqual(len(bc.sectors(s)),1)
        self.assertFalse(bc.sectors(s)[0]['basis'])
        self.assertEqual(bc.attach(s,[dict(text='公差范围怎么选',id='x')])[0][1]['id'],'x')
        s['sourceHash']='b'
        self.assertFalse(bc.sectors(s))
    def test_equal_numbers_different_units(self):
        self.assertFalse(bc.numeric_alignment('有效期 30 天','期满 30 小时'))
        self.assertTrue(bc.numeric_alignment('折后 9 元','此商品折后 9 元'))
    def test_counts_are_nested(self):
        base=dict(domain='docs.example',level='支持',scopeCheck='双边提到本品牌',located=True)
        x=bc.evidence_summary(dict(rows=[base,dict(base,located=False),dict(base,scopeCheck='主体未锁定')]))
        self.assertEqual((x['supported'],x['explicit'],x['direct'],x['hosts']),(1,1,2,1))
    def test_unverified_no_channel(self):
        x=bc.trial({},'什么方案可选',dict(event='在应用中预约'),['缺少凭据'])
        self.assertNotIn('预约',str(x))
        self.assertIn(x['event'],x['metric'])
        self.assertIn(x['event'],x['stop'])
    def test_blind_codes(self):
        covers=[dict(id=i,clarity=9,contrast=8,identity=9,balance=7) for i in 'BCA']
        def run():return vr.parse(json.dumps(dict(covers=covers)),['linen','mineral','nocturne'])
        self.assertEqual(run()['scores']['mineral']['mean'],8.25)
        covers[0]['id']='A'
        with self.assertRaises(ValueError):run()
        covers[0]['identity']=11
        with self.assertRaises(ValueError):run()
    def test_primary_is_real_question(self):
        p=dict(first='q1',second='q2')
        s=dict(manifests=[dict(rows=[dict(id='q1'),dict(id='q2')])])
        self.assertTrue(bc.priority(p,s))
        self.assertFalse(bc.priority(dict(p,second='other'),s))
    def test_instruction_never_confers_fact(self):
        self.assertFalse(bc.short('https://example.com',60))
        self.assertFalse(bc.short('13900000000',60))
    def test_no_visual_vote_no_pass(self):
        class Book:
            pages=[('title',[('text',10,100,'Heading',20,'191919',False)])]
        value=vr.page_checks(Book(),dict(sparse=[],rendered=1),{},'linen')
        self.assertEqual(value['status'],'需对照复看')
