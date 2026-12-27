"""Reweight training stock-days, retain censored labels, distinguish absolute return from peer strength."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'round27'))
from flow27 import *
from fit25 import grouped
import hashlib
root=Path(__file__).resolve().parent
r27=root.parent/'round27';pub=root/'release';work=root/'build'
def hsh(x):return hashlib.sha256(np.ascontiguousarray(x).view('u1')).hexdigest()
def labels28(d):
 a=np.load(old25/'build'/'y.npy')
 y=a[:,0]*.60+a[:,1]*.40
 bad=~np.isfinite(y)
 mature=d+7<T
 assert not np.any(np.isfinite(y[~mature]))
 missing=np.any(bad,axis=1)&mature
 # Conservative training stress, never applied to realised account exits.
 x=np.where(np.isfinite(a),a,-.25)
 ref=x[:,0]*.6+x[:,1]*.4
 ref[~mature]=np.nan
 return np.clip(ref,-.14,.14),missing,bad
def setup():
 z,x=data();d,u,j,_=z.T;slot=d*45+u
 assert np.all(slot[1:]>=slot[:-1])
 y,missing,bad=labels28(d)
 vote=d.astype('int64')*10000+j
 n=np.bincount(vote)
 w=1./n[vote]
 # Unit and clock weights exist for training only; none enters predictors.
 mean,nameslot=grouped(y,slot)
 target=(y-mean[slot]).astype('f')
 keep='ret gap move vwap fade speed cash bar industry broad lockedPremium yRet r5 risk since eventCash resetQty under5 age eventBoards previousClose sectorAge prePeak'.split()
 core=np.array(x[:,[fields.index(t) for t in keep]],order='C')
 full=np.column_stack([x,scale(core,slot)])
 return z,full,target,y,w,missing,bad
def learn():
 tic=time.time();z,full,res,net,w,missing,bad=setup()
 d,k,j,_=z.T;slot=d*45+k
 results=np.full((len(d),5,4),np.nan,'f');folds=[]
 # First four quarters supply parameter training, from 2024 all 12 are evaluated.
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  left=max(21,lo-484)
  tr=np.flatnonzero((d>=left)&(d+7<lo));te=np.flatnonzero((d>=lo)&(d<hi))
  assert d[tr].max()+7<lo and np.isfinite(res[tr]).all()
  assert np.isclose(w[tr].sum(),len(np.unique(d[tr]*10000+j[tr])))
  train=full[tr];test=full[te];target=res[tr]
  wt=(w[tr]*(.6+.4*(d[tr]-left)/(lo-left))).astype('f');wt/=wt.mean()
  results[te,0]=lin(train,target,wt,test,.25)
  results[te,2]=lin(train,target,np.ones(len(tr),'f')*(.6+.4*(d[tr]-left)/(lo-left)),test,.25)
  clean=~missing[tr];raw=net[tr]
  if clean.all():results[te,3]=results[te,0]
  else:
   adj=raw.copy()
   avg=grouped(raw[clean],slot[tr][clean])[0]
   adj=(adj-avg[slot[tr]]).astype('f')
   results[te,3]=lin(train[clean],adj[clean],wt[clean],test,.25)
  # Separate uncentered risk forecast, magnitude of negative outcomes.
  results[te,4]=lin(train,np.maximum(0.,-raw),wt,test,.5)
  params=dict(objective='regression',learning_rate=.06,num_leaves=12,min_data_in_leaf=550,lambda_l2=110,feature_fraction=.73,max_bin=47,verbosity=-1,feature_pre_filter=False,seed=728,num_threads=5,deterministic=True,force_col_wise=True)
  trset=lgb.Dataset(train,label=target[:,0],weight=wt,params=params,free_raw_data=False)
  for h in range(4):
   trset.set_label(target[:,h]);tree=lgb.train(params,trset,num_boost_round=55)
   results[te,1,h]=tree.predict(test,num_threads=5)
   del tree
  del trset,train,test
  folds.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),mature=date(d[tr].max()+7),start=date(lo),end=date(hi-1),rows=len(tr),units=int(round(w[tr].sum())),censored=int(missing[tr].sum()),testing=len(te),signature=hsh(results[te]),training=hsh(tr)))
  print(qi,date(lo),len(tr),int(round(w[tr].sum())),int(missing[tr].sum()),len(te),round(time.time()-tic,2),flush=True)
 assert np.isfinite(results[d>=start23]).all()
 np.save(work/'rated',results)
 info=dict(folds=folds,rows=len(z),units=int(round(w.sum())),mature=int((d+7<T).sum()),censored=int(missing.sum()),censoredUnits=len(np.unique((d*10000+j)[missing])),censoredBySale=bad[d+7<T].sum(0).tolist(),signals=int((d>=start).sum()),days=int(round(w[d>=start].sum())),last=date(T-1))
 save(pub/'fit.json',info)
if __name__=='__main__':learn()
