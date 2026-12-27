"""Estimate end-of-session follow-through using only information at first qualification.
No realised labels are read by nomination code. The historical split is at a whole session."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'round28'))
from rank28 import *
from clock28 import ordinal
root=Path(__file__).resolve().parent
r28=root.parent/'round28';work=root/'build';pub=root/'release'
outcomes=['站稳昨高','收盘再涨','收盘转弱','至少九次入池']
def beginnings():
 z,x=data();d,u,j,age=z.T
 keys=d.astype('i8')*10000+j
 _,f,rev,n=np.unique(keys,return_index=True,return_inverse=True,return_counts=True)
 rev=rev.ravel();place=np.argsort(f);src=f[place].astype('i');ix=np.argsort(place)[rev].astype('i')
 assert np.array_equal(src,np.flatnonzero(ordinal(z)==1))
 assert np.all(src[ix]<=np.arange(len(z))) and np.all(keys[src[ix]]==keys)
 return z,x,src,ix,n[place]
def targets(z,x,src,n):
 d,k,j,_=z[src].T
 b,_,_,_,up,dn=info19()
 hi,br=extra()
 prior=np.rint(hi[d-1,j].astype(np.float64)*100).astype('i8')
 seq=b[d,j].astype('i8')
 o,h,l,c,v,a=seq.transpose(2,0,1)
 top=up[d,j].astype('d')*100.-.1;bottom=dn[d,j].astype('d')*100.+.1
 later=np.arange(48)>k[:,None]
 valid=(l>0)&(l<=o)&(l<=c)&(c<=h)&(o<=h)&(a>0)&(v>0)&(h<=top[:,None]+.2)&(l>=bottom[:,None]-.2)
 ok=np.all(valid|~later,axis=1)
 today=c[np.arange(len(src)),k];last=c[:,-1]
 assert np.all(today>prior)
 first=x[src,fields.index('firstAbove')].astype('i')
 assert np.array_equal(first,np.argmax(c>prior[:,None],axis=1))
 assert np.all(first<=k)
 portion=((c>prior[:,None])&later).sum(axis=1)
 strong=(portion*3>=2*(47-k))&(last>prior)
 up15=(last*1000>=today*1015)|((last>=top)&(last>today))
 weak=(last*1000<=today*985)|(last<=prior)
 out=np.column_stack([strong,up15,weak,n>=9]).astype('i')
 out[k>36,3]=-1;out[~ok]=-1
 y=np.column_stack([src,first,out]).astype('<i4')
 np.save(work/'labels',y);np.save(work/'terminal',np.column_stack([today,last,prior,portion,47-k]).astype('i'))
 print(len(y),len(y[~ok]),hsh(y),flush=True)
 return y
def predictors(z,x,src):
 d,k,j,_=z[src].T
 env=market();m=env[d,k,:];feedback=bars()
 pieces=[x[src],m]
 # Three recent changes, aligned by trading bars. A short history starts at 09:35.
 for lag in (1,3,6):
  v=env[d,np.maximum(k-lag,0)]
  pieces.append(m[:,[0,1,2,4,5,6,7,9,12]]-v[:,[0,1,2,4,5,6,7,9,12]])
 for i in (1,2,3,4):
  q=feedback[d,k,i]
  pieces.append(q[:,[0,1,2,3,4,5,6,7]])
  pieces.append(q[:,[1,4,7]]-feedback[d,np.maximum(k-3,0),i][:,[1,4,7]])
 # Volume and time relative to all previous bars of the same session are in x.
 ans=np.column_stack(pieces).astype('f')
 assert np.isfinite(ans[:,fields.index('ret')]).all()
 return ans
def learn():
 tic=time.time();z,x,src,ix,n=beginnings()
 y=targets(z,x,src,n);d,k,j,_=z[src].T;features=predictors(z,x,src)
 pred=np.full((len(src),4),np.nan,'f');folds=[]
 # Keep last seven sessions out to align with the pre-existing return models.
 for qi,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  left=max(21,lo-484)
  te=np.flatnonzero((d>=lo)&(d<hi));records=[]
  train=(d>=left)&(d+7<lo)
  for task in range(4):
   tr=np.flatnonzero(train&(y[:,task+2]>=0))
   test=te if task!=3 else te[k[te]<=36]
   assert d[tr].max()+7<lo and set(tr).isdisjoint(te)
   # Normalised day weights temper the effect of unusually busy days.
   weight=(np.maximum(10,np.bincount(d[tr])[d[tr]])**-.5*(.65+.35*(d[tr]-left)/(lo-left))).astype('f')
   weight/=weight.mean()
   params=dict(objective='binary',learning_rate=.055,num_leaves=11,min_data_in_leaf=170,lambda_l2=20,feature_fraction=.8,max_bin=45,verbosity=-1,feature_pre_filter=False,seed=729,num_threads=5,deterministic=True,force_col_wise=True)
   dataset=lgb.Dataset(features[tr],label=y[tr,task+2].copy(),weight=weight,params=params)
   model=lgb.train(params,dataset,num_boost_round=73)
   pred[test,task]=model.predict(features[test],num_threads=5)
   records.append(dict(first=date(d[tr[0]]),last=date(d[tr[-1]]),mature=date(d[tr[-1]]+7),number=len(tr),tests=len(test),train=hsh(src[tr]),mean=float(np.mean(y[tr,task+2])),forecast=hsh(pred[test,task])))
  folds.append(dict(start=date(lo),end=date(hi-1),models=records))
  print(date(lo),records[0]['number'],len(te),round(time.time()-tic,1),flush=True)
 assert np.isfinite(pred[d>=start23,:3]).all()
 assert np.array_equal(np.isfinite(pred[:,3]),(d>=start23)&(k<=36))
 np.savez(work/'input.npz',src=src,ix=ix,pred=pred)
 save(pub/'fit.json',dict(folds=folds,targets=outcomes,signature=hsh(y),features=features.shape[1],units=len(src),signals=int((d>=start).sum()),trueFirst=int(((d>=start)&(k==y[:,1])).sum()),invalid=int(((d>=start)&(y[:,2]<0)).sum())))
if __name__=='__main__':learn()
