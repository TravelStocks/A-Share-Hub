"""Two securities at one observable signal. No post-signal fields enter the features."""
from fit35 import *
from pathlib import Path
prior=Path(__file__).resolve().parent.parent/'round35'
root=Path(__file__).resolve().parent
work=root/'build';pub=root/'release'
more=('Pprice Pgap PrelOpen Pavg PvsAvg Pbounced PdistanceHigh Pstep Pstep3 Pbody Pamount Ptotal Pshare Plimit Pclosed '
      'Pprior1 Pprior5 Pprior10 Pprior20 Ppeak Ptouch Plocks Page Pmain Pzone Pvolatility PpriorValid PvsMean PcashShare Pslope PreturnGap PturnGap').split()
@njit(cache=True)
def paired(z,x,tape,cl,hi,lo,vol,amt,sector,fac,st,ref,up,dn,lmt,hit,main,allowed):
 n=len(z);v=np.zeros((n,32),'f');pairs=np.empty((n*2,4),'i')
 for t in range(n):
  d,k,j,flag=z[t];u=int(x[t,64]);i=d+offset;p=i-1
  pairs[2*t]=z[t];pairs[2*t+1]=z[t];pairs[2*t+1,2]=u
  assert j!=u and ref[i,u]>0
  b=tape[d,u];base=round(ref[i,u]*100.);cap=round(up[i,u]*100.);o=b[0,0]
  cv=0.;ca=0.;mx=0.;mn=1.e9;oldavg=0.;avg=0.
  for r in range(k+1):
   assert b[r,4]>0 and b[r,2]>0 and b[r,5]>0
   cv+=b[r,4];ca+=b[r,5];mx=max(mx,b[r,1]);mn=min(mn,b[r,2]);oldavg=avg;avg=ca*10000/cv
  c=b[k,3];ret=c/base-1
  assert abs(ret-x[t,65])<1e-6
  prev=b[k-1,3] if k>0 else o
  v[t,:15]=np.array([c*.01,o/base-1.,c/o-1.,avg*.01,c/avg-1.,c/mn-1.,c/mx-1.,(c-prev)/base,(c-b[max(0,k-3),3])/base,c/b[k,0]-1.,b[k,5]/1.e6,ca/1.e6,ca*100/amt[p,u],cap/100.,1. if c>=cap else 0.])
  peak=0.;count=0;lock=0;touch=0;age=30;range0=0.
  for h in range(20):
   a=p-h
   if not (cl[a,u]>0 and hi[a,u]>=cl[a,u]>=lo[a,u]>0 and amt[a,u]>0 and vol[a,u]>0 and fac[a,u]>0):continue
   count+=1;peak=max(peak,hi[a,u]*fac[a,u]);range0+=hi[a,u]/lo[a,u]-1.
   if hit[a,u]:touch+=1
   if lmt[a,u]:lock+=1;age=min(age,h+1)
  y=cl[p,u]*fac[p,u];valid=count==20
  for m in range(4):
   h=(1,5,10,20)[m];a=p-h
   if amt[a,u]>0 and vol[a,u]>0 and cl[a,u]>0 and fac[a,u]>0:v[t,15+m]=y/(cl[a,u]*fac[a,u])-1.
   else:valid=False
  rel=y/peak-1 if peak>0 else -1.
  zone=0
  if valid and 2<=cl[p,u]<=280 and amt[p,u]>=8.e7:
   if amt[p,u]>=2.e8 and (v[t,16]>=.045 or v[t,17]>=.09 or v[t,18]>=.15 or amt[p,u]>=8.e8) and rel>=-.18:zone|=1
   if main[u] and (hit[p,u] or age<=5) and v[t,17]<.80 and rel>=-.22:zone|=2
   if main[u] and rel>=-.18:zone|=4
  v[t,19:]=np.array([rel,touch,lock,age,1. if main[u] else 0.,float(zone),range0/max(count,1),1. if valid else 0.,ret-x[t,66],b[k,5]/ca,avg/max(1.,oldavg)-1. if k else 0.,ret-x[t,6],ca*100/amt[p,u]-x[t,19]])
 return pairs,v
drop=[1,2,3,4,5,39,62,64,74,87,92,81,83,84,85]
keep=[k for k in range(96) if k not in drop]
keep2=[k for k in range(32) if k not in (3,13,24)]
def features(z,x,v):
 f=np.empty((len(z),len(keep)+len(keep2)+16),'f')
 for i,k in enumerate(keep):f[:,i]=x[:,k]
 for i,k in enumerate(keep2):f[:,i+len(keep)]=v[:,k]
 for j in range(10):f[:,-16+j]=(x[:,83].astype('i')>>j)&1
 for j in range(3):
  f[:,-6+j]=((z[:,3]>>(10*j))&1023)>0
  f[:,-3+j]=(v[:,24].astype('i')>>j)&1
 return f
def prepare():
 z,x=records();t=time.time()
 rows,v=paired(z,x,tape19(),*raw34())
 assert np.isfinite(v).all()
 np.save(work/'rows.npy',rows);np.save(work/'v.npy',v)
 print('pairs',len(z),v[:,14].mean(),time.time()-t,flush=True)
 s=execution();y=targets(rows[1::2].copy(),*s[1:7]);np.save(work/'peerY.npy',y)
 assert np.isfinite(y[z[:,0]<T-3]).all()
 print('peer returns',np.nanmean(y,0),time.time()-t,flush=True)
def models(q,lo,hi,z,f,y,w,hold=None):
 d=z[:,0];a=int(np.searchsorted(d,max(t0,lo-324)));b=int(np.searchsorted(d,lo-5))
 c=int(np.searchsorted(d,lo));e=int(np.searchsorted(d,hi))
 assert d[b-1]+3<lo and d[c]==lo and d[e-1]<hi
 tr=np.arange(a,b)
 if len(tr)>170000:
  rng=np.random.default_rng(3600+int(lo));tr=np.sort(rng.choice(tr,170000,replace=False))
 days=d[tr];wt=np.power(.5,(lo-days)/200.)
 # Repeated peer names on the same trading day are not independent firm-days.
 counts=np.bincount(days)[days]
 peer=np.load(work/'rows.npy',mmap_mode='r')[1::2,2][tr]
 dup=np.unique(days.astype('i8')*len(codes)+peer,return_counts=True,return_inverse=True)
 inv=1./dup[2][dup[1]];adj=inv/np.bincount(days,inv)[days]
 norm=lambda u:u/u.mean()
 weights=[norm(wt*np.clip(np.sqrt(350/counts),.45,2.)),norm(wt/counts),norm(wt*adj)]
 train=f[tr];sample=f[c:e] if hold is None else hold
 o=y[tr,:2].mean(1);p=w[tr,:2].mean(1);delta=p-o
 pred=np.empty((len(sample),11),'f')
 def task(h):
  values=[o,p,delta,o,p,delta,p,delta,y[tr,2],w[tr,2],w[tr,4]][h]
  prob=h>=8;wt=weights[[0,0,0,1,1,1,2,2,1,2,2][h]]
  params=dict(objective='binary' if prob else 'regression',learning_rate=.062,num_leaves=13,min_data_in_leaf=160,lambda_l2=35,feature_fraction=.83,max_bin=39,verbosity=-1,feature_pre_filter=False,seed=3609+h%3,num_threads=2,deterministic=True,force_col_wise=True)
  label=values if prob else np.clip(values,-.15,.15)
  model=lgb.train(params,lgb.Dataset(train,label=label,weight=wt,params=params),num_boost_round=56)
  return model.predict(sample,num_threads=2)
 with ThreadPoolExecutor(4) as pool:
  for h,m in enumerate(pool.map(task,range(pred.shape[1]))):pred[:,h]=m
 assert np.isfinite(pred).all()
 log=dict(train=date(d[tr[0]]),last=date(d[tr[-1]]),labelThrough=date(d[tr[-1]]+3),begin=date(lo),end=date(hi-1),rows=len(tr),test=len(pred),peerDays=len(dup[0]),days=len(np.unique(days)))
 return c,e,pred,log
def fit():
 t=time.time();z,x=records();v=np.load(work/'v.npy');y=np.load(prior/'build/labels.npy');w=np.load(work/'peerY.npy')
 f=features(z,x,v);pred=np.full((len(z),11),np.nan,'f');logs=[]
 for q,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  c,e,r,log=models(q,lo,hi,z,f,y,w)
  pred[c:e]=r;logs.append(log)
  print(q,lo,c,e,log['peerDays'],np.round(r.mean(0)[:4]*100,3),round(time.time()-t,1),flush=True)
 np.save(work/'pred.npy',pred)
 save(pub/'fit.json',dict(rounds=logs,features=[fields35[k] for k in keep]+[more[k] for k in keep2]+['mode'+str(i) for i in range(10)]+['eligible'+str(i) for i in range(6)],fields=more))
if __name__=='__main__':
 prepare()
 fit()
