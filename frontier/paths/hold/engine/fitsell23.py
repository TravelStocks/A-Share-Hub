"""At seven completed intervals of the first sellable day estimate holding to 14:30 versus selling one interval later."""
from base23 import *
@njit(cache=True,parallel=True)
def make_y(keys,bars,tape,dn):
 n=len(keys)
 z=np.full((n,7,2),np.nan,'f')
 for i in prange(n):
  d=keys[i,0]+1;j=keys[i,1]
  if d>=len(tape):continue
  for h in range(7):
   for lag in range(2):
    a=tape[d,j,bars[h]+1+lag];b=tape[d,j,42+lag]
    if min(a[0],b[0])<=100*dn[d,j]+.1 or min(a[4],b[4],a[5],b[5])<=0:continue
    z[i,h,lag]=vwap(b)/vwap(a)-1.
 return z
def fit():
 t0=time.time();v=np.load(work/'sellpanel.npz')
 z,x=data();keys=v['keys'];assert np.array_equal(keys,np.unique(z[:,[0,2]],axis=0)) and np.array_equal(checkpoints,v['bars'])
 ok=v['valid'].astype(bool);x=v['x'];cols=v['names'].tolist();print(x.shape,cols,flush=True)
 yy=make_y(keys,checkpoints,tape19(),t(matrices()[1]['down']))
 assert not ok[keys[:,0]>=T-1].any()
 # sort by SELL day and observation time, not by originating signal time
 ii,u=np.nonzero(ok);d=keys[ii,0]+1
 order=np.argsort(d*7+u,kind='stable')
 ii=ii[order];u=u[order];d=d[order];key=d*7+u
 X=x[ii,u].astype('f')
 y=(yy[ii,u,0]*.6+yy[ii,u,1]*.4).clip(-.12,.12)
 y=y.reshape(-1,1);avg,count=sample(y,key)
 slot=np.searchsorted(clock,checkpoints)
 assert np.array_equal(clock[slot],checkpoints)
 context=slotFeatures()[:,slot].reshape(T*7,-1)
 a=np.column_stack([X,scale(X,key),u]).astype('f')
 ctx=np.column_stack([context,np.eye(7)[np.arange(T*7)%7]]).astype('f')
 hist=np.full((T*7,1),np.nan,'f');prediction=np.full((len(d),2),np.nan,'f')
 folds=[]
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  pre=max(22,lo-484)
  tr=np.flatnonzero((d>=pre)&(d<lo)&np.isfinite(y[:,0]))
  te=np.flatnonzero((d>=lo)&(d<hi))
  train=np.flatnonzero((count[:T*7]>0)&(np.arange(T*7)//7>=pre)&(np.arange(T*7)//7<lo))
  assert d[tr].max()<lo and train[-1]//7<lo
  w=np.sqrt(np.minimum(count[train],35))
  mean=grouped(avg[train],train%7,w)[0][:7];ts=np.arange(lo*7,hi*7)
  hist[ts]=mean[ts%7]+.55*lin(ctx[train],avg[train]-mean[train%7],w,ctx[ts],1.25)
  if len(tr)>168000:tr=np.sort(np.random.default_rng(qi+2331).choice(tr,168000,replace=False))
  w=(np.maximum(count[key[tr]],10)**-.4*(.65+.35*(d[tr]-pre)/(lo-pre))).astype('f')
  w/=w.mean()
  learn=a[tr];predict=a[te];label=(y[tr]-avg[key[tr]]).astype('f')
  prediction[te,0]=lin(learn,label,w,predict,.35).ravel()
  params=dict(objective='regression',learning_rate=.07,num_leaves=12,min_data_in_leaf=540,
     lambda_l2=100,feature_fraction=.68,max_bin=45,verbosity=-1,feature_pre_filter=False,
     seed=2302,num_threads=4,deterministic=True,force_col_wise=True)
  model=lgb.train(params,lgb.Dataset(learn,label=label.ravel(),weight=w,params=params),num_boost_round=68)
  prediction[te,1]=model.predict(predict,num_threads=4)
  folds.append(dict(first=date(d[tr].min()),last=date(d[tr].max()),start=date(lo),end=date(hi-1),rows=len(tr),testing=len(te)))
  print(qi,folds[-1],round(time.time()-t0,2),flush=True)
  del model,learn,predict
 f=hist[key,0]+prediction@np.array([.31,.69],'f')
 assert np.isfinite(f[d>=start23]).all()
 score=np.full(ok.shape,np.nan,'f');score[ii,u]=f
 base=hist.reshape(T,7)
 np.savez(work/'sell.npz',keys=keys,score=score,y=yy,valid=ok,avg=base,ret=x[:,:,cols.index('ret')],vw=x[:,:,cols.index('vw')],gap=x[:,:,cols.index('gap')])
 save(pub/'sellfit.json',dict(folds=folds,features=cols,times=moments,rows=len(keys),examples=len(d),testRows=int((d>=start).sum()),missing=int((~np.isfinite(y[d>=start])).sum()),scores=quant(f[d>=start])))
if __name__=='__main__':fit()
