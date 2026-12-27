"""Quarter-specific rankers use matured event outcomes. No date in a test quarter contributes a label to its own fit."""
from research import *
def fit():
 tic=time.time()
 ids,_,x=read();d,u,j,_=ids.T
 desc=old.get(old.out/'names.json')['features']
 env=np.load(old.out/'state.npz')['env']
 # The first completed candle, same-stock and same-session. The peer data exclude the candidate itself.
 b=old.loadbars()[d,j,0,:];c=b[:,3].astype('f');o=b[:,0].astype('f')
 v=np.maximum(b[:,4].astype('f'),1)
 first=c/o-1
 extra=np.column_stack([first,(1+x[:,3])/(1+first)-1,c*v/np.maximum(1,b[:,5].astype('f')*10000)-1,
   np.log1p(v),x[:,49]-env[d,0,1],x[:,11]/x[:,9],x[:,12]/x[:,9],x[:,2]-x[:,49],np.exp(x[:,28])*x[:,29]]).astype('f')
 f=np.column_stack([x,extra]);assert not np.isinf(f).any()
 desc+=['firstMove','afterFirst','firstAway','firstVolume','marketAfterFirst','strongShare','boardShare','edgeMarket','barAmount']
 del extra,b,c,o,v
 y=np.load(work/'targets.npy');ok=np.isfinite(y).all((1,2))
 g=d*12+u;n=np.maximum(1,np.bincount(g[ok],minlength=T*12))
 v=y.mean(axis=1)
 raw=[v[:,0],v[:,1],v[:,2],v[:,3],np.minimum(y[:,0],y[:,1])@np.array([.35,.25,.22,.18],dtype='f')]
 targets=[]
 for z in raw:
  center=np.bincount(g[ok],weights=z[ok],minlength=T*12)/n
  targets.append((z-.8*center[g]-.20*np.maximum(-.03-z,0)).astype('f'))
 results=np.full((len(x),len(raw)),np.nan,'f')
 history=[];gain=np.zeros((len(raw),len(desc)))
 for a,e in zip(qs[:-1],qs[1:]):
  valid=np.flatnonzero((d>=a-500)&(d<a-7)&ok)
  # Fixed seed. Keep at least one row from every mature time slice.
  rng=np.random.default_rng(1300+int(a));sample=valid
  if len(valid)>240000:
   _,fi=np.unique(g[valid],return_index=True)
   sample=np.union1d(rng.choice(valid,240000,replace=False),valid[fi+rng.integers(np.diff(np.r_[fi,len(valid)]))])
  test=(d>=a)&(d<e)
  assert d[sample].max()+7<a and np.array_equal(np.unique(g[sample]),np.unique(g[valid]))
  w=np.exp(-.0015*(a-d[sample]))/np.sqrt(np.maximum(20,n[g[sample]]))
  dataset=old.lgb.Dataset(f[sample],label=targets[0][sample],weight=w/w.mean())
  live=f[test]
  for ix,y0 in enumerate(targets):
   if ix:dataset.set_label(y0[sample])
   p=dict(objective='regression',num_leaves=15,min_data_in_leaf=220,max_bin=63,learning_rate=.063,num_threads=5,max_depth=5,bagging_freq=4,feature_fraction=.80,bagging_fraction=.85,lambda_l2=9,seed=130+ix,verbosity=-1,deterministic=True,force_col_wise=True)
   model=old.lgb.train(p,dataset,num_boost_round=60)
   results[test,ix]=model.predict(live,num_threads=5);gain[ix]+=model.feature_importance('gain')
  del model,dataset,live
  history.append(dict(first=asday(a),last=asday(e-1),labelsThrough=asday(d[sample].max()+7),fromDay=asday(d[sample].min()),through=asday(d[sample].max()),pool=len(valid),sample=len(sample),test=int(test.sum())))
  print(history[-1],round(time.time()-tic,1),flush=True)
 assert np.isfinite(results[d>=qs[0]]).all()
 np.save(work/'scores13',results)
 save(dist/'training.json',dict(features=desc,gain=gain.tolist(),history=history,events=len(y),usable=int(ok.sum()),censored=int(((d<T-7)&~ok).sum()),immature=int((d>=T-7).sum()),evaluated=int((d>=start).sum())))
if __name__=='__main__':fit()
