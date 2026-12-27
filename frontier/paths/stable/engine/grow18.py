"""Low-depth non-subsampled trees. Training-only offsets and coarse input bins."""
from common18 import *
import lightgbm as lgb
def grow(snap,more):
 t=time.time()
 rows,ids,cols,x,y=dataset(snap,more)
 d=ids[:,0];valid=np.isfinite(y).all((1,2))
 # The return labels include zero when no purchase was possible. Failed sales are censored.
 w=np.minimum(y[:,0],y[:,1]).astype(float)
 ymean=.50*(y[:,0]+y[:,1]).astype(float)
 def center(r):
  n=np.bincount(d[valid],minlength=T);sm=np.bincount(d[valid],weights=r[valid],minlength=T)
  return r-.8*(sm/np.maximum(n,1))[d]
 targets=[center(np.clip(w[:,0],-.09,.12)),center(np.clip(w[:,1],-.10,.14)),center(np.clip(w@np.array([.1,.15,.3,.45]),-.12,.17))]
 labels=['open','pm','carry']
 if more:
  targets=[center(np.clip(ymean@np.array([.6,.3,.07,.03]),-.09,.12)),(w[:,0]>.012).astype(float),(w[:,1]<-.025).astype(float)]
  labels=['recent','win','lose']
 out=np.full((len(ids),3),np.nan,'f')
 qslog=[];importance=np.zeros((3,len(cols)))
 for lo,hi in zip(qs[:-1],qs[1:]):
  tr=(d<lo-7)&(d>=lo-(360 if more else 500))&valid
  test=(d>=lo)&(d<hi)
  assert d[tr].max()+7<lo
  weights=np.exp(.001*(d[tr]-lo))/np.sqrt(np.maximum(25,np.bincount(d[tr])[d[tr]]))
  weights/=weights.mean()
  dat=lgb.Dataset(x[tr],weight=weights,label=targets[0][tr])
  for j,r in enumerate(targets):
   if j:dat.set_label(r[tr])
   # No row or column sampling, bin calculation covers all training records.
   cfg=dict(objective='binary' if more and j else 'regression',num_leaves=8 if more else 6,max_depth=3,min_data_in_leaf=480,
    max_bin=31,bin_construct_sample_cnt=1000000,feature_fraction=1.,bagging_freq=0,learning_rate=.065,lambda_l2=30,
    force_col_wise=True,deterministic=True,num_threads=4,seed=180,verbosity=-1)
   model=lgb.train(cfg,dat,num_boost_round=52)
   out[test,j]=model.predict(x[test],num_threads=4)
   importance[j]+=model.feature_importance('gain')
   del model
  del dat
  qslog.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),lastOutcome=date(d[tr].max()+7),start=date(lo),end=date(hi-1),samples=int(tr.sum()),test=int(test.sum())))
  print(snap,more,date(lo),int(tr.sum()),round(time.time()-t,1),flush=True)
 assert np.isfinite(out[d>=qs[0]]).all()
 stem=('microtrees-' if more else 'trees-')+snap
 np.savez(work/(stem+'.npz'),rows=rows,x=out)
 save(dist/(stem+'.json'),dict(names=labels,features=cols,importance=importance.tolist(),training=qslog,rows=len(rows),complete=int(valid.sum())))
if __name__=='__main__':
 for snap in (sys.argv[2:] or ['fix','base']):grow(snap,int(sys.argv[1]))
