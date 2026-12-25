"""Workspace identities and project access. Never include this database in project exports."""
import hashlib
import json
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from http.cookies import CookieError, SimpleCookie

COOKIE = '__Secure-geoWorkspace'
TTL = 12 * 3600
HASH_SLOTS = threading.BoundedSemaphore(3)
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    name TEXT PRIMARY KEY, admin INTEGER NOT NULL, salt BLOB NOT NULL, verifier BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
    token BLOB PRIMARY KEY, name TEXT NOT NULL REFERENCES users, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS failures(name TEXT, at INTEGER);
CREATE TABLE IF NOT EXISTS projects(
    name TEXT PRIMARY KEY, owner TEXT REFERENCES users, label TEXT NOT NULL DEFAULT '',
    members TEXT NOT NULL DEFAULT '[]', pending TEXT NOT NULL DEFAULT '[]', rev INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS history(
    at INTEGER, actor TEXT, project TEXT, action TEXT, state TEXT);
"""


class Denied(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def password_hash(password, salt):
    with HASH_SLOTS:
        return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=64*1024**2)


def cookie(headers):
    try:
        raw = SimpleCookie(headers.get('Cookie', ''))[COOKIE].value
        return hashlib.sha256(raw.encode()).digest()
    except (CookieError, KeyError):
        return b''


def session_cookie(token):
    return (f'{COOKIE}={token}; Path=/geo/api/; Max-Age={TTL if token else 0}; '
            'Secure; HttpOnly; SameSite=Strict')


def manager(user, row):
    return user['admin'] or user['name'] == row['owner']


def decode(row):
    return dict(owner=row['owner'] or '', group=row['label'], members=json.loads(row['members']),
                pending=json.loads(row['pending']), rev=row['rev'],restricted=bool(row['restricted']))


class Access:
    def __init__(self, path, *, shared=False):
        self.path = path
        self.shared = shared
        path.touch(mode=0o600, exist_ok=True)
        with self.db() as c:
            c.executescript(SCHEMA)
        with self.db(True) as c:
            columns = {r['name'] for r in c.execute('PRAGMA table_info(users)')}
            if 'restricted' not in {r['name'] for r in c.execute('pragma table_info(projects)')}:
                c.execute("ALTER TABLE projects ADD COLUMN restricted INTEGER NOT NULL DEFAULT 0")
            for column in ('disabled', 'rev'):
                if column not in columns:
                    c.execute(f'ALTER TABLE users ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0')

    @contextmanager
    def db(self, write=False):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            c.execute('PRAGMA foreign_keys=ON')
            with c:
                if write:
                    c.execute('BEGIN IMMEDIATE')
                yield c
        finally:
            c.close()

    def enroll(self, name, password, admin=False):
        """Host-only provisioning. Re-running must never reset a changed password."""
        salt = secrets.token_bytes(16)
        hashed = password_hash(password, salt)
        with self.db(True) as c:
            return c.execute('INSERT OR IGNORE INTO users(name,admin,salt,verifier) VALUES(?,?,?,?)',
                             (name, int(admin), salt, hashed)).rowcount

    def register(self, projects):
        with self.db(True) as c:
            c.executemany('INSERT OR IGNORE INTO projects(name) VALUES(?)',
                          [(p['id'],) for p in projects])

    def create(self, user, create_project, name):
        with self.db(True) as c:
            meta = create_project(name)
            c.execute('INSERT INTO projects(name,owner) VALUES(?,?)', (meta['id'], user['name']))
            self.audit(c, user, meta['id'], 'create', dict(owner=user['name']))
            return meta

    def identity(self, key):
        if not key:
            return None
        with self.db() as c:
            row = c.execute('SELECT name,admin FROM sessions JOIN users USING(name) '
                            'WHERE token=? AND expires>? AND disabled=0', (key, int(time.time()))).fetchone()
            return dict(name=row['name'], admin=bool(row['admin'])) if row else None

    def verify(self, name, password):
        if not isinstance(name, str) or not isinstance(password, str) or len(password)>256:
            raise Denied(400, '请检查账号和密码')
        now = int(time.time())
        with self.db(True) as c:
            c.execute('DELETE FROM failures WHERE at<=?', (now-60,))
            row = c.execute('SELECT * FROM users WHERE name=?', (name,)).fetchone()
            bucket = name if row else ''
            if c.execute('SELECT count(*) FROM failures WHERE name=?', (bucket,)).fetchone()[0] >= 6:
                raise Denied(429, '尝试过于频繁，请一分钟后重试')
            c.execute('INSERT INTO failures VALUES(?,?)', (bucket, now))
        try:
            test = password_hash(password, row['salt'] if row else bytes(16))
        except UnicodeError:
            raise Denied(400, '请检查密码字符')
        if not row or not secrets.compare_digest(test, row['verifier']):
            raise Denied(401, '账号或密码不正确')
        if row['disabled']:
            raise Denied(403, '账号已禁用，请联系管理员')
        return row

    def authenticate(self, action, key, user, body):
        if action == 'logout':
            with self.db(True) as c:
                c.execute('DELETE FROM sessions WHERE token=?', (key,))
            return '', None
        if action not in ('login', 'password'):
            raise Denied(404, '没有这个接口')
        change = action == 'password'
        name = user['name'] if change else body.get('name')
        row = self.verify(name, body.get('password'))
        if change:
            new = body.get('newPassword')
            if not isinstance(new, str) or len(new.strip()) < 8 or len(new) > 128 or new == body['password']:
                raise Denied(400, '新密码需为 8–128 个字符，且与原密码不同')
            salt = secrets.token_bytes(16)
            hashed = password_hash(new, salt)
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.db(True) as c:
            if not c.execute('SELECT 1 FROM users WHERE name=? AND verifier=? AND disabled=0 AND rev=?',
                             (name, row['verifier'], row['rev'])).fetchone():
                raise Denied(409, '账号已更新，请重新登录')
            c.execute('DELETE FROM failures WHERE name=?', (name,))
            c.execute('DELETE FROM sessions WHERE expires<=? OR token=?', (now, key))
            if change:
                c.execute('UPDATE users SET salt=?,verifier=?,rev=rev+1 WHERE name=?', (salt, hashed, name))
                c.execute('DELETE FROM sessions WHERE name=?', (name,))
            c.execute('INSERT INTO sessions VALUES(?,?,?)',
                      (hashlib.sha256(token.encode()).digest(), name, now+TTL))
        return token, dict(name=name, admin=bool(row['admin']))

    @staticmethod
    def admin_session(c, key, message='仅管理员可以管理账号'):
        row = c.execute('SELECT name,admin FROM sessions JOIN users USING(name) '
                        'WHERE token=? AND expires>? AND disabled=0', (key, int(time.time()))).fetchone()
        if not row:
            raise Denied(401, '请重新登录')
        if not row['admin']:
            raise Denied(403, message)
        return row

    def accounts(self, key):
        with self.db() as c:
            self.admin_session(c, key)
            return [dict(name=r['name'], admin=bool(r['admin']), disabled=bool(r['disabled']),
                         rev=r['rev'], owned=r['owned'])
                    for r in c.execute('SELECT u.name,u.admin,u.disabled,u.rev,count(p.name) AS owned '
                                       'FROM users u LEFT JOIN projects p ON p.owner=u.name '
                                       'GROUP BY u.name ORDER BY u.disabled,u.admin DESC,u.name')]

    def manage_account(self, key, body):
        action, name = body.get('action'), body.get('name')
        with self.db() as c:
            self.admin_session(c, key)
        if action not in ('create', 'reset', 'role', 'disable', 'enable'):
            raise Denied(400, '无效的账号操作')
        if not isinstance(name, str) or not re.fullmatch(r'[\w.-]{1,32}', name) or name.startswith('.'):
            raise Denied(400, '账号限 1–32 个中英文字符、数字、下划线、短横线或点，不能以点开头')
        admin = body.get('admin', False)
        if action in ('create', 'role') and (type(admin) is not bool or (action=='role' and 'admin' not in body)):
            raise Denied(400, '请选择账号身份')
        if action in ('create', 'reset'):
            password = body.get('password')
            if not isinstance(password, str) or len(password.strip()) < 8 or len(password) > 128:
                raise Denied(400, '密码需为 8–128 个字符')
            salt = secrets.token_bytes(16)
            try:
                hashed = password_hash(password, salt)
            except UnicodeError:
                raise Denied(400, '请检查密码字符')
        # Recheck the actor inside the write transaction after expensive password hashing.
        with self.db(True) as c:
            actor = self.admin_session(c, key)
            row = c.execute('SELECT admin,disabled,rev FROM users WHERE name=?', (name,)).fetchone()
            if action == 'create':
                if row or c.execute('SELECT 1 FROM users WHERE name=? COLLATE NOCASE', (name,)).fetchone():
                    raise Denied(409, '该账号已经存在')
                c.execute('INSERT INTO users(name,admin,salt,verifier) VALUES(?,?,?,?)',
                          (name, int(admin), salt, hashed))
            else:
                if not row:
                    raise Denied(404, '账号不存在')
                if name == actor['name']:
                    raise Denied(403, '不能在此修改自己的账号，请在个人菜单中改密')
                if type(body.get('rev')) is not int or body['rev'] != row['rev']:
                    raise Denied(409, '账号已变化，请刷新列表后重试')
                if action == 'reset':
                    c.execute('UPDATE users SET salt=?,verifier=? WHERE name=?', (salt, hashed, name))
                    c.execute('DELETE FROM failures WHERE name=?', (name,))
                elif action == 'role':
                    c.execute('UPDATE users SET admin=? WHERE name=?', (int(admin), name))
                else:
                    c.execute('UPDATE users SET disabled=? WHERE name=?', (int(action=='disable'), name))
                c.execute('UPDATE users SET rev=rev+1 WHERE name=?', (name,))
                c.execute('DELETE FROM sessions WHERE name=?', (name,))
            result = c.execute('SELECT name,admin,disabled,rev FROM users WHERE name=?', (name,)).fetchone()
            self.audit(c, actor, '', 'account.'+action, dict(result))

    def visible(self, user, row):
        return bool(user) and ((self.shared and not row.get("restricted")) or manager(user, row) or user['name'] in row['members'])

    def require(self, user, name):
        with self.db() as c:
            row = c.execute('SELECT * FROM projects WHERE name=?', (name,)).fetchone()
        if not row or not self.visible(user, decode(row)):
            if self.shared:
                raise Denied(403, '项目不可用，请刷新项目列表')
            raise Denied(403, '没有项目权限，请返回项目列表申请加入')

    def listing(self, user, projects):
        allowed, pending = [], []
        with self.db() as c:
            rows = {r['name']:decode(r) for r in c.execute('SELECT * FROM projects')}
            accounts = c.execute('SELECT name,disabled FROM users ORDER BY name').fetchall()
            users = [r['name'] for r in accounts if not r['disabled']]
            disabled = {r['name'] for r in accounts if r['disabled']}
        for p in projects:
            row = rows.get(p['id'])
            if not row:
                continue
            if self.visible(user, row):
                row['manage'] = manager(user, row)
                row['ownerDisabled'] = row['owner'] in disabled
                row["shared"]=self.shared and not row["restricted"]
                if row["shared"]:
                    row.update(members=[], pending=[])
                if row['manage']:
                    row['disabled'] = sorted(disabled.intersection(row['members']+row['pending']))
                if not row['manage']:
                    row.pop('pending')
                allowed.append(dict(p, access=row))
            elif user['name'] in row['pending']:
                pending.append(p['id'])
        return dict(projects=allowed, pending=pending, shared=self.shared, canApply=not self.shared or any(x["restricted"] for x in rows.values()),
                    users=users if user['admin'] or any(p['access']['manage'] for p in allowed) else [])

    @staticmethod
    def audit(c, user, name, action, state):
        c.execute('INSERT INTO history VALUES(?,?,?,?,?)',
                  (int(time.time()), user['name'], name, action, json.dumps(state, ensure_ascii=False)))

    def update(self, user, body):
        name, op, who = body.get('project'), body.get('action'), user['name']
        if not isinstance(name, str) or not name:
            raise Denied(400, '请输入项目名称')
        with self.db(True) as c:
            row = c.execute('SELECT * FROM projects WHERE name=?', (name,)).fetchone()
            if not row:
                raise Denied(404, '未找到项目，请核对完整项目名')
            state = decode(row)
            shared=self.shared and not state['restricted']
            if op=='visibility':
                if not self.shared or not manager(user,state):
                    raise Denied(403,'请由负责人或管理员设置共享范围')
                if state['rev']!=body.get('rev') or type(body.get('restricted')) is not bool:
                    raise Denied(409,'共享设置已更新，请刷新')
                owner=state['owner'] or user['name']
                c.execute('update projects set owner=?,restricted=?,rev=rev+1 where name=?',(owner,int(body['restricted']),name))
                self.audit(c,user,name,op,dict(restricted=body['restricted'],owner=owner))
                return
            if shared and op!='details':
                raise Denied(409,'请先将该项目改为受限共享')
            pending = set(state['pending'])
            if op in ('join', 'cancel'):
                if self.visible(user, state):
                    raise Denied(409, '已有项目权限，请刷新列表')
                if op == 'join':
                    if not state['owner']:
                        raise Denied(409, '项目尚未分配，请联系管理员')
                    pending.add(who)
                else:
                    pending.discard(who)
            elif op == ('details' if shared else 'save'):
                if not manager(user, state):
                    raise Denied(403, '只有负责人和管理员可以管理项目')
                if body.get('rev') != state['rev']:
                    raise Denied(409, '项目信息已变化，请关闭后重新打开')
                owner = body.get('owner')
                if owner != state['owner'] and not user['admin']:
                    raise Denied(403, '只有管理员可以转移项目归属')
                accounts = c.execute('SELECT name,disabled FROM users').fetchall()
                users = {r['name'] for r in accounts}
                disabled = {r['name'] for r in accounts if r['disabled']}
                group = body.get('group', '')
                if (not isinstance(owner, str) or owner not in users or
                        not isinstance(group, str) or len(group)>32):
                    raise Denied(400, '请核对负责人和分组')
                if owner != state['owner'] and owner in disabled:
                    raise Denied(409, '不能指定已禁用的负责人')
                if shared:
                    # Only metadata can change. Leave the per-project access lists intact.
                    c.execute('UPDATE projects SET owner=?,label=?,rev=rev+1 WHERE name=?',
                              (owner, group.strip(), name))
                    self.audit(c, user, name, op, dict(owner=owner, group=group.strip(), rev=state['rev']+1))
                    return
                members, reject = body.get('members'), body.get('reject', [])
                if not all(isinstance(lst, list) and all(isinstance(v, str) and v in users for v in lst)
                           for lst in (members, reject)):
                    raise Denied(400, '请核对成员')
                if (set(members)-set(state['members'])) & disabled:
                    raise Denied(409, '不能添加已禁用的账号，请刷新后重试')
                state.update(owner=owner, members=sorted(set(members)-{owner}), group=group.strip())
                pending -= set(members) | set(reject) | {owner}
            else:
                raise Denied(400, '无效的操作')
            state.update(pending=sorted(pending), rev=state['rev']+1)
            c.execute('UPDATE projects SET owner=?,label=?,members=?,pending=?,rev=? WHERE name=?',
                      (state['owner'] or None, state['group'], json.dumps(state['members']),
                       json.dumps(state['pending']), state['rev'], name))
            self.audit(c, user, name, op, state)
