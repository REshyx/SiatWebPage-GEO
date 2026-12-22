"""Host-only enrollment. Run with the same OS account as geo-api."""
import argparse
import os
from pathlib import Path
from types import SimpleNamespace
from geo_core import workspace as w, office as o
import sys

def main():
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=['issue','revoke'])
    a.add_argument('subject')
    a.add_argument('--role',choices=o.ROLES,default='reader')
    a.add_argument('--project',action='append',default=[])
    p=a.parse_args()
    w.G=SimpleNamespace(PROJECTS=Path(os.environ.get('GEO_PROJECTS', Path.home() / '.local/share/geo/projects')).resolve())
    with w.db(True) as c:
        if p.action=='revoke':
            c.execute('DELETE FROM team_sessions WHERE owner IN (SELECT id FROM team_identity WHERE subject=?)',(p.subject,))
            c.execute('INSERT INTO team_audit VALUES(?,?,?,?)',(o.now(),p.subject,'revoke',''))
            return
        keys=[]
        for name in p.project:
            if Path(name).name!=name or name in ('.','..'):
                sys.exit('项目无效')
            folder=w.G.PROJECTS/name
            pid=w.marker(folder)
            if not pid or folder.is_symlink():
                sys.exit('请指定已建立委托的项目')
            keys.append(pid)
        ticket=o.issue(c,p.subject,p.role,keys)
    print(ticket)

if __name__=='__main__':
    main()
