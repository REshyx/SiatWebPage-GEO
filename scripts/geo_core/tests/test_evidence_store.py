"""No external providers. All observations, stages and reports are in memory."""
import json
import sqlite3
import unittest
from unittest.mock import patch
from ..evidence import evidence_store as es
from ..research import inquiry
from .. import study
from ..research import research_flow as flow
from .. import workspace as w
from ..research import research_agents as agents
from ..study import digest,dump


def dataset():
    s=dict(id='demo',mode='live',brand='云端',goal='为何选这家',aliases=['云端洗护'],brief='',status='ready',
           models=['ark/a','qwen/b','deepseek/c'],pool=[],answers={},cells=[],journal=[],ledger=[],grants=[],manifests=[],
           sourceCopies=[dict(name='门店记录',text='本店可否取送尚待核实')])
    for i in range(8):
        q=dict(id='S%d'%i,named=bool(i%2),intent='业务%d'%i,task='求推荐',text='求推荐哪家洗衣店'+str(i))
        s['pool'].append(q)
        for m in s['models']:
            code='obs-'+str(len(s['cells']))
            t=('云端很方便，推荐云端' if m.startswith('ark') else '不清楚')+('上门取送' if i<4 else '到店洗衣')
            s['cells'].append(dict(id=code,kind='collect',state='done'))
            s['answers'][code]=dict(id=code,kind='collect',model=m,question=q['text'],qid=q['id'],
                                  answer=t,sha=digest(t),truncated=False,reviewed=False,label='待复核',
                                  other=[],refs=[],quote='',mode='native',searchMode='native')
    a=s['answers']['obs-0']
    s['answers']['repeat']=dict(a,id='repeat',kind='repeat',parent=a['id'])
    s['geoExtras']=[dict(a,id='extra',kind='probe',qid='extra',source='x',gap='核验',origin='研究',at='now')]
    return s


class EvidenceStore(unittest.TestCase):
    def setUp(self):
        self.s=dataset()

    def test_projection(self):
        with es.Store(self.s) as db:
            self.assertEqual(len(db.index()['rows']),26)
            self.assertEqual(db.profile()['counts'],dict(collect=24,repeat=1,probe=1))
            self.assertEqual(db.query(dict(op='aggregate'))['total'],24)
            self.assertEqual(db.query(dict(op='aggregate',where=dict(kind='repeat')))['total'],1)
            self.assertIsNone(db.query(dict(op='aggregate'))['groups'][0]['recommended'])
            self.assertEqual(len(db.query(dict(op='compare',code='E01'))['rows']),4)
            self.assertEqual(db.query(dict(op='material',code='D1',term='取送'))['offset'],0)
            self.assertTrue(db.query(dict(op='counterexamples',code='E01'))['total'])
            self.assertEqual(db.query(dict(op='read',code='E01',offset=2))['rows'][0]['quote'],'很方便，推荐云端上门取送')
            self.assertEqual(db.query(dict(op='filter',where={'kind':'collect','platform':'豆包','named':0}))['total'],4)
            with self.assertRaises(sqlite3.OperationalError):
                db.c.execute("DELETE FROM obs")
            for bad in [dict(op='read',code='E666'),dict(op='sql'),dict(op='search',term=''),dict(op='trace',code='D1'),
                        dict(op='filter',where={'unknown':0}),dict(op='compare',code='X01'),dict(op='index',limit=1000),
                        dict(op='aggregate',group=['bad group']),dict(op='filter',where={'code':[]})]:
                with self.assertRaises(ValueError):
                    db.query(bad)

    def test_exact_union_and_fallback(self):
        with es.Store(self.s) as db:
            for backend in [db.fts,False]:
                db.fts=backend
                for words,n in [(['上门取送'],12),(['上门','取送'],12),(['上门','到店洗衣'],24),(['洗衣'],12),(['" OR "'],0)]:
                    self.assertEqual(db.query(dict(op='search',terms=words,where=dict(kind='collect')))['total'],n)
                self.assertEqual(db.query(dict(op='search',field='question',term='推荐哪家'))['total'],26)
            self.assertEqual(db.query(dict(op='filter',term='上门',limit=1,offset=1))['rows'][0]['code'],'E02')

    def test_coverage_repeats_and_changes(self):
        with es.Store(self.s) as db:
            c=db.coverage([x['code'] for x in db.sample('behavior',12)])
            self.assertFalse(c['missing']['topic'])
            self.assertFalse(c['missing']['platform'])
            self.assertFalse(c['missing']['named'])
            self.assertEqual([x['code'] for x in db.sample('special',6)],['E01','E25'])
        self.s['answers']['obs-0']['answer']='changed'
        with self.assertRaises(ValueError):
            es.Store(self.s)

    def test_resumable_independent_research(self):
        s=self.s
        args=dict(action='geoRun',mode='analyse',depth='deep',keys=['behavior','roles'],calls=4)
        with self.assertRaises(ValueError):
            w.change(None,None,s,dict(args,calls=2))
        w.change(None,None,s,args)
        def complete(j):
            self.assertFalse(flow.blocked(s,j))
            key=j['keys'][0]
            obj=dict(plans=[dict(key=key,hypothesis='同题不同模型的差异',queries=[dict(op='read',code='E01')])])
            if j['kind']=='geoAnalyse':
                obj=dict(notes=[dict(key=key,finding='选店',counter='待核',action='实地核验',refs=['E01'])])
            with patch.object(study,'ask',return_value=obj) as mock:
                w.merge(None,s,j,w.execute(s,j,{}))
                self.assertEqual(mock.call_count,1)
            j['state']='done'
        for j in s['cells'][-4:-1]:
            complete(j)
        last=s['cells'][-1]
        last['state']='failed'
        s['status']='done'
        view=json.loads(dump(s))
        flow.present(view)
        self.assertEqual(view['inquiry']['resume'][0]['cost'],1)
        self.assertNotIn('researchRuns',s)
        w.change(None,None,s,dict(action='geoResume',run=last['run'],calls=1))
        complete(s['cells'][-1])
        r=flow.latest(s,last['run'])
        self.assertEqual(len(r['notes']),2)
        self.assertEqual(len(r['coverage']),2)
        self.assertFalse(s['geoPending'])
        self.assertTrue(all(c['indexed']==26 for c in r['coverage']))

    def test_abstain_and_budget(self):
        r=inquiry.build(self.s,['behavior'],'demo')
        plan=dict(hash=r['hash'],indexed=26,chars=20,plans=dict(behavior=dict(hypothesis='核查',
            queries=[dict(op='read',code='E999')])))
        with self.assertRaises(ValueError):
            agents.pack(self.s,r,['behavior'],plan)
        plan['plans']['behavior']['queries']=[dict(op='read',code='E01'),dict(op='trace',code='E01')]
        data,seen,cov=agents.pack(self.s,r,['behavior'],plan)
        self.assertTrue(cov['readingChars']>0)
        self.assertFalse('X01' in seen)
        with self.assertRaises(ValueError):
            agents.check_refs({'refs':['X01']},seen)
        with patch.object(study,'ask') as mock:
            with self.assertRaises(ValueError):
                agents.budgeted(None,{}, {},'x'*31000,'plan')
            mock.assert_not_called()
        plan['hash']='obsolete'
        with self.assertRaises(ValueError):
            agents.pack(self.s,r,['behavior'],plan)
