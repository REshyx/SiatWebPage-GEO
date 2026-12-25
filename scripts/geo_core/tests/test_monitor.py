"""No network. Frames, independent readings, immutability and one-way access."""
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from .. import workspace as w, monitor as m, study
from ..research import inquiry, research_agents
from .test_evidence_store import dataset


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.s=dataset()
        self.c=sqlite3.connect(':memory:')
        self.c.executescript(w.SCHEMA)
        self.addCleanup(self.c.close)
        for p in (patch.object(w,'G',SimpleNamespace(DEFAULT_PLATFORMS=['deepseek/test'])),
                  patch.object(w,'db',return_value=self.c)):
            p.start()
            self.addCleanup(p.stop)
        self.s['answers']['obs-0']['refs']=[dict(url='https://example.org/',title='取送',start=0,via='native',depth='cited')]
        self.stamp=inquiry.fingerprint(self.s)

    def make(self,**modes):
        count=m.plan(self.c,self.s,m.frame(self.s),'deepseek/test',modes)[0]['calls']
        w.change(self.c,None,self.s,dict(action='snapshotCreate',calls=count,confirmed=True,modes=modes))
        return m.history(self.c,self.s)[0]['id']

    def test_freeze(self):
        s=self.s
        n=len(s['cells'])
        fid=self.make()
        ref=m.reference(self.c,s,fid)
        self.assertEqual(ref['valid'],24)
        self.assertEqual(ref['cited'],1)
        self.assertEqual(ref['repeats'],1)
        self.assertEqual(ref['matchedPairs'],1)
        self.assertEqual(ref['choiceRoles'],{'待核':12})
        self.assertEqual(n,len(s['cells']))
        self.assertEqual(inquiry.fingerprint(s),self.stamp)
        r=m.read(self.c,s,fid)
        self.assertEqual([x['diff'] for x in r['rows'] if x['parent']],[[]])
        with self.assertRaises(FileNotFoundError):
            m.read(self.c,dict(s,id='other'),fid)
        w.change(self.c,None,s,dict(action='geoRun',mode='local',keys=['behavior'],snapshot=fid,calls=0))
        research=s['researchRuns'][0]
        self.assertEqual(research_agents.outline(s,research,['behavior'])['snapshot']['seal'],ref['seal'])
        s['answers']['obs-0']['sha']='x'
        with self.assertRaises(ValueError):
            m.reference(self.c,s,fid)
        self.assertEqual(m.read(self.c,s,fid),r)

    def test_readers(self):
        s=self.s
        old=study.digest(s['answers'])
        fid=self.make(source='sample',role='sample',claim='sample')
        with self.assertRaises(ValueError):
            m.reference(self.c,s,fid)
        for j in [x for x in s['cells'] if x['kind']==m.JOB]:
            label=dict(role='未提及',claim='明确陈述',source='支持')[j['reader']]
            out=dict(rows=[dict(code=k,label=label,quote='不存在的句子',sourceQuote='不存在') for k in j['keys']])
            with patch.object(study,'ask',return_value=out) as request:
                w.merge(self.c,s,j,w.execute(s,j,{}))
                request.assert_called_once()
                j['state']='done'
        self.assertEqual(study.digest(s['answers']),old)
        self.assertEqual(inquiry.fingerprint(s),self.stamp)
        f=m.read(self.c,s,fid)
        self.assertEqual(f['marks']['E01']['source']['label'],'证据不足')
        self.assertEqual(f['marks']['E01']['role']['label'],'待核')
        self.assertEqual(f['marks']['E01']['claim']['label'],'待核')
        self.assertEqual(m.plan(self.c,s,m.frame(s),'deepseek/test',{'source':'sample'})[0]['calls'],0)

    def test_limits(self):
        for args in [dict(calls=0,modes={'role':'sample'}),dict(calls=1,modes={'source':'sample'}),
                     dict(calls=0,modes={'bad':'all'}),dict(calls=0,modes={'role':'unknown'})]:
            with self.assertRaises(ValueError):
                w.change(self.c,None,self.s,dict(action='snapshotCreate',**args))
        self.assertFalse(m.history(self.c,self.s))

    def test_evidence_is_local(self):
        s=self.s
        s['ledger']=[dict(op='page',url='https://example.org/',excerpt='本店提供上门取送。')]
        r=m.frame(s)['rows'][0]
        val=dict(label='支持',sourceQuote='本店提供上门取送',quote='上门取送')
        self.assertEqual(m.normalize('source',r,val)['label'],'支持')
        self.assertEqual(m.normalize('source',r,dict(val,sourceQuote='虚构'))['label'],'证据不足')
        s['answers']['repeat']['searchMode']='unknown'
        self.assertEqual(m.frame(s)['rows'][-1]['diff'],['searchMode'])
