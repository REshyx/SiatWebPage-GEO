import unittest
from unittest.mock import patch
from ..design import brand_cover
from ..reports import claim_audit as audit


class EvidenceScope(unittest.TestCase):
    def test_literal_is_not_recommendation(self):
        records=[['E01','q1','开放','选址',1,'待核',''],['E02','q2','点名','信息',1,'提及','']]
        p=audit.profile(records)
        self.assertEqual(audit.risk('未点名时均未出现品牌。',p),'未点名反例')
        self.assertEqual(audit.risk('开放选择中均未明确推荐。',p),'')
        self.assertEqual(audit.risk('未点名时均未列为候选。',p),'待核候选')
        self.assertEqual(audit.risk('复测应沿用原问、模型和通道，只改一个条件。',p),'混淆复测')
        records[0][5]='明确推荐'
        self.assertTrue(audit.risk('开放选择中均未明确推荐。',audit.profile(records)))
        self.assertEqual(audit.risk('做一次复测，只改面积。',p),'混淆复测')

    def test_different_offer(self):
        s=dict(brand='示例',brief='三楼约500㎡商铺招租',answers={'a':dict(answer='示例商业街 415㎡ 未装修')})
        d=dict(first=[dict(code='E31',choice=True,hit=True,name='测试',role='待核')],propertyStudy=True)
        with patch.object(audit.publication,'codes',return_value={'a':'E31'}):
            item=audit.open_excerpts(s,d)[0]
            self.assertIn('415㎡',item['note'])
            self.assertIn('500㎡',item['note'])
            d['propertyStudy']=False
            self.assertNotIn('铺位',audit.open_excerpts(s,d)[0]['note'])
        self.assertEqual(brand_cover.identity(s)['level'],3)
        self.assertFalse(brand_cover.identity(dict(brand='示例',brief='瓶装水选购')))
