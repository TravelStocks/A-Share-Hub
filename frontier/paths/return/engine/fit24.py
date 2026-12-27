"""Market clock + cross-sectional prediction. Hold-out labels never enter fitting."""
from base24 import *
import gc
def fit():
 began=time.time()
 rows,x=data();d,u,j,age=rows.T;slot=d*12+u;n=T*12
 labels=np.load(work/'y.npy')
 response=np.clip(labels[:,0]*.60+labels[:,1]*.40,-.14,.14)
 avg,count=sample(response,slot);target=(response-avg[slot]).astype('f')
 del labels,response
 # Contemporaneous cross-sectional ranks, no full-day aggregation.
 reduced=['ret','gap','move','vwap','fade','speed','cash','bar','industry','broad','lockedPremium','yRet','r5','risk','since','eventCash','resetQty','under5','age','eventBoards','previousClose','sectorAge','prePeak']
 feature=np.column_stack([x[:,fields.index(s)] for s in reduced])
 climate=np.column_stack([slotFeatures().reshape(n,-1),np.eye(12)[np.arange(n)%12],grouped(feature,slot)[0],np.log1p(np.bincount(slot,minlength=n))]).astype('f')
 norm=scale(feature,slot)
 del feature
 full=np.column_stack([x,norm]);del norm
 pred=np.full((len(rows),3,4),np.nan,'f');prior=np.full((n,4),np.nan,'f')
 notes=[];gc.collect()
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  left=max(21,lo-484)
  tr=np.flatnonzero((d>=left)&(d+7<lo)&np.isfinite(target).all(1));te=np.flatnonzero((d>=lo)&(d<hi))
  cand=np.flatnonzero((count>0)&(np.arange(n)//12>=left)&(np.arange(n)//12+7<lo))
  assert d[tr].max()+7<lo and cand.max()//12+7<lo
  to=np.arange(lo*12,hi*12)
  w=np.sqrt(np.minimum(count[cand],30));const=grouped(avg[cand],cand%12,w)[0][:12]
  prior[to]=const[to%12]+.5*lin(climate[cand],avg[cand]-const[cand%12],w,climate[to],1.6)
  if len(tr)>175000:tr=np.sort(np.random.default_rng(qi+2400).choice(tr,175000,replace=False))
  wt=(np.maximum(5,count[slot[tr]])**-.5*(.6+.4*(d[tr]-left)/(lo-left))).astype('f');wt/=wt.mean()
  train=full[tr];test=full[te];y=target[tr]
  pred[te,0]=lin(train,y,wt,test,.25)
  pred[te,2]=lin(train[:,:54],y,wt,test[:,:54],.25)
  params=dict(objective='regression',learning_rate=.063,num_leaves=15,min_data_in_leaf=420,lambda_l2=80,feature_fraction=.73,max_bin=47,verbosity=-1,feature_pre_filter=False,seed=724,num_threads=5,deterministic=True,force_col_wise=True)
  trset=lgb.Dataset(train,label=y[:,0],weight=wt,params=params,free_raw_data=False)
  for h in range(4):
   trset.set_label(y[:,h]);tree=lgb.train(params,trset,num_boost_round=65)
   pred[te,1,h]=tree.predict(test,num_threads=5)
   del tree
  del trset,train,test
  notes.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),mature=date(d[tr].max()+7),start=date(lo),end=date(hi-1),rows=len(tr),testing=len(te),slots=len(cand)))
  print(qi,date(lo),len(tr),len(te),round(time.time()-began,2),flush=True)
 assert np.isfinite(pred[d>=start23]).all()
 np.savez(work/'alpha.npz',pred=pred,prior=prior)
 save(pub/'learn.json',notes)
if __name__=='__main__':fit()
