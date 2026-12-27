"""Pre-quarter forecasts. Labels simulated separately with the next five-minute fill and T+1 exits."""
from base34 import *
from engine26 import px,fee
import lightgbm as lgb
from concurrent.futures import ThreadPoolExecutor
def equalFit():
 z,x=records();tic=time.time()
 y=np.load(work/'labels.npy')
 keep=[k for k in range(x.shape[1]) if k not in [1,2,3,4,5,39,62,81,83,84,85]]
 d=z[:,0]
 feat=np.empty((len(z),len(keep)+13),'f')
 for k,j in enumerate(keep):feat[:,k]=x[:,j]
 for j in range(10):feat[:,len(keep)+j]=(np.rint(x[:,83]).astype('i')>>j)&1
 for j in range(3):feat[:,len(keep)+10+j]=((z[:,3]>>(10*j))&1023)>0
 cuts=qs;pred=np.full((len(z),4),np.nan,'f');logs=[]
 for q,(lo,hi) in enumerate(zip(cuts[:-1],cuts[1:])):
  a=int(np.searchsorted(d,max(t0,lo-324)));b=int(np.searchsorted(d,lo-5))
  c=int(np.searchsorted(d,lo));e=int(np.searchsorted(d,hi))
  assert d[b-1]+3<lo and d[c]==lo and d[e-1]<hi
  tr=np.arange(a,b)
  if len(tr)>158000:
   rng=np.random.default_rng(3400+int(lo))
   tr=np.sort(rng.choice(tr,158000,replace=False))
  wt=np.power(.5,(lo-d[tr])/200.)
  # Keep recency weights, normalize event mass within each observed day.
  ct=np.bincount(d[tr]);old=wt*np.clip(np.sqrt(350/ct[d[tr]]),.45,2.)
  wt/=ct[d[tr]];wt*=old.sum()/wt.sum()
  np.testing.assert_allclose(np.bincount(d[tr],weights=wt)[ct>0]/np.power(.5,(lo-np.flatnonzero(ct))/200.),old.sum()/np.power(.5,(lo-np.flatnonzero(ct))/200.).sum(),rtol=1.e-9)
  # Label-only cross-sectional baseline: demean by the contemporaneous set.
  # Include only rows already in the training cut and within the retained training sample.
  ticks=d[tr]*45+z[tr,1];freq=np.bincount(ticks)
  def transform(h):
   base=np.clip(y[tr,h%2],-.15,.15)
   if h<=1:return base
   return base-np.bincount(ticks,weights=base)[ticks]/(freq[ticks]+3.)
  train=feat[tr];sample=feat[c:e]
  def task(h):
   isprob=False
   params=dict(objective='binary' if isprob else 'regression',learning_rate=.061,num_leaves=13,min_data_in_leaf=147,lambda_l2=30,feature_fraction=.82,max_bin=39,verbosity=-1,feature_pre_filter=False,seed=3414+(h%2),num_threads=2,deterministic=True,force_col_wise=True)
   label=transform(h)
   model=lgb.train(params,lgb.Dataset(train,label=label,weight=wt,params=params),num_boost_round=53)
   return model.predict(sample,num_threads=2)
  with ThreadPoolExecutor(4) as pool:
   for h,v in enumerate(pool.map(task,range(4))):pred[c:e,h]=v
  assert np.isfinite(pred[c:e]).all()
  logs.append(dict(train=date(d[tr[0]]),last=date(d[tr[-1]]),labelThrough=date(d[tr[-1]]+3),begin=date(lo),end=date(hi-1),rows=len(tr),test=e-c,days=int((ct>0).sum()),maxBefore=float(np.bincount(d[tr],weights=old).max()/old.sum()),maxAfter=float(np.bincount(d[tr],weights=wt).max()/wt.sum())))
  print(q,date(lo),len(tr),e-c,np.round(pred[c:e].mean(0),5),round(time.time()-tic,1),flush=True)
 np.save(work/'equal.npy',pred)
 save(pub/'equalFit.json',dict(fields=[fields34[k] for k in keep]+[f"touch{j}" for j in range(10)]+["moon","bibabu","laiqu"],rounds=logs))
if __name__=='__main__':equalFit()
