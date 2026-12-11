"""Find the blinking item on the floor and walk the player onto it (prototype via XD_Remote_NX).
The camera follows the player, so both positions are re-measured together every step."""
import os, time
import cv2, numpy as np
import nxmc
R=os.path.join(os.environ['LOCALAPPDATA'],'XD-Eevee','remote')
def frame():
    nxmc.pad({'op':'capture'}); return cv2.imread(os.path.join(R,'frame.png'))
def player(f):
    g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
    m=(g<100).astype(np.uint8); m[:250,:]=0; m[600:,:]=0; m[:, :80]=0; m[:, -80:]=0
    n,lab,st,cen=cv2.connectedComponentsWithStats(m)
    best=None
    for i in range(1,n):
        x,y,w,h,a=st[i]
        if 150<a<6000 and 30<h<200 and w<110 and h>w:
            if best is None or a>best[4]: best=(x,y,w,h,a)
    if not best: return None
    x,y,w,h,a=best
    return x+w//2, y+h
def measure(n=45):
    fs=[frame() for _ in range(n)]
    p=player(fs[-1])
    g=np.stack([f.astype(int).mean(2) for f in fs])
    d=g.max(0)-np.median(g,0); d[:250,:]=0; d[620:,:]=0
    if p: d[max(0,p[1]-150):p[1]+15,max(0,p[0]-50):p[0]+50]=0
    d=cv2.GaussianBlur(d.astype(np.float32),(5,5),0)
    y,x=np.unravel_index(np.argmax(d),d.shape)
    return p,((int(x),int(y)) if d[y,x]>12 else None)
def walk_to_item(tol=22, tries=10, log=print):
    for i in range(tries):
        for _ in range(2): nxmc.pad({'op':'press','keys':['B'],'duration':.1,'wait':.4})
        p,s=measure()
        log(f'step {i}: player {p} item {s}')
        if p is None: continue
        if s is None: return True        # item hidden behind the player = standing on/next to it
        dx,dy=s[0]-p[0], s[1]-p[1]
        if abs(dx)<=tol and abs(dy)<=tol: return True
        keys=[]
        if abs(dx)>tol: keys.append('SLEFT' if dx<0 else 'SRIGHT')
        if abs(dy)>tol: keys.append('SUP' if dy<0 else 'SDOWN')
        dist=max(abs(dx),abs(dy))
        nxmc.pad({'op':'press','keys':keys,'duration':min(.7,max(.12,dist/450)),'wait':.6})
    return False
if __name__=='__main__':
    ok=walk_to_item(); print('reached',ok)
    for _ in range(2): nxmc.pad({'op':'press','keys':['B'],'duration':.1,'wait':.5})
    nxmc.pad({'op':'press','keys':['A'],'duration':.1,'wait':1.5})
    cv2.imwrite(os.path.join(R,'pick.png'),cv2.resize(frame(),(640,360)))
