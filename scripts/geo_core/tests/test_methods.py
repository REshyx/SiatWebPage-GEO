"""Project-local experiments. No network or provider keys needed."""
from pathlib import Path
import sqlite3
from unittest import TestCase,skipUnless
from unittest.mock import patch
from ..research import methods as m
from .. import workspace as w
from ..research import isolation

SQL="SELECT DISTINCT id FROM rows WHERE valid=1 AND label IN ('R','P')"
PY='result = [r["id"] for r in rows if r["valid"] == 1 and r["label"] in ("R","P")]'


@skipUnless(Path('/usr/bin/bwrap').exists(),'requires the production isolation worker')
class IsolationTests(TestCase):
    def test_queries(self):
        data=m.sample(31)
        for k,src in [('sql',SQL),('python',PY)]:
            self.assertTrue(m.compare(dict(kind=k,content=src),data)['ok'])
        self.assertEqual(isolation.run('sql','select count(*) as n from rows',data),[{'n':len(data)}])

    def test_cannot_write_or_read_files(self):
        for src in ['drop table rows','pragma database_list',"attach ':memory:' as t",'select * from sqlite_master',
                    'select 1; select 2','select randomblob(100)','select * from rows a, rows b']:
            with self.assertRaises(ValueError):
                isolation.run('sql',src,m.sample(45))

    def test_language(self):
        for src in ['import os','result=[open("x") for r in rows]','result=[r.values() for r in rows]',
                    'result=[r.__class__ for r in rows]','while True: pass','result = [1]*1000']:
            with self.assertRaises(ValueError):
                isolation.run('python',src,m.sample(42))

    def test_broken_counter_matches_archive_not_holdout(self):
        pack=dict(data=[dict(m.sample(42)[0],valid=1,label='M')],use='describe',groups={'holdout':m.sample(24)})
        d=dict(kind='sql',target='count',content=SQL.replace(",'P'",''))
        r=m.tool_test(d,pack,False)
        self.assertTrue(r['cite'])
        self.assertFalse(r['passed'])
        self.assertIn('X0',r['checks'][0]['miss'])
        for use in ('rank','cause'):
            r=m.tool_test(dict(d,content=SQL),dict(pack,use=use),False)
            self.assertTrue(r['passed'])
            self.assertFalse(r['cite'])


class LifecycleTests(TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        self.c.executescript(w.SCHEMA)
        self.s=dict(project='p',brand='A',id='S',models=['model'],grants=[],cells=[],answers={},manifests=[],status='done')
        self.m=m.ledger(self.s)
        self.d=dict(kind='sql',target='count',content=SQL,title='count',gap='count')
        for i in range(2):
            self.cmd('methodSave',**self.d)
            self.m['runs'].append(dict(stamp=m.fingerprint(self.s),version='V'+str(i+1),trial=False,passed=True))

    def cmd(self,a,**kw):
        return w.change(self.c,None,self.s,dict(action=a,**kw))

    def trial(self,v):
        self.cmd('methodTrial',id=v,limit=2,hours=1)

    def test_deny_failure_and_rollback(self):
        self.trial('V1')
        self.trial('V2')
        m.finish(self.s,dict(version='V2',trial=True),dict(passed=False))
        self.assertEqual(self.m['active']['count'],'V1')
        with self.assertRaises(ValueError):
            self.trial('V2')
        self.cmd('methodStop',id='V1')
        with self.assertRaises(ValueError):
            self.cmd('methodApply',id='V1')
        self.assertFalse(self.m['active'])

    def test_failed_current_or_changed(self):
        self.m['runs'][-1]['passed']=False
        with self.assertRaises(ValueError):
            self.trial('V2')
        self.s['brand']='B'
        with self.assertRaises(ValueError):
            self.trial('V1')

    def test_no_inherited_validation(self):
        self.cmd('methodSave',parent='V1',**self.d)
        with self.assertRaises(ValueError):
            self.trial('V3')
        self.m['versions'][0]['spec']['title']='changed'
        with self.assertRaises(ValueError):
            self.trial('V1')

    def test_project_and_stage_notes(self):
        for layer in ('委托','项目'):
            self.cmd('methodNote',text='核对主体',tags='洗护',layer=layer,enable=True)
        w.save(self.c,self.s,'memory')
        self.assertEqual(len(m.record_read(self.c,self.s,'洗护')),2)
        self.assertEqual(len(m.recall(self.c,dict(self.s,id='other'),'洗护')),1)
        self.assertFalse(m.recall(self.c,dict(self.s,project='other'),'洗护'))
        self.cmd('methodMute',id='M1',enable=False)
        self.cmd('methodNote',parent='M2',text='更新',tags='新词',layer='项目',enable=True)
        w.save(self.c,self.s,'changed')
        self.assertFalse(m.recall(self.c,self.s,'洗护'))
        self.assertEqual(m.recall(self.c,self.s,'新词')[0]['text'],'更新')

    def test_role_holdout_and_scoring(self):
        self.m['cases']=[dict(status='confirmed',source='one',question='q',excerpt='x',id='E1',expected='提及',group='q')]
        used=set()
        for i in m.FAMILIES:
            p=m.role_pack(self.c,self.s,self.m,False)
            self.assertNotIn(p['family'],used)
            used.add(p['family'])
            self.m['runs'].append(dict(family=p['family']))
            w.save(self.c,self.s,'eval')
        with self.assertRaises(ValueError):
            m.role_pack(self.c,self.s,self.m,False)
        correct={x['id']:[x['expect'],'why'] for x in p['data']}
        r=m.score(dict(pack=p,baseline=correct,candidate=dict(correct,E1=['推荐','why'])))
        self.assertEqual(r['regression'],1)
        self.assertFalse(r['passed'])
        with patch.object(m,'ask',return_value=dict(rows=[[k,*v] for k,v in correct.items()])) as model:
            m.role_result(None,dict(model='model'),dict(pack=p),dict(content='prompt'),{})
            self.assertNotIn('"expect"',model.call_args.args[2])

    def test_fail_closed(self):
        with patch('subprocess.run',side_effect=OSError('missing')):
            with self.assertRaises(ValueError):
                isolation.run('sql',SQL,[])
