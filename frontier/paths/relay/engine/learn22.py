from observe22 import *
from learn21 import lin,scale,sample,grouped,lgb
def enriched(z,x):
 d,u,j,cat=z.T
 v=np.load(work/'touch.npz')
 names=['first','last','locked','breaks','straight','opens','firstSeal']
 good=v['good'][d-1,j]&(cat<4)
 xx=np.column_stack([np.where(good,v[k][d-1,j],np.nan) for k in names]).astype('f')
 assert np.all(xx[good,0]>=0)
 return xx
def fit():
 z,x=data();d,u,j,cat=z.T;key=d*12+u;n=T*12
 yy=np.load(work/'y.npy')
 y=.6*yy[:,0]+.4*yy[:,1]
 avg,count=sample(y,key);target=y-avg[key]
 extra=enriched(z,x)
 a=np.column_stack([x,extra,scale(np.column_stack([x,extra]),key)])
 del extra
 market=np.load(past/'round21/build/flux.npz')['x'].reshape(n,-1)
 pred=np.full((len(z),3,4),np.nan,'f');prior=np.full((n,4),np.nan,'f')
 ctx=np.column_stack([market,env.reshape(n,-1),np.eye(12)[np.arange(n)%12],grouped(np.column_stack([x[:,[0,1,2,3,10,11,13,18,23,25]],cat==3,cat==4]),key)[0]]).astype('f')
 notes=[];t0=time.time()
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  pre=max(21,lo-484)
  tr=np.flatnonzero((d>=pre)&(d+7<lo)&np.isfinite(target).all(1))
  test=np.flatnonzero((d>=lo)&(d<hi))
  train=np.flatnonzero((count>0)&(np.arange(n)//12>=pre)&(np.arange(n)//12+7<lo))
  assert d[tr].max()+7<lo and train[-1]//12+7<lo
  w=np.sqrt(np.minimum(count[train],30))
  avgtime=grouped(avg[train],train%12,w)[0][:12]
  ts=np.arange(lo*12,hi*12)
  prior[ts]=avgtime[ts%12]+.62*lin(ctx[train],avg[train]-avgtime[train%12],w,ctx[ts],1.25)
  if len(tr)>160000:tr=np.sort(np.random.default_rng(qi+2200).choice(tr,160000,replace=False))
  w=(np.maximum(5,count[key[tr]])**-.5*(.6+.4*(d[tr]-pre)/(lo-pre))).astype('f')
  w/=w.mean()
  learn=a[tr];to=a[test];labels=target[tr].astype('f')
  pred[test,0]=lin(learn,labels,w,to,.22)
  cols=np.r_[0:54,61:115]
  pred[test,2]=lin(learn[:,cols],labels,w,to[:,cols],.22)
  params=dict(objective='regression',learning_rate=.065,num_leaves=15,min_data_in_leaf=360,
     lambda_l2=80,feature_fraction=.73,max_bin=47,verbosity=-1,feature_pre_filter=False,
     seed=722,num_threads=5,deterministic=True,force_col_wise=True)
  ds0=lgb.Dataset(learn,label=labels[:,0],weight=w,params=params,free_raw_data=False)
  for h in range(4):
   ds0.set_label(labels[:,h])
   model=lgb.train(params,ds0,num_boost_round=62)
   pred[test,1,h]=model.predict(to,num_threads=5)
   del model
  del ds0,learn,to
  notes.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),mature=date(d[tr].max()+7),start=date(lo),end=date(hi-1),rows=len(tr),testing=len(test),slots=len(train)))
  print(qi,notes[-1],round(time.time()-t0,1),flush=True)
 np.savez(work/'alpha.npz',pred=pred,prior=prior)
 save(pub/'learn.json',notes)
if __name__=='__main__':fit()
