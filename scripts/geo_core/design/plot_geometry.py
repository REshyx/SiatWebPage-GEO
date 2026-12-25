"""Matplotlib geometry only. The report engine owns type, evidence, links and colour."""
import sys
import threading
from ..layout import folio

_lock=threading.RLock()


def load():
    # Optional project-local wheels are kept in the ignored runtime directory.
    root=folio.ROOT.parent/'plotting'
    if root.is_dir() and str(root) not in sys.path:
        sys.path.append(str(root))
    import numpy as np
    from matplotlib import patches
    return np,patches


def baseline(points,heights,mode):
    """Preserve the exact data coordinates, without applying any axes rescaling."""
    with _lock:
        np,patches=load()
        x=np.array([p[0] for p in points])
        y=points[0][1]
        gap=x[1]-x[0] if len(x)>1 else 18
        if mode=='step':
            edges=np.r_[x-gap/2,x[-1]+gap/2]
            steps=patches.StepPatch(y-np.asarray(heights),edges,baseline=y)
            return [list(map(tuple,steps.get_path().vertices.tolist()))]
        return [list(map(tuple,patches.Rectangle((q-min(3.5,gap*.24),y),min(7,gap*.48),-h)
                .get_corners().tolist())) for q,h in zip(x,heights)]


def contours(n,focus,depth,wave,phase):
    # No pyplot registry, files, user-supplied code, text or plotting backends.
    with _lock:
        np,_=load()
        from matplotlib.figure import Figure
        fig=Figure()
        try:
            ax=fig.subplots()
            x,y=np.meshgrid(np.linspace(0,1,144),np.linspace(0,1,110))
            a=x-.25-.5*focus
            b=y-.5+.12*wave*np.sin(9*x+phase)
            z=np.exp(-12*a*a-10*b*b)+depth*.73*np.exp(-36*(a+.26)**2-16*(b-.12)**2)
            z+=.07*wave*np.sin(22*y-7*x+phase)*np.cos(14*x)
            contour=ax.contour(x,y,z,levels=np.linspace(.09,.94*z.max(),n))
            return [(j/(n-1),path.tolist()) for j,paths in enumerate(contour.allsegs)
                    for path in paths if len(path)>3]
        finally:
            fig.clear()
