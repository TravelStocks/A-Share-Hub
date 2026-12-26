"""Annual cross-sectional estimates. Labels are computed separately from inference."""
from replay import *
sys.path.insert(0,str(ROOT/'ml'))
import lightgbm as lgb
@njit(cache=True)
def targets(rows,tape,up,dn,fac,clock):
 y=np.full((len(rows),2),np.nan)
 for i in range(len(rows)):
  d,u,j,bits=rows[i];k=clock[u];z=tape[d,j];o=z[k+1,0]/100.
  if d+5>=len(tape) or o<=dn[d,j]+.001 or o>=up[d,j]-.001 or abs(o*100/z[k,3]-1)>.01000001:continue
  for a in range(2):
   st=1 if a==0 else 42
   for b in range(st,48*5):
    t=d+1+b//48;bar=tape[t,j,b%48];pr=bar[0]/100.
    if bar[4]>0 and pr>dn[t,j]+.001:
     y[i,a]=max(-.18,min(.18,pr*fac[t,j]/fac[d,j]/o-1-.00312))
     break
 return y
def fit():
 rows=np.load(out/'records.npy');X=np.load(out/'X.npy',mmap_mode='r')
 p,gate,tape,ratio,lot,cl,up,dn,group,w,clock,*_=inputs()
 fac=np.load(path/'daily.npz')['fac'][offset:]
 y=targets(rows,tape,up,dn,fac,clock);d,u=rows[:,:2].T
 valid=np.isfinite(y).all(axis=1);g=d*4+u
 n=np.maximum(1,np.bincount(g[valid],minlength=T*4))
 for col in range(2):
  mu=np.bincount(g[valid],weights=y[valid,col],minlength=T*4)/n
  y[:,col]-=mu[g]
 labels=[y[:,0],y[:,1],(y.mean(axis=1)>0).astype('f')]
 pred=np.full((len(rows),3),np.nan,np.float32);audit=[];begin=time.time()
 for year in [2023,2024,2025,2026]:
  t=ds.searchsorted(str(year));end=ds.searchsorted(str(year+1))
  train=(d<t-5)&valid&(d>=max(0,t-490));test=(d>=t)&(d<end)
  assert d[train].max()+5<t
  w=1/np.sqrt(n[g[train]]);w/=w.mean()
  st=int(d[train].min());q=dict(year=year,earliest=str(ds[st].date()),lastLabel=str(ds[int(d[train].max())+5].date()),first=str(ds[t].date()),train=int(train.sum()),events=int(test.sum()))
  audit.append(q);print(q,flush=True)
  data=None
  for feature,lab in enumerate(labels):
   params=dict(objective='regression' if feature!=2 else 'binary',num_threads=5,max_depth=6,num_leaves=24,min_data_in_leaf=450,learning_rate=.055,feature_fraction=.8,bagging_fraction=.8,bagging_freq=5,lambda_l2=10,max_bin=63,deterministic=True,force_col_wise=True,verbosity=-1,seed=447)
   if data is None:data=lgb.Dataset(X[train],label=lab[train],weight=w)
   else:data.set_label(lab[train])
   model=lgb.train(params,data,num_boost_round=85)
   pred[test,feature]=model.predict(X[test],num_threads=5)
   print(year,feature,round(time.time()-begin,2),flush=True)
  del data
  np.save(out/'pred',pred)
 (out/'training.json').write_text(json.dumps(audit,indent=2))
def rank():
 rows=np.load(out/'records.npy');pred=np.load(out/'pred.npy')
 assert np.isfinite(pred[rows[:,0]>=ds.searchsorted('2023')]).all()
 group=inputs()[8]
 p=np.full((T,4,12,10,3),-1,np.int32)
 seq=rows[:,0]*4+rows[:,1];loc=np.searchsorted(seq,np.arange(T*4+1))
 for i in range(ds.searchsorted('2023')*4,T*4):
  l,r=loc[i:i+2];d=i//4;u=i%4
  if r==l:continue
  a,b,win=pred[l:r].T;j,bits=rows[l:r,2:].T
  mix=.35*(a+b)+.022*(win-.5)
  scores=np.array([a,b,win,mix,np.minimum(a,b)])
  masks=((bits[None,:]&(1<<np.arange(12)[:,None]))>0)
  p[d,u,:,:5]=np.where((z:=leaders(masks,scores,group[d,j]))<0,-1,j[z])
  p[d,u,:,5:]=np.where((z:=leaders(masks&(mix>.007),scores,group[d,j]))<0,-1,j[z])
 np.save(out/'learned',p)
if __name__=='__main__':fit();rank()
