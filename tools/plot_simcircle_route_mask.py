"""Render generated router obstacle masks and connectivity for diagnosis."""
from pathlib import Path
from collections import deque
import argparse,numpy as np, matplotlib.pyplot as plt
a=argparse.ArgumentParser();a.add_argument('mask',type=Path);a.add_argument('output',type=Path);args=a.parse_args()
d=np.load(args.mask);m=d['m'];v=d['v'];seen=np.zeros_like(m)
q=deque([(0,584,381),(1,584,381)])
for n in q:seen[n]=True
while q:
    l,x,y=q.popleft()
    ns=[(l,x+1,y),(l,x-1,y),(l,x,y+1),(l,x,y-1)]
    if not v[x,y]:ns.append((1-l,x,y))
    for n in ns:
        if 0<=n[1]<m.shape[1] and 0<=n[2]<m.shape[2] and not m[n] and not seen[n]:
            seen[n]=True;q.append(n)
f,axs=plt.subplots(1,2,figsize=(12,9))
for l,ax in enumerate(axs):
    z=np.where(m[l],0,np.where(seen[l],2,1))
    ax.imshow(z.T,extent=(80,120,128,80),interpolation='nearest',vmin=0,vmax=2)
    ax.grid();ax.set_title(['F: reachable yellow; blocked purple','B: reachable yellow; blocked purple'][l]);ax.scatter([109.2],[99.05],c='r')
    coords=np.argwhere(seen[l]);print(l,len(coords),coords.min(axis=0)*.05+80,coords.max(axis=0)*.05+80)
f.savefig(args.output,dpi=150)
