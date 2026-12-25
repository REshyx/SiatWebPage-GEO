"""Office authorization, transfer and budget invariants. No real provider or project I/O."""
import json
import sqlite3
import os
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from .. import office as o, workspace as w


class OfficeTest(TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript(w.SCHEMA+o.SCHEMA)
        self.addCleanup(setattr,w,'G',w.G)
        w.G=SimpleNamespace(DEFAULT_PLATFORMS=['a','b','c'],project_dir=lambda x:x)
        self.s=o.empty()
        self.u=dict(id='A',name='test',role='admin',projects=['p'])
        self.scope=dict(industry='洗衣',area='郑州',seed='样本',public=True)
        self.grant=dict(area='郑州',industry='洗衣',seeds=['样本'],calls=3,each=3,fen=0,hours=2)
        self.env=patch.dict(os.environ,{'GEO_TEAM_MAX_REQUEST_FEN':'','GEO_V3_EXEC':'on'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def act(self,op,**b):
        return o.change(self.db,self.s,self.u,dict(action=op,**b))

    def topic(self,name='验证',**kw):
        k=self.act('propose',question=name,**self.scope,**kw)
        self.act('queue',id=k)
        return self.s['topics'][-1]

    def finished(self):
        t=self.topic()
        self.act('grant',**self.grant)
        self.act('resume')
        for i in range(2):
            _,j=o.claim(self.s)
            j.update(state='done',result=dict(items=['样本客服电话','样本设备'+str(i)]))
        o.complete(t)
        self.act('publish',id=t['id'],reviewed=True,selected=['样本客服电话'])
        return t

    def test_sessions(self):
        token=o.issue(self.db,'a','admin',['p'])
        session=o.exchange(self.db,token)
        self.assertEqual(o.identify(self.db,session)['role'],'admin')
        for wrong in [token,session,'']:
            with self.assertRaises(PermissionError):
                o.exchange(self.db,wrong)
        o.issue(self.db,'a','reader',[])
        with self.assertRaises(PermissionError):
            o.identify(self.db,session)

    def test_pause_and_whole_group(self):
        first=self.topic()
        self.topic('第二组')
        self.act('grant',**self.grant)
        self.assertIsNone(o.claim(self.s))
        self.act('resume')
        _,j=o.claim(self.s)
        self.assertEqual(o.counters(self.s)['calls'],2)
        self.act('pause')
        j['state']='done'
        self.assertIsNone(o.claim(self.s))
        self.act('resume')
        _,nextj=o.claim(self.s)
        self.assertNotEqual(j['id'],nextj['id'])
        self.assertIsNone(o.claim(self.s))
        self.assertIn('不足整组',o.reason(self.s,self.s['topics'][1]))
        self.act('hold',id=first['id'])
        with self.assertRaises(ValueError):
            self.act('grant',**dict(self.grant,calls=1,each=1))

    def test_no_fee_bound(self):
        self.topic(kind='compare')
        self.act('grant',**dict(self.grant,fen=50,paid=True))
        self.act('resume')
        self.assertIsNone(o.claim(self.s))
        self.assertFalse(o.counters(self.s)['calls'])

    def test_fee_hold_and_chain(self):
        os.environ['GEO_TEAM_MAX_REQUEST_FEN']='7'
        t=self.topic(kind='suggest')
        self.act('grant',**dict(self.grant,calls=5,fen=27,paid=True,auto=True))
        self.act('resume')
        _,j=o.claim(self.s)
        j.update(state='done',result=dict(question='送洗选哪家？',why='同题对照'))
        o.complete(t)
        o.next_study(self.s,t)
        self.assertIsNone(o.claim(self.s))
        self.act('grant',**dict(self.grant,calls=5,fen=28,paid=True,auto=True))
        self.assertEqual(o.claim(self.s)[0]['kind'],'compare')
        self.assertEqual(o.counters(self.s)['fen'],28)
        os.environ['GEO_TEAM_MAX_REQUEST_FEN']='8'
        self.assertIsNone(o.claim(self.s))

    def test_sales_isolation(self):
        t=self.finished()
        seal=o.digest(t)
        lid=self.act('nominate',id=t['id'],brand='样本',goal='客服是否可达')
        self.act('sale',id=lid,note='内部保留',status='成交待交接')
        self.act('draft',id=lid)
        self.assertEqual(seal,o.digest(t))
        self.assertNotIn('内部保留',str(self.s['drafts']))
        for role in ('reader','research'):
            x=o.view(self.db,json.loads(o.dump(self.s)),dict(self.u,role=role),None)
            self.assertNotIn('内部保留',str(x))
        self.assertNotIn('设备',str(o.view(self.db,self.s,dict(self.u,role='sales'),None)))
        self.act('withdraw',id=t['id'])
        self.assertFalse(o.view(self.db,self.s,self.u,None)['drafts'])

    def test_acl(self):
        for role,op in [('sales','queue'),('research','sale'),('reader','propose'),('research','grant'),('sales','publish')]:
            with self.assertRaises(PermissionError):
                o.change(self.db,self.s,dict(self.u,role=role),dict(action=op))

    def test_context(self):
        t=self.finished()
        for stage in ('a','b'):
            w.save(self.db,dict(id=stage,project='p',brand=stage),'test')
        with patch.object(w,'marker',return_value='p'):
            self.act('attach',project='P',stage='a',id=t['id'])
            for stage,n in [('a',1),('b',0)]:
                out=o.view(self.db,self.s,self.u,dict(project='P',stage=stage))
                self.assertEqual(len(out['context']['refs']),n)
        with patch.object(w,'marker',return_value='q'):
            with self.assertRaises(PermissionError):
                o.view(self.db,self.s,self.u,dict(project='P',stage='a'))

    def test_idempotency(self):
        b=dict(self.scope,action='propose',rev=0,key='key')
        for i in range(2):
            o.command(self.db,self.u,b)
        self.assertEqual(len(o.load(self.db)['topics']),1)
        for changed in [dict(b,area='杭州'),dict(b,key='other')]:
            with self.assertRaises(ValueError):
                o.command(self.db,self.u,changed)
