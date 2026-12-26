"""Separate calibration panels for each quarter and the ex-post full-period benchmark."""
from strategy import *
def score(z):
 q=z[:,:,1]+.065*z[:,:,2]+.02*z[:,:,4]-.03*z[:,:,8]-.003*z[:,:,10]/z[:,:,0]
 # Reduce dependence on a single budget, a single exit and a single ranker.
 merit=.55*q.mean(axis=0)+.45*q.min(axis=0)
 lock=merit.reshape(len(sets),len(routes),len(climates),len(screens),6,4)
 def smooth(axis):return np.broadcast_to(np.median(lock,axis=axis,keepdims=True),lock.shape).ravel()
 return .42*merit+.20*smooth(5)+.20*smooth((4,5))+.18*smooth(1)
def eligible(z):
 return (z[0,:,6]>=22)&(z[0,:,2]>=-.04)&(z[2,:,6]>=15)
def benchmark(m):
 start0=time.time();k=names[m]
 a=pickdata(m)
 # Reproduce the old top, including its known sample-selection bias.
 old=get(public/'pack.json')['models'][k]['post']['base']
 ref=np.array([[keyindex(0),3 if m==2 else 4,3 if m==1 else 1]],np.int32)
 for scenario,result in zip((0,2,3,1,6),old['results']):
  v=run(start,T,ref,scenario,False,*a)[0]
  assert np.allclose(v,[result[s] for s in metrics],rtol=1.e-8,atol=1.e-9)
 print(k,'control reproduced',flush=True)
 for h in qs[4:-1]:
  l=max(qs[0],h-360)
  z=np.array([sweep(l,h,params,i,a) for i in [0,2,3]])
  assert np.isfinite(z).all()
  np.save(build/f'{k}-past{h}',z)
  print(k,asday(h),len(params),round(time.time()-start0,1),flush=True)
 ex=np.array([sweep(start,T,params,i,a) for i in [0,2,3,1,6]])
 np.save(build/(k+'-after'),ex)
 ok=(ex[:,:,6]>=72)&(ex[:,:,2]>=-.04)
 print(k,'post max',np.where(ok,ex[:,:,1],-np.inf).max(axis=1),'pass',((ex[:,:,1]>=.018)&(ex[:,:,2]>=-.04)).sum(axis=1),flush=True)
if __name__=='__main__':
 for m in range(3):benchmark(m)
