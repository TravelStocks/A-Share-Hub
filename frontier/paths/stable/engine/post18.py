"""Retrospective return boundary on the fully revised sample. Never used for quarterly rules."""
from roll18 import *
def broad():
 box=np.indices((4,24,10,10,6,8),dtype='i').reshape((6,-1)).T
 n=len(box)
 return np.ascontiguousarray(np.column_stack([box,np.tile([45,300,1],(n,1))]),dtype='i')
def score(pack,params,k):
 return batch(start,T,params,pack[1],pack[2],pack[0],k)
def reserve(acc,x,z):
 # Keep the strongest return and risk-adjusted paths overall and by component.
 valid=(z[:,6]>=60)&(z[:,2]>=-.048)
 def best(obj,mask,n):
  ids=np.flatnonzero(mask)
  if len(ids)>n:ids=ids[np.argpartition(-obj[ids],n-1)[:n]]
  acc.update([tuple(y) for y in x[ids,:6].tolist()])
 for obj in (z[:,1],z[:,1]+.3*z[:,2]+.034*z[:,4]):
  best(obj,valid,800)
  best(obj,valid&(z[:,2]>=-.03),500)
  for j in [1,4,5]:
   for val in np.unique(x[:,j]):best(obj,valid&(x[:,j]==val),8)
def search(m):
 t=time.time()
 pack=data('clean',m)
 grid=broad()
 initial=np.vstack([score(pack,p,0) for p in np.array_split(grid,24)])
 acc=set()
 reserve(acc,grid,initial)
 print(names[m],'broad',len(grid),len(acc),initial[:,1].max(),round(time.time()-t,1),flush=True)
 reserve_only=np.array([[*rule,s,b,z] for rule in sorted(acc) for s,b,z in itertools.product([25,35,45,55,65,75,85,95],[150,250,350],[1,2]) if (s,b,z)!=(45,300,1)],'i')
 new=np.vstack([score(pack,p,0) for p in np.array_split(reserve_only,6)])
 x=np.vstack([grid,reserve_only]);z=np.vstack([initial,new])
 # Different ranking methods can produce the same path. Count parameter vectors, not unique return streams.
 qualified=(z[:,2]>=-.03)&(z[:,6]>=72)
 good=np.flatnonzero(qualified)
 keep=set()
 for obj in [z[:,1],z[:,1]+.25*z[:,2]+.03*z[:,4]]:
  keep.update(good[np.argsort(-obj[good],kind='stable')[:2400]].tolist())
  for r in range(24):
   g=good[x[good,1]==r]
   keep.update(g[np.argsort(-obj[g],kind='stable')[:60]].tolist())
 joint=np.flatnonzero(qualified&(z[:,1]>=.018));keep.update(joint.tolist())
 idx=np.array(sorted(keep))
 print(names[m],'size',len(x),len(good),len(joint),len(idx),z[good,1].max(),round(time.time()-t,1),flush=True)
 v=np.stack([z[idx],*[score(pack,x[idx],k) for k in primary[1:]]],axis=1)
 ok=(v[:,:,2].min(1)>=-.03)&(v[:,:,6].min(1)>=72)
 floor=v[:,:,1].min(1)
 ids=set()
 def best(y,mask,n=160):
  ix=np.flatnonzero(mask);ids.update(ix[np.argsort(-y[ix],kind='stable')[:n]].tolist())
 best(floor,ok,1000);best(v[:,0,1],ok)
 best(v[:,0,1],np.ones(len(v),bool))
 best(floor+v[:,:,4].min(1)*.03,ok)
 # Evaluate the exact same parameters on both historical vintages.
 j=np.array(sorted(ids));x2=x[idx[j]]
 other=[]
 for s in ('base','fix'):
  a=data(s,m);other.append(np.stack([score(a,x2,k) for k in primary],axis=1));del a
 allcases=np.stack([*other,v[j]],axis=1)
 valid=(allcases[:,:,:,2].min((1,2))>=-.03)&(allcases[:,:,:,6].min((1,2))>=72)
 def item(y,q):
  if not q.any():return None
  i=int(np.argmax(np.where(q,y,-np.inf)))
  return dict(plan=x2[i].tolist(),tests=allcases[i][:,:,[1,2,4,6]].tolist())
 record=dict(grid=len(grid),extended=len(new),qualified=int(len(good)),joint=len(joint),stress=len(idx),passed=int(ok.sum()),full=int((ok&(floor>=.018)).sum()),repeated=len(j),allPass=int(valid.sum()),maxRet=item(v[j,0,1],np.ones(len(j),bool)),floor=item(floor[j],ok[j]),robust=item(allcases[:,:,:,1].min((1,2)),valid))
 for key in ['maxRet','floor','robust']:
  f=record[key]
  if f:print(names[m],key,f['plan'],f['tests'][2][0],round(time.time()-t,1),flush=True)
 save(work/f'post-{m}.json',record)
if __name__=='__main__':
 from numba import set_num_threads
 set_num_threads(4)
 for m in (0,1,2):search(m)
