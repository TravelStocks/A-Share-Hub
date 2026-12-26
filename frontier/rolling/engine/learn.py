"""All labels on a separate training track. Causal features reference only prior sessions or finished bars."""
from market import *
from numba import njit
sys.path.insert(0,str(ROOT/'ml'))
import lightgbm as lgb
import json
from events import KEYS
@njit(cache=True)
def intraday(x,tape,up,down,fac,ref,cl,amt):
 n=len(x);out=np.zeros((n,17));y=np.full((n,2),np.nan)
 for e in range(n):
  z=x[e];d=int(z[0]);k=int(z[1]);j=int(z[2]);i=offset+d;prev=ref[i,j]
  bars=tape[d,j]
  now=z[13];o=bars[0,0]/100.;h=now;l=now;cash=0.;qty=0.;hr=now;lr=now
  for u in range(k+1):
   if bars[u,4]<=0:continue
   cash+=bars[u,5]*100.;qty+=bars[u,4]
   h=max(h,bars[u,1]/100.);l=min(l,bars[u,2]/100.)
   if u>=k-5:
    hr=max(hr,bars[u,1]/100.);lr=min(lr,bars[u,2]/100.)
  a=out[e]
  a[0]=o/prev-1;a[1]=now/max(.01,o)-1
  a[2]=now/h-1;a[3]=now/l-1;a[4]=now*qty/max(1.,cash)-1
  a[5]=cash/max(1.,amt[i-1,j]);a[6]=np.log(1+cash)
  a[7]=now*100/max(1,bars[max(0,k-3),3])-1
  a[8]=now*100/max(1,bars[k-1,3])-1
  a[9]=now*100/max(1,bars[k,0])-1
  a[10]=(h-l)/prev;a[11]=(hr-lr)/prev
  a[12]=(now-lr)/max(.01,hr-lr);a[13]=up[i,j]/now-1
  a[14]=now/max(z[12],.01)-1;a[15]=np.log(1.+bars[k,5])
  a[16]=bars[k,4]/max(1,qty)*(k+1)
  # The following section writes targets only, never X.
  entry=bars[k+1,0]/100.
  if entry<=down[i,j]+.001 or entry>=up[i,j]-.001 or entry<=0 or abs(entry/now-1)>.01 or d+5>=len(tape):continue
  for t in range(2):
   for dt in range(1,6):
    b=6 if t==0 else 41
    ix=b if dt==1 else 0
    p=tape[d+dt,j,ix,0]/100.
    if p>down[i+dt,j]+.001 and p>0:
     y[e,t]=min(.15,max(-.15,p*fac[i+dt,j]/fac[i,j]/entry-1-.00312))
     break
 return out,y
def features(z):
 f=dict(np.load(path/'features.npz'));x=dict(np.load(path/'daily.npz'))
 d=z[:,0].astype(int);j=z[:,2].astype(int);i=d+offset-1
 aux,label=intraday(z,loadbars(),f['up'],f['down'],x['fac'],f['ref'],x['cl'],x['amt'])
 prev=x['cl'][i,j]
 X=[*z[:,[1,4,5,6,7,8,9,10,11]].T,*aux.T]
 for k in range(3):X.append(z[:,14]==k)
 for k in range(1,7):X.append(z[:,3]==k)
 X.extend([np.log(prev),np.log(x['amt'][i,j]),f['growth'][j],(prev-x['lo'][i,j])/np.maximum(.01,x['hi'][i,j]-x['lo'][i,j]),prev/f['ma5'][i,j]-1,prev/f['high5'][i,j]-1,prev/f['vwap'][i,j]-1,f['ratio'][i,j],f['lead'][i,j]])
 for n in [1,2,3,5,10,20,40,60]:
  ret=prev*x['fac'][i,j]/(x['cl'][i-n,j]*x['fac'][i-n,j])-1
  X.extend((ret,x['idx'][i,0]/x['idx'][i-n,0]-1))
 X.extend(f['env'][i].T)
 for n in [3,10,20]:
  ids=i[:,None]-np.arange(n)
  r=f['change'][ids,j[:,None]]
  X.extend([np.nanstd(r,axis=1),np.nanmin(r,axis=1),np.nanmax(r,axis=1),f['hit'][ids,j[:,None]].sum(axis=1),f['lmt'][ids,j[:,None]].sum(axis=1)])
 ar=np.array(X,dtype=np.float32).T
 ar[~np.isfinite(ar)]=np.nan
 return ar,label
def fit():
 z=np.load(path/'gathered.npy')
 X,y=features(z)
 target=np.mean(y,axis=1)
 print('Features',X.shape,'valid targets',np.isfinite(target).sum(),flush=True)
 pred=np.full((len(z),3),np.nan)
 ds=dates[offset:]
 qtr=ds.to_period('Q')
 audit=[]
 for quarter in qtr.unique()[2:]:
  sel=np.where(qtr==quarter)[0];l,r=sel[0],sel[-1]+1
  d=z[:,0]
  train=(d<l-5)&(d>=max(0,l-484))&np.isfinite(target)
  use=(d>=l)&(d<r)
  assert d[train].max()+5<l
  # Equalize trading day and strategy contributions rather than overweight dense trend signals.
  group=z[train,0].astype(int)*3+z[train,14].astype(int)
  w=1./np.sqrt(np.bincount(group)[group]);w=w/w.mean()
  scores=[]
  for col,values in enumerate([target,(target>0).astype(float)]):
   model=lgb.train(dict(objective='regression' if col==0 else 'binary',num_leaves=12,min_data_in_leaf=120,learning_rate=.045,num_threads=4,lambda_l2=8.,max_depth=5,feature_fraction=.8,seed=374,deterministic=True,force_col_wise=True,verbosity=-1),lgb.Dataset(X[train],label=values[train],weight=w),num_boost_round=70)
   scores.append(model.predict(X[use],num_threads=4))
  pred[use,0]=scores[0];pred[use,1]=scores[1]
  # A normalized estimate in return units. 0.5 probability maps to zero.
  pred[use,2]=.7*scores[0]+.30*(scores[1]-.5)*.07
  row=dict(q=str(quarter),lastLabel=str(ds[int(d[train].max())+5].date()),start=str(ds[l].date()),train=int(train.sum()),events=int(use.sum()))
  audit.append(row);print(row,flush=True)
 assert np.isfinite(pred[z[:,0]>=np.sum(qtr<qtr.unique()[2])]).all()
 np.save(path/'pred.npy',pred)
 (path/'learning.json').write_text(json.dumps(audit,indent=2))
if __name__=='__main__':fit()
