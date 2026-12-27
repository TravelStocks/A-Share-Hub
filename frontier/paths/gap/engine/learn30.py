from fit30 import *
def history(z,x,src):
 # Only use data up through the prior trading date, plus measured conditions at first admission.
 d,k,j,_=z[src].T
 base=predictors(z,x,src);pieces=[base]
 a,f=matrices()
 price,op,vol,fac=[a[n] for n in ['cl','op','vol','fac']]
 h=d+offset
 with np.errstate(invalid='ignore',divide='ignore'):
  gap=op[1:]*fac[1:].astype('d')/(price[:-1]*fac[:-1])-1
  gap[(vol[1:]<=0)|(vol[:-1]<=0)|~np.isfinite(gap)|(abs(gap)>.31)]=np.nan
  gap=np.vstack([np.full((1,len(price[0])),np.nan),gap])
  med=np.nanmedian(gap[1:],axis=1)
  med=np.r_[np.nan,med]
  for width in (5,20,60):
   old=h[:,None]-np.arange(1,width+1);vals=gap[old,j[:,None]];res=vals-med[old]
   tails=np.where(np.isfinite(vals),vals<=-.02,np.nan)
   parts=[np.nanmean(vals,1),np.nanstd(vals,1),np.nanmin(vals,1),np.nanmax(vals,1),np.nanmean(tails,1),np.nanmean(res,1),np.nanstd(res,1),np.nanmean(med[old],1)]
   pieces.append(np.column_stack(parts))
 feedback=bars()[d,0]
 pieces.append(np.column_stack([feedback[:,t,2] for t in range(5)]))
 out=np.column_stack(pieces).astype('f')
 assert not np.isinf(out).any()
 return out
def learn():
 tic=time.time();z,x,src,ix=inputs();d,k,j,_=z[src].T
 obs=np.load(work/'observed.npz')
 np.testing.assert_array_equal(obs['idx'],z[src])
 y=obs['y'];folds=[]
 with warnings.catch_warnings():
  warnings.simplefilter('ignore',RuntimeWarning)
  feat=history(z,x,src)
 pred=np.full(y.shape,np.nan,'f');prior=np.full(y.shape,np.nan,'f')
 slot=np.searchsorted(buckets,k,side='right')-1
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  left=max(21,lo-484)
  test=np.flatnonzero((d>=lo)&(d<hi));records=[]
  train=(d>=left)&(d+7<lo)
  for t in range(6):
   tr=np.flatnonzero(train&np.isfinite(y[:,t]))
   assert d[tr].max()+7<lo and set(tr).isdisjoint(test)
   wt=(np.maximum(10,np.bincount(d[tr])[d[tr]])**-.5*(.65+.35*(d[tr]-left)/(lo-left))).astype('f')
   wt/=wt.mean()
   binomial=t in (1,2)
   target=y[tr,t] if binomial else np.clip(y[tr,t],-.12,.12)*100
   rates=[float(y[tr[slot[tr]==i],t].mean()) for i in range(len(buckets)-1)]
   prior[test,t]=np.array(rates)[slot[test]]
   params=dict(objective='binary' if binomial else 'regression',learning_rate=.044,num_leaves=9,min_data_in_leaf=220,lambda_l2=25,feature_fraction=.75,max_bin=38,verbosity=-1,feature_pre_filter=False,seed=3030+t,num_threads=5,deterministic=True,force_col_wise=True)
   ds=lgb.Dataset(feat[tr],label=target.copy(),weight=wt,params=params)
   model=lgb.train(params,ds,num_boost_round=72)
   pred[test,t]=model.predict(feat[test],num_threads=5)/(1 if binomial else 100.)
   records.append(dict(first=date(d[tr[0]]),last=date(d[tr[-1]]),mature=date(d[tr[-1]]+7),number=len(tr),tests=len(test),train=hsh(src[tr]),truth=hsh(y[tr,t].copy()),mean=float(np.mean(y[tr,t])),prior=rates,forecast=hsh(pred[test,t].copy())))
  folds.append(dict(start=date(lo),end=date(hi-1),models=records))
  print(date(lo),records[0]['number'],len(test),round(time.time()-tic,1),flush=True)
 assert np.isfinite(pred[d>=start23]).all()
 np.savez(work/'fc.npz',pred=pred,prior=prior,src=src,ix=ix)
 save(pub/'fit.json',dict(folds=folds,targets=series,signature=hsh(src),features=feat.shape[1],units=len(src),signals=int((d>=start).sum()),missing=[int(v) for v in np.isnan(y[d>=start]).sum(0)],buckets=buckets))
if __name__=='__main__':learn()
