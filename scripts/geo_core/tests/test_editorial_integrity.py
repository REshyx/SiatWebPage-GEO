"""Synthetic, unrelated category. No archived report or live answer is loaded."""
from unittest import TestCase
from ..reports import claim_audit as audit, business_case as case
from ..design import visual_review as vision
from ..evidence import source_audit as source
from ..research import research_flow
from ..workbench import commission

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
    def test_chart_counts_not_free_prose(self):
        first=[dict(named=False,hit=True,role='候选'),dict(named=True,hit=True,role='提及')]
        msg=audit.recall_caption(first)
        self.assertIn('题面未指名品牌的 1 份首答中，1 份写出全名，0 份仅提及，1 份列为候选',msg)
        self.assertIn('题面指名品牌的 1 份首答中，1 份写出全名，1 份仅提及，0 份列为候选',msg)
        self.assertEqual(audit.risk('点名后多被列为候选。',self.p),'角色遗漏')
        self.assertFalse(source.readable('xx.'+'azK8pU'*8))

    def test_no_instructions_in_final_copy(self):
        bad=dict(rationale=dict(defer='暂缓哪项开支以及何时再考虑，六十字内。',check='试点前对照哪一条原始记录'))
        self.assertFalse(case.safe_fields(bad))
        actions=[dict(name='镜头试拍',owner='导购',question='a'),dict(name='租赁询价')]
        result=case.decision_reasons(bad,actions,dict(answers={},brand='样例'),dict(a='如何选择镜头？'))
        self.assertTrue(case.safe_fields(result))
        self.assertIn('租赁询价',result['defer'])
        self.assertIn('导购',result['check'])
        self.assertFalse(case.safe_fields([dict(guard='用户误解或履约风险')]))
        self.assertTrue(case.safe_fields('以实际登记的试拍记录确认。'))

    def test_cross_route_pairs(self):
        from ..layout.field_layout import twins
        a=[dict(model='m1',searchMode='confirmed'),dict(model='m2'),dict(model='m3'),dict(model='m4')]
        z=[dict(model='m4'),dict(model='m2',alternate='other'),dict(model='m1',searchMode='unconfirmed'),dict(model='m3',truncated=True)]
        self.assertEqual(list(twins(a,z)),[(a[3],z[0])])

    def test_zero_hits_do_not_feature_punctuation(self):
        from ..layout.studio_layout import focus_heading,matched_pair
        rows=[[dict(q=q,model=m,choice=True,pair='q',factor='，只看加急',hit=False) for m in 'abc']
              for q in ['有哪家？','有哪家，只看加急？']]
        d=dict(groups=rows,first=sum(rows,[]))
        self.assertTrue(focus_heading(d).startswith('6 份'))
        rows[1][0].update(hit=True,alternate='other')
        self.assertFalse(focus_heading(d))
        self.assertFalse(matched_pair(d))
        rows[1][2].update(hit=True)
        self.assertIn('“只看加急”',focus_heading(d))
        self.assertEqual(len(matched_pair(d)[0]),2)

    def test_investment_lens(self):
        from ..layout.strategy_pages import investment_lens
        group=[dict(qid='a',code='E01',role='候选',named=False,hit=True)]
        d=dict(groups=[group],pairs=[])
        self.assertIsNone(investment_lens(d,'recall'))
        d.update(investmentAgenda=[dict(name='镜头试拍',owner='导购',question='a')])
        for key in ('recall','roles','special'):
            title,lead,action,note,applied=investment_lens(d,key)
            self.assertIn('镜头试拍',lead)
            self.assertIn('导购',action)
            self.assertEqual(applied,group)

    def test_style_does_not_override_review(self):
        from ..layout.preflight import voted_score
        def grade(n):return dict(contrast=n,clarity=n,identity=n,balance=n,mean=n)
        self.assertGreater(voted_score(10,grade(8),0,True),voted_score(18,grade(7),1,False))
        ops=[('box',0,0,595,842,'FFFFFF'),('box',45,90,370,27,'143735'),('text',50,94,'短表头文字',11,'FFFFFF',True)]
        self.assertGreater(min(vision.label_contrast(ops)),7)
        self.assertEqual(min(vision.label_contrast(ops[2:])),1)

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
