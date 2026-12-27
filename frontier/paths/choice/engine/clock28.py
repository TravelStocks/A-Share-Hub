"""Weight by count to date, not the eventual number of qualifying bars in a stock-day."""
from fit28 import *
@njit(cache=True)
def ordinal(z):
 n=np.zeros(10000,'i');a=np.zeros(len(z),'i')
 for i in range(len(z)):
  d,k,j,_=z[i]
  if i==0 or d!=z[i-1,0]:n[:]=0
  n[j]+=1;a[i]=n[j]
 return a
def refit():
 tic=time.time();z,full,res,net,w,missing,bad=setup()
 d,k,j,_=z.T;slot=d*45+k
 nth=ordinal(z)
 assert np.sum(nth==1)==int(round(w.sum()))
 assert np.array_equal(np.flatnonzero(nth==1),np.sort(np.unique(d*10000+j,return_index=True)[1]))
 pred=np.full((len(z),3,4),np.nan,'f');folds=[]
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  left=max(21,lo-484);tr=np.flatnonzero((d>=left)&(d+7<lo));te=np.flatnonzero((d>=lo)&(d<hi))
  assert np.isfinite(res[tr]).all() and d[tr].max()+7<lo
  train=full[tr];test=full[te];target=res[tr]
  age=(.6+.4*(d[tr]-left)/(lo-left)).astype('f')
  wt=age/nth[tr].astype('f');wt/=wt.mean()
  pred[te,0]=lin(train,target,wt,test,.25)
  first=nth[tr]==1
  pred[te,2]=lin(train[first],target[first],age[first],test,.25)
  params=dict(objective='regression',learning_rate=.06,num_leaves=12,min_data_in_leaf=550,lambda_l2=110,feature_fraction=.73,max_bin=47,verbosity=-1,feature_pre_filter=False,seed=728,num_threads=5,deterministic=True,force_col_wise=True)
  trset=lgb.Dataset(train,label=target[:,0].copy(),weight=wt,params=params,free_raw_data=False)
  for h in range(4):
   trset.set_label(target[:,h].copy());tree=lgb.train(params,trset,num_boost_round=55)
   pred[te,1,h]=tree.predict(test,num_threads=5)
   del tree
  del trset,train,test
  folds.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),mature=date(d[tr].max()+7),start=date(lo),end=date(hi-1),rows=len(tr),unique=int(first.sum()),testing=len(te),signature=hsh(pred[te]),training=hsh(tr)))
  print(qi,date(lo),int(first.sum()),len(te),round(time.time()-tic,2),flush=True)
 assert np.isfinite(pred[d>=start23]).all()
 np.save(work/'clock',pred);np.save(work/'nth',nth)
 info=dict(folds=folds,diagnosis=[])
 # This analysis is descriptive. The eventual count never goes into the ordinal rule.
 for pi,(l,h) in enumerate([(start,anchor),(anchor,T-7)]):
  for lo,hi in [(1,1),(2,3),(4,8),(9,45)]:
   a=(d>=l)&(d<h)&(nth==1)&(1./w>=lo-.001)&(1./w<=hi+.001)
   info['diagnosis'].append(dict(period=pi,lo=lo,hi=hi,n=int(a.sum()),avg=net[a].mean(axis=0,dtype='d').tolist(),censored=int(missing[a].sum())))
 save(pub/'clock.json',info)
if __name__=='__main__':refit()
