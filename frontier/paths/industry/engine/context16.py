"""Re-rank the primary list only when the previous study proposed an opening name."""
from catalog import *
from engine16 import run
prev.minute15.expand()
dayindex=np.arange(T)
def data16(m):
 s,traces=prior.merge(m)
 add=np.load(work/(names[m]+'-extra.npz'))
 mapping=s[13].copy()
 assert (mapping[add['rows']]==-1).all()
 mapping[add['rows']]=len(s[14])+np.arange(len(add['rows']))
 # The project-specific final column is deliberately unavailable for newly ranked names.
 triggers=np.vstack((s[14],np.column_stack([add['x'],np.full(len(add['rows']),-1,'i1')])))
 rows,ids,_,_,_=old.source()
 ok=((ids[:,3]>>(4*m))&15>0)&(ids[:,0]>=qs[0])
 assert (mapping[rows[ok]]>=0).all() and not triggers[mapping[rows[ok]],0].any()
 assert np.all(s[11][rows[ok]]>=0)
 return (s[:13]+(mapping,triggers)+s[15:]),traces,prior.load_paths(m)[0]
class Account:
 def __init__(self,m,tag,pack):
  s,prevTraces,traces=pack
  a=original['models'][names[m]]['accounts'][tag]
  b,base,_=prior.setup(m,traces[a['origin']],s,prevTraces)
  b[:start]=[prior.reference,1,-1,-1,0]
  ix=np.zeros((T,2),'i');protect=np.tile(none,(T,1))
  alt=np.full(T,-1,'i');features=np.full(T,-1,'i');src0=b[:,0]
  for r,h,end in zip(a['quarters'],qs[4:-1],qs[5:],strict=True):
   ix[h:end]=r['times'];protect[h:end]=r['point']
   src=base[h,0]
   # Budget cutoffs which depend on the stock must be reapplied after substitution.
   if 0<=src<len(prior.base_tags):
    rule=prevTraces[prior.base_tags[src]][list(qs[4:]).index(h)]
    if 'feature' in rule:
     features[h:end]=rule['feature'];alt[h:end]=rule['trueIndex']
  cfg=prev.duration.replace(b,ix);ss=prev.duration.setup(s,b)
  plan=ss[0][np.maximum(0,cfg[:,0]),dayindex].copy()
  live=(cfg[:,0]>=0)&(plan[:,0]>=0)
  orig=np.where(live,s[1][np.maximum(plan[:,0],0),dayindex],-1)
  route=(src0>=prior.offset)&live
  primary=(orig>=0)&~route
  assert np.all(plan[primary,1]<404) and (s[2][orig[primary],1]==0).all()
  assert (s[2][orig[route&(orig>=0)],1]>0).all()
  # Use two policy slots for the inactive/active stock budget trigger. Market-only triggers remain as-is.
  source=np.tile(plan,(2,1,1));source[:,:,0]=0
  cfg[:,0]=np.where(live,0,-1)
  cfg=np.column_stack([cfg,np.full(T,100,'i'),np.full(T,350,'i')])
  values=np.zeros((T,2),float)
  for i in np.unique(features[primary]):
   if i<0:continue
   col,threshold=v12.cutoffs[i]
   if col<6:continue
   ds0=primary&(features==i)
   for d in np.flatnonzero(ds0):
    p=prevTraces[prior.base_tags[src0[d]]][int(np.searchsorted(qs[4:],d,side='right')-1)]
    source[0,d,4]=p['rule'][4];source[1,d,4]=alt[d]
    values[d]=[col,threshold]
  keys=prev11.expand(m)[1]
  # Before 2024 the basic reference is used only when estimating a rolling selector.
  group=plan[primary&(dayindex>=start),0]
  combos={prev11.unpack(keys[p-2592][0] if p>=2592 else p)[:2] for p in np.unique(group)}
  assert len(combos)==1,combos
  self.m=m;self.tag=tag;self.a=a;self.b=b;self.q=a['quarters']
  self.pool=next(iter(combos));self.orig=orig;self.route=route;self.primary=primary
  self.size=values;self.cfg=cfg;self.guard=protect
  self.s=(source,orig[None,:],*ss[2:])
  self.attr=plan[:,4].copy()
  ref=self.eval(orig,0,True)
  np.testing.assert_allclose(np.c_[ref[1],ref[2]],a['weekly'],atol=1.e-10,rtol=1.e-10)
  for k,j in scenarios.items():
   old_stats=a['scenario'][k] if j else a['stats']
   cur=describe(self.eval(orig,j)[0])
   for name in cur:
    if name!='breaches':np.testing.assert_allclose(cur[name],old_stats[name],atol=1.e-10,rtol=1.e-10)
 def eval(self,pick,kind,detail=False,adjust=None):
  assert pick.shape==(T,) and not np.any(pick[~self.primary]!=self.orig[~self.primary])
  cfg=budget(self.cfg,pick,self.size,self.s[2],self.s[3],self.s[7])
  if adjust is not None:
   cfg[:,5]=np.where(self.route,adjust[:,1],adjust[:,0]);cfg[:,6]=adjust[:,2]
  if np.array_equal(pick,self.orig):
   assert (self.s[0][cfg[self.primary,0],dayindex[self.primary],4]==self.attr[self.primary]).all()
  return run(start,T,cfg,self.guard,kind,detail,self.s[0],pick[None,:],*self.s[2:])
 def batch(self,picks,lo,h,k):
  return simulate(lo,h,self.cfg,picks,self.size,self.guard,k,self.s)
@njit(cache=True)
def budget(cfg,pick,size,ids,tape,up):
 new=cfg.copy()
 for d in range(len(cfg)):
  col,threshold=size[d]
  if col==0 or pick[d]<0:continue
  j=ids[pick[d],2];b=tape[d,j,0]
  o,h,l,c,v,m=b
  vwap=max(float(l),min(float(h),10000.*m/v))
  z=c/vwap-1. if col==6 else h/l-1. if col==7 else c/o-1. if col==8 else up[d,j]*100./c-1.
  new[d,0]=int(z>=threshold)
 return new
@njit(cache=True,parallel=True)
def simulate(lo,h,cfg,picks,size,guard,k,ss):
 z=np.empty((len(picks),34))
 for i in prange(len(picks)):
  plan=budget(cfg,picks[i],size,ss[2],ss[3],ss[7])
  z[i]=run(lo,h,plan,guard,k,False,ss[0],picks[i:i+1],*ss[2:])[0]
 return z
def check(m):
 s=data16(m);ans={}
 for tag in ['walk','walkSize','plain','clock','leader','fine','stable','timed','defense']:
  a=Account(m,tag,s);x=a.batch(np.tile(a.orig,(2,1)),start,T,0)
  np.testing.assert_allclose(np.delete(x[0],10),np.delete(list(a.a['stats'].values()),10),atol=1.e-9,rtol=1.e-10)
  print(names[m],tag,a.pool,sum(a.primary[start:]),sum(a.size[:,0]>0),x[0,1],flush=True)
  ans[tag]=dict(pool=a.pool,primary=int(sum(a.primary[start:])),size=int(sum(a.size[:,0]>0)),scenarios=len(scenarios))
 save(work/(names[m]+'-check.json'),ans)
if __name__=='__main__':
 for i in (2,1,0):check(i)
