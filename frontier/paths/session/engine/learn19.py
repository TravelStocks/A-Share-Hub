"""Quarter-locked forecasts of short-horizon net P&L. Each slot is fitted separately."""
from base19 import *
import lightgbm as lgb
from scipy.stats import rankdata
import warnings
from numba import njit
@njit(cache=True)
def scale(x,d):
 # Point-in-time cross-sectional standardized values with bounded outliers.
 n,p=x.shape
 z=np.zeros(x.shape,np.float32);l=0
 while l<n:
  h=l+1
  while h<n and d[h]==d[l]:h+=1
  for k in range(p):
   v=0.;s=0.;m=0
   for i in range(l,h):
    a=x[i,k]
    if np.isfinite(a):s+=a;v+=a*a;m+=1
   if m<4:continue
   s/=m;v=max(0.,v/m-s*s)**.5
   if v<1.e-6:continue
   for i in range(l,h):
    a=x[i,k]
    if np.isfinite(a):z[i,k]=min(3.,max(-3.,(a-s)/v))
  l=h
 return z
def train(slot,extra=True):
 t=time.time()
 rows,ids=rows19()
 ii=np.flatnonzero(ids[:,1]==slot)
 rr=rows[ii];ids=ids[ii];d=ids[:,0];j=ids[:,2]
 labs,x=fields(rr)
 bar=tape19()[d,j,clock[slot]]
 cash=bar[:,5]/100.
 # capacity observed before submitting a possible order
 extras=np.column_stack([np.log1p(cash),np.log1p(bar[:,4]),bar[:,3]/np.maximum(bar[:,0],1)-1,
  bar[:,3]/np.maximum(bar[:,2],1)-1,bar[:,3]/np.maximum(bar[:,1],1)-1])
 x=np.column_stack([x,extras]).astype('f')
 labs=labs+['logBarMoney','logBarVolume','barBody','barFromLow','barFromHigh']
 if extra:
  for key in ['prefix','memory']:
   v=np.load(out/f'{key}.npz')
   np.testing.assert_array_equal(rows,v['rows'])
   x=np.column_stack([x,v['x'][ii]]).astype('f')
   labs+=v['names'].tolist()
 assert len(set(labs))==len(labs),[s for s in labs if labs.count(s)>1]
 assert np.isfinite(x[~np.isnan(x)]).all()
 y=np.load(out/'labels.npy',mmap_mode='r')[ii].astype('d')
 ok=np.isfinite(y).all((1,2))
 a=y[:,0];b=y[:,1]
 # A failed purchase should have zero cash impact, not be classified as a profitable trade.
 med=.5*(a+b)
 low=np.minimum(a,b)
 # Train only on sufficiently liquid, valid signals. No future fill condition.
 seen=ok&(cash>=150.)
 def center(row):
  n=np.maximum(1,np.bincount(d[seen],minlength=T))
  mean=np.bincount(d[seen],weights=row[seen],minlength=T)/n
  return row-.85*mean[d]
 targets=[center(np.clip(.7*med[:,0]+.3*low[:,0],-.055,.085)),
          center(np.clip(.7*med[:,1]+.3*low[:,1],-.085,.115)),
          (low[:,0]>.0075).astype('d'),(low[:,1]<-.023).astype('d'),
          center(np.clip(med@np.array([.1,.2,.3,.4]),-.105,.16))]
 if not extra:targets=targets[:2]
 z=scale(x,d)
 answer=np.full((len(ii),len(targets)+2),np.nan,'f')
 logs=[];gains=np.zeros((len(targets),len(labs)))
 for lo,hi in zip(qs[:-1],qs[1:]):
  tr=seen&(d>=lo-500)&(d+7<lo)
  test=(d>=lo)&(d<hi)
  assert d[tr].max()+7<lo
  w=np.exp(.001*(d[tr]-lo))/np.maximum(25.,np.bincount(d[tr])[d[tr]])**.5
  w/=w.mean()
  # Uniform regression shrinkage, fixed before any evaluation.
  u=z[tr].astype(float);mat=u.T*w
  wR=np.linalg.solve(mat@u+np.eye(u.shape[1])*(.13*len(u)),mat@np.column_stack(targets[:2])[tr])
  answer[test,-2:]=z[test]@wR
  del u,mat
  dat=lgb.Dataset(x[tr],weight=w,label=targets[0][tr],free_raw_data=True)
  for k,r in enumerate(targets):
   if k:dat.set_label(r[tr])
   cfg=dict(objective='binary' if k in (2,3) else 'regression',num_leaves=12,max_depth=5,min_data_in_leaf=280,
    max_bin=47,bin_construct_sample_cnt=1000000,feature_fraction=1.,bagging_freq=0,learning_rate=.055,lambda_l2=15,
    force_col_wise=True,deterministic=True,num_threads=4,seed=190,verbosity=-1)
   model=lgb.train(cfg,dat,num_boost_round=72)
   answer[test,k]=model.predict(x[test],num_threads=4)
   gains[k]+=model.feature_importance('gain');del model
  del dat
  log=dict(trainStart=date(d[tr].min()),trainEnd=date(d[tr].max()),lastOutcome=date(d[tr].max()+7),tr=int(tr.sum()),first=date(lo),last=date(hi-1),samples=int(test.sum()))
  logs.append(log)
  if (len(logs)-1)%3==0:print(slot,extra,log['first'],log['tr'],log['samples'],round(time.time()-t,1),flush=True)
 assert np.isfinite(answer[d>=qs[0]]).all()
 name=('full' if extra else 'plain')+str(slot)
 np.savez(out/f'{name}.npz',rows=rr,x=answer)
 save(dest/f'{name}.json',dict(slot=slot,features=labs,training=logs,importance=gains.tolist(),rows=len(d),valid=int(seen.sum())))
 print('done',name,round(time.time()-t,1),flush=True)
if __name__=='__main__':
 for u in [int(a) for a in sys.argv[2:]] or [11,10,0]:train(u,sys.argv[1]=='full')
