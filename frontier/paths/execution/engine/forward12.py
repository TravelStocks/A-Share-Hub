"""Rolling selection uses only the preceding sessions; ex-post winner rules never enter the search."""
from sweep12 import *
rollscene=[0,10,11,3,12,2]
def choices():
 # 16 ordinary stock books, five exits excluding the calibrated late clock, and four cash budgets.
 pools=[prev11.book(p,1200,e,r,0) for p,e,r in itertools.product(range(2),range(4),[0,1])]
 timing=[0,1,2,3,5,7]+[conditions.index((g,11,e)) for g,e in itertools.product([1,3,4,6,10,11,12],[0,2])]
 base=np.array(list(itertools.product([0],range(len(spec)),range(len(bands)),[0],[2])),'i')
 full=np.array(list(itertools.product(pools,timing,[1,3,5],range(5),[1,2,4,6])),'i')
 return base,full
def score(z):
 p=z[:,:,1]+.045*z[:,:,2]+.022*z[:,:,4]-.035*z[:,:,8]-.003*z[:,:,10]/z[:,:,0]
 return .35*p[0]+.30*np.mean(p,axis=0)+.35*np.min(p,axis=0)
def plan(q):
 cfg=np.full((T,5),-1,'i')
 for h,end,row in zip(qs[4:-1],qs[5:],q,strict=True):
  assert asday(h)==row['start'] and row['end']==asday(end-1)
  if row.get('cutoff'):assert row['cutoff']<asday(h)
  cfg[h:end]=row['rule']
 return cfg
def learn(m):
 tic=time.time();data,keys=corpus(m);name=names[m]
 traces={k:[] for k in ['select','confirm','joint','stable','lock','oldjoint']}
 one,full=choices();v=np.vstack([one,full])
 print(name,len(one),len(full),flush=True)
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([batch(lo,h,v,k,data) for k in rollscene])
  ok=(z[0,:,6]>=22)&(z[3,:,6]>=15)&(z[0,:,2]>=-.04)
  guard=ok&(z[:,:,2].min(axis=0)>=-.04)&(z[:,:,4].min(axis=0)>=-.20)&(z[:,:,1].min(axis=0)>0)&(v[:,4]<=4)
  score0=score(z)
  raw=score0[:len(one)].reshape(len(spec),len(bands))
  rank0=(.5*raw+.30*np.median(raw,axis=1,keepdims=True)+.2*np.median(raw,axis=0,keepdims=True)).ravel()
  def regular(items):
   a=items.reshape(16,-1,5,4)
   return (.40*a+.25*np.median(a,axis=1,keepdims=True)+.20*np.median(a,axis=(2,3),keepdims=True)+.15*np.median(a,axis=0,keepdims=True)).ravel()
  oneid=np.arange(len(one));fullid=np.arange(len(one),len(v))
  short=oneid[one[:,2]==3]
  control=fullid[(full[:,1]==0)&(full[:,2]==3)]
  rank=regular(score0[fullid])
  for k,ids,grade,mask in [('select',oneid,rank0,ok),('confirm',short,score0[short],ok),('joint',fullid,rank,ok),('stable',fullid,rank,guard),('oldjoint',control,regular(score0[control]),ok)]:
   pick=int(ids[np.argmax(np.where(mask[ids],grade,-np.inf))]) if mask[ids].any() else -1
   rule=v[pick].tolist() if pick>=0 else [-1,0,3,0,0]
   traces[k].append(dict(start=asday(h),end=asday(end-1),first=asday(lo),cutoff=asday(h-1),rule=rule,
     tested=len(ids),eligible=int(mask[ids].sum()),train=stats(z[0,pick]) if pick>=0 else None))
  traces['lock'].append(dict(traces['joint'][0],start=asday(h),end=asday(end-1)))
  print(name,asday(h),traces['joint'][-1]['rule'],traces['select'][-1]['rule'],round(time.time()-tic,1),flush=True)
 save(work12/(name+'-forward.json'),traces)
 for tag,q in traces.items():
  x=[stats(simulate(start,T,plan(q),k,False,*data)[0]) for k in rollscene]
  print(name,tag,[round(s['ret']*100,3) for s in x],x[0]['count'],x[0]['dd'],x[0]['mdd'],flush=True)
if __name__=='__main__':
 for m in range(3):learn(m)
