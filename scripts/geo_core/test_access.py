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

from . import access, workspace


class AccountTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('access_fixture', Path(__file__).parents[1]/'geo-api.py')
        self.g = g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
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

    def test_membership(self):
        a, o, m = map(self.login, ('admin','owner','member'))
        self.assertEqual(len(self.call('projects',a)[0]['projects']),1)
        self.assertFalse(self.call('projects',m)[0]['projects'])
        self.call('projects/旧项目',o,status=403)
        self.call('projects',o,dict(name='客户'))
        for prefix in ('projects/客户','projects/客户/chats','projects/客户/sources/file',
                       'v3/projects/客户/workspace','v3/projects/客户/reports/id/pdf',
                       'v3/projects/客户/content/file'):
            self.call(prefix,m,status=403)
        for endpoint in ('projects/客户/sources','projects/客户/chat','v3/projects/客户/commands'):
            self.call(endpoint,m,{},403)
        self.call('projects/客户/chats/test',m,method='DELETE',status=403)
        self.call('office',m,dict(action='read',context=dict(project='客户')),403)
        self.call('membership',m,dict(action='join',project='客户'))
        self.call('projects/客户',m,status=403)
        self.assertEqual(self.call('projects',m)[0]['pending'],['客户'])
        self.call('membership',m,dict(action='cancel',project='客户'))
        self.assertFalse(self.call('projects',m)[0]['pending'])
        self.call('membership',m,dict(action='join',project='客户'))
        change = dict(action='save', project='客户', owner='owner', group='研发', members=['member'], rev=3)
        self.call('membership',m,change,403)
        self.call('membership',o,dict(change,owner='admin'),403)
        self.call('membership',o,change)
        self.call('membership',a,change,409)
        self.call('v3/projects/客户/workspace',m)
        self.call('projects/客户/chats',m,{})
        self.call('membership',a,dict(change,rev=4,owner='admin',members=[]))
        for old in (o,m):
            self.call('projects/客户',old,status=403)
        self.store.register(self.g.list_projects())
        self.call('projects/客户',a)
