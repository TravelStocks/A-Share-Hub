"""Estimate how much of a prior rolling score survives fees. No future return enters X."""
from core20 import *
import lightgbm as lgb
import warnings
def observations():
 z=np.load(work/'labels.npz')
 ids=z['ids'];y=z['y']
 assert np.array_equal(np.load(out/'stock.npz')['ids'],ids)
 # Regular, delayed and delayed with doubled slippage, each net of charges.
 target=y[:,0]*.55+y[:,1]*.30+y[:,2]*.15
 considered=np.array([.09,.12,.16,.20])
 # symmetric truncation applies only to fit, not the P&L, calibration reports or stress tests
 return ids,np.clip(target,-considered,considered)
def grp(x,k,n,weights=None):
 return np.column_stack([np.bincount(k,weights=v if weights is None else v*weights,minlength=n) for v in x.T])
def lin(x,y,test,w,alpha):
 # learn all normalization constants exclusively inside a training fold
 with warnings.catch_warnings():
  warnings.simplefilter('ignore')
  mu=np.nanmean(x,axis=0);sig=np.nanstd(x,axis=0)
 ix=np.isfinite(mu)&(sig>1.e-6)
 def norm(v):return np.nan_to_num(np.clip((v[:,ix]-mu[ix])/sig[ix],-3.,3.).astype('f8'))
 a=norm(x);b=norm(test)
 w=w/w.sum();baseline=w@y
 mean=w@a;a-=mean;b-=mean
 moment=a.T*w
 beta=np.linalg.solve(moment@a+alpha*np.eye(a.shape[1]),moment@(y-baseline))
 return b@beta+baseline
def stock():
 t=time.time()
 ids,y=observations()
 pack=[np.load(work/f'short{m}.npz') for m in range(3)]
 ix=np.concatenate([v['ix'] for v in pack])
 x=np.vstack([v['x'] for v in pack])
 m=np.concatenate([np.full(len(v['ix']),i,'i') for i,v in enumerate(pack)])
 d=ids[ix,0];k=np.searchsorted(slots,ids[ix,1]);g=(3*d+k)*3+m
 labels=pack[0]['cols'].tolist()+names
 x=np.column_stack([x,np.eye(3,dtype='f')[m]])
 valid=np.isfinite(y[ix]).all(1)
 n=np.bincount(g[valid],minlength=T*9)
 true=y[ix]
 means=grp(true[valid],g[valid],T*9)/np.maximum(1,n[:,None])
 delta=true-means[g]
 pred=np.full((len(ix),2,4),np.nan,'f')
 audits=[];gain=np.zeros((4,len(labels)))
 for lo,hi in zip(qs[2:-1],qs[3:]):
  sel=valid&(d>=lo-504)&(d+7<lo)
  future=(d>=lo)&(d<hi)
  assert d[sel].max()+7<lo and not (sel&future).any()
  weights=np.exp(.001*(d[sel]-lo))/np.maximum(8,n[g[sel]])**.5
  weights/=weights.mean()
  # Do not use observed outcomes in centering at prediction time.
  pred[future,0]=lin(x[sel],delta[sel],x[future],weights,.18)
  dat=lgb.Dataset(x[sel],weight=weights,label=delta[sel,0])
  for j in range(4):
   if j:dat.set_label(delta[sel,j])
   cfg=dict(objective='regression',num_leaves=8,max_depth=4,min_data_in_leaf=220,max_bin=47,
    bin_construct_sample_cnt=1000000,learning_rate=.048,lambda_l2=25,feature_fraction=1.,bagging_freq=0,force_col_wise=True,
    deterministic=True,num_threads=4,seed=200,verbosity=-1)
   model=lgb.train(cfg,dat,num_boost_round=68)
   pred[future,1,j]=model.predict(x[future],num_threads=4)
   gain[j]+=model.feature_importance('gain')
   del model
  del dat
  audits.append(dict(first=date(d[sel].min()),last=date(d[sel].max()),lastPossible=date(d[sel].max()+7),begin=date(lo),end=date(hi-1),train=int(sel.sum()),predict=int(future.sum())))
  print(date(lo),sel.sum(),future.sum(),round(time.time()-t,1),flush=True)
 assert np.isfinite(pred[d>=first]).all()
 for a in range(3):
  np.savez(work/f'alpha{a}.npz',ix=ix[m==a],x=pred[m==a])
 save(pub/'skill.json',dict(fields=labels,importance=gain.tolist(),folds=audits,rows=len(ix),uniqueRows=len(np.unique(ix)),target=['T+1 open','T+1 14:30','T+2 14:30','T+4 14:30']))
def market():
 ids,y=observations()
 z=np.load(work/'breadth.npz')
 br=z['x'].astype(float);keys=z['names'].tolist()
 env=env19()[0]
 assert br.shape==(T,3,len(keys))
 x=np.concatenate([br,env],axis=2).reshape(T*3,-1)
 x=np.column_stack([x,np.tile(np.eye(3),(T,1))])
 d=np.repeat(np.arange(T),3);s=np.tile(np.arange(3),T)
 audits=[]
 for m in range(3):
  v=np.load(work/f'short{m}.npz');ix=v['ix']
  label=y[ix];k=np.searchsorted(slots,ids[ix,1]);g=ids[ix,0]*3+k
  valid=np.isfinite(label).all(1)
  n=np.bincount(g[valid],minlength=T*3)
  means=grp(label[valid],g[valid],T*3)/np.maximum(1,n[:,None])
  pred=np.full((T*3,2,4),np.nan)
  for lo,hi in zip(qs[2:-1],qs[3:]):
   train=(n>0)&(d>=lo-504)&(d+7<lo)
   test=(d>=lo)&(d<hi)
   assert d[train].max()+7<lo and not (train&test).any()
   w=np.exp(.001*(d[train]-lo))*np.sqrt(np.minimum(n[train],12))
   # Strong regularization because stocks sharing a clock also share price shocks.
   pred[test,1]=lin(x[train],means[train],x[test],w,3.)
   for u in range(3):
    i=train&(s==u)
    pred[test&(s==u),0]=np.average(means[i],axis=0,weights=np.exp(.001*(d[i]-lo))*np.sqrt(np.minimum(n[i],12)))
   audits.append(dict(who=names[m],begin=date(lo),last=date(d[train].max()),lastPossible=date(d[train].max()+7),n=int(train.sum())))
  assert np.isfinite(pred[d>=first]).all()
  np.savez(work/f'climate{m}.npz',x=pred.reshape(T,3,2,4))
 save(pub/'climate.json',dict(names=keys+['marketWidth','marketReturn','widthChange','hs300','down','up','premium','dispersion','seal','repair','morning','afternoon','late'],windows=audits))
if __name__=='__main__':
 if 'market' in sys.argv:market()
 else:stock()
