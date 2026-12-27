"""Pre-quarter forecasts. Labels simulated separately with the next five-minute fill and T+1 exits."""
from base35 import *
from engine26 import px,fee
import lightgbm as lgb
from concurrent.futures import ThreadPoolExecutor
@njit(cache=True)
def targets(z,tape,ratio,lot,cl,up,dn):
 out=np.zeros((len(z),8),np.float32)
 for i in range(len(z)):
  d,k,j,_=z[i]
  if d>=len(tape)-3:out[i,:]=np.nan;continue
  sig=tape[d,j,k];b=tape[d,j,k+1];o=b[0]/100.;base=sig[3]/100.
  if b[4]<=0 or o<=dn[d,j]+.001 or o>=up[d,j]-.001 or abs(o/base-1.)>.01000001:continue
  fill=px(b,0);wanted=int(min(45000/(base*1.01*1.00131),sig[4]*.01)/100)*100
  qty=min(wanted,int(b[4])//10000*100)
  if qty<lot[j]:continue
  val=qty*fill;cost=val+fee(val,0,.001)
  r0=cl[d,j]*qty/cost-1.
  out[i,3]=r0;out[i,4]=1.
  out[i,5]=int(cl[d,j]>=up[d,j]-.001)
  out[i,6]=int(b[1]/100.>=up[d,j]-.001)
  acc=0.
  for s in range(2):
   left=float(qty);net=0.;mark=cl[d,j]
   for h in range(1,4):
    day=d+h;adj=ratio[day,j];left*=adj;mark/=adj
    for at in range(6 if h==1 and s==0 else 42 if h==1 else 0,48):
     v=tape[day,j,at]
     if v[3]>0:mark=v[3]/100.
     if v[0]/100.<=dn[day,j]+.001 or v[4]<=0:continue
     q=left if left<=v[4]*.01 else min(int(left//100),int(v[4])//10000)*100.
     if q<=0:continue
     vol=q*px(v,0);net+=vol-fee(vol,1,.001);left-=q
     if left<=0:break
    if left<=0:break
   out[i,s]=(net+left*mark)/cost-1.
  out[i,2]=int(min(r0,out[i,0])<-.03)
  out[i,7]=min(0.,out[i,0]) if out[i,6] else out[i,0]
 return out
def fits():
 z,x=records();s=execution();tic=time.time()
 print(len(z),z[-1],flush=True)
 y=targets(z,*s[1:7]);np.save(work/'labels.npy',y)
 assert np.isfinite(y[z[:,0]<T-3]).all()
 print('targets',time.time()-tic,np.nanmean(y,0),flush=True);del s
 keep=[k for k in range(x.shape[1]) if k not in [1,2,3,4,5,39,62,64,74,87,92,81,83,84,85]]
 d=z[:,0]
 feat=np.empty((len(z),len(keep)+13),'f')
 for k,j in enumerate(keep):feat[:,k]=x[:,j]
 for j in range(10):feat[:,len(keep)+j]=(np.rint(x[:,83]).astype('i')>>j)&1
 for j in range(3):feat[:,len(keep)+10+j]=((z[:,3]>>(10*j))&1023)>0
 cuts=qs;pred=np.full((len(z),10),np.nan,'f');logs=[]
 for q,(lo,hi) in enumerate(zip(cuts[:-1],cuts[1:])):
  a=int(np.searchsorted(d,max(t0,lo-324)));b=int(np.searchsorted(d,lo-5))
  c=int(np.searchsorted(d,lo));e=int(np.searchsorted(d,hi))
  assert d[b-1]+3<lo and d[c]==lo and d[e-1]<hi
  tr=np.arange(a,b)
  if len(tr)>158000:
   rng=np.random.default_rng(3500+int(lo))
   tr=np.sort(rng.choice(tr,158000,replace=False))
  wt=np.power(.5,(lo-d[tr])/200.)
  # Training dates with many simultaneous candidates receive less weight per row.
  eq=wt/np.bincount(d[tr])[d[tr]]
  wt*=np.clip(np.sqrt(350/np.bincount(d[tr])[d[tr]]),.45,2.)
  eq*=wt.sum()/eq.sum()
  train=feat[tr];sample=feat[c:e]
  def task(h):
   isprob=h in (2,4,5,6)
   params=dict(objective='binary' if isprob else 'regression',learning_rate=.061,num_leaves=13,min_data_in_leaf=147,lambda_l2=30,feature_fraction=.82,max_bin=39,verbosity=-1,feature_pre_filter=False,seed=3514+h%8,num_threads=2,deterministic=True,force_col_wise=True)
   label=np.clip(y[tr,h%8],-.15,.15) if not isprob else y[tr,h%8]
   model=lgb.train(params,lgb.Dataset(train,label=label,weight=wt if h<8 else eq,params=params),num_boost_round=53)
   return model.predict(sample,num_threads=2)
  with ThreadPoolExecutor(4) as pool:
   for h,v in enumerate(pool.map(task,range(10))):pred[c:e,h]=v
  assert np.isfinite(pred[c:e]).all()
  logs.append(dict(train=date(d[tr[0]]),last=date(d[tr[-1]]),labelThrough=date(d[tr[-1]]+3),begin=date(lo),end=date(hi-1),rows=len(tr),test=e-c))
  print(q,date(lo),len(tr),e-c,np.round(pred[c:e].mean(0),5),round(time.time()-tic,1),flush=True)
 np.save(work/'pred.npy',pred)
 save(pub/'fit.json',dict(fields=[fields35[k] for k in keep]+[f"mode{j}" for j in range(10)]+["moon","bibabu","laiqu"],rounds=logs))
if __name__=='__main__':fits()
