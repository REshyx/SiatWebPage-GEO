import unittest
from unittest.mock import patch
from types import SimpleNamespace
from ..design import design_subject as subject
from .. import study
from ..design import vector_plate, visual_review
from ..layout import preflight, studio_layout
from ..design import whitepaper
from ..layout import folio
from .test_cover_field import specimen
from .test_whitepaper import sample


def definition():
    return dict(provider='服务商',buyer='委托方',offering='交付批次',context='客户自身的活动',invariant='分批接收合并交接')


class DesignSubject(unittest.TestCase):
    def test_context_is_current(self):
        s=dict(brand='甲',goal='计划',brief='介绍',decisionContexts=[dict(buyer='订购方',unit='服务',other='不传')])
        self.assertFalse(subject.facts(s)['decisionHints'])
        s['contextProfile']=study.digest([s.get(k) for k in ('brand','products','sourceHash','region','brief')])
        self.assertEqual(subject.facts(s)['decisionHints'],[dict(buyer='订购方',unit='服务')])
        s['brief']='已变更'
        self.assertFalse(subject.facts(s)['decisionHints'])

    def test_missing_or_conflated_commission(self):
        for raw in ({},None,dict(definition(),buyer=''),dict(definition(),context='交付批次')):
            with self.assertRaises(ValueError):subject.read(raw)
        self.assertEqual(subject.read(dict(definition(),context='无'))['context'],'无')

    def test_one_design_call_goal_and_legacy_editorial(self):
        raw=dict(commission=definition(),plates=[specimen(x='%d*t'%k) for k in (160,180,200)],charts=['a'])
        s=dict(answers={},brand='甲',brief='资料描述',goal='项目目标',reportColors={'pinned':dict(colors=['224433','985223','436678','179976'])})
        ed=dict(reader='委托方',order=['a'],aims={'a':'判断'},visual='使用情境')
        with patch.object(study,'ask',return_value=raw) as mocked:
            design=vector_plate.design(None,s,dict(model='x',book='insight',editorial=ed),{'a':[]},{})
        self.assertEqual(mocked.call_count,1)
        self.assertIn('项目目标',mocked.call_args.args[2])
        self.assertEqual(design['commission'],definition())
        self.assertEqual(design['charts'],['a'])

    def test_critic_does_not_see_solution(self):
        s=dict(brand='例名',products='服务',brief='例名客户',goal='如何判断')
        ctx=str(visual_review.business_context(s,dict(art={'commission':definition()},plan={'editorial':{'visual':'禁传设计','reader':'用户'}})))
        self.assertIn('如何判断',ctx)
        for term in ['例名','禁传设计','分批接收合并交接']:self.assertNotIn(term,ctx)

    def test_missing_marks_are_not_a_pass(self):
        for line in ('','S|other|unknown|core','S|unclear|core|core','S|incidental|core|core','S|core|core|core\nS|core|core|core'):
            score=dict(mean=9,balance=9,identity=9,clarity=9,contrast=9)
            v=dict(state='reviewed',distinguished=True,concern='none',scores={k:score.copy() for k in 'zyx'})
            visual_review.assess_subject(v,list('zyx'),line)
            result=visual_review.page_checks(SimpleNamespace(pages=[('封面',[])]),dict(sparse=[],rendered=1),v,'z')
            self.assertEqual(result['needsReview'],[1])
            self.assertEqual(result['status'],'需对照复看')

    @unittest.skipUnless(folio.available(),'requires server typography')
    def test_legible_core_before_highly_rated_incidental(self):
        raw=dict(commission=definition(),plates=[specimen(x='%d*t'%k) for k in (160,180,200)])
        art,d=sample(12,False)
        art.update(vector_plate.validate(raw,dict(chapters={},subjectRequired=True,colorway={'colors':art['palette']})))
        whitepaper.prepare(art,d)
        keys=art['plateOrder']
        def compose():
            b=studio_layout.Issue('测试','报告','说明','2026')
            b.d=d
            b.critic=dict(scores={k:dict(mean=g,clarity=g,contrast=g,identity=g,balance=g) for k,g in zip(keys,[10,8,9])})
            visual_review.assess_subject(b.critic,keys,'S|incidental|core|unclear')
            preflight.cover_candidates(b,d,art)
            self.assertEqual(art['edition'],keys[1])
            return b
        folio.publish(compose)
