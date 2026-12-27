"""Conditional extensions. All fit windows stop strictly before the next evaluation quarter."""
from model26 import *
from numba import set_num_threads
import itertools
# Input [scan, uncertainty penalty index, market, planned exit, renewal, maximum age, size, slots, pause].
# A negative order size requests a dynamic prior-risk budget (R25, 13-week window).
fixed=[0,9,1,4,0,5,-1,2,300]
def daily(m,p,plans):
 z=np.array(plans,'i')
 if z.ndim==1:z=np.tile(z,(T,1))
 z=z.copy();dyn=z[:,6]<0
 if dyn.any():
  assert np.all(z[dyn,1]==9)
  z[dyn,6]=baseline(m)[0][dyn]
 return z
def inputs(z,p):
 plan=np.column_stack([z[:,0],np.zeros(T,'i'),z[:,1],z[:,3],z[:,2],np.full(T,2,'i'),z[:,6],z[:,8],z[:,7]]).astype('i')
 return assemble(start23,T,plan,*p[1:])
def replay(m,p,ex,plan,kind=0,detail=True,lo=start,hi=T):
 z=daily(m,p,plan)
 cfg,protect,src,sel=inputs(z,p)
 return run26(lo,hi,cfg,np.ascontiguousarray(z[:,4:6]),*ex,protect,kind,detail,src,sel,*p[0])
@njit(cache=True)
def inbound(keys,picks,score,chosen,passed,mask,lo):
 n=picks.shape[0]
 selected=np.full((len(keys),n),-1,'i')
 sale=np.zeros_like(selected)
 for i in range(len(keys)):
  tm,r,c,b=keys[i]
  for d in range(lo,n):
   for k in range(45):
    if not mask[tm,k] or not passed[d,k,c]:continue
    a=picks[d,k,0,r,b]
    if a>=0 and score[a,r,b]>0.:
     selected[i,d]=a;sale[i,d]=b if b<4 else chosen[a,r]
     break
 return selected,sale
@njit(cache=True,parallel=True)
def trial(lo,hi,grid,pred,s,ex,dynamic,cases):
 sel,exits=pred
 out=np.zeros((len(grid),len(cases),11))
 for i in prange(len(grid)):
  key,r,h,amt,maxpos,stop=grid[i]
  cfg=np.zeros((hi,7),'i');cfg[:,1]=maxpos;cfg[:,2]=-1;cfg[:,3]=-1;cfg[:,6]=stop
  if amt<0:cfg[:,5]=dynamic[:hi]
  else:cfg[:,5]=amt
  src=np.zeros((1,hi,5),'i');src[0,:,3]=exits[key,:hi]
  review=np.empty((hi,2),'i');review[:,0]=r;review[:,1]=h
  protect=np.zeros((1,8),'i');protect[0,5]=1
  for j in range(len(cases)):
   curve=run26(lo,hi,cfg,review,ex[0],ex[1],protect,cases[j],False,src,sel[key:key+1],*s)
   a,w=curve[0],curve[1];n=len(w)
   for col in range(8):out[i,j,col]=a[(1,2,4,6,8,5,7,3)[col]]
   best=-1.e5
   for k in range(n-3):best=max(best,w[k]+w[k+1]+w[k+2]+w[k+3])
   out[i,j,8]=(w.sum()-best)/(n-4)
   out[i,j,9]=min(w[:n//2].mean(),w[n//2:].mean())
   out[i,j,10]=w[-min(n,52):].mean()
 return out
def prepare_grid(grid,p):
 keys,inds=np.unique(grid[:,:4],axis=0,return_inverse=True)
 q=np.column_stack([inds.ravel(),grid[:,4:]]).astype('i')
 pred=inbound(keys,*p[1:],start23)
 return q,pred
def tests(z,minN):
 ret,dd,mdd,n,vol,total,win,worst,trim,half,last=z.transpose(2,0,1)
 ok=(n.min(1)>=minN)&(dd.min(1)>=-.03)
 score=.25*ret.min(1)+.2*ret.mean(1)+.3*trim.min(1)+.25*half.min(1)+.04*dd.mean(1)+.009*mdd.min(1)-.035*vol.mean(1)
 return ok,score
def gridlearn():
 # Candidate set fixed for every future quarter.
 core=[[tm,rank,env,sale,r,h,amt,2,300] for tm,rank,env,sale,(r,h),amt in itertools.product(
 [0,1,2,3,6,10],[0,4,7,9],[0,1,3],[0,2,4],[(0,5),(1,5),(2,5),(3,5),(4,5),(5,5),(6,5),(7,5),(9,5),(10,5),(11,5),(12,5),(13,5),(14,5),(15,5),(3,2),(5,2),(1,3)],[25,45])]
 only=[fixed[:4]+[r,d]+fixed[6:] for r,d in itertools.product(range(len(styles)),[2,3,5]) if r or d==5]
 return np.array(core+only,'i')
def grow(x,allow):
 s=x.copy()
 for i in range(4):
  s=.8*s+.2*np.median(x,axis=i,keepdims=True)
 return s.ravel()
def train(m,p,ex,dyn):
 tick=time.time();grid=gridlearn();q,pr=prepare_grid(grid,p);core=grid[:,6]>0
 assert np.flatnonzero(core).tolist()==list(range(core.sum()))
 result={}
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(start23,lo-360)
  z=trial(pre,lo,q,pr,p[0],ex,dyn,np.array(primary,'i'))
  minN=max(12,round(.08*(lo-pre)))
  ok,b=tests(z,minN)
  score=b.copy();score[core]=grow(b[core].reshape(6,4,3,3,18,2),ok[core])
  for tag,elig in dict(walk=~core,joint=core,defense=core&(grid[:,6]<=25)&(z[:,:,0].min(1)>0),direct=core&(grid[:,4]==0),extend=core&(grid[:,4]>0)).items():
   keep=ok&elig
   idx=int(np.argmax(np.where(keep,score,-np.inf)))
   chosen=grid[idx].tolist() if keep.any() else fixed[:6]+[0,2,300]
   row=dict(first=date(pre),last=date(lo-1),start=date(lo),end=date(hi-1),tested=int(elig.sum()),valid=int(keep.sum()),minN=minN,plan=chosen,prior=z[idx].tolist() if keep.any() else [])
   result.setdefault(tag,[]).append(row)
  print('frozen',names[m],date(lo),len(grid),ok.sum(),round(time.time()-tick,2),flush=True)
 save(work/f'walk{m}.json',result)
 for tag,seq in result.items():
  a=replay(m,p,ex,path([v['plan'] for v in seq]),detail=False)
  print(names[m],tag,np.round(np.array(metrics26(a))[[0,1,2,6,7]]*100,3),flush=True)
def search(m,p,ex,dyn,end):
 # Independent parameter sweep, rerun from scratch for the first 104 weeks.
 tic=time.time()
 base=np.array([[t,r,c,s,u,5,b,2,300] for t,r,c,s,u,b in itertools.product(
 [0,1,2,3,4,5,6,7,8,9,10,12,14,15,16,17,18,19,20,21,22,23,24,25],[0,2,4,6,7,8,9],[0,1,2,3,4,5,6],range(5),range(17),[35,55])],'i')
 cutoff=72 if end==T else 48
 q,pr=prepare_grid(base,p)
 case=np.array([0],'i')
 part=[]
 for low in range(0,len(base),40000):
  part.append(trial(start,end,q[low:low+40000],pr,p[0],ex,dyn,case))
  print('sweep',names[m],end,min(low+40000,len(base)),round(time.time()-tic,1),flush=True)
 z=np.concatenate(part);u=z[:,0]
 ok=(u[:,3]>=cutoff)&(u[:,1]>=-.03)
 # Take high returns, drawdown-adjusted and strong across both halves, before extending budgets.
 v=u.copy();v[:,0]+=2*np.minimum(0,v[:,1]+.03)
 aa=[]
 for arr in (v[:,0],v[:,0]+.18*v[:,1]+.01*v[:,2],v[:,8]+.4*v[:,9]):
  aa.append(np.argsort(np.where(u[:,3]>=cutoff,arr,-np.inf))[-1500:])
 # Include leaders from every conditional rule, giving each an opportunity for refinement.
 for i in range(len(styles)):
  aa.append(np.argsort(np.where((base[:,4]==i)&(u[:,3]>=cutoff),v[:,0],-np.inf))[-100:])
 top=np.unique(base[np.concatenate(aa),:5],axis=0)
 add=np.array([[*x,h,b,k,w] for x in top for h,b,(k,w) in itertools.product([2,3,5],[20,30,40,45,50,60,70,80,90],[(1,300),(2,250),(2,400)]) if h==5 or x[4]],'i')
 print('refine',names[m],len(add),round(time.time()-tic,1),flush=True)
 q,pr=prepare_grid(add,p)
 z2=trial(start,end,q,pr,p[0],ex,dyn,case)
 u=np.vstack([u,z2[:,0]]);g=np.vstack([base,add])
 ok=(u[:,3]>=cutoff)&(u[:,1]>=-.03)
 leaders=[]
 for arr in [u[:,0],u[:,0]+.2*u[:,1]+.01*u[:,2],u[:,8]+.35*u[:,9]]:
  leaders.extend(np.argsort(np.where(ok,arr,-np.inf))[-3000:].tolist())
 ix=np.unique(leaders)
 g1=g[ix]
 q,pr=prepare_grid(g1,p)
 z=trial(start,end,q,pr,p[0],ex,dyn,np.array(primary,'i'))
 np.testing.assert_allclose(z[:,0],u[ix],atol=1.e-10)
 feasible,rank=tests(z,cutoff)
 ans=dict(end=date(end-1),base=len(base),refine=len(add),qualified=int(ok.sum()),hit=int(np.sum(ok&(u[:,0]>=.018))),stressed=len(ix),valid=int(feasible.sum()),allHit=int(np.sum(feasible&(z[:,:,0].min(1)>=.018))),minN=cutoff)
 for name,values in [('highest',z[:,0,0]),('lowest',np.where(feasible,z[:,:,0].min(1),-np.inf)),('robust',np.where(feasible,rank,-np.inf))]:
  i=int(np.argmax(values));assert np.isfinite(values[i])
  best=dict(plan=g1[i].tolist(),train=z[i].tolist())
  if end<T:
   a=[replay(m,p,ex,g1[i],k,False,lo=end) for k in scenes.values()]
   best['validation']=[metrics26(c) for c in a]
   best['weekly']=np.column_stack(a[0][1:3]).tolist()
  ans[name]=best
  print('best',names[m],name,date(end-1),round(100*z[i,0,0],4),best.get('validation',[[None]])[0][0],g1[i].tolist(),round(time.time()-tic,1),flush=True)
 if end==anchor and ans['hit']:
  idx=np.flatnonzero(ok&(u[:,0]>=.018))
  np.savez(work/f'qualified{m}.npz',plans=g[idx],train=u[idx])
 save(work/f'search{m}-{end}.json',ans)
def go():
 s=execution();ex=extra()
 for m in ([int(v) for v in sys.argv[2:]] or range(3)):
  p=getpack(m,s);dyn=baseline(m)[0]
  if sys.argv[1]=='train':train(m,p,ex,dyn)
  if sys.argv[1]=='search':
   for end in [anchor,T]:
    if not (work/f'search{m}-{end}.json').exists():search(m,p,ex,dyn,end)
  del p;gc.collect()
if __name__=='__main__':go()
