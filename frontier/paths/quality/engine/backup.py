"""On a failed first pick, pretest a single alternative from the same market and pattern book."""
from forward import *
def expand(m):
 src=corpus(m);picks=src[0];a,b=anchors(m)
 other=[];encoded=[]
 for code in [a,b]:
  for filter_ in range(1,ng):
   i=code+filter_
   for route in range(nr):
    j=(code//(nr*ng)*nr+route)*ng+filter_
    if i==j:continue
    other.append(np.where(picks[i]>=0,picks[i],picks[j]));encoded.append((i,j))
 return (*[np.vstack([picks,other])],*src[1:]),encoded
def test(m):
 data,keys=expand(m);s=len(settings)*nr*ng
 w0=old.get(prev.engine/(names[m]+'-clock.json'))['raw']['rule'][2]
 forward=np.arange(s,s+len(keys)//2)
 test=np.array([[k,0,2] for k in forward],np.int32)
 traces=[]
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([batch(lo,h,test,k,data) for k in kinds[:3]])
  ok=(z[0,:,6]>=22)&(z[2,:,6]>=15)&(z[0,:,2]>=-.04)
  merit=grade(z).reshape(-1,8)
  value=(.50*merit+.25*np.median(merit,axis=0,keepdims=True)+.25*np.median(merit,axis=1,keepdims=True)).ravel()
  win=int(np.argmax(np.where(ok,value,-np.inf))) if ok.any() else -1
  traces.append(dict(start=asday(h),end=asday(end-1),first=asday(lo),cutoff=asday(h-1),tested=len(test),
      eligible=int(ok.sum()),rule=test[win].tolist() if win>=0 else [-1,0,0],train=stats(z[0,win]) if win>=0 else None))
 x=[stats(simulate(start,T,plan(traces),k,False,*data)[0]) for k in kinds]
 v=np.array(list(itertools.product(range(s+len(keys)//2,s+len(keys)),[5],sorted(set([2,3,4,w0])))),np.int32)
 z=np.stack([batch(start,T,v,k,data) for k in kinds])
 def find(mask):
  good=(z[0,:,6]>=72)&(z[0,:,2]>=-.04)&mask
  if not good.any():return None
  w=int(np.argmax(np.where(good,z[0,:,1],-np.inf)))
  return dict(rule=v[w].tolist(),results=[stats(y[w]) for y in z],ids=keys[v[w,0]-s])
 hi=find(v[:,2]==w0);low=find(v[:,2]<=4)
 hist=dict(n=len(v),nAnchor=int((v[:,2]==w0).sum()),nLow=int((v[:,2]<=4).sum()),
    met=((z[:,:,6]>=72)&(z[:,:,2]>=-.04)&(z[:,:,1]>=.018)).sum(axis=1).tolist(),hi=hi,low=low)
 print(names[m],'rolling',[(round(y['ret']*100,3),y['count']) for y in x],flush=True)
 for item in [hi,low]:
  if item:print(names[m],item['rule'],item['ids'],[(round(y['ret']*100,3),y['count']) for y in item['results']],flush=True)
 save(work/(names[m]+'-back.json'),dict(trace=traces,history=hist))
if __name__=='__main__':
 for m in range(3):test(m)
