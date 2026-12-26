from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from .. import workspace as w, study
from ..agents import routes
from ..research import research_flow as rf
from .test_evidence_store import dataset

class SixDirections(TestCase):
    def test_role_and_transport(self):
        for k in ('geoPlan','geoAnalyse','geoSynthesis','geoJudge','recallRead','sourceJudge','brandRead','demandMap','strategyDesign','competeRead'):
            self.assertTrue(routes.research_max(k))
        for k in ('labAsk','geoProbe','geoVector','collect','labVote','repeat','geoPrint'):
            self.assertFalse(routes.research_max(k))
        sent=[]
        g=SimpleNamespace(model_route=lambda m: dict(model=m,base='',key=''),
            provider_post=lambda url,key,data,**kw:sent.append(data) or dict(choices=[dict(message=dict(content='{}'))]))
        study.ask(g,'other','test',500,.2,dict(researchMax=True,reportMax=True))
        self.assertEqual(sent[0]['model'],rf.pipe.FLASH)
        self.assertEqual(sent[0]['thinking'],{'type':'enabled'})
        self.assertEqual(sent[0]['reasoning_effort'],'max')

    def test_barrier_and_resume(self):
        s=dict(dataset(),v6=True)
        s['sourceCopies']=[dict(name='项目资料',text='无关键词命中也带入原文。')]
        for cell in s['cells']:cell['grant']='initial'
        keys=list(rf.iq.MODULES)
        args=dict(action='geoRun',mode='analyse',depth='joint',keys=keys,calls=13,retrieval='off')
        with self.assertRaises(ValueError):rf.change(w,s,dict(args,calls=12))
        rf.change(w,s,args)
        jobs=s['cells'][-13:]
        last=jobs[-1]
        self.assertEqual(last['kind'],'geoSynthesis')
        self.assertTrue(all(x['model']==rf.pipe.FLASH and x['researchMax'] for x in jobs))
        self.assertEqual(w.direction_batch(s,jobs,jobs[0]),jobs[:-1:2])
        self.assertTrue(rf.blocked(s,last))
        for j in reversed(jobs[:-1:2]):
            key=j['slot']
            obj=dict(plans=[dict(key=key,hypothesis='核查同题',queries=[dict(op='read',code='E01')])])
            with patch.object(study,'ask',return_value=obj):w.merge(None,s,j,w.execute(s,j,{}))
            j['state']='done'
        self.assertTrue(rf.blocked(s,jobs[-2]))
        self.assertTrue(rf.blocked(s,jobs[5]))
        self.assertEqual([x['slot'] for x in w.direction_batch(s,jobs[1:-1:2],jobs[1])],['behavior','recall','evidence'])
        for j in jobs[1:-1:2]:
            self.assertFalse(rf.blocked(s,j))
            self.assertTrue(rf.blocked(s,last))
            obj=dict(notes=[dict(key=j['slot'],refs=['E01'],finding='选店',counter='待核',action='核对')])
            with patch.object(study,'ask',return_value=obj):w.merge(None,s,j,w.execute(s,j,{}))
            j['state']='done'
        self.assertFalse(s.get('researchRuns'))
        self.assertFalse(rf.blocked(s,last))
        out=dict(finding='同题存在分歧',counter='样本有限',action='先看原答',refs={k:['E01'] for k in keys})
        with patch.object(study,'ask',return_value=dict(out,refs=dict(out['refs'],roles=['E999']))):
            with self.assertRaises(ValueError):w.execute(s,last,{})
        last['state']='failed'
        s['status']='done'
        rf.change(w,s,dict(action='geoResume',run=last['run'],calls=1))
        j=s['cells'][-1]
        self.assertEqual(j['kind'],'geoSynthesis')
        with patch.object(study,'ask',return_value=out):w.merge(None,s,j,w.execute(s,j,{}))
        run=rf.latest(s,j['run'])
        self.assertEqual(run['synthesis']['refs'],out['refs'])
        self.assertEqual([r['key'] for r in run['notes']],keys)
        self.assertEqual(len(run['coverage']),6)
        self.assertEqual(set(run['coverage'][-1]['peers']),set(keys)-{'strategy'})
        self.assertEqual(run['coverage'][0]['peers'],{})
        self.assertTrue(all(c['documents'][0]['sent']==len(s['sourceCopies'][0]['text']) for c in run['coverage']))
        self.assertEqual(len(set(code for c in run['coverage'] for code in c["full"])),len(s["answers"]))
        old=study.dump(run)
        s['status']='done'
        refresh=dict(action='geoRun',run=j['run'],refreshKey='recall',calls=3)
        with self.assertRaises(ValueError):rf.change(w,s,dict(refresh,calls=2))
        rf.change(w,s,refresh)
        jobs=s['cells'][-3:]
        self.assertEqual([x['kind'] for x in jobs],['geoPlan','geoAnalyse','geoSynthesis'])
        for j,reply in zip(jobs,[
                dict(plans=[dict(key='recall',hypothesis='反证',queries=[dict(op='read',code='E01')])]),
                dict(notes=[dict(key='recall',refs=['E01'],finding='改选',counter='未确定',action='再查')]),out]):
            self.assertFalse(rf.blocked(s,j))
            with patch.object(study,'ask',return_value=reply):
                w.merge(None,s,j,w.execute(s,j,{}))
            j['state']='done'
        new=rf.latest(s,j['run'])
        self.assertEqual(new['parent'],run['id'])
        self.assertEqual(study.dump(run),old)
        self.assertEqual(new['team']['versions']['behavior'],run['id'])
        self.assertEqual(set(new['team']['review']),{'roles','special','strategy'})
        self.assertEqual(len(new['coverage'][1]['peers']),5)
        self.assertEqual(new['notes'][1]['finding'],'改选')
        self.assertEqual(new['notes'][-1],run['notes'][-1])
        s['brief']='已变化'
        with self.assertRaises(ValueError):rf.change(w,s,refresh)

    def test_platform_audit(self):
        from ..research import cooperation
        self.assertTrue(cooperation.audit([dict(finding='千问称“在这里更合适”',counter='',action='')],
             {'E01':dict(platform='DeepSeek',quote='在这里更合适')}))
