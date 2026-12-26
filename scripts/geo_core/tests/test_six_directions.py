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
        for j in reversed(jobs[1:-1:2]):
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
