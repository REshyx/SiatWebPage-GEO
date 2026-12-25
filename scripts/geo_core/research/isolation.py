"""Launch only the bounded evaluator. No service environment or project mount."""
import json
from pathlib import Path
import subprocess

WORKER=Path(__file__).with_name('isolated_worker.py')


def run(language,source,rows):
    argv=['/usr/bin/bwrap','--unshare-all','--die-with-parent','--new-session','--clearenv',
          '--uid','65534','--gid','65534','--cap-drop','ALL',
          '--ro-bind','/usr/bin/python3.10','/usr/bin/python3.10',
          '--ro-bind','/usr/lib/python3.10','/usr/lib/python3.10',
          '--ro-bind','/usr/lib/x86_64-linux-gnu','/lib/x86_64-linux-gnu',
          '--symlink','lib/x86_64-linux-gnu','/lib64',
          '--ro-bind',str(WORKER),'/worker.py','--remount-ro','/',
          '/usr/bin/python3.10','-I','-B','-S','-X','utf8','/worker.py']
    payload=json.dumps([language,source,rows]).encode()
    if len(payload)>160000 or len(rows)>300 or len(source)>3000:
        raise ValueError('超过隔离器输入上限')
    try:
        p=subprocess.run(argv,input=payload,env={},cwd='/',capture_output=True,timeout=4,close_fds=True)
    except (OSError,subprocess.TimeoutExpired):
        raise ValueError('隔离环境不可用或超时，已停止') from None
    if p.returncode or not p.stdout or len(p.stdout)>32000:
        raise ValueError('隔离检查未通过或资源超限，已停止')
    data=json.loads(p.stdout)
    if 'error' in data:
        raise ValueError('隔离器拒绝执行 · '+data['error'])
    return data['result']
