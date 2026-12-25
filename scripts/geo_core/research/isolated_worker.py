"""Single-use worker inside bubblewrap. Never import into the web process."""
import ast
import ctypes
import errno
import json
import os
import resource
import socket
import sqlite3
import sys


def restrict():
    if os.getuid()!=65534 or set(os.environ)-{'LC_CTYPE','PWD'} or os.path.exists('/home') or os.path.exists('/proc'):
        raise RuntimeError('namespace')
    for key,n in [('CPU',2),('AS',96<<20),('NOFILE',12),('FSIZE',0),('CORE',0),('NPROC',0)]:
        resource.setrlimit(getattr(resource,'RLIMIT_'+key),(n,n))
    lib=ctypes.CDLL('libseccomp.so.2')
    lib.seccomp_init.restype=ctypes.c_void_p
    ctx=ctypes.c_void_p(lib.seccomp_init(0x50000 | errno.EPERM))
    if not ctx.value:
        raise RuntimeError('filter')
    for call in b'read write close fstat brk mmap munmap mprotect mremap madvise rt_sigaction rt_sigreturn rt_sigprocmask futex getrandom getpid gettid clock_gettime exit exit_group'.split():
        num=lib.seccomp_syscall_resolve_name(call)
        if num<0 or lib.seccomp_rule_add(ctx,0x7fff0000,num,0):
            raise RuntimeError('rule')
    if lib.seccomp_load(ctx):
        raise RuntimeError('seccomp')
    # Positive control: even reading this worker or opening a socket must fail.
    for probe in (lambda:os.open('/worker.py',os.O_RDONLY),socket.socket):
        try:
            probe()
        except PermissionError:
            continue
        raise RuntimeError('isolation')


FIELDS=('id','platform','qid','label','valid','named','origin','search')


def sql(code,rows):
    db=sqlite3.connect(':memory:',cached_statements=0)
    db.execute('pragma temp_store=memory')
    db.execute('create table rows ('+','.join(FIELDS)+')')
    db.executemany('insert into rows values (?,?,?,?,?,?,?,?)',[[r[k] for k in FIELDS] for r in rows])
    db.execute('pragma query_only=on')
    def allow(op,a,b,*unused):
        ok=(op==sqlite3.SQLITE_SELECT or op==sqlite3.SQLITE_READ and a=='rows' and (not b or b in FIELDS)
            or op==sqlite3.SQLITE_FUNCTION and b in ('count','sum','min','max','avg','round','coalesce','nullif','abs'))
        return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY
    db.set_authorizer(allow)
    steps=iter(range(1000))
    db.set_progress_handler(lambda:next(steps,None) is None,500)
    cursor=db.execute(code)
    names=[k[0] for k in cursor.description]
    if not 1<=len(names)<=10 or len(set(names))!=len(names):
        raise ValueError()
    return [dict(zip(names,line)) for line in cursor.fetchmany(301)]


def python_subset(code,rows):
    # Interpret a single assignment and one list comprehension, without exec/eval.
    stmt,=ast.parse(code).body
    if not isinstance(stmt,ast.Assign) or len(stmt.targets)!=1 or not isinstance(stmt.targets[0],ast.Name) or stmt.targets[0].id!='result':
        raise ValueError()
    comp=stmt.value
    gen,=comp.generators
    if not isinstance(comp,ast.ListComp) or gen.is_async or not isinstance(gen.iter,ast.Name) or gen.iter.id!='rows' or not isinstance(gen.target,ast.Name):
        raise ValueError()
    def expr(n,row):
        if isinstance(n,ast.Constant) and type(n.value) in (str,int,bool):
            return n.value
        if isinstance(n,(ast.Tuple,ast.List,ast.Set)):
            return tuple(expr(x,row) for x in n.elts)
        if isinstance(n,ast.Subscript) and isinstance(n.value,ast.Name) and n.value.id==gen.target.id and isinstance(n.slice,ast.Constant):
            return row[n.slice.value]
        if isinstance(n,ast.BoolOp):
            return (all if isinstance(n.op,ast.And) else any)([expr(x,row) for x in n.values])
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not):
            return not expr(n.operand,row)
        if isinstance(n,ast.Compare) and len(n.ops)==1:
            x,y=expr(n.left,row),expr(n.comparators[0],row)
            op=n.ops[0]
            if isinstance(op,ast.Eq):return x==y
            if isinstance(op,ast.NotEq):return x!=y
            if isinstance(op,ast.In):return x in y
            if isinstance(op,ast.NotIn):return x not in y
        raise ValueError()
    return [{'id':expr(comp.elt,r)} for r in rows if all(expr(n,r) for n in gen.ifs)]


if __name__=='__main__':
    restrict()
    try:
        language,code,rows=json.load(sys.stdin)
        out={'sql':sql,'python':python_subset}[language](code,rows)
        result=json.dumps(dict(result=out),allow_nan=False)
        if len(out)>300 or len(result)>30000:
            raise ValueError()
        print(result)
    except Exception as e:
        print(json.dumps(dict(error=type(e).__name__)))
