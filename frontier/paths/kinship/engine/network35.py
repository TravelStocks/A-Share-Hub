"""Prior 60-session co-movement; freeze every trading week. No price from the new week."""
import os,sys,time
os.environ['OPENBLAS_NUM_THREADS']='3'
os.environ['MKL_NUM_THREADS']='3'
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'round34'))
from base34 import *
from numba import prange
root=Path(__file__).resolve().parent;work=root/'build';pub=root/'release'
begins=np.r_[t0,np.flatnonzero(np.diff(weeks[t0:])!=0)+1+t0]
block=np.searchsorted(begins,np.arange(T),side='right')-1
def inputs():
 a,f=matrices()
 cl,amt,fac,st,sector=[a[k] for k in ('cl','amt','fac','st','groups')]
 y=cl*fac
 ok=(amt>0)&(st==0)&eligible34()&(y>0)
 ok&=(a['hi']<=f['up']+.001)&(a['lo']>=f['down']-.001)&(a['vol']>0)
 ok[1:]&=(y[:-1]>0)&(amt[:-1]>0)&(st[:-1]==0)
 r=np.zeros_like(y,dtype=float);r[1:]=np.divide(y[1:],y[:-1],out=np.ones_like(r[1:]),where=y[:-1]>0)-1.
 ok&=np.isfinite(r)&(np.abs(r)<.22)
 r=np.where(ok,np.clip(r,-.20,.20),0.)
 residual=np.where(ok,r-r.sum(1)[:,None]/np.maximum(1,ok.sum(1))[:,None],0.)
 return ok,residual,amt,sector,r,cl
@njit(cache=True,parallel=True)
def top(sim,ix,industry,group,random,ids,corr):
 for a in prange(len(ix)):
  j=ix[a]
  for b in range(len(ix)):
   if a==b:continue
   l=ix[b];score=sim[a,b]
   for k in range(3):
    if k==1 and industry[j]!=industry[l]:continue
    if k==2 and group[a]!=group[b]:continue
    v=score if k!=2 else random[(a*17+b)%len(random)]
    if v<=corr[k,j,7]:continue
    u=7
    while u>0 and v>corr[k,j,u-1]:
     corr[k,j,u]=corr[k,j,u-1];ids[k,j,u]=ids[k,j,u-1];u-=1
    corr[k,j,u]=v;ids[k,j,u]=l
  for z0 in range(8):
   l=ids[2,j,z0]
   if l>=0:corr[2,j,z0]=sim[a,np.searchsorted(ix,l)]
def vectors(d,args):
 ok,res,amt,sector,r,cl=args
 i=offset+d;p=i-1
 valid=ok[i-60:i];v=res[i-60:i];n=valid.sum(0)
 z=np.where(valid,v-v.sum(0)/np.maximum(n,1),0.)
 norm=np.sqrt((z*z).sum(0));cash=amt[i-5:i].mean(0)
 use=(n>=55)&ok[p]&(sector[p]>0)&(cash>=4e7)&(cl[p]>=2)&(norm>.015)
 ix=np.flatnonzero(use)
 x=np.ascontiguousarray((z[:,ix]/norm[ix]).T,dtype='f')
 trend=np.prod(1+r[i-20:i,ix],axis=0)-1.
 group=(np.array([str(codes[j]).startswith(('30','68')) for j in ix],int)*100+
    np.searchsorted([1e8,2e8,4e8,8e8,15e8,30e8],cash[ix])*10+np.searchsorted([-.12,-.04,.04,.12,.25],trend))
 return ix,x,sector[p],group,n
def network():
 args=inputs();tic=time.time();set_num_threads(6)
 size=(len(begins),3,len(codes),8)
 ids=np.full(size,-1,'i2');corr=np.full(size,-2.,'f');log=[]
 for w,d in enumerate(begins):
  ix,x,g,groups,n=vectors(d,args)
  sim=x@x.T
  raw=np.random.default_rng(3500+w).random(19*len(ix)).astype('f')
  top(sim,ix,g,groups,raw,ids[w],corr[w])
  assert np.all(ids[w,0,ix,:]>=0) and (ids[w]!=np.arange(len(codes))[None,:,None]).all()
  log.append(dict(first=date(d-60),last=date(d-1),start=date(d),end=date(begins[w+1]-1 if w<len(begins)-1 else T-1),stocks=len(ix),med=float(np.median(corr[w,0,ix,0])),outside=float(np.mean(g[ix]!=g[ids[w,0,ix,0]]))))
  if w%35==0:print(w,date(d),len(ix),log[-1]['med'],round(time.time()-tic,1),flush=True)
 np.save(work/'peers.npy',ids);np.save(work/'corr.npy',corr)
 save(pub/'history.json',log);print('ready',size,flush=True)
if __name__=='__main__':network()
