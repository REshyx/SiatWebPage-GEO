"""Exercise delivery with no provider calls or production data."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from .. import workspace as w
from ..reports import strategy_press as press
from .. import study
from .test_evidence_store import dataset


class Delivery(TestCase):
    def setUp(self):
        self.s=dataset()
        for obj,name,value in [(w,'G',SimpleNamespace(DEFAULT_PLATFORMS=['deepseek/test'])),
                               (press.folio,'available',lambda:True),(press.vl,'default',lambda g,s:'off')]:
            p=patch.object(obj,name,value)
            p.start()
            self.addCleanup(p.stop)

    def runbook(self,**kw):
        press.change(w,None,self.s,dict(dict(action='strategyBook',confirmed=True,calls=16),**kw))
        return list(self.s['pressDrafts'].values())[-1]

    def test_raw_only(self):
        s=self.s
        original=study.digest(s['answers'])
        d=self.runbook(draftOnly=True)
        self.assertEqual(len(d['rows']),25)
        self.assertFalse(d['version'] or d['frame'])
        self.assertEqual([j['kind'] for j in s['cells'][-16:]],['pressPlan']+['pressRead']*8+['pressProof']*4+['pressPolish']*2+['pressEdit'])
        self.assertEqual(s['grants'][-1]['reserved'],16)
        pres=deepcopy(s)
        press.present(pres)
        self.assertNotIn('pressDrafts',pres)
        self.assertEqual(pres['pressTopics'],8)
        self.assertEqual(study.digest(s['answers']),original)

    def test_snapshot_scope(self):
        frame=dict(rows=[dict(code='E01',qid='S1',kind='collect',platform='豆包',full=True,bound=[],diff=[],answer='完整内容')],marks={})
        before=deepcopy(frame)
        qs=[dict(op='monitor',mode='rows',qid='S1'),dict(op='monitor',mode='rows',qid='S3'),
            dict(op='questions',qid='S2'),dict(op='compare',code='E01'),dict(op='sql')]
        a=press.read_tools(self.s,{},dict(queries=qs),frame)
        self.assertIn('完整内容',a[0]['result'])
        self.assertEqual(a[1]['result'],'[]')
        self.assertIn('S2',a[2]['result'])
        self.assertIn('E01',a[3]['result'])
        self.assertIn('error',a[4])
        self.assertEqual(before,frame)
        self.assertIn('error',press.read_tools(self.s,{},dict(queries=qs[:1]),None)[0])

    def test_approval_and_budget(self):
        with self.assertRaises(ValueError):
            self.runbook(calls=13)
        with self.assertRaises(ValueError):
            self.runbook(confirmed=False)
        self.assertEqual(self.s['grants'],[])

    def test_local_new_edition_and_stale_rejection(self):
        d=self.runbook(draftOnly=True)
        d.update(editor=dict(title='原稿'),chapters={k:{} for k in d['topics']})
        edition=self.runbook(action='pressPublish',draft=d['id'],edits=dict(title='校订'),calls=0)
        self.assertEqual(d['editor']['title'],'原稿')
        self.assertEqual(edition['parent'],d['id'])
        self.assertEqual(self.s['cells'][-1]['kind'],'pressPrint')
        self.assertTrue(self.s['cells'][-1]['local'])
        self.assertEqual(len(self.s['grants']),1)
        with self.assertRaises(ValueError):
            self.runbook(action='pressPublish',draft=d['id'],edits=dict(title='越界〔E888〕'),calls=0)
        self.s['answers']['obs-0']['answer']='数据已换'
        with self.assertRaises(ValueError):
            self.runbook(action='pressPublish',draft=d['id'],calls=0)

    def test_role_and_citation_conflicts(self):
        e=press.editorial
        rows=[dict(code='E0'+str(i),qid='S1',kind='collect',question='如何选择？',role=role,
                   model='甲乙'[i-1],cited=count) for i,role,count in [(1,'候选',2),(2,'明确推荐',0)]]
        text=e.role_review('品牌在比较题中只作备选〔E01〕〔E02〕，包装还需确认。','品牌',{x['code']:x for x in rows})
        self.assertIn('明确推荐',text)
        self.assertIn('包装还需确认',text)
        self.assertNotIn('只作备选',text)
        self.assertIn('甲 2 个',e.citation_summary('据〔E01〕。三份回答均未附正式引用。',rows))
        quote=e.customer_action(dict(title='品质',finding='据〔E01〕',action='客服回复“保证赔付”。'),rows)
        self.assertIn('如何选择',quote)
        self.assertFalse(e.screen(quote))

    def test_proof_gate(self):
        d=self.runbook()
        with self.assertRaises(ValueError):
            press.editorial.gate(d)
        d.update(chapters={t:dict(title=t,lead=t+'问题',action=t+'方案',test=t+'验证') for t in d['topics']})
        for k,ch in d['chapters'].items():
            d['proofs'][k]=dict(after=study.digest(ch))
            d['finalized'][k]=study.digest(ch)
        press.editorial.gate(d)
        ch['action']='改动'
        with self.assertRaises(ValueError):
            press.editorial.gate(d)

    def test_candidate_order_and_exclusion(self):
        base=dict(module='strategy',state='已完成',cards=[{}],at='2',summary='汇总',refs={})
        board=dict(versions=dict(a=dict(base,at='1'),b=base,c=dict(base,rejected=True)),heads=dict(strategy='a'))
        e=press.editorial
        with patch.object(e.bb,'raw_keys',return_value={}),patch.object(e.bb,'invalid',return_value=False),patch.object(e.bb,'impact',return_value=False):
            self.assertEqual([v['id'] for v in e.options(dict(blackboard=board))[0]],['a','b'])
            board['versions']['a']['state']='待复核'
            self.assertEqual([v['id'] for v in e.options(dict(blackboard=board))[0]],['b'])
            board['versions']['b']['refs']['brand']='missing'
            self.assertEqual(e.options(dict(blackboard=board))[0],[])

    def test_only_unchanged_automatic_work_is_reused(self):
        d=self.runbook()
        d['plan']=dict(queries=[])
        d['manual']=True
        self.assertNotIn('reused',self.runbook())
        d['manual']=False
        self.assertNotIn('reused',self.runbook(focus='另一场景'))
        self.assertEqual(self.runbook()['reused'],d['id'])

    def test_sensitivity_uses_open_valid_answers(self):
        f=press.editorial.sensitivity
        rows=[dict(kind='collect',scope='开放选购',valid=True,full=True,question=q,qid='S'+str(i),
                   role='明确推荐' if i%2 else '候选') for i,q in enumerate(['本地品牌','本地产品','选哪个','什么款','哪款好'])]
        rows+= [dict(rows[0],kind='repeat'),dict(rows[1],scope='点名回答'),dict(rows[0],valid=False)]
        result=f('本地甲',dict(rows=rows))
        self.assertIn('2 份可判定',result)
        self.assertIn('剩余 3 份中有 1 份',result)

    def test_reserve_repairs_only_missing_work(self):
        d=self.runbook(calls=18,repair=True)
        jobs=[j for j in self.s['cells'] if j['kind']=='pressEdit']
        self.assertEqual(len(jobs),3)
        self.assertTrue(press.route(self.s,jobs[0]))
        self.assertEqual(jobs[0]['kind'],'pressProof')
        d['proofs']={t:{} for t in d['topics']}
        self.assertTrue(press.route(self.s,jobs[1]))
        self.assertEqual(jobs[1]['kind'],'pressPolish')
        d['editor']=dict(title='已完成')
        self.assertFalse(press.route(self.s,jobs[2]))
        self.assertEqual(jobs[2]['state'],'skipped')
