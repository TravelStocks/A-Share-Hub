"""Round 21. Every row is keyed by trading date, clock and security, with three independent 4-bit screens."""
from pathlib import Path
import sys,os,itertools,time
root=Path(__file__).resolve().parent;past=root.parent
for a in [3,18,19,20]:sys.path.insert(0,str(past/f'round{a}'))
from base19 import T,N,ds,start,names,codes,date,tape19,clock,raw,cache,info19,get,save,offset,qs
import numpy as np
from numba import njit,prange
work=root/'build';pub=root/'release'
def stamp(k):
 n=570+5*int(k)+(90 if k>=24 else 0)
 return f'{n//60:02d}:{n%60:02d}'
times=[stamp(q+1) for q in clock]
meta=get(raw/'names.json');styles=meta['features'][-12:]
ids=np.memmap(raw/'ids.i32','i4','r').reshape(-1,4)
x=np.memmap(raw/'input.f32','f','r').reshape(len(ids),-1)
form=np.memmap(raw/'scores.f32','f','r').reshape(len(ids),12)
env=np.load(raw/'state.npz')['env']
start23=int(qs[0]);anchor=int(ds.searchsorted('2025-12-29'))
assert len(ids)==meta['rows'] and x.shape[1]==len(meta['features'])
def col(k):return meta['features'].index(k)
def slim(m,minCash=300):
 f=(ids[:,3]>>(m*4))&15
 return np.flatnonzero((f!=0)&(np.load(work/'cash.npy',mmap_mode='r')>=minCash))
def makecash():
 d,u,j,_=ids.T
 assert (np.diff(12*d+u)>=0).all()
 bar=tape19()[d,j,clock[u]]
 assert np.array_equal(x[:,col('bar')],clock[u])
 np.testing.assert_allclose(bar[:,3]/100.,np.exp(x[:,col('last')]),rtol=1.e-6)
 np.save(work/'cash.npy',bar[:,5].astype('f8')/100.)
 np.save(work/'bar.npy',bar)
 print(times,qs,start,anchor,T,flush=True)
 for m in range(3):
  ix=slim(m);sel=ix[d[ix]>=start]
  print(names[m],len(ix),len(sel),np.bincount(u[sel]),np.sum(np.bincount(d[sel],minlength=T)[start:]>0),flush=True)
if __name__=='__main__':makecash()
