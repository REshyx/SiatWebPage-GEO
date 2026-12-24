"""V6 acceptance tests. External providers replaced by deterministic responses."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from . import workspace as w


class Project(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(setattr,w,'G',w.G)
        self.sent=[]
        def ask(model,q,mode,cfg):
            self.sent.append([model,q,cfg])
            return dict(answer='原文 '+q,native='fixture',trace=[dict(ok=True)])
        self.g=SimpleNamespace(V6=True,PROJECTS=Path(temp.name)/'projects',RESEARCH_MAX_RUNS=40,
            DEFAULT_PLATFORMS=['qwen/q','ark/a','deepseek/d'],jsonl_rows=lambda _:[],list_sources=lambda _:[],
            research_native=ask,research_citations=lambda a,r:[])
        stub=patch.object(w,'kick')
        stub.start()
        self.addCleanup(stub.stop)
        w.recover(self.g)
        self.p=self.create()
        self.models=self.g.DEFAULT_PLATFORMS[:1]

    def create(self):
        p=self.g.PROJECTS/w.uid('p')
        p.mkdir(parents=True)
        (p/'meta.json').write_text('{}')
        w.ps.create(w,p,'同名')
        return p

    def read(self):
        with w.db() as c:
            return w.get(c,self.p.name)

    def cmd(self,action,**kw):
        return w.command(self.p,dict(dict(action=action,rev=self.read()['rev'],key=w.uid('key')),**kw))

    def start(self):
        e=w.view(self.p,'')['workspace']['estimate']
        return dict(manifest=e['manifest'],confirmed=True,calls=e['calls'],seal=e['seal'])

    def one(self):
        self.cmd('manual',texts=['附近哪家店好？'],models=self.models)
        self.cmd('start',**self.start())
        w.drain(self.p.name)

    def test_chain(self):
        q=dict(texts=['哪家店比较可靠？'],models=self.models)
        self.assertEqual(w.ps.preview(w,self.read(),dict(q,action='manual'))['calls'],1)
        self.cmd('manual',**q)
        args=self.start()
        self.assertEqual(self.sent,[])
        with self.assertRaises(ValueError):
            self.cmd('start',**dict(args,calls=2))
        self.assertEqual(self.cmd('start',**args),self.cmd('start',**args))
        w.drain(self.p.name)
        a=self.read()
        self.assertEqual(len(a['answers']),1,a['cells'])
        self.assertEqual(len(self.sent),1)
        self.cmd('countEvidence',ids=list(a['answers']))
        self.one()
        self.cmd('countEvidence',ids=list(self.read()['answers']))
        self.assertEqual([r['first'] for r in self.read()['counts']],[1,2])
        self.assertFalse(w.view(self.create(),'')['workspace']['answers'])
        self.assertTrue(w.chat(self.p))
        with w.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM tasks").fetchone()[0],2)
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='stages'").fetchone())

