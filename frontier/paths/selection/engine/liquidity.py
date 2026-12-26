"""Exploratory grid around the best observed opening setup, isolated from the original 14 paths."""
from paths import *
from functools import lru_cache
lower=[40,45,50,55,60,65,70]
upper=[.75,1.25,2.,None]
yuan=[1200,2000,3000,5000,8000,12000]
amounts=np.array([.30,.50,.60,.70,.75,.80,.85,.90,.95])
filters9=list(itertools.product([False,True],lower,upper,yuan))
def anchor(m):return [(0,0,4),(1,3,4),(0,0,3)][m]
def base_case(m):return [(False,55,1.25,1200,.5),(True,45,None,3000,.85),(False,55,2.,3000,.5)][m]
def detail(m,j):
 i,b=divmod(int(j),len(amounts));trend,lo,hi,cash=filters9[i]
 p,s,r=anchor(m)
 return dict(index=int(j),trend=trend,lower=lo,upper=hi,minCash=cash,budget=amounts[b],
  description=' · '.join([sets[p] if p else styles[m],routes[s],('沪深300昨收高于20日均线且' if trend else '')+f'上涨≥{lo}%'+('' if hi is None else f'、均涨<{hi}%'),f'首根≥{cash}万元',sales[r],f'预算{amounts[b]:.0%}']))
def variant(m):
 p,s,r=anchor(m)
 rows,ids,v,cap,cash=scores(m)
 edges=np.searchsorted(ids[:,0],np.arange(T+1))
 raw=np.full((len(yuan),T),-1,'i')
 for d in range(qs[0],T):
  l,h=edges[d:d+2];flag=(ids[l:h,3]>>(4*m))&15
  ix=np.flatnonzero(flag if p else flag&1)+l
  for i,threshold in enumerate(yuan):
   ok=ix[cash[ix]>=threshold/10000.]
   if len(ok):raw[i,d]=rows[ok[np.argmax(v[ok,s])]]
 br,avg,_,ma=np.load(out/'state.npz')['env'][:,0,:4].T
 picks=np.full((len(filters9),T),-1,np.int32)
 for i,(trend,lo,hi,amt) in enumerate(filters9):
  ok=br>=lo/100.
  if trend:ok&=ma>0
  if hi is not None:ok&=avg<hi/100.
  picks[i,ok]=raw[yuan.index(amt),ok]
 v=np.array([[i,r,w] for i in range(len(picks)) for w in range(len(amounts))],np.int32)
 a=list(pickdata(m));a[0]=picks;a[-2]=amounts
 return v,tuple(a)
def fit(m):
 key=names[m]
 v,a=variant(m)
 prev=after_analysis(m)['top']
 i=filters9.index(base_case(m)[:4]);w=list(amounts).index(base_case(m)[4])
 check=i*len(amounts)+w
 assert np.array_equal(a[0][i],pickdata(m)[0][prev['rule'][0]])
 z=np.array([sweep(start,T,v,k,a) for k in [0,2,3,1,6]])
 for t,r in enumerate(prev['results']):
  assert np.allclose(z[t,check],[r[k] for k in metrics],atol=1.e-9,rtol=1.e-8)
 pathfile=build/(key+'-liquidity.npy');np.save(pathfile,z)
 valid=(z[:,:,6]>=72)&(z[:,:,2]>=-.04)
 print(key,'best',np.where(valid,z[:,:,1],-np.inf).max(axis=1),'passed',((z[:,:,1]>=.018)&(z[:,:,2]>=-.04)).sum(axis=1),flush=True)
 train=[]
 for h in qs[4:-1]:
  l=max(qs[0],h-360)
  trial=np.array([sweep(l,h,v,k,a) for k in [0,2,3]])
  train.append(trial)
 np.save(build/(key+'-liquidity-past.npy'),np.array(train))
def analyze(m):
 key=names[m];v,a=variant(m)
 x=np.load(build/(key+'-liquidity.npy'))
 valid=(x[:,:,6]>=72)&(x[:,:,2]>=-.04)
 best=int(np.argmax(np.where(valid[0],x[0,:,1],-np.inf)))
 robust=int(np.argmax(np.where(valid.all(axis=0),x[:,:,1].min(axis=0),-np.inf)))
 def show(i):return dict(**detail(m,i),results=[stats(z[i]) for z in x])
 result=dict(tested=len(v),passed=((x[:,:,1]>=.018)&(x[:,:,2]>=-.04)).sum(axis=1).tolist(),eligible=valid.sum(axis=1).tolist(),best=show(best),robust=show(robust))
 # A local plateau requires improvement across nearby lower breadth cutoffs, amount floors and budgets.
 def smoothed(values):
  ar=values.reshape(2,len(lower),len(upper),len(yuan),len(amounts));total=np.zeros_like(ar)
  for axis in [1,3,4]:
   near=np.stack([ar.take(np.clip(np.arange(ar.shape[axis])+shift,0,ar.shape[axis]-1),axis=axis) for shift in [-1,0,1]])
   total+=np.mean(near,axis=0)
  return total.ravel()/3
 past=np.load(build/(key+'-liquidity-past.npy'))
 plan=np.full((T,3),-1,np.int32);trace=[]
 for h,end,trial in zip(qs[4:-1],qs[5:],past):
  l=max(qs[0],h-360)
  t=trial[:,:,1]+.065*trial[:,:,2]+.02*trial[:,:,4]-.03*trial[:,:,8]-.003*trial[:,:,10]/trial[:,:,0]
  merit=.55*t.mean(axis=0)+.45*t.min(axis=0)
  eligible9=eligible(trial)
  if not eligible9.any():
   trace.append(dict(start=asday(h),end=asday(end-1),firstTrain=asday(l),lastTrain=asday(h-1),index=-1,description='暂停新增',rule=[-1,-1,-1]));continue
  rank=.35*merit+.65*smoothed(merit)
  idx=int(np.argmax(np.where(eligible9,rank,-np.inf)))
  plan[h:end]=v[idx]
  trace.append(dict(start=asday(h),end=asday(end-1),firstTrain=asday(l),lastTrain=asday(h-1),**detail(m,idx),rule=v[idx].tolist(),training=stats(trial[0,idx])))
 result['weights']=amounts.tolist();result['floors']=yuan
 result['cells']=[]
 for cash in yuan:
  i=filters9.index(base_case(m)[:3]+(cash,))
  for j in range(len(amounts)):
   h=i*len(amounts)+j
   result['cells'].append([float(x[0,h,1]),float(x[0,h,2]),int(x[0,h,6]),float(x[2,h,1]),float(x[:,h,1].min()),bool(valid[:,h].all())])
 result['anchor']=base_case(m)
 return result,plan,trace,a
if __name__=='__main__':
 for m,k in enumerate(names):
  fit(m)
  res,plan,log,a=analyze(m)
  print(k,'best rule',res['best']['description'],'robust',res['robust']['description'],'hold',run(start,T,plan,0,False,*a)[0][:7],flush=True)
