import vcam, cv2, numpy as np, item_finder as F
fs=vcam.burst(3.5)
g=np.stack([cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in fs]).astype(np.int16)
mx=g.max(0); med=np.median(g,0)
d=((mx>230)&(mx-med>15)).astype(np.uint8); d[:320]=0; d[620:]=0
n,lab,st,cen=cv2.connectedComponentsWithStats(d)
print('items',[(int(cen[i][0]),int(cen[i][1]),int(st[i][4])) for i in range(1,n) if st[i][4]>=2],'player',F.player(fs[-1]))
