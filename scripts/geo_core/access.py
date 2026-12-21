"""Workspace identities and project access. Never include this database in project exports."""
import hashlib
import json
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


def visible(user, row):
    return user['admin'] or user['name'] == row['owner'] or user['name'] in row['members']


def manager(user, row):
    return user['admin'] or user['name'] == row['owner']


def decode(row):
    return dict(owner=row['owner'] or '', group=row['label'], members=json.loads(row['members']),
                pending=json.loads(row['pending']), rev=row['rev'])


class Access:
    def __init__(self, path):
        self.path = path
        path.touch(mode=0o600, exist_ok=True)
        with self.db() as c:
            c.executescript(SCHEMA)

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
            return c.execute('INSERT OR IGNORE INTO users VALUES(?,?,?,?)',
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
                            'WHERE token=? AND expires>?', (key, int(time.time()))).fetchone()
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
            if not c.execute('SELECT 1 FROM users WHERE name=? AND verifier=?',
                             (name, row['verifier'])).fetchone():
                raise Denied(409, '密码已更新，请重新登录')
            c.execute('DELETE FROM failures WHERE name=?', (name,))
            c.execute('DELETE FROM sessions WHERE expires<=? OR token=?', (now, key))
            if change:
                c.execute('UPDATE users SET salt=?,verifier=? WHERE name=?', (salt, hashed, name))
                c.execute('DELETE FROM sessions WHERE name=?', (name,))
            c.execute('INSERT INTO sessions VALUES(?,?,?)',
                      (hashlib.sha256(token.encode()).digest(), name, now+TTL))
        return token, dict(name=name, admin=bool(row['admin']))

    def require(self, user, name):
        with self.db() as c:
            row = c.execute('SELECT * FROM projects WHERE name=?', (name,)).fetchone()
        if not row or not visible(user, decode(row)):
            raise Denied(403, '没有项目权限，请返回项目列表申请加入')

    def listing(self, user, projects):
        allowed, pending = [], []
        with self.db() as c:
            rows = {r['name']:decode(r) for r in c.execute('SELECT * FROM projects')}
            users = [r[0] for r in c.execute('SELECT name FROM users ORDER BY name')]
        for p in projects:
            row = rows.get(p['id'])
            if not row:
                continue
            if visible(user, row):
                row['manage'] = manager(user, row)
                if not row['manage']:
                    row.pop('pending')
                allowed.append(dict(p, access=row))
            elif user['name'] in row['pending']:
                pending.append(p['id'])
        return dict(projects=allowed, pending=pending,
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
            pending = set(state['pending'])
            if op in ('join', 'cancel'):
                if visible(user, state):
                    raise Denied(409, '已有项目权限，请刷新列表')
                if op == 'join':
                    if not state['owner']:
                        raise Denied(409, '项目尚未分配，请联系管理员')
                    pending.add(who)
                else:
                    pending.discard(who)
            elif op == 'save':
                if not manager(user, state):
                    raise Denied(403, '只有负责人和管理员可以管理项目')
                if body.get('rev') != state['rev']:
                    raise Denied(409, '成员或申请已变化，请关闭后重新打开')
                owner = body.get('owner')
                if owner != state['owner'] and not user['admin']:
                    raise Denied(403, '只有管理员可以转移项目归属')
                users = {r[0] for r in c.execute('SELECT name FROM users')}
                group = body.get('group', '')
                members, reject = body.get('members'), body.get('reject', [])
                if (not isinstance(owner, str) or owner not in users or
                        not isinstance(group, str) or len(group)>32 or
                        not all(isinstance(lst, list) and all(isinstance(v, str) and v in users for v in lst)
                                for lst in (members, reject))):
                    raise Denied(400, '请核对负责人、分组和成员')
                state.update(owner=owner, members=sorted(set(members)-{owner}), group=group.strip())
                pending -= set(members) | set(reject) | {owner}
            else:
                raise Denied(400, '无效的操作')
            state.update(pending=sorted(pending), rev=state['rev']+1)
            c.execute('UPDATE projects SET owner=?,label=?,members=?,pending=?,rev=? WHERE name=?',
                      (state['owner'] or None, state['group'], json.dumps(state['members']),
                       json.dumps(state['pending']), state['rev'], name))
            self.audit(c, user, name, op, state)
