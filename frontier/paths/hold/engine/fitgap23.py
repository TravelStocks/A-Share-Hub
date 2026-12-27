"""Ex-ante estimates of the overnight gap, left tail and intraday carry."""
from base23 import *
import warnings
def fit():
 t0=time.time();z,x=data();d,u,j,cat=z.T;key=d*12+u;n=T*12
 v=np.load(work/'gap.npz');g=v['g'];c=v['carry']
 assert g.shape==(len(z),) and c.shape==g.shape
 # Multiple same-day rows share one overnight label. Group-aware weight bounds their combined influence.
 ids,inv,freq=np.unique(d*N+j,return_inverse=True,return_counts=True);inv=inv.ravel()
 Y=np.column_stack([np.clip(g,-.1,.1),np.clip(c,-.15,.15),(g<=-.03).astype('f')])
 Y[~np.isfinite(g+c)]=np.nan
 avg,count=sample(Y,key)
 cols=np.r_[0:15,17:24,25,27,29,30,33:43,48:51]
 features=np.column_stack([x,enriched(z,x),scale(x[:,cols],key)])
 freq=freq[inv]
 ctx=np.column_stack([slotFeatures().reshape(n,-1),np.eye(12)[np.arange(n)%12],grouped(np.column_stack([x[:,[0,1,2,3,10,11,13,18,23,25]],cat==3,cat==4]),key)[0]]).astype('f')
 base=np.full((n,3),np.nan,'f')
 tree=np.full((len(z),3),np.nan,'f');linear=tree[:,:2].copy();notes=[]
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  pre=max(21,lo-484)
  tr=np.flatnonzero((d>=pre)&(d+1<lo)&np.isfinite(Y).all(1))
  te=np.flatnonzero((d>=lo)&(d<hi))
  train=np.flatnonzero((count>0)&(np.arange(n)//12>=pre)&(np.arange(n)//12+1<lo))
  assert d[tr].max()+1<lo and train[-1]//12+1<lo
  w=np.sqrt(np.minimum(count[train],40))
  anchorTime=grouped(avg[train],train%12,w)[0][:12]
  ts=np.arange(lo*12,hi*12)
  base[ts]=anchorTime[ts%12]+.58*lin(ctx[train],avg[train]-anchorTime[train%12],w,ctx[ts],1.2)
  if len(tr)>180000:tr=np.sort(np.random.default_rng(qi+2300).choice(tr,180000,replace=False))
  w=(np.maximum(10,count[key[tr]])**-.35*freq[tr]**-.5*(.5+.5*(d[tr]-pre)/(lo-pre))).astype('f')
  w/=w.mean()
  learn=features[tr];to=features[te]
  labels=(Y[tr]-avg[key[tr]]).astype('f')
  linear[te]=lin(learn,labels[:,:2],w,to,.26)
  params=dict(objective='regression',learning_rate=.065,num_leaves=14,min_data_in_leaf=480,
     lambda_l2=95,feature_fraction=.75,max_bin=45,verbosity=-1,feature_pre_filter=False,
     seed=2301,num_threads=4,deterministic=True,force_col_wise=True)
  for h in range(3):
   if h==2:params.update(objective='binary',lambda_l2=12)
   trY=np.ascontiguousarray(Y[tr,2] if h==2 else labels[:,h])
   dataset=lgb.Dataset(learn,label=trY,weight=w,params=params)
   model=lgb.train(params,dataset,num_boost_round=66)
   tree[te,h]=model.predict(to,num_threads=4)
   del model,dataset
  notes.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),mature=date(d[tr].max()+1),start=date(lo),end=date(hi-1),rows=len(tr),testing=len(te),slots=len(train)))
  print(qi,notes[-1],round(time.time()-t0,2),flush=True)
 mix=(.32*linear+.68*tree[:,:2]+base[key,:2]).astype('f')
 prob=tree[:,2]
 assert np.isfinite(mix[d>=start23]).all() and np.isfinite(prob[d>=start23]).all()
 np.savez(work/'predict.npz',mix=mix,prob=prob,base=base,linear=linear,tree=tree)
 save(pub/'folds.json',notes)
 if __name__=='__main__':print('pred',quant(mix[d>=start,0]),quant(prob[d>=start]))
if __name__=='__main__':fit()
