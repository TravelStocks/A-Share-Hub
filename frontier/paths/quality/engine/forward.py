"""No clock winner in training. Entries retain their own sell rule across changes of quarter."""
from pool import *
rankset=[0,1,2,3,5,8];gset=[0,1,5,6]
def configs():
 # Keep a rectangular search set; do not include the fine clock fitted on the evaluation period.
 books=[book(*row) for row in itertools.product([0,1],[1200,3000],range(4),rankset,gset)]
 return np.array(list(itertools.product(books,[0,1,3,4],[1,2,3])),'i')
def grade(z):
 p=z[:,:,1]+.065*z[:,:,2]+.020*z[:,:,4]-.03*z[:,:,8]-.003*z[:,:,10]/z[:,:,0]
 return .55*p.mean(axis=0)+.45*p.min(axis=0)
def learn(m):
 key=names[m];data=corpus(m);v=configs()
 base=anchors(m)[0]
 ref=((v[:,0]//(nr*ng))==base//(nr*ng))&(v[:,1]==0)&(v[:,2]==2)
 before=(v[:,0]%(nr*ng)<2*ng)&(v[:,0]%ng==0)
 traces={tag:[] for tag in ['fixed','base','walk','guard','freeze']}
 t=time.time()
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([batch(lo,h,v,k,data) for k in kinds[:3]])
  ok=(z[0,:,6]>=22)&(z[2,:,6]>=15)&(z[0,:,2]>=-.04)
  safety=ok&(z[:,:,1].min(axis=0)>0)&(z[:,:,4].min(axis=0)>=-.20)
  merit=grade(z)
  for tag,scope in [('fixed',ref),('base',before),('walk',np.ones(len(v),bool)),('guard',np.ones(len(v),bool))]:
   eligible=scope&(safety if tag=='guard' else ok)
   # Shrink each score toward adjacent budget/exit and same pool alternatives. Each arm is independent.
   if tag=='fixed':value=merit[scope]
   else:
    cube=merit[scope].reshape(16,-1,4,3)
    value=(.45*cube+.30*np.median(cube,axis=(2,3),keepdims=True)+.25*np.median(cube,axis=1,keepdims=True)).ravel()
   idx=np.flatnonzero(scope)[np.argmax(np.where(eligible[scope],value,-np.inf))] if eligible.any() else -1
   rule=v[idx].tolist() if idx>=0 else [-1,0,0]
   traces[tag].append(dict(start=asday(h),end=asday(end-1),first=asday(lo),cutoff=asday(h-1),
       eligible=int(eligible.sum()),tested=int(scope.sum()),rule=rule,**info(m,rule),train=stats(z[0,idx]) if idx>=0 else None))
  traces['freeze'].append(dict(traces['walk'][0],start=asday(h),end=asday(end-1)))
  print(key,asday(h),traces['walk'][-1]['rule'],traces['guard'][-1]['rule'],int(time.time()-t),flush=True)
 save(work/(key+'-forward.json'),traces)
 for tag,q in traces.items():
  x=[simulate(start,T,plan(q),k,False,*data)[0] for k in kinds]
  print(key,tag,[round(s[1]*100,3) for s in x],x[0][2:5],flush=True)
def plan(trace):
 cfg=np.full((T,3),-1,'i')
 for h,end,row in zip(qs[4:-1],qs[5:],trace,strict=True):
  assert row['start']==asday(h) and row['end']==asday(end-1) and (not row.get('cutoff') or row['cutoff']<row['start'])
  cfg[h:end]=row['rule']
 return cfg
if __name__=='__main__':
 for m in range(3):learn(m)
