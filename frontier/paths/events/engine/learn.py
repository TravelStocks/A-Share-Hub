"""Prediction for variable-time decisions. Targets are never consulted when constructing the candidate list."""
from scan import *
sys.path.insert(0,str(ROOT/'ml'))
import lightgbm as lgb
@njit(cache=True)
def vwap(b):
 return min(b[1]/100.,max(b[2]/100.,b[5]*100./max(1,b[4])))
@njit(cache=True)
def outcomes(ids,tape,up,dn,fac,slots):
 z=np.full((len(ids),3),np.nan)
 for i in range(len(ids)):
  d,u,j,_=ids[i];k=slots[u]
  if d+5>=len(tape):continue
  price=tape[d,j,k,3]/100.
  for p in range(3):
   bar=tape[d,j,k+1+(1 if p==2 else 0)]
   opening=bar[0]/100.
   if bar[4]<10000 or not dn[d,j]+.001<opening<up[d,j]-.001 or abs(opening/price-1)>.01000001:
    z[i,p]=0.;continue
   cost=vwap(bar)
   begin=0 if p==0 else 42 if p==1 else 1
   for r in range(begin,48*5):
    day=d+1+r//48;b=tape[day,j,r%48]
    if b[4]<10000 or b[0]/100.<=dn[day,j]+.001:continue
    z[i,p]=min(.18,max(-.18,vwap(b)/cost*fac[day,j]/fac[d,j]-1-.00312))
    break
 return z
def fit():
 ids,scores,x=read();d,u=ids[:,:2].T
 z=np.load(path/'features.npz');fac=np.load(path/'daily.npz')['fac']
 y=outcomes(ids,loadbars(),z['up'][offset:],z['down'][offset:],fac[offset:],clock)
 good=np.isfinite(y).all(axis=1)
 np.save(out/'outcomes',y)
 print('complete',len(y),sum(good),flush=True)
 batch=d*S+u
 n=np.maximum(1,np.bincount(batch[good],minlength=T*S))
 blend=.35*y[:,0]+.30*y[:,1]+.35*y[:,2]
 mean=np.bincount(batch[good],weights=blend[good],minlength=T*S)/n
 targets=[blend-mean[batch],blend-.20*np.maximum(-.025-blend,0.),(blend>.008).astype(float)]
 predictions=np.full(y.shape,np.nan,dtype='f');records=[];begin=time.time()
 for yr in [2023,2024,2025,2026]:
  end=int(ds.searchsorted(str(yr)));cut=int(ds.searchsorted(str(yr+1)))
  tr=(d>=max(0,end-500))&(d<end-5)&good
  te=(d>=end)&(d<cut)
  assert d[tr].max()+5<end
  w=np.exp(-.001*(end-d[tr]))/np.sqrt(np.maximum(10,n[batch[tr]]))
  w/=w.mean()
  log=dict(year=yr,firstTrain=str(ds[d[tr].min()].date()),lastSignal=str(ds[d[tr].max()].date()),lastOutcome=str(ds[d[tr].max()+5].date()),
    firstLive=str(ds[end].date()),train=int(tr.sum()),test=int(te.sum()))
  records.append(log);print(log,flush=True)
  dataset=lgb.Dataset(x[tr],label=targets[0][tr],weight=w)
  xt=x[te]
  for p,target in enumerate(targets):
   if p:dataset.set_label(target[tr])
   options=dict(objective='binary' if p==2 else 'regression',num_leaves=24,min_data_in_leaf=480,max_bin=63,learning_rate=.057,
    num_threads=4,max_depth=6,bagging_freq=5,feature_fraction=.83,bagging_fraction=.8,lambda_l2=12,seed=761+3*p,verbosity=-1,deterministic=True,force_col_wise=True)
   model=lgb.train(options,dataset,num_boost_round=75)
   predictions[te,p]=model.predict(xt,num_threads=4)
   print(yr,p,round(time.time()-begin,1),flush=True)
  del model,xt,dataset
  assert np.isfinite(predictions[te]).all()
 np.save(out/'pred',predictions);save(out/'train.json',records)
if __name__=='__main__':fit()
