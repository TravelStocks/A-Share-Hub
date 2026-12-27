"""Fixed 104/52 week replay and a separate retrospective search. The final block is restarted in cash."""
from sim19 import *
from numba import set_num_threads
cut=int(ds.searchsorted('2025-12-29'))
assert weeks[cut]-weeks[start]==104 and weeks[T-1]-weeks[cut]==51
def grid():
 # Fixed-size screening, then a local expansion of exposure on the better paths.
 raw=np.indices((6,4,16,6,8,8),dtype='i').reshape(6,-1).T
 return np.ascontiguousarray(np.column_stack([raw,np.tile([45,300,1],(len(raw),1))]),dtype='i')
def simulate19(x,p,l,h,k,trace=False):
 s,w,allow,route=p
 cfg,prot,src,choose=prepare(l,h,x,w,allow,route)
 return run(l,h,cfg,prot,k,trace,src,choose,*s)
def evaluate(x,p,l,h,k):
 return np.vstack([batch(l,h,block,*p,k) for block in np.array_split(x,max(1,(len(x)+14999)//15000))])
def unit(v):
 return dict(ret=float(v[0]),dd=float(v[1]),mdd=float(v[2]),count=int(v[3]),vol=float(v[4]),total=float(v[5]),win=float(v[6]),worst=float(v[7]))
def measure(x,p,l,h):
 v=np.array([simulate19(x[None,:],p,l,h,k)[0][[1,2,4,6,8,5,7,3]] for k in scenarios.values()])
 return [unit(r) for r in v]
def search(m,p,end):
 t=time.time();l=start
 short=end==cut;minimum=48 if short else 72
 x=grid();z=evaluate(x,p,l,end,0)
 def best(idx,score,num):
  return idx[np.argsort(-score[idx],kind='stable')[:num]]
 initial=len(x)
 add=set()
 mask=(z[:,1]>=-.048)&(z[:,3]>=minimum*.80)
 # No validation-period statistics used for expanding, filtering or ranking the 104-week rules.
 for score in [z[:,0],z[:,0]+.25*z[:,1]+.025*z[:,2]]:
  def include(ok,n):
   idx=best(np.flatnonzero(mask&ok),score,n);add.update(map(tuple,x[idx,:6]))
  include(z[:,1]>=-.03,700);include(mask,600)
  for j in [0,2,5]:
   for value in np.unique(x[:,j]):include(x[:,j]==value,18)
 x2=np.array([[*a,s,b,u] for a in sorted(add) for s,b,u in itertools.product([25,35,45,55,65,75,85,95],[150,250,350],[1,2])],'i')
 x=np.vstack([x,x2]);z=np.vstack([z,evaluate(x2,p,l,end,0)])
 good=(z[:,1]>=-.03)&(z[:,3]>=minimum)
 keep=set(np.flatnonzero(good&(z[:,0]>=.018)))
 for score in [z[:,0],z[:,0]+.25*z[:,1]+.025*z[:,2]]:
  keep.update(best(np.flatnonzero(good),score,2200))
  for j in [0,2]:
   for value in np.unique(x[:,j]):keep.update(best(np.flatnonzero(good&(x[:,j]==value)),score,70))
 ix=np.array(sorted(keep))
 v=np.stack([z[ix],*[evaluate(x[ix],p,l,end,k) for k in primary[1:]]],axis=1)
 ok=(v[:,:,1].min(1)>=-.03)&(v[:,:,3].min(1)>=minimum)
 strong=v[:,:,0].min(1)
 assert ok.any()
 winners={'maxRet':int(np.argmax(v[:,0,0])),'floor':int(np.argmax(np.where(ok,strong,-np.inf)))}
 obj=dict(trainedThrough=date(end-1),screened=initial,expanded=len(x2),qualified=int(good.sum()),success=int((good&(z[:,0]>=.018)).sum()),tested=len(ix),qualifiedFive=int(ok.sum()),successFive=int((ok&(strong>=.018)).sum()))
 for tag,i in winners.items():
  plan=x[ix[i]]
  result=dict(plan=plan.tolist(),stats=[unit(one) for one in v[i]])
  if short:
   result['validation']=measure(plan,p,cut,T)
   curve=simulate19(plan[None,:],p,cut,T,0)
   result['weekly']=np.column_stack(curve[1:3]).tolist()
  obj[tag]=result
  print(names[m],end,tag,len(x),obj['success'],plan.tolist(),np.round(v[i,0,:4],5),round(strong[i],6),'held',round(result['validation'][0]['ret'],6) if short else '-',round(time.time()-t,1),flush=True)
 save(out/f'search{m}-{end}.json',obj)
if __name__=='__main__':
 set_num_threads(4);s=execution()
 for h in [cut,T]:
  for m in range(3):
   search(m,data(m,s),h)
