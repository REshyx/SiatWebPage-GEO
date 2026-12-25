"""HTTP regression cases use disposable fixtures only, never a deployed project."""
import http.client
import importlib.util
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import quote
from unittest.mock import patch

from .. import access, workspace


class AccountTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('access_fixture', Path(__file__).parents[2]/'geo-api.py')
        self.g = g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
        g.V6=False  # historical name-based ACL fixtures
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        g.PROJECTS = Path(tmp.name)/'projects'
        g.PROJECTS.mkdir()
        old = g.create_project('旧项目')
        context = patch.object(workspace, 'G', g)
        context.start()
        self.addCleanup(context.stop)
        with workspace.db() as c:
            c.executescript(workspace.SCHEMA)
        server = g.ThreadingHTTPServer(('127.0.0.1', 0), g.Handler)
        self.store = server.access = access.Access(Path(tmp.name)/'access.db')
        self.store.register([old])
        for who in ('admin', 'owner', 'member'):
            self.store.enroll(who, 'fixture-pass', who=='admin')
        self.port = server.server_port
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def test_project_v6(self):
        self.g.V6=True
        workspace.recover(self.g)
        who=self.login('owner')
        entry=self.call('v6/projects',who,dict(name='同名客户'))[0]['project']
        self.assertNotEqual(entry['name'],entry['id'])
        url='v6/projects/'+entry['id']+'/'
        s=self.call(url+'workspace',who)[0]['workspace']
        self.assertEqual(s['brand'],entry['name'])
        args=dict(action='manual',texts=['哪家比较好？'],models=s['models'][:1])
        self.assertEqual(self.call(url+'preview',who,args)[0]['calls'],1)
        self.call(url+'commands',who,dict(args,key='one',rev=s['rev']))
        self.call(url+'workspace',self.login('member'),status=403)
        self.assertEqual(self.call(url+'workspace',who)[0]['workspace']['estimate']['calls'],1)

    def test_delete_v6_project(self):
        self.g.V6 = True
        workspace.recover(self.g)
        self.store.shared = True
        admin, owner = self.login('admin'), self.login('owner')
        body = dict(name='同名项目')
        pid, other = [self.call('v6/projects', owner, body)[0]['project']['id'] for _ in range(2)]
        path = self.g.PROJECTS / pid
        url = 'v6/projects/' + pid + '/delete'
        confirm = dict(confirmName=body['name'])
        self.call(url, '', confirm, status=401)
        self.call(url, owner, confirm, status=403)
        self.call(url, self.login('member'), confirm, status=403)
        self.call(url, admin, confirm, status=403, origin='https://example.org')
        for name in (None, '', pid, '同名项目 '):
            self.call(url, admin, dict(confirmName=name), status=400)
        with workspace.db(True) as c:
            for state in workspace.ACTIVE:
                c.execute('UPDATE projects SET status=? WHERE id=?', (state, pid))
                c.commit()
                self.call(url, admin, confirm, status=409)
            c.execute("UPDATE projects SET status='ready' WHERE id=?", (pid,))
            c.execute("INSERT INTO commands VALUES(?, 'k', 'h', '{}')", (pid,))
            c.execute("INSERT INTO reports(id,project_id) VALUES('report',?)", (pid,))
        with patch.object(self.g, 'media_load', return_value=dict(items=[], films=[dict(status='running')])):
            self.call(url, admin, confirm, status=409)
        with patch.dict(self.g.project_requests, {pid: 1}):
            self.call(url, admin, confirm, status=409)
        with self.assertLogs('geo', level='ERROR'), patch.object(Path, 'rename', side_effect=OSError('fixture')):
            self.call(url, admin, confirm, status=500)
        self.assertTrue(path.is_dir())
        self.store.require(dict(name='admin', admin=True), pid)
        with workspace.db() as c:
            self.assertEqual(workspace.ps.load(c, pid)['displayName'], body['name'])
            self.assertEqual(c.execute('SELECT count(*) FROM reports WHERE project_id=?', (pid,)).fetchone()[0], 1)
        staged = path.with_name('.deleting-' + pid)
        path.rename(staged)
        self.g.recover_deletions(self.store)
        self.assertTrue(path.is_dir())
        with patch.object(self.g, 'purge_staged'):
            self.call(url, admin, confirm)
        self.assertTrue(staged.is_dir())
        self.g.recover_deletions(self.store)
        self.g.source_index_set(path, 'late.png', caption='late')
        self.assertFalse(staged.exists() or path.exists())
        self.call(url, admin, confirm, status=403)
        self.call('v6/projects/'+pid+'/workspace', owner, status=403)
        self.assertTrue((self.g.PROJECTS / other).is_dir())
        self.assertEqual(self.call('v6/projects/'+other+'/workspace', owner)[0]['workspace']['brand'], body['name'])
        with self.store.db() as c:
            self.assertEqual(c.execute("SELECT actor FROM history WHERE project=? AND action='delete'", (pid,)).fetchone()[0], 'admin')
        with workspace.db() as c:
            for table, in c.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                column = {'projects':'id', 'commands':'project'}.get(table, 'project_id')
                self.assertIsNone(c.execute(f'SELECT 1 FROM {table} WHERE {column}=?', (pid,)).fetchone(), table)

    def test_individual_project_can_be_private(self):
        self.store.shared=True
        admin=dict(name='admin',admin=True)
        user=dict(name='member',admin=False)
        body=dict(project='旧项目',action='visibility',rev=0,restricted=True)
        with self.assertRaises(access.Denied):
            self.store.update(user,body)
        self.store.update(admin,body)
        with self.assertRaises(access.Denied):
            self.store.require(user,'旧项目')
        with self.assertRaises(access.Denied):
            self.store.update(admin,body)
        self.store.update(admin,dict(body,rev=1,restricted=False))
        self.store.require(user,'旧项目')

    def call(self, path, cookie='', body=None, status=200, method=None, origin=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        try:
            headers = {'Cookie':cookie,'Content-Type':'application/json'}
            if origin:
                headers['Origin'] = origin
            conn.request(method or ('POST' if body is not None else 'GET'), quote('/'+path),
                         None if body is None else json.dumps(body), headers)
            r = conn.getresponse()
            raw = r.read()
            self.assertEqual(r.status, status, (path,raw[:200]))
            return json.loads(raw), r.getheader('Set-Cookie','')
        finally:
            conn.close()

    def login(self, who, password='fixture-pass'):
        data, cookie = self.call('auth/login', body=dict(name=who,password=password))
        self.assertEqual(data['user']['name'], who)
        for flag in ('Secure', 'HttpOnly', 'SameSite=Strict'):
            self.assertIn(flag,cookie)
        return cookie.split(';')[0]

    def test_chat_turn_recovery_http(self):
        import sys
        cookie=self.login('admin')
        base='projects/旧项目/'
        payload=dict(message='测试轮次',turnId='turn-123456789')
        headers={'Cookie':cookie,'Content-Type':'application/json'}
        with patch.object(self.g,'llm_available',return_value=True), \
             patch.dict(sys.modules,{self.g.__name__:self.g}), \
             patch.object(self.g,'run_model',return_value=dict(model='test',ok=True,reply='本轮回答')) as model:
            self.call(base+'chat',cookie,dict(payload,turnId='?'),status=400)
            conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
            try:
                conn.request('POST',quote('/'+base+'chat'),json.dumps(payload),headers)
                r=conn.getresponse()
                self.assertEqual(r.status,200)
                self.assertIn(b'event: done',r.read())
            finally:
                conn.close()
            model.assert_called_once()
        row=self.call(base+'chats',cookie)[0]['chats'][0]
        self.assertEqual(row['lastTurnId'],payload['turnId'])
        msg=self.call(base+'chats/'+row['id'],cookie)[0]['chat']['messages'][-1]
        self.assertEqual((msg['turnId'],msg['content']),(payload['turnId'],'本轮回答'))

    def test_account_admin(self):
        a, m = self.login('admin'), self.login('member')
        self.call('accounts',status=401)
        self.call('accounts',m,status=403)
        create = dict(action='create',name='新人',password='first-pass',admin=False)
        for action in ('create','reset','role','disable','enable'):
            self.call('accounts',m,dict(create,action=action),403)
        self.call('accounts',a,dict(create,name='invalid space'),400)
        self.call('accounts',a,dict(create,password='bad'),400)
        self.call('accounts',a,dict(create,admin='false'),400)
        self.call('accounts',a,create)
        self.call('accounts',a,create,409)
        rows = self.call('accounts',a)[0]['accounts']
        self.assertEqual(len(rows),4)
        self.assertEqual(set(rows[0]),{'name','admin','disabled','rev','owned'})
        first = self.login('新人','first-pass')
        self.call('accounts',a,dict(action='reset',name='新人',password='second-pass',rev=0))
        self.call('projects',first,status=401)
        self.call('auth/login',body=dict(name='新人',password='first-pass'),status=401)
        second = self.login('新人','second-pass')
        role = dict(action='role',admin=True,name='新人',rev=1)
        self.call('accounts',a,role)
        self.call('accounts',a,role,409)
        self.call('accounts',second,status=401)
        promoted = self.login('新人','second-pass')
        self.call('accounts',promoted)
        self.call('accounts',a,dict(role,admin=False,rev=2))
        self.call('accounts',promoted,status=401)
        self.call('accounts',self.login('新人','second-pass'),status=403)
        for action in ('disable','role','reset'):
            self.call('accounts',a,dict(create,action=action,name='admin',rev=0),403)
        with self.store.db() as c:
            history = list(c.execute("SELECT state FROM history WHERE action LIKE 'account.%'"))
            self.assertEqual(len(history),4)
            self.assertFalse(any('pass' in row[0] for row in history))

    def test_account_disable_preserves_projects(self):
        a, o = self.login('admin'), self.login('owner')
        self.call('projects',o,dict(name='保留'))
        cmd = dict(action='disable',name='owner',rev=0)
        self.call('accounts',a,cmd)
        self.call('projects',o,status=401)
        self.call('auth/login',body=dict(name='owner',password='fixture-pass'),status=403)
        data = self.call('projects',a)[0]
        self.assertNotIn('owner',data['users'])
        item = next(p for p in data['projects'] if p['id']=='保留')
        self.assertTrue(item['access']['ownerDisabled'])
        change = dict(action='save',project='旧项目',rev=0,owner='owner',members=[])
        self.call('membership',a,change,409)
        self.call('membership',a,dict(change,owner='member',members=['owner']),409)
        self.call('accounts',a,dict(cmd,action='enable',rev=1))
        self.call('projects',o,status=401)
        self.call('projects/保留',self.login('owner'))
        self.call('membership',a,change)

    def test_account_migration(self):
        import sqlite3
        path = self.store.path.with_name('legacy.db')
        with sqlite3.connect(path) as c:
            c.execute('CREATE TABLE users(name TEXT PRIMARY KEY, admin INTEGER, salt BLOB, verifier BLOB)')
            c.execute('INSERT INTO users VALUES(?,?,?,?)', ('old',1,b'salt',b'verifier'))
        c.close()
        access.Access(path)
        with access.Access(path).db() as c:
            self.assertEqual(tuple(c.execute('SELECT * FROM users').fetchone()),
                             ('old',1,b'salt',b'verifier',0,0))

    def test_read_only_agent_directory(self):
        self.call('agents', status=401)
        cookie = self.login('owner')
        data, _ = self.call('agents', cookie)
        by_id = {row['id']: row for row in data['agents']}
        self.assertIn('geoArt', by_id['reports.design']['jobs'])
        for row in by_id.values():
            self.assertEqual(set(row), {'id', 'name', 'version', 'revision', 'output', 'evaluation', 'jobs'})
        self.call('agents', cookie, body={}, status=404)

    def test_session(self):
        self.call('projects', status=401)
        self.call('projects', body=dict(name='no'), status=401)
        self.call('auth/login', body={}, status=403, origin='https://example.org')
        a = self.login('owner')
        b = self.login('owner')
        _, fresh = self.call('auth/password', a, dict(password='fixture-pass',newPassword='changed-password'))
        for old in (a,b):
            self.call('projects',old,status=401)
        self.assertFalse(self.store.enroll('owner','fixture-pass',True))
        self.call('auth/login',body=dict(name='owner',password='fixture-pass'),status=401)
        self.login('owner','changed-password')
        fresh = fresh.split(';')[0]
        self.call('auth/logout', fresh, {})
        self.call('projects', fresh, status=401)

    def test_team_session_requires_both_identities(self):
        office = self.g.office
        with workspace.db(True) as c:
            c.executescript(office.SCHEMA)
            ticket = office.issue(c,'researcher','reader',[])
            session = office.exchange(c,ticket,'original')
            self.assertEqual(office.identify(c,session+'original')['role'],'reader')
            with self.assertRaises(PermissionError):
                office.identify(c,session+'another')

    def test_shared_projects(self):
        a, o, m = map(self.login, ('admin','owner','member'))
        self.call('projects',o,dict(name='客户'))
        self.call('membership',m,dict(action='join',project='客户'))
        self.store.shared = True
        self.call('projects',status=401)
        self.call('projects/旧项目',status=401)
        self.call('projects/未登记',m,status=403)
        self.call('projects/旧项目',m)
        self.call('v6/projects/客户/workspace',m)
        self.call('projects/客户/chats',m,{})
        self.call('projects',o,dict(name='新项目'))
        self.call('accounts',a,dict(action='create',name='新人',password='fixture-pass'))
        new = self.login('新人')
        for cookie in (m,new):
            data = self.call('projects',cookie)[0]
            self.assertTrue(data['shared'])
            self.assertEqual({p['id'] for p in data['projects']}, {'旧项目','客户','新项目'})
            self.assertFalse(data['pending'])
            self.assertFalse(any(p['access']['manage'] for p in data['projects']))
            self.call('projects/新项目',cookie)
            self.call('accounts',cookie,status=403)
        change = dict(action='details',project='客户',owner='owner',group='研发',rev=1)
        self.call('membership',m,change,403)
        self.call('membership',o,dict(change,owner='member'),403)
        self.call('membership',o,dict(change,action='save',members=[]),409)
        self.call('membership',o,change)
        self.call('membership',a,change,409)
        self.call('membership',a,dict(change,project='旧项目',rev=0))
        self.call('accounts',a,dict(action='disable',name='新人',rev=0))
        self.call('projects/新项目',new,status=401)
        self.store.shared = False
        self.assertEqual(self.call('projects',m)[0]['pending'],['客户'])
        self.call('projects/客户',m,status=403)
        self.call('projects/旧项目',o)

    def test_membership(self):
        a, o, m = map(self.login, ('admin','owner','member'))
        self.assertEqual(len(self.call('projects',a)[0]['projects']),1)
        self.assertFalse(self.call('projects',m)[0]['projects'])
        self.call('projects/旧项目',o,status=403)
        self.call('projects',o,dict(name='客户'))
        for prefix in ('projects/客户','projects/客户/chats','projects/客户/sources/file',
                       'v6/projects/客户/workspace','v6/projects/客户/reports/id/pdf',
                       'v6/projects/客户/content/plans','v6/projects/客户/content/plans/sample/delivery',
                       'v6/projects/客户/content/file'):
            self.call(prefix,m,status=403)
        for endpoint in ('projects/客户/sources','projects/客户/chat','v6/projects/客户/commands'):
            self.call(endpoint,m,{},403)
        self.call('projects/客户/chats/test',m,method='DELETE',status=403)
        self.call('office',m,dict(action='read',context=dict(project='客户')),403)
        self.call('membership',m,dict(action='join',project='客户'))
        self.call('projects/客户',m,status=403)
        self.call('v6/projects/客户/content/plans',m,dict(action='save'),403)
        self.assertEqual(self.call('projects',m)[0]['pending'],['客户'])
        self.call('membership',m,dict(action='cancel',project='客户'))
        self.assertFalse(self.call('projects',m)[0]['pending'])
        self.call('membership',m,dict(action='join',project='客户'))
        change = dict(action='save', project='客户', owner='owner', group='研发', members=['member'], rev=3)
        self.call('membership',m,change,403)
        self.call('membership',o,dict(change,owner='admin'),403)
        self.call('membership',o,change)
        self.call('membership',a,change,409)
        self.call('v6/projects/客户/workspace',m)
        self.call('projects/客户/chats',m,{})
        self.call('membership',a,dict(change,rev=4,owner='admin',members=[]))
        for old in (o,m):
            self.call('projects/客户',old,status=403)
            self.call('v6/projects/客户/content/plans',old,status=403)
        self.store.register(self.g.list_projects())
        self.call('projects/客户',a)
