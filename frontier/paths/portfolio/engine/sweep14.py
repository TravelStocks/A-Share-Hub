from plans14 import *
stress=[0,10,11,3,12]
def historic(a,m):
 tick=time.time()
 every=[(l,w,b,g) for l,w,b,g in itertools.product([2,3],[2,4,6,9,-1],[10,0,2,4,-1],range(8))]
 grid_old=[[s,*v] for s in range(len(base_tags)) for v in every]
 # Fresh combinations are capped below 96k to keep this full five-scene search reproducible.
 cand=[(2,2,2,0),(2,2,2,1),(2,2,2,3),(3,0,0,0),(3,1,0,1)]
 cand.extend((2,w,b,g) for w,b,g in itertools.product([4,6,9],[10,2],[0,1,2,3,6]))
 grid_new=[[s+len(base_tags),*v] for s in range(len(combos)) for v in cand]
 grid=np.array(grid_old+grid_new,'i');base=batch(start,T,grid,0,a)
 ok=(base[:,2]>=-.04)&(base[:,6]>=72)&(base[:,22]>=10)
 print(names[m],len(grid),ok.sum(),round(time.time()-tick,1),flush=True)
 v=grid[ok];z=[base[ok]]
 for k in stress[1:]:
  z.append(batch(start,T,v,k,a))
  print(names[m],k,round(time.time()-tick,1),flush=True)
 z=np.stack(z,axis=1)
 eligible=(z[:,:,2]>=-.04)&(z[:,:,6]>=72)&(z[:,:,22]>=10)
 joint=eligible&(z[:,:,1]>=.018)
 safe=eligible.all(axis=1);floor=z[:,:,1].min(axis=1)
 def best(mask,metric):
  indices=np.flatnonzero(mask)
  if not len(indices):return None
  i=indices[np.argmax(metric[indices])]
  return dict(rule=v[i].tolist(),stats=[describe(row) for row in z[i]])
 result=dict(n=len(grid),books=len(combos),qualified=len(v),joint=int(joint[:,0].sum()),allQualified=int(safe.sum()),allJoint=int(joint.all(axis=1).sum()),
    high=best(eligible[:,0],z[:,0,1]),steady=best(safe,floor),
    new=best((v[:,0]>=len(base_tags))&safe,floor),
    cautious=best(safe&(v[:,2]>=0)&(v[:,3]>=0)&(budgets[v[:,2]]<=.7)&(budgets[v[:,3]]<=.7)&(z[:,:,4].min(axis=1)>=-.2),floor),
    active=best(safe&(z[:,:,22].min(axis=1)>=30),floor))
 for t in ['high','steady','cautious','new','active']:
  row=result[t];assert row is not None
  print(names[m],t,row['rule'],[round(item['ret']*100,3) for item in row['stats']],row['stats'][0]['extra'],flush=True)
 save(work/(names[m]+'-hist.json'),result)
def adaptive(a,m):
 # The adaptive sleeve uses 2023-onward source plans only. It never imports the fitted R12 paths.
 p0=[len(base_tags)+i for i,((p,e,b),t,g,r) in enumerate(combos) if e in [0,1,2] and b in [0,1,3] and t in [0,1,timeids[3]] and r in [0,3,4] and g==3]
 # Compare the same universe with / without overlap under identical per-name budgets.
 p1=[(1,w,w,0) for w in [2,4,6]]+[(2,w,b,g) for w,b,g in itertools.product([2,4,6],[10,2],[0,1,2,3])]+[(3,1,0,g) for g in [0,1]]
 grid=np.array([[s,*v] for s in p0 for v in p1],'i')
 count=len(p1);assert len(p0)==162
 fam=grid[:,1]
 mask={'flex':fam>0,'single':fam==1,'double':fam==2,'protect':(fam>0)&(grid[:,2]<=4)}
 ans={k:[] for k in mask}
 ans.update({k:[] for k in ['priorFlex','priorGuard']})
 # First plan frozen at the opening primary source and model-timed exit. Learn only allocation.
 anchor=np.array([[len(base_tags)+combos.index(((0,0,0),0,3,0)),*v] for v in p1],dtype='i')
 ticks=time.time()
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([batch(lo,h,grid,k,a) for k in stress],axis=1)
  ok=(z[:,0,6]>=22)&(z[:,:,6].min(axis=1)>=15)&(z[:,:,2].min(axis=1)>=-.04)
  r=z[:,:,1];u=(.5*r.min(axis=1)+.5*r.mean(axis=1)+.11*z[:,:,2].mean(axis=1)+.021*z[:,:,4].min(axis=1)-.04*z[:,:,8].mean(axis=1))
  score=u.reshape(len(p0),count)
  # Pool across allocation neighbors. Use only same-capacity neighbors in the single-position control.
  def pick(tag,test,grade):
   good=test&ok
   if tag in ['priorGuard','protect']:
    good&=(z[:,:,4].min(axis=1)>=-.20)&(r.min(axis=1)>0)
   if tag=='double':good&=(z[:,0,22]>=4)
   ix=np.flatnonzero(good)
   i=ix[np.argmax(grade[ix])] if len(ix) else -1
   ans[tag].append(dict(start=asday(h),end=asday(end-1),cutoff=asday(h-1),begin=asday(lo),tested=int(test.sum()),eligible=len(ix),
     rule=grid[i].tolist() if i>=0 else [-1,1,2,2,0],training=describe(z[i,0]) if i>=0 else None))
  for tag,test in mask.items():
   group=np.where(test.reshape(len(p0),count)[0])[0]
   stable=.55*score+.3*np.median(score[:,group],axis=1,keepdims=True)+.15*np.median(score,axis=0,keepdims=True)
   pick(tag,test,stable.ravel())
  for tag in ('priorFlex','priorGuard'):
   pick(tag,grid[:,0]==anchor[0,0],u)
  print(names[m],asday(h),len(grid),round(time.time()-ticks,2),flush=True)
 save(work/(names[m]+'-walk.json'),ans)
if __name__=='__main__':
 for m in [2,0,1]:
  ctx,_=model(m)
  adaptive(ctx,m)
  historic(ctx,m)
