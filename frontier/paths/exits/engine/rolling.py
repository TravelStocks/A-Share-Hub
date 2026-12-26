"""Select exits using only calendar days that precede each quarter."""
from universe import *
def candidates(n):
 compact=[i for i,(g,a,b,s) in enumerate(POL) if (g<=1 and s in (0,1,3)) or (g>1 and a in (0,6,42) and b in (90,186) and s in (0,1,3))]
 # Q1 2024 does not know which 2024-26 templates will lead. Neither ex-post entry pool is eligible.
 scoped=list(itertools.product([0]+list(range(3,n)),compact,[0,2,4,6,8]))
 fixed=list(itertools.product([0],range(len(POL)),[2]))
 joint=list(dict.fromkeys(fixed+scoped))
 ix={j:i for i,j in enumerate(joint)}
 return np.array(joint,np.int32),np.arange(len(fixed)),np.array([ix[x] for x in scoped])
def grade(z):
 # weekly net return, with penalties for loss, volatility and large drawdowns.
 p=z[:,:,1]+.065*z[:,:,2]+.02*z[:,:,4]-.03*z[:,:,8]-.003*z[:,:,10]/z[:,:,0]
 return .55*np.mean(p,axis=0)+.45*np.min(p,axis=0)
def learn(m):
 key=names[m];meta,data=corpus(m)
 v,one,full=candidates(len(meta))
 print(key,len(one),len(full),flush=True)
 traces={s:[] for s in ['roll','joint','safe','freeze']}
 t=time.time()
 for ix,(h,end) in enumerate(zip(qs[4:-1],qs[5:])):
  lo=max(qs[0],h-360)
  z=np.stack([batch(lo,h,v,k,data) for k in kinds[:3]])
  ok=(z[0,:,6]>=22)&(z[2,:,6]>=15)&(z[0,:,2]>=-.04)
  guard=ok&(z[:,:,1].min(axis=0)>0)&(z[0,:,4]>=-.20)&(v[:,2]<=4)
  score=grade(z)
  # Shrink contributions of individual thresholds and sell conditions.
  raw=score[full].reshape(24,-1,5)
  robust=(.4*raw+.25*np.median(raw,axis=2,keepdims=True)+.35*np.median(raw,axis=1,keepdims=True)).ravel()
  for tag,indices,obj,mask in [('roll',one,score[one],ok),('joint',full,robust,ok),('safe',full,robust,guard)]:
   allowed=mask[indices]
   top=indices[np.argmax(np.where(allowed,obj,-np.inf))] if allowed.any() else -1
   trace=dict(start=asday(h),end=asday(end-1),first=asday(lo),cutoff=asday(h-1),eligible=int(allowed.sum()),tested=len(indices),
       rule=v[top].tolist() if top>=0 else [-1,0,0],train=stats(z[0,top]) if top>=0 else None)
   traces[tag].append(trace)
  traces['freeze'].append(dict(traces['joint'][0],start=asday(h),end=asday(end-1)))
  print(key,asday(h),traces['joint'][-1]['rule'],traces['safe'][-1]['rule'],int(time.time()-t),flush=True)
 old.write(engine/(key+'-forward.json'),traces)
 for tag,trace in traces.items():
  cfg=plan(trace);x=simulate(start,T,cfg,0,False,*data)[0]
  print(key,tag,x[1:7],flush=True)
def plan(trace):
 cfg=np.full((T,3),-1,'i')
 for h,end,row in zip(qs[4:-1],qs[5:],trace,strict=True):
  assert asday(h)==row['start'] and row['cutoff']<row['start'] and asday(end-1)==row['end']
  cfg[h:end]=row['rule']
 return cfg
if __name__=='__main__':
 for m in range(3):learn(m)
