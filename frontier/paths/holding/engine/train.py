"""Quarterly fit for distinct sale horizons, purged by seven trading days."""
from inputs import *
sys.path.insert(0,str(ROOT/'ml'))
import lightgbm as lgb
qs=np.array([int(ds.searchsorted(str(d.date()))) for d in pd.date_range('2023-01-01','2027-01-01',freq='QS')])
def fit():
 starttime=time.time()
 meta=json.loads((out/'names.json').read_text(encoding='utf8'))
 rows,ids=select();d,u=ids[:,:2].T
 hist=np.load(build8/'memory.npz',allow_pickle=False)
 assert np.array_equal(rows,hist['rows'])
 raw=read()[2][rows]
 extra=hist['x'];x=np.column_stack([raw,extra]).astype('f')
 assert not np.isinf(x).any()
 names_all=meta['features']+hist['names'].tolist()
 assert x.shape[1]==len(names_all)
 profits=np.load(build8/'outcomes.npy')
 good=np.isfinite(profits).all(axis=(1,2))
 label=.60*profits[:,0]+.40*profits[:,1]
 # De-mean within the same time and date. Today's market return is unavailable at trade time.
 key=d*S+u;n=np.maximum(1,np.bincount(key[good],minlength=T*S))
 targets=[]
 for j in range(4):
  y=label[:,j].astype(float)
  center=np.bincount(key[good],weights=y[good],minlength=T*S)/n
  targets.append(y-.75*center[key]-.15*np.maximum(-.04-y,0))
 # separate sign classifier for next-session sale
 targets.append((label[:,0]>.005).astype(float))
 predictions=np.full((len(x),5),np.nan,'f')
 scope=[];importance=np.zeros((len(targets),x.shape[1]))
 for first,end in zip(qs[:-1],qs[1:]):
  train=(d>=max(0,first-500))&(d<first-7)&good
  live=(d>=first)&(d<end)
  assert d[train].max()+7<first and d[live].min()>=first
  weights=np.exp(-.0015*(first-d[train]))/np.sqrt(np.maximum(20,n[key[train]]))
  weights/=weights.mean()
  tmp=lgb.Dataset(x[train],label=targets[0][train],weight=weights)
  for j,y in enumerate(targets):
   if j:tmp.set_label(y[train])
   options=dict(objective='binary' if j==4 else 'regression',num_leaves=16,min_data_in_leaf=240,max_bin=63,learning_rate=.06,num_threads=5,max_depth=5,bagging_freq=4,feature_fraction=.78,bagging_fraction=.82,lambda_l2=9,seed=815+j,verbosity=-1,deterministic=True,force_col_wise=True)
   model=lgb.train(options,tmp,num_boost_round=62)
   predictions[live,j]=model.predict(x[live],num_threads=5)
   importance[j]+=model.feature_importance('gain')
  del model,tmp
  assert np.isfinite(predictions[live]).all()
  scope.append(dict(firstTrain=asday(d[train].min()),lastTrain=asday(d[train].max()),lastLabel=asday(d[train].max()+7),first=asday(first),end=asday(end-1),sample=int(train.sum()),live=int(live.sum())))
  print(asday(first),train.sum(),live.sum(),round(time.time()-starttime,1),flush=True)
 np.save(build8/'predictions',predictions)
 write(build8/'training.json',dict(features=names_all,scope=scope,importance=importance.tolist(),rows=len(x),complete=int(good.sum())))
if __name__=='__main__':fit()
