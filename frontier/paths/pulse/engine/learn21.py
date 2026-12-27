"""Fit stock and market effects separately, excluding every outcome that is not yet observable."""
from base21 import *
import warnings,lightgbm as lgb
from learn19 import scale
def lin(a,b,w,test,penalty=.75):
 with warnings.catch_warnings():
  warnings.simplefilter('ignore')
  mu=np.nanmean(a,axis=0);sd=np.nanstd(a,axis=0)
 ix=np.isfinite(sd)&(sd>1.e-6)
 def norm(v):return np.nan_to_num(np.clip((v[:,ix]-mu[ix])/sd[ix],-3.,3.).astype('f'))
 z=norm(a);v=norm(test)
 w=(w/w.sum()).astype('f');avg=w@b;ctr=w@z;z-=ctr;v-=ctr
 q=z.T*w
 beta=np.linalg.solve(q@z+penalty*np.eye(z.shape[1]),q@(b-avg))
 return v@beta+avg
def grouped(y,s,w=None):
 if w is None:w=np.ones(len(s))
 n=T*12
 count=np.bincount(s,w,minlength=n)
 return np.column_stack([np.bincount(s,r*w,minlength=n) for r in y.T])/np.maximum(1.e-10,count[:,None]),count
def sample(y,s,minc=1):
 ok=np.isfinite(y).all(axis=1)
 average,count=grouped(y[ok],s[ok])
 return average,count
def fit(m,Y):
 starttime=time.time()
 v=np.load(work/f'seq{m}.npz');ix=v['ix'];z=ids[ix]
 d,u,j,flag=z.T;key=12*d+u;keyN=T*12
 aux=v['aux']
 mask=np.r_[0:48,58:70]
 a=np.column_stack([x[ix[:,None],mask],aux]).astype('f')
 norm=scale(a,key)
 # Same-clock standardized predictors plus interactions with trajectory. No calendar ID feature.
 pick=np.r_[[col(n) for n in ['ret','sectorR','turn','lead','away','activity','gap','move','amt','risk20','r3','prior','rel5','expansion','proximity','bounce','sectorBreadth','fade','strong','speed','inBar','dist20','rel20','daypos','vel']],60+np.array([0,1,2,3,4,5,13,14,22])]
 sw=norm[:,pick]
 rep=v['kind']>0
 a=np.column_stack([a,norm,sw*rep[:,None],sw*(u>=6)[:,None]]).astype('f')
 del norm,sw
 y=Y[ix]
 avg,count=sample(y,key)
 target=y-avg[key]
 # Climate row maps only to information at this same timestamp. No individual outcome in the predictors.
 flux=np.load(work/'flux.npz')['x'].reshape(keyN,-1)
 freq=np.bincount(key,minlength=keyN)
 ctx=np.column_stack([env.reshape(keyN,-1),flux,np.log1p(freq),np.eye(12)[np.arange(keyN)%12],
          grouped(np.column_stack([a[:,col(k)] for k in ['gap','away','risk20','sectorR','ret','activity']]+[rep,aux[:,15]]),key)[0]]).astype('f')
 pred=np.full((len(ix),3,4),np.nan,'f');market=np.full((keyN,4),np.nan,'f');means=market.copy()
 notes=[]
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  pre=max(20,lo-504)
  tr=np.flatnonzero((d>=pre)&(d+7<lo)&np.isfinite(target).all(1))
  test=np.flatnonzero((d>=lo)&(d<hi))
  s=key[tr]
  trainSlots=np.flatnonzero((count>0)&(np.arange(keyN)//12>=pre)&(np.arange(keyN)//12+7<lo))
  teSlots=np.arange(lo*12,hi*12)
  assert d[tr].max()+7<lo and d[tr].min()>=pre and trainSlots[-1]//12+7<lo
  # Date-clock means shrink thin observations towards the trailing clock average.
  bytime=lambda i:i%12
  g=bytime(trainSlots);weights=np.sqrt(np.minimum(count[trainSlots],25))
  cm=grouped(avg[trainSlots],g,weights)[0][:12]
  means[teSlots]=cm[bytime(teSlots)]
  base=lin(ctx[trainSlots],avg[trainSlots]-cm[g],weights,ctx[teSlots],1.1)
  market[teSlots]=base+means[teSlots]
  rng=np.random.default_rng(2100+m*50+qi)
  # Bounded working set sampled only among the eligible past observations.
  if len(tr)>140000:tr=np.sort(rng.choice(tr,140000,replace=False))
  w=(np.maximum(4,count[key[tr]])**-.5*(.65+.35*(d[tr]-pre)/(lo-pre))).astype('f')
  w/=w.mean()
  learn=a[tr];to=a[test];labels=target[tr].astype('f')
  pred[test,0]=lin(learn,labels,w,to,.28)
  # One ensemble for execution through next day and one for the later exits.
  params=dict(objective='regression',learning_rate=.065,num_leaves=13,min_data_in_leaf=340,
      lambda_l2=50,feature_fraction=.68,max_bin=47,verbosity=-1,feature_pre_filter=False,
      seed=721+m,num_threads=5,deterministic=True,force_col_wise=True)
  # Trees use raw measurements and their contemporaneous standardized values.
  train=lgb.Dataset(learn[:,:168],label=labels[:,0],weight=w,params=params,free_raw_data=False)
  for h in range(4):
   train.set_label(labels[:,h])
   model=lgb.train(params,train,num_boost_round=45)
   pred[test,1,h]=model.predict(to[:,:168],num_threads=5)
   del model
  del train,learn,to
  # Compare a trajectory-aware learner to a restricted one using only 60 original columns.
  pred[test,2]=lin(a[tr,:60],labels,w,a[test,:60],.28)
  notes.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),mature=date(d[tr].max()+7),start=date(lo),end=date(hi-1),rows=len(tr),testing=len(test),slots=len(trainSlots)))
  print(m,qi,date(lo),len(tr),len(test),round(time.time()-starttime,1),flush=True)
 use=d>=start23
 for r in range(3):
  sc=pred[use,r]
  pred[use,r]=sc-grouped(sc,key[use])[0][key[use]]
 assert np.isfinite(pred[use]).all() and np.isfinite(market[key[use]]).all()
 np.savez(work/f'scores{m}.npz',ix=ix,alpha=pred,market=market.reshape(T,12,4),prior=means.reshape(T,12,4))
 save(pub/f'folds{m}.json',dict(rows=len(ix),columns=a.shape[1],quarters=notes))
if __name__=='__main__':
 z=np.load(work/'labels.npz')
 np.testing.assert_array_equal(ids,z['ids'])
 y=z['y'];Y=np.clip(.55*y[:,0]+.30*y[:,1]+.15*y[:,2],-np.array([.09,.12,.16,.20]),np.array([.09,.12,.16,.20])).astype('f')
 del y
 for m in ([int(u) for u in sys.argv[1:]] or [1,0,2]):fit(m,Y)
