"""Use the same self-financed clock, lock, T+1, lot and participation rules in every arm."""
from rank19 import *
from sim18 import sales,stops,defenses,scenarios,states,primary,describe,weeks,run
from numba import prange
import itertools
# One order can be attempted per day. Never replace an earlier nominee after observing the future.
route=np.array([[(int(j in search)) for j in range(3)] for search in searches],'i')
def execution():
 ids=np.load(out/'stock.npz')['ids']
 tape,_,lot,cl,up,dn=info19()
 z=np.load(cache/'daily.npz')
 fac=z['fac'].astype('d')
 ratio=fac[offset:]/fac[offset-1:-1]
 trig=clock[ids[:,1],None].astype('i1')
 return (ids,tape,ratio,lot,cl,up,dn,weeks,np.array([1.]),np.zeros(len(ids),'i1'),defenses,
    np.arange(len(ids),dtype='i4'),trig,np.array([.01]),z['groups'][offset-1:-1],np.zeros(T))
def data(m,engine):
 env,allow=env19()
 v=np.load(out/f'pick{m}.npz')
 return engine,v['win'],allow,route
@njit(cache=True)
def prepare(l,h,plan,w,allow,route):
 cfg=np.zeros((h,7),'i');protect=np.empty((h,8),'i')
 src=np.zeros((1,h,5),'i');picks=np.full((1,h),-1,'i')
 for d in range(l,h):
  tm,p,r,f,c,u,s,b,z=plan[d if len(plan)>1 else 0]
  cfg[d,1]=z;cfg[d,2]=-1;cfg[d,3]=-1;cfg[d,5]=s;cfg[d,6]=b
  protect[d]=stops[u]
  src[0,d,3]=u
  for k in range(3):
   if not route[tm,k] or not allow[d,k,c]:continue
   ix=w[d,k,p,r,f]
   if ix>=0:picks[0,d]=ix;break
 return cfg,protect,src,picks
@njit(cache=True,parallel=True)
def batch(l,h,grid,s,w,allow,route,k):
 result=np.empty((len(grid),8))
 for i in prange(len(grid)):
  cfg,protect,src,picks=prepare(l,h,grid[i:i+1],w,allow,route)
  v=run(l,h,cfg,protect,k,False,src,picks,*s)[0]
  result[i,0]=v[1];result[i,1]=v[2];result[i,2]=v[4];result[i,3]=v[6]
  result[i,4]=v[8];result[i,5]=v[5];result[i,6]=v[7];result[i,7]=v[3]
 return result
def path(seq):
 v=np.zeros((T,9),'i')
 for x,l,h in zip(seq,qs[4:-1],qs[5:],strict=True):v[l:h]=x
 return v
def simulate(plan,pack,k=0,detail=False):
 s,w,allow,order=pack
 cfg,protect,src,picks=prepare(start,T,plan,w,allow,order)
 return run(start,T,cfg,protect,k,detail,src,picks,*s)
def grid19():
 combos=[(0,0),(0,1),(0,2),(0,3),(0,4),(1,1),(2,0),(3,1),(4,2),(5,3)]
 return np.array([[a,p,r,f,c,*z] for a,p,r,(f,c),z in itertools.product([0,1,2,3],[0,1,3],[0,1,3,4,5,9,10,12,15],combos,
 [(0,45,300,1),(1,45,300,1),(2,30,250,2),(3,45,300,1),(4,40,250,1),(7,35,250,2)])],'i')
def walk(m,pack):
 grid=grid19();t=time.time()
 result={};base=[3,1,9,0,1,0,45,300,1]
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(lo-360,qs[0])
  v=np.stack([batch(pre,lo,grid,*pack,k) for k in primary],axis=1)
  ret,dd,mdd,n,vol,total,win,worst=v.transpose(2,0,1)
  # Eligibility is based solely on earlier quarters, including all five execution stresses.
  ok=(n[:,0]>=24)&(n.min(1)>=18)&(dd.min(1)>=-.03)
  score=.5*ret.min(1)+.5*ret.mean(1)+.15*dd.mean(1)+.02*mdd.min(1)-.03*vol.mean(1)
  g=score.reshape(4,3,9,10,6)
  smooth=.40*g+.20*np.median(g,axis=4,keepdims=True)+.15*np.median(g,axis=2,keepdims=True)+.15*np.median(g,axis=3,keepdims=True)+.10*np.median(g,axis=1,keepdims=True)
  tests=dict(walk=ok,early=ok&(grid[:,0]==0),pm=ok&(grid[:,0]==1),tail=ok&(grid[:,0]==2),flex=ok&(grid[:,0]==3),defense=ok&(mdd.min(1)>=-.15)&(grid[:,6]<=40))
  for key,mask in tests.items():
   q=dict(start=date(lo),end=date(hi-1),first=date(pre),last=date(lo-1),eligible=int(mask.sum()),tested=len(grid),fallback=not mask.any())
   if mask.any():
    i=int(np.argmax(np.where(mask,smooth.ravel(),-np.inf)))
    q.update(plan=grid[i].tolist(),training=v[i].tolist())
   else:
    fixed=base.copy()
    if key in ('early','pm','tail'):fixed[0]=['early','pm','tail'].index(key)
    if key=='defense':fixed[6]=35
    q.update(plan=fixed,training=[])
   result.setdefault(key,[]).append(q)
  print(names[m],date(lo),len(grid),ok.sum(),round(time.time()-t,1),flush=True)
 save(out/f'walk{m}.json',result)
if __name__=='__main__':
 s=execution()
 for m in range(3):walk(m,data(m,s))
