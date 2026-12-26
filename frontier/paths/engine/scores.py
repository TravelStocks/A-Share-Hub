"""Chronological estimates of next-session performance. No price beyond a signal enters X."""
from universe import *
import hashlib
sys.path.insert(0,str(ROOT/'ml'))
import lightgbm as lgb
@njit(cache=True)
def label(rec,tape,up,dn,fac,clock):
 z=np.full((len(rec),3),np.nan)
 for i in range(len(rec)):
  d,u,j,flags,mode=rec[i];k=clock[u];s=tape[d,j,k,3]*.01
  if d+5>=len(tape):continue
  bar=tape[d,j,k+1];p=bar[0]*.01
  if not (dn[d,j]+.001 < p < up[d,j]-.001 and abs(p/s-1)<=.0100001 and bar[4]>0):continue
  # Target a quote less favorable than a perfect opening print in a fast tape.
  paid=.5*p+.5*(bar[0]+bar[1]+bar[2]+bar[3])/400.
  for c in range(3):
   anchor=0 if c==0 else (2 if c==1 else 42)
   for t in range(anchor,5*48):
    day=d+1+t//48;v=tape[day,j,t%48];o=v[0]*.01
    if not (o>dn[day,j]+.001 and v[4]>0):continue
    received=.5*o+.5*(v[0]+v[1]+v[2]+v[3])/400.
    z[i,c]=max(-.16,min(.16,received/paid*fac[day,j]/fac[d,j]-1-.00312));break
 return z
def targets():
 rec=np.load(out/'signals.npy')
 daily=np.load(path/'daily.npz');f=np.load(path/'features.npz')
 y=label(rec,loadbars(),f['up'][offset:],f['down'][offset:],daily['fac'][offset:],times)
 np.save(out/'targets',y)
 print('estimated first-sale targets',len(rec),np.isfinite(y).all(axis=1).sum(),flush=True)
def frame():
 rec=np.load(out/'signals.npy');d,u,j,flags,mode=rec.T;y=d+offset-1
 raw=np.load(out/'features.npy',mmap_mode='r')
 cols=json.loads((out/'columns.json').read_text());feature={n:raw[:,i] for i,n in enumerate(cols)}
 db=np.load(base/'floatdata'/'float.npz')
 cap=db['float_cap'];tvr=db['turnover'].astype('f')
 cash=feature['cash']
 market=np.load(out/'state.npy')[d,u]
 added=dict(time=times[u],floatCap=np.log(cap[y,j]),turnover=tvr[y,j],turn5=roll(tvr,5)[y,j],turn20=roll(tvr,20)[y,j],nowTurn=np.exp(cash)*1.e8/cap[y,j])
 for i in range(9):added['signal'+str(i)]=((flags&(1<<i))>0)
 for i,n in enumerate(['breadth','mean','repair','up','down','premium','index','seal','std','slope','promotion','median']):added['market_'+n]=market[:,i]
 bds=np.load(base/'themes'/'themes.npz')
 i=np.arange(len(rec))
 last=roll(np.where(bds['limit_up']==1,np.arange(D)[:,None]+1.,0.),20,'max')[y,j].astype(int)-1
 on=last>=0
 for f in ['streak','first_min','seal_amount','one_price','open_lb']:
  a=bds[f][last,j].astype('f')
  a[(~on)|(a<0)]=np.nan
  if f=='seal_amount':a=a/cap[last,j]
  added[f]=a
 added['lastBoardAge']=np.where(on,y-last,np.nan)
 added['lastBoardDensity']=roll((bds['limit_up']==1).astype('f'),20,'sum')[y,j]
 x=np.column_stack([raw,*[a.astype('f') for a in added.values()]])
 x[~np.isfinite(x)]=np.nan
 np.save(out/'X',x)
 (out/'names.json').write_text(json.dumps(cols+list(added),indent=2))
 print('features',x.shape,flush=True)
def fit():
 X=np.load(out/'X.npy',mmap_mode='r')
 rec=np.load(out/'signals.npy')
 d,u=rec[:,0],rec[:,1]
 y=np.load(out/'targets.npy');ok=np.isfinite(y).all(axis=1)
 batch=d*4+u
 n=np.maximum(1,np.bincount(batch[ok],minlength=T*4))
 rel=y.copy()
 for k in range(3):
  average=np.bincount(batch[ok],weights=y[ok,k],minlength=T*4)/n
  rel[:,k]-=average[batch]
 # Loss-aware linearly weighted return, chance of relative outperformance, plus continuation reward.
 early=(rel[:,0]+rel[:,1])/2
 net=.6*early+.4*rel[:,2]
 tail=.6*y[:,0]+.4*y[:,2]
 utility=net-.25*np.maximum(0,-tail-.025)
 labs=[early,rel[:,2],utility,(net>0).astype(float)]
 pr=np.full((len(rec),4),np.nan,dtype='f');audit=[];begin=time.time()
 for year in [2023,2024,2025,2026]:
  startYr=int(ds.searchsorted(str(year)));endYr=int(ds.searchsorted(str(year+1)))
  tr=(d>=max(0,startYr-510))&(d<startYr-5)&ok;te=(d>=startYr)&(d<endYr)
  assert d[tr].max()+5<startYr and np.all(d[te]>=startYr)
  w=np.exp(-.001*(startYr-d[tr]))/np.sqrt(n[batch[tr]])
  w/=w.mean()
  record=dict(year=year,featuresBegin=str(ds[d[tr].min()].date()),lastSignal=str(ds[d[tr].max()].date()),lastTarget=str(ds[d[tr].max()+5].date()),firstTest=str(ds[startYr].date()),train=int(tr.sum()),test=int(te.sum()))
  audit.append(record);print(record,flush=True)
  dataset=None
  for m,lab in enumerate(labs):
   if dataset is None:dataset=lgb.Dataset(X[tr],label=lab[tr],weight=w)
   else:dataset.set_label(lab[tr])
   params=dict(objective='binary' if m==3 else 'regression',max_bin=63,num_leaves=20,min_data_in_leaf=530,learning_rate=.05,max_depth=6,bagging_fraction=.78,bagging_freq=5,feature_fraction=.82,lambda_l2=15,verbosity=-1,num_threads=5,seed=320+m*31,deterministic=True,force_col_wise=True)
   model=lgb.train(params,dataset,num_boost_round=95)
   pr[te,m]=model.predict(X[te],num_threads=5)
   print(year,m,round(time.time()-begin,2),flush=True)
  del dataset
  np.save(out/'est',pr)
 (out/'training.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
if __name__=='__main__':
 targets()
 if '--targets' not in sys.argv:frame();fit()
