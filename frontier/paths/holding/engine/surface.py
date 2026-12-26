"""Exploratory sensitivity surface. Compare every budget/rank/exit at each opening threshold."""
from policies import *
lower=np.arange(40,71,5)
upper=[.5,.75,1.,1.25,1.5,1.75,2.,None]
def sensitivity():
 result=dict(lower=lower.tolist(),upper=upper,models={})
 env=np.load(out/'state.npz')['env'][:,0,:]
 breadth,market=env[:,:2].T
 for m,key in enumerate(names):
  a=data(m);alg=a[0]
  subset=np.arange(len(grid)).reshape(3,5,6,len(filters),6,4)[0,0,:,0].ravel()
  template=grid[subset];trials=[]
  prior=np.load(build8/(key+'-after.npy'))
  naive=prior[:,subset]
  h=np.flatnonzero((entries[:,0]==0)&(entries[:,1]==0)&(entries[:,3]==0))
  assert (entries[h,2]==np.arange(6)).all()
  for i,p in enumerate(lower):
   for j,q in enumerate(upper):
    gate=(breadth>=p/100)
    if q is not None:gate&=market<q/100
    trials.append(np.where(gate,alg[h],-1))
  signal=np.vstack(trials)
  v=np.tile(template,(len(trials),1))
  v[:,0]=np.repeat(np.arange(len(trials)*6),24)
  z=np.array([sweep(start,T,v,k,(signal,*a[1:])) for k in (0,2,3,1,6)]).reshape(5,len(trials),len(template),-1)
  same=3*len(upper)+3
  assert np.allclose(z[:,same],prior[:,subset+48],rtol=0,atol=1.e-10)
  eligible=(z[:,:,:,6]>=72)&(z[:,:,:,2]>=-.04)
  feasible=np.min(np.where(eligible,z[:,:,:,1],-np.inf),axis=0)
  i,b=np.unravel_index(np.argmax(feasible),feasible.shape)
  bi,bj=np.unravel_index(np.argmax(np.where(eligible[0],z[0,:,:,1],-np.inf)),feasible.shape)
  def record(i,k):
   r=template[k]
   selected=description(m,r).split(' · ');selected[3]=f'上涨≥{lower[i//len(upper)]}%' + (f'且均涨<{upper[i%len(upper)]}%' if upper[i%len(upper)] is not None else '')
   return dict(cell=int(i),rule=int(k),description=' · '.join(selected),results=[stats(t) for t in z[:,i,k]])
  cells=[]
  for l,p in enumerate(trials):
   x=z[:,l];ok=eligible[:,l]
   useful=(x[0,:,6]>=72)&(naive[0,:,6]>=72)
   if not useful.any():
    cells.append(dict(n=0,eligible=0,peak=None,robust=None,median=None,diff=None));continue
   vals=x[:,useful,1];diff=vals-naive[:,useful,1]
   cells.append(dict(n=int(useful.sum()),better=int((diff[0]>0).sum()),allBetter=int((diff>0).all(axis=0).sum()),
     median=np.median(vals,axis=1).tolist(),diff=np.median(diff,axis=1).tolist(),dd=float(np.median(x[0,useful,2])),
     profiting=int((vals[0]>0).sum()),meeting=int(((x[0,:,1]>=.018)&(x[0,:,2]>=-.04)).sum()),eligible=int(ok[0].sum()),
     peak=float(x[0,ok[0],1].max()) if ok[0].any() else None,robust=float(feasible[l].max()) if np.isfinite(feasible[l].max()) else None))
  matches=((z[:,:,:,1]>=.018)&(z[:,:,:,2]>=-.04)).sum(axis=(1,2))
  result['models'][key]=dict(cells=cells,highest=record(bi,bj),robust=record(i,b),matches=matches.tolist(),tested=len(v))
  print(key,len(v),matches,z[0,bi,bj,1],feasible[i,b],record(bi,bj)['description'],flush=True)
 write(public/'surface.json',result)
if __name__=='__main__':sensitivity()
