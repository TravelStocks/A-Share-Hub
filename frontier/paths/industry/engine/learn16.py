"""Predict stock and industry-relative gains. Never learn labels from the prediction period."""
from catalog import *
def load_features(rows,x):
 cols=old.get(old.build8/'training.json')['features']
 for fn in [old.build/'capital.npz',old.build/'peer.npz',work/'sector.npz']:
  z=np.load(fn)
  assert np.array_equal(rows,z['rows'])
  x=np.column_stack([x,z['x'].astype('f')]);cols+=z['names'].tolist()
 assert x.shape[1]==len(cols) and not np.isinf(x).any()
 return cols,x,z['sector'].astype(int)
def train():
 t=time.time()
 rows,ids,x,y,pred=old.source()
 while not (dist/'sector.json').exists():time.sleep(4)
 cols,x,g=load_features(rows,x)
 d=ids[:,0];good=np.isfinite(y).all((1,2));assert g.min()>=0 and g.shape==d.shape
 # The labels are from the R8 frozen account, using the weaker of normal and delayed returns.
 # Treat any unfilled purchase as no trade. Do not extrapolate a sale for censored outcomes.
 safe=y.min(axis=1).astype(float)
 long=safe@np.array([.12,.18,.28,.42])
 short=safe@np.array([.55,.30,.10,.05])
 risk=long-.25*np.maximum(-.025-long,0)
 def center(col,key):
  return col-(np.bincount(key[good],weights=col[good],minlength=key.max()+1)/np.maximum(1,np.bincount(key[good],minlength=key.max()+1)))[key]
 centered=center(risk,d)
 relative=center(centered,d*(g.max()+1)+g)
 targets=[center(short,d),centered,relative,(long>.022).astype(float)]
 labels=['overnight','carry','within','advance']
 z=np.full((len(rows),len(targets)),np.nan,'f');training=[]
 gain=np.zeros((len(targets),x.shape[1]))
 ns=np.bincount(d[good],minlength=T)
 for a,b in zip(qs[:-1],qs[1:]):
  train=good&(d<a-7)&(d>=max(0,a-500));idx=(d>=a)&(d<b)
  assert d[train].max()+7<a and d[idx].min()>=a
  first=asday(d[train].min());last=asday(d[train].max())
  lens=[]
  for j,target in enumerate(targets):
   use=train.copy()
   if j==2:
    k=d*(g.max()+1)+g
    use&=(np.bincount(k[good],minlength=k.max()+1)[k]>=3)
   w=np.exp(.0016*(d[use]-a))/np.sqrt(np.maximum(ns[d[use]],10));w/=w.mean()
   lens.append(int(use.sum()))
   d0=old.lgb.Dataset(x[use],label=target[use],weight=w)
   cfg=dict(objective='binary' if j==3 else 'regression',num_threads=4,num_leaves=12,min_data_in_leaf=130,max_bin=63,learning_rate=.045,max_depth=5,lambda_l2=12,bagging_fraction=.84,bagging_freq=5,feature_fraction=.90,seed=16160+j,verbosity=-1,deterministic=True,force_col_wise=True)
   fit=old.lgb.train(cfg,d0,num_boost_round=70);z[idx,j]=fit.predict(x[idx],num_threads=4)
   gain[j]+=fit.feature_importance('gain');del fit,d0
  training.append(dict(first=first,last=last,lastOutcome=asday(d[train].max()+7),start=asday(a),end=asday(b-1),counts=lens,test=int(idx.sum())))
  print(asday(a),lens,int(idx.sum()),round(time.time()-t,2),flush=True)
 assert np.isfinite(z[d>=qs[0]]).all()
 np.savez(work/'fit.npz',rows=rows,x=z)
 save(dist/'training.json',dict(names=labels,features=cols,weights=gain.tolist(),periods=training,rows=len(rows),complete=int(good.sum())))
if __name__=='__main__':train()
