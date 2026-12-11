"""Manual drive helper: python drive.py "SLEFT:0.5" "A" "B*3" ... ; saves a snapshot after each step to remote/drv.png."""
import sys, os, cv2, numpy as np, nxmc
R=os.path.join(os.environ['LOCALAPPDATA'],'XD-Eevee','remote')
def snap():
    nxmc.pad({'op':'capture'}); return cv2.resize(cv2.imread(os.path.join(R,'frame.png')),(400,225))
shots=[]
for step in sys.argv[1:]:
    rep=1
    if '*' in step: step,rep=step.split('*'); rep=int(rep)
    key,_,dur=step.partition(':')
    for _ in range(rep):
        nxmc.pad({'op':'press','keys':key.split('+'),'duration':float(dur or .12),'wait':.6})
    shots.append(snap())
if not shots: shots=[snap()]
while len(shots)%3: shots.append(np.zeros_like(shots[0]))
cv2.imwrite(os.path.join(R,'drv.png'),np.vstack([np.hstack(shots[i:i+3]) for i in range(0,len(shots),3)]))
