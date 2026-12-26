"""Release regression cases. Generated locally with no live customer data."""
from unittest import TestCase
from copy import deepcopy
from . import test_v6
from ..evidence import evidence_scope as es
from ..research import research_flow as rf, inquiry as iq, blackboard
from ..reports import assurance as qa
from ..research import research_agents as ra
from ..studio import content
from ..layout import preflight
from ..evidence import source_audit
from .. import study

class DeliveryChecks(TestCase):
    setUp=test_v6.Project.setUp
    read=test_v6.Project.read
    create=test_v6.Project.create
    cmd=test_v6.Project.cmd
    start=test_v6.Project.start
    one=test_v6.Project.one

    def scoped(self,name):
        s=self.read()
        es.request(s,'')
        x=es.define(s,dict(name=name,originalProfile=True,batches={s['manifests'][0]['id']:'primary'}))
        s['selections']=[x]
        es.request(s,x['id'])
        es.focus(s)
        return s

    def test_ignore_display_name_only(self):
        self.one()
        a,b=self.scoped('研究范围'),self.scoped('最近一次主采集')
        self.assertNotEqual(a['_scope']['seal'],b['_scope']['seal'])
        self.assertEqual(iq.fingerprint(a),iq.fingerprint(b))
        for field in ['platforms','profile','businessKey','protocols','groups','annotations','positions']:
            c=deepcopy(b);c['_scope'][field]=['changed']
            self.assertNotEqual(iq.fingerprint(a),iq.fingerprint(c),field)

    def test_two_titles_one_open_request(self):
        self.one()
        s=self.scoped('研究范围')
        gap=dict(keyword=s['brand'],reason='资料',text='核实资料')
        snap=dict(quality=dict(evidence=dict(gaps=[gap])),title='独立报告',research=dict(id='r'),at='now')
        qa.record(s,'one',snap)
        s['_scope']['id']=s['manifests'][-1]['id']='display-2'
        qa.record(s,'two',snap)
        self.assertEqual(len(s['requests']),1)
        self.assertEqual(s['requests'][0]['related'],['two'])
        self.assertEqual(s['requests'][0]['reportScopes']['two'],'display-2')
        s['_scope']['platforms']=['different']
        qa.record(s,'three',snap)
        self.assertEqual(len(s['requests']),2)

    def test_adopt_and_pin(self):
        self.one()
        s=self.scoped('研究范围')
        keys=list(iq.MODULES)
        r=iq.build(s,keys,'research-one')
        r.update(workbenchVersion=qa.REV,synthesis={'finding':'跨方向研判'},notes=[dict(key=k) for k in keys])
        blackboard.setup(s)
        rf.archive(s,r)
        qa.register(s,r)
        es.register(s)
        self.assertIs(qa.choose(s),r)
        self.assertEqual(s['blackboard']['heads']['inquiry'],r['id'])
        s['blackboard']['versions'][r['id']]['withdrawn']=True
        self.assertIsNone(qa.choose(s))

    def test_web_checks(self):
        self.one()
        s=self.scoped('研究范围')
        k,a=next(iter(s['answers'].items()))
        before=iq.fingerprint(s)
        row=dict(aid=k,url='https://example.com/',hash='abc',claim=a['answer'],quote='网页正文',level='不能证明',why='待核',domain='example.com')
        s['fieldChecks']={'x':[row,row]}
        self.assertNotEqual(before,iq.fingerprint(s))
        r=iq.build(s,['evidence'],'r')
        self.assertEqual(len(r['context']['pages']),1)
        self.assertNotIn('尚无原页检查记录',str(r['gaps']))
        self.assertEqual(len(source_audit.current(s)['rows']),1)
        self.assertTrue(any(x['type']=='网页核对 · 不能证明' for x in content.sources(s).values()))

    def test_two_separate_plans(self):
        groups=rf.units(list(iq.MODULES),'contrast')
        self.assertEqual(len(groups),2)
        self.assertEqual(set(sum(groups,[])),set(iq.MODULES))
        self.assertFalse(set(groups[0])&set(groups[1]))

    def test_repair_queries(self):
        q=dict(op='search',term='服务 网点',terms=['服务','网点'],match='any')
        self.assertNotIn('term',ra.normalize_query(q))
        self.assertIn('term',q)
        self.assertEqual(ra.normalize_query(dict(op='aggregate',group=['topic','role']))['group'],['topic','label'])

    def test_regression_cases(self):
        self.one()
        s=self.scoped('研究范围')
        a=next(iter(s['answers'].values()))
        a['answer']=s['brand']+' '+a['answer']
        s['manifests'][0]['rows'][0].update(named=False,task='求推荐')
        bad=dict(title='点名才出现',agenda=[dict(action='运营审查',decision='点击')],pilot=dict(metric='预约',event='预约',deliverable='首个触点改动示例'))
        self.assertIn('标题与开放选择冲突',qa.evaluate(s,{},bad,'insight'))
        self.assertIn('访谈缺少问句',qa.evaluate(s,{},bad,'insight'))
        self.assertIn('试点验收口径不一致',qa.evaluate(s,{},bad,'strategy'))
        self.assertIn('试点含提示占位语',qa.evaluate(s,{},bad,'strategy'))
        self.assertTrue(content.audit(dict(prompt='当天送达',refs=[]),{}))

    def test_cover_palette(self):
        from ..design.report_colors import cover_colors
        for bg in ('0B2343','F8F7EF','FBF6EF','024832','FFDC68'):
            swatch=cover_colors(dict(papers=[bg,bg],colors=['123B5D','00A6A6','D9E8F2','F2B705']),False)
            self.assertGreater(preflight.contrast(bg,swatch['ink']),7)
            self.assertGreater(preflight.contrast(bg,swatch['accent']),3)
            self.assertGreater(preflight.contrast(bg,swatch['field']),3)

    def test_no_free_text_feedback(self):
        s=dict(qualityHistory=[dict(defects=['geoProof','不要检查'])])
        self.assertEqual(len(qa.learn(s)),1)
        self.assertNotIn('不要检查',str(qa.learn(s)))
