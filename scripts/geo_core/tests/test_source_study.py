"""Local-only source provenance checks."""
import unittest
from types import SimpleNamespace
from copy import deepcopy
from unittest.mock import patch
from ..research import source_study as ss
from .. import workspace as w
from ..research import inquiry
from .. import study
from .test_evidence_store import dataset

class Sources(unittest.TestCase):
    def setUp(self):
        self.s=s=dataset()
        s.update(rev=1,raw=[],manifests=[dict(rows=deepcopy(s['pool']),models=s['models'])])
        stub=patch.object(w,'G',SimpleNamespace(RESEARCH_MAX_RUNS=40,DEFAULT_PLATFORMS=['deepseek/test']))
        stub.start()
        self.addCleanup(stub.stop)
        a=s['answers']['obs-0']
        ref=dict(url='https://www.test.example/u#1',depth='cited',via='native',start=0)
        a['refs']=[ref,dict(ref,url='https://www.test.example/u?utm_campaign=n'),
            dict(ref,url='https://www.test.example/b',start=4),dict(ref,url='javascript:bad')]
        a['trace']=[dict(args=dict(queries=['云端 prefer:test.example']))]
        s['answers']['obs-1']['refs']=[dict(ref,depth='retrieved',start=-1)]
        s['answers']['obs-2']['refs']=[dict(ref,via='text')]
        s['answers']['obs-3']['refs']=[dict(ref,start=-1)]
        self.orig=inquiry.fingerprint(s)
        self.change('sourceStudy',calls=0)
        self.f=ss.frame(s,self.d)
        self.x=next(x for x in self.f['rows'] if x['aid']=='obs-0')
        self.key=self.x['links'][0]['id']
        self.pair=dict(code=self.x['code'],subject='云端',page=self.key)
        self.t=dict(self.pair,claim='云端很方便',quote='云端可上门取件',why='无法证实便利程度',level='部分支持')

    def change(self,a,**kw):
        return w.change(None,None,self.s,dict(action=a,**kw))

    @property
    def d(self):
        return self.s['sourceStudies'][-1]

    def test_layers(self):
        self.assertEqual(len(self.f['rows']),24)
        self.assertEqual(len(self.f['pages']),2)
        self.assertEqual(len(self.x['links']),2)
        self.assertEqual(self.x['prefer'],['test.example'])
        stats=ss.summary(self.f['rows'],self.f['pages'])
        self.assertEqual(sum(y['cited'] for y in stats),2)
        self.assertEqual(sum(y['text'] for y in stats),1)
        self.assertEqual(sum(y['retrieved'] for y in stats),1)
        self.assertEqual(next(y['citeTop'] for y in stats if y['model']==self.x['model']),[('test.example',2)])
        self.assertEqual(ss.tier(dict(depth='cited',via='text')),'正文网址')
        self.assertEqual(ss.tier(dict(depth='fetched',via='fetch')),'其他关联')

    def test_query_steps_and_edges(self):
        s=self.s
        a=s['answers']['obs-1']
        a.update(trace=[dict(args=dict(queries=['洗衣取件','云端洗衣取件'],results=2))])
        a['refs'][0].update(retrieval=[[1,2]])
        self.change('sourceStudy',calls=0)
        f=ss.frame(s,self.d)
        x=next(x for x in f['rows'] if x['aid']=='obs-1')
        k=x['links'][0]['id']
        view=ss.view(s)
        v=view['paths'][x['code']]
        self.assertEqual(v['terms'],['洗衣取件','云端洗衣取件'])
        self.assertTrue(v['mentions'])
        self.assertEqual(v['positions'][k],[[1,2]])
        self.assertEqual(len(v['picks']),1)
        self.assertFalse(v['matches'])
        a['answer']+='依据变化'
        self.assertFalse(ss.view(s)['paths'])

    def test_company_match_is_identity_only(self):
        name='示例泉水食品饮料有限公司'
        self.assertTrue(ss.sp.company_name('**'+name+'**'))
        self.assertFalse(ss.sp.company_name(name+'成立于2010年'))
        self.assertFalse(ss.sp.specific(name,name,name,'哪家生产','示例泉水'))

    def test_suggested_detail(self):
        specific=ss.sp.specific
        for a in ('示例泉水','示例泉水矿泉水','示例泉水有限公司','矿泉水','饮用水品牌'):
            self.assertFalse(specific(a,'示例泉水矿泉水 示例泉水有限公司 饮用水品牌', '示例泉水矿泉水 示例泉水有限公司','示例泉水矿泉水是什么','示例泉水'))
        self.assertTrue(specific('天然矿化自涌泉','长寿山天然矿化自涌泉','水源地为天然矿化自涌泉','示例泉水矿泉水是什么','示例泉水'))

    def test_adoption_is_not_a_citation(self):
        s=self.s
        a=s['answers']['obs-1']
        text='云端干洗仅在河南提供冬季羊绒双面大衣取送服务'
        a['answer']=text
        a['sha']=study.digest(text)
        self.change('sourceStudy',calls=0)
        f=ss.frame(s,self.d)
        x=next(x for x in f['rows'] if x['aid']=='obs-1')
        k=x['links'][0]['id']
        self.d['cache'][k]=dict(text=text,source='读取')
        view=ss.view(s)
        self.assertEqual(view['paths'][x['code']]['matches'][0]['claim'],text)
        self.assertEqual(view['checks'],[])
        t=dict(self.t,code=x['code'],page=k,adoption='可能采纳',adoptionWhy='相同地区与特殊服务条件',level='支持',claim=text,quote=text)
        for kw in [dict(adoptionWhy=''),dict(level='无关'),dict(adoption='已采纳'),dict(claim='云端干洗')]:
            with self.assertRaises(ValueError):
                ss.audit(s,f,self.d,dict(t,**kw),'人工')
        self.change('sourceEdit',version=self.d['id'],items=[t])
        new=ss.reference(s,self.d['id'])
        self.assertEqual(sum(r['possible'] for r in new['searchSignals']),1)
        self.assertEqual(sum(r['cited'] for r in new['stats']),2)
        self.assertEqual(new['checks'][0]['link'],'检索候选')
        self.assertFalse(ss.sp.overlap(*ss.sp.anchors(text,text,[]),text))
        self.assertFalse(ss.sp.overlap(*ss.sp.anchors('云端冬季羊毛护理123.45元','',''), '云端冬季羊毛护理12345元'))

    def test_annotation_is_not_inference(self):
        self.d['cache'][self.key]=dict(text='云端可上门取件',source='读页')
        with self.assertRaisesRegex(ValueError,'检索候选'):
            ss.audit(self.s,self.f,self.d,dict(self.t,adoption='可能采纳',adoptionWhy='无权推断引文采用'),'人工')

    def test_read(self):
        self.change('sourceInspect',version=self.d['id'],pages=[self.key],calls=1,confirmed=True)
        j=self.s['cells'][-1]
        self.assertTrue(ss.busy(self.s,self.d))
        with patch.object(ss.specialist,'read_page',return_value=dict(status='已读取',text='Security Verification Protected')):
            result=ss.execute(None,self.s,j,None)
        self.assertFalse(result['text'])
        ss.merge(self.s,j,result)
        self.assertEqual(self.d['cache'][self.key]['status'],'受限或空页')

    def test_no_guessing(self):
        self.d['cache'][self.key]=dict(text='云端可上门取件',source='读页')
        for kw in [dict(quote='云端便宜又好用'),dict(claim='云端免费服务'),dict(code='E999'),dict(page='bogus'),dict(subject='假冒')]:
            with self.assertRaises(ValueError):
                ss.audit(self.s,self.f,self.d,dict(self.t,**kw),'人工')
        for kw in [dict(calls=0),dict(confirmed=False),dict(pages=['bad']),dict(pages=[self.key])]:
            with self.assertRaises(ValueError):
                ss.change(w,deepcopy(self.s),dict(dict(action='sourceInspect',confirmed=True,calls=1,version=self.d['id'],pages=[self.key]),**kw))

    def test_pinned_directions(self):
        self.change('recallStudy',calls=0)
        rc=self.s['recallStudies'][-1]
        self.change('competeStudy',calls=0,recall=rc['id'])
        co=self.s['competitions'][-1]
        self.change('sourceStudy',calls=0,competition=co['id'])
        self.change('geoRun',mode='local',keys=['roles','recall','evidence'],calls=0,reference=self.d['id'])
        r=self.s['researchRuns'][-1]
        summaries={x['key']:x['summary'] for x in r['findings']}
        self.assertIn('竞争版本',summaries['roles'])
        self.assertIn('召回版本',summaries['recall'])
        self.assertIn('返回检索词',summaries['evidence'])
        self.assertEqual(r['reference']['id'],self.d['id'])
        self.assertEqual(self.orig,inquiry.fingerprint(self.s))

    def test_judgment(self):
        self.d['cache'][self.key]=dict(text='云端可上门取件',source='读页')
        original=self.d
        self.change('sourceReview',version=self.d['id'],pairs=[self.pair],calls=1,confirmed=True)
        job=self.s['cells'][-1]
        with patch.object(ss.study,'ask',return_value=dict(items=[self.t])):
            r=ss.execute(None,self.s,job,None)
        ss.merge(self.s,job,r)
        job.update(state='done')
        self.s['status']='done'
        self.assertFalse(ss.reference(self.s,self.d['id'])['checks'])
        self.assertEqual(len(self.d['drafts']),1)
        self.change('sourceEdit',version=self.d['id'],items=[self.t,dict(mode='classify',page=self.key,channel='媒体与资讯',family='原稿一',why='核对署名')])
        ref=ss.reference(self.s,self.d['id'],self.x['group'])
        self.assertFalse(self.d['drafts'])
        self.assertEqual(ref['checks'][0]['family'],'原稿一')
        self.assertFalse(original['history'])
        self.change('geoRun',mode='local',keys=['evidence'],calls=0,reference=self.d['id'])
        self.assertIn('引用和检索',self.s['researchRuns'][-1]['findings'][0]['title'])
        self.assertEqual(self.orig,inquiry.fingerprint(self.s))
        self.s['answers']['obs-0']['refs']=[]
        self.assertTrue(ss.view(self.s)['stale'])
        with self.assertRaises(ValueError):
            ss.reference(self.s,self.d['id'])
