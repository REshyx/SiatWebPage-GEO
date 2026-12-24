"""Synthetic, unrelated category. No archived report or live answer is loaded."""
from unittest import TestCase
from . import claim_audit as audit, business_case as case, visual_review as vision, source_audit6 as source
from . import research_flow,commission

class EditorialIntegrity(TestCase):
    def setUp(self):
        self.p=audit.profile([['E2','q','开放','入门',1,'提及','可调焦'],['E5','z','开放','选型',1,'候选',''],
                              ['E7','u','点名','保修',1,'劝退','']])
    def test_counterexample_outside_editor_refs(self):
        self.assertEqual(self.p['ordinaryHits'],['E5'])
        self.assertEqual(audit.risk('这一型号仅在可调焦时出现。',self.p),'排他判断')
        self.assertEqual(audit.risk('点名询问时只被提及。',self.p),'角色遗漏')
        self.assertEqual(audit.risk('没有单变量实验。',self.p),'对照遗漏')
        self.assertFalse(audit.risk('该题未出现明确推荐。',self.p))
    def test_claims(self):
        self.assertEqual(audit.risk('我们承诺免费更换一次。',self.p),'未核承诺')
        self.assertTrue(audit.risk('资质已核实',self.p))
        v=case.trial({},'可更换镜头吗',dict(deliverable='承诺免费更换',entry='镜头说明',event='受试者是否选择',guard='理解偏差'),[])
        self.assertNotIn('免费',v['deliverable'])
        self.assertNotIn('是否',v['metric'])
        self.assertIn('只计入分母',v['metric'])
    def test_invalid_fragments(self):
        for x in ('菜单','数据来源：','官网\\x00无效字符串'.replace('\\x00',chr(0)),'网页内容缺失�','免责声明'):
            self.assertFalse(source.readable(x))
        self.assertTrue(source.readable('镜头仅在特定焦段兼容。'))
    def test_duplicate_interviews(self):
        items=[dict(name=q,question=q,action='上次怎么决定？',decision='用户没有提出这些条件。') for q in ['距离','价格','焦段']]
        audit.interviews(items,{},dict(brand='甲企业'))
        self.assertEqual(len(set(x['action'] for x in items)),3)
        self.assertEqual(len(set(x['decision'] for x in items)),3)
    def test_absolute_and_relative_marks(self):
        keys=['mineral','linen','nocturne']
        t='A|7|7|6|7|小字间距太窄\nB|9|8|8|9|中部轮廓鲜明\nC|8|9|7|7|色块偏重过密\nP|contrast|下栏数字对比不足\nR|BCA'
        a=vision.ballots(t,keys)
        self.assertEqual(a['order'],['linen','nocturne','mineral'])
        self.assertTrue(a['distinguished'])
        for bad in (t[:-1],t.replace('P|','T|'),t.replace('B|9','B|19')):
            with self.assertRaises(ValueError):vision.ballots(bad,keys)
    def test_wait_for_real_proof(self):
        j=dict(kind='geoPrint',grant='g',run='r',book='strategy')
        s=dict(researchRuns=[dict(id='r')],geoDrafts={'rstrategy':dict(text=True,art=True,proof=True)},
               cells=[dict(kind='geoTaste',grant='g',book='strategy',state='running')])
        self.assertTrue(research_flow.blocked(s,j))
    def test_switch_only_outside_paired_questions(self):
        import time
        for paired in [True,False]:
            j=dict(id='j',planId='p',grant='g',kind='collect',model='ark/m',qid='z',manifest='m',attempt='a',
                   error='RuntimeError HTTP 500',state='failed',failures=[{}])
            p=dict(id='p',state='执行中',commission=dict(cap=9,nativeFallback=True),mandate=dict(expires=time.time()+60))
            s=dict(plans=[p],status='running',cells=[j],grants=[dict(id='g')],
                manifests=[dict(id='m',arkSearch='ai_search',rows=[dict(id='z',pair=paired)])])
            commission.retry(s,j)
            self.assertEqual(j.get('alternate'),None if paired else 'web_search')
