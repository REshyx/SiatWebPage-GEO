"""Recall is a read-only lens over original observations."""
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from .. import workspace as w
from ..research import recall as r, inquiry, demand
from .test_evidence_store import dataset

class Recall(unittest.TestCase):
    def setUp(self):
        self.s=s=dataset()
        s.update(rev=1,raw=[],manifests=[dict(rows=deepcopy(s['pool']),models=s['models'])])
        for a in s['answers'].values():
            a['named']=s['pool'][int(a['qid'][1:])]['named']
        stub=patch.object(w,'G',SimpleNamespace(RESEARCH_MAX_RUNS=40,DEFAULT_PLATFORMS=['deepseek/test']))
        stub.start()
        self.addCleanup(stub.stop)

    def change(self,a,**kw):
        return w.change(None,None,self.s,dict(action=a,**kw))

    def save(self):
        self.change('recallStudy',calls=0)
        return r.active(self.s)[0]

    def test_conditional_choice(self):
        s=self.s
        x=dict(truncated=False,aid='obs-0')
        mark=dict(role='候选',source='模型')
        for line in ['其次选云端','不建议选云端','若选云端，务必留证','有些人不优先选云端','其他可选云端']:
            s['answers']['obs-0']['answer']=line
            self.assertEqual(r.explicit_choice(s,x,mark),mark)
        s['answers']['obs-0']['answer']='以下任选。\\n注重便利 → 选 **云端**。'
        self.assertEqual(r.explicit_choice(s,x,mark)['role'],'明确推荐')
        manual=dict(mark,source='人工')
        self.assertEqual(r.explicit_choice(s,x,manual),manual)

    def test_scope(self):
        q=dict(named=False,task='求推荐',use='开放选择',text='除了云端哪家好')
        self.assertEqual(r.scope(q),'排除对照')
        self.assertEqual(r.scope(dict(q,text='选哪家')),'开放选购')
        self.assertEqual(r.scope(dict(q,text='多少钱',task='询价')),'其他未点名')
        self.assertEqual(r.scope(dict(q,text='云端好不好',named=True)),'点名回答')

    def test_roles(self):
        s=self.s
        d=self.save()
        rows={x['code']:x for x in d['rows']}
        k=next(k for k,x in rows.items() if x['aid']=='obs-0')
        out=r.parse(s,d,dict(codes=[k]),dict(rows=[[k,'明确推荐','推荐云端','存在正向建议','断言待核',[]]]))
        self.assertEqual(out[k]['role'],'明确推荐')
        self.assertEqual(out[k]['risk'],'断言待核')
        self.assertEqual(out[k]['why'],'存在正向建议')
        self.assertTrue(r.certify(s,rows[k],'明确推荐','推荐其他品牌','未标疑点','',[])['rejected'])
        s['answers']['obs-0']['answer']='不推荐云端'
        self.assertTrue(r.certify(s,rows[k],'明确推荐','不推荐云端','未标疑点','',[])['rejected'])
        self.assertTrue(r.certify(s,rows[k],'明确推荐','推荐云端','未标疑点','',[])['rejected'])
        self.assertEqual(r.locate('建议 **云端** 取送','建议云端取送'),'建议 **云端** 取送')

    def test_version(self):
        s=self.s
        raw=inquiry.fingerprint(s)
        self.change('demandStudy',calls=0)
        ref=demand.menu(s)[0]['id']
        self.change('recallStudy',calls=0,demand=ref)
        d=r.active(s)[0]
        x=next(x for x in d['rows'] if x['aid']=='obs-0')
        self.change('recallRevise',version=d['id'],code=x['code'],role='明确推荐',risk='未标疑点',quote='推荐云端',why='有明确建议')
        self.assertFalse(d['marks'])
        current=r.active(s)[0]
        self.assertEqual(r.view(s)['total']['recommended'],1)
        self.assertEqual(inquiry.fingerprint(s),raw)
        self.change('geoRun',mode='local',calls=0,keys=['recall'],reference=current['id'],referenceGroup=x['group'])
        run=s['researchRuns'][-1]
        self.assertEqual(run['reference']['demand'],ref)
        self.assertIn('明确推荐 1 份',run['findings'][0]['summary'])
        self.assertEqual(inquiry.fingerprint(s),raw)
        s['pool'][0]['intent']='已更改'
        self.assertTrue(r.view(s)['stale'])
        self.assertFalse(r.menu(s))
        with self.assertRaises(ValueError):
            r.reference(s,current['id'])

    def test_comparison(self):
        s=self.s
        d=self.save()
        self.assertEqual(len(d['rows']),25)
        self.assertTrue(d['rows'][-1]['comparable'])
        s['answers']['repeat']['searchMode']='off'
        self.assertFalse(r.seed(s)['rows'][-1]['comparable'])
        s['answers']['obs-0']['truncated']=True
        self.assertEqual(r.stats(r.records(s,r.seed(s)))['total'],23)

    def test_human_guard(self):
        s=self.s
        d=self.save()
        first=d['rows'][0]
        with self.assertRaises(ValueError):
            self.change('recallRevise',version=d['id'],code=first['code'],role='待复核',risk='已核有误',why='有疑点')
        with self.assertRaises(ValueError):
            self.change('recallRevise',version=d['id'],code=first['code'],scope='点名回答',why='修改范围')

    def test_handoff_keeps_diagnostic_provenance(self):
        s=self.s
        self.change('demandStudy',calls=0)
        ref=demand.menu(s)[0]['id']
        self.change('recallStudy',calls=0,demand=ref)
        d=r.active(s)[0]
        d['notes']['D01']=dict(test='夜里能取鞋吗？')
        b=dict(version=ref,title='验证',models=['ark/a'],expected=1,items=[dict(source='manual',
            group='D01',recall=d['id'],text='夜里能取鞋吗？',why='时段条件')])
        child=dict(id='draft',version='test',rev=0,models=s['models'],taskName='验证',cells=[])
        before=inquiry.fingerprint(s)
        with patch.object(demand.suite,'fork',return_value=child),patch.object(w,'save'):
            new=demand.handoff(w,None,None,s,b)
        self.assertEqual(new['cells'],[])
        self.assertEqual(new['pool'][0]['sourceKey'],'recall/'+d['id']+'/D01')
        self.assertEqual(before,inquiry.fingerprint(s))

    def test_online_budget_and_reuse(self):
        s=self.s
        n=r.view(s)['fullCalls']
        self.assertEqual(n,4)
        self.change('recallStudy',calls=n,confirmed=True)
        d=r.active(s)[0]
        self.assertFalse(r.menu(s))
        for j in r.jobs(s,d):
            if j['kind']=='recallRead':
                result=dict(rows=[])
                for x in d['rows']:
                    if x['code'] not in j['codes']:
                        continue
                    result['rows'].append([x['code'],'提及' if x['literal'] else '未提及',s['answers'][x['aid']]['answer'],'理由','未标疑点',[]])
            else:
                result=dict(notes=[['D01',['E03','E700'],'观察','边界','验证题？',['W100']]])
            with patch.object(r.study,'ask',return_value=result):
                w.merge(None,s,j,w.execute(s,j,{}))
            j['state']='done'
        self.assertEqual(d['notes']['D01']['refs'],['E03'])
        self.assertFalse(d['notes']['D01']['links'])
        self.assertEqual(r.view(s)['resumeCalls'],1)
        self.assertEqual(r.view(s)['total']['valid'],24)
