from engine import *
from functools import lru_cache
@lru_cache(None)
def closing():
 with np.load(old.path/'daily.npz') as data:
  high=data['hi'][old.offset:].astype('d')
  vol=data['vol'][old.offset:].astype('d')
  avg=np.divide(data['amt'][old.offset:].astype('d'),vol,out=np.zeros_like(vol),where=vol>0)
 return high,avg
prior=old.get(old.release/'report.json')
@lru_cache(None)
def corpus(m):
 p=names[m];ref=prior['models'][p]
 base=old.pickdata(m)[0];facts=old.variant(m)[1][0]
 picks=[];meta=[]
 def add(tag,source,r,weight,explain):
  refindex=0 if r==4 else policy(1,186,186) if r==3 else 3
  picks.append(source)
  meta.append(dict(tag=tag,description=explain,reference=refindex,weight=at_weight(weight)))
 i=old.keyindex(0)
 add('prior',base[i],4,.50,old.label(m,(i,4,1)).split(' · 按预测')[0])
 for tag,name in [('ceiling','best'),('floor','robust')]:
  a=ref['liquidity'][name]
  add(tag,facts[a['index']//9],old.anchor(m)[2],a['budget'],' · '.join(a['description'].split(' · ')[:4]))
 for pi,ri,gi,fi in itertools.product([0,1],[0,3],[2,5,7],[0,4]):
  if (pi,ri,gi,fi)==(0,0,2,0):continue
  index=old.keyindex(ri,gi,pi,fi)
  add('pool'+str(index),base[index],4,.50,' · '.join(old.label(m,(index,4,1)).split(' · ')[:4]))
 arr=np.stack(picks)
 data=tuple([arr,*market_inputs()[:-2],weights,market_inputs()[-1],POL,*closing()])
 ids=data[1]
 eligible=arr[arr>=0]
 assert (ids[eligible,1]==0).all() and (data[-4][eligible]>=0).all()
 assert (ids[eligible,0]==np.broadcast_to(np.arange(T),arr.shape)[arr>=0]).all()
 return meta,data
def verify(m):
 meta,data=corpus(m)
 for index in range(3):
  c=meta[index];row=prior['models'][names[m]]['accounts'][c['tag']]
  v=np.array([[index,c['reference'],c['weight']]],'i')
  for k,name in zip(kinds,['stats','cost','delay','band','small']):
   ref=row['stats'] if k==0 else row['stress'][name]
   x,w,dd,daily,events=simulate(start,T,v,k,True,*data)
   np.testing.assert_allclose(x,[ref[s] for s in metrics],rtol=1e-8,atol=1e-9)
   if k==0:np.testing.assert_allclose(np.column_stack([w,dd]),row['weekly'],atol=1e-9)
  print(names[m],index,'5 controls OK',flush=True)
def grid(pools,budgets=range(len(weights))):
 return np.array(list(itertools.product(pools,range(len(POL)),budgets)),np.int32)
if __name__=='__main__':
 print('start',len(POL),flush=True)
 for m,key in enumerate(names):
  t=time.time();verify(m);meta,data=corpus(m)
  v=grid(range(len(meta)));print(key,len(v),len(meta),len(POL),flush=True)
  for k in kinds:
   trial=batch(start,T,v,k,data)
   assert np.isfinite(trial).all()
   np.save(engine/(key+'-closing'+str(k)),trial)
   affected=POL[v[:,1],0]>=4
   fallback=trial.copy()
   fallback[affected]=batch(start,T,v[affected],k,(*data[:-2],np.zeros_like(data[-2]),np.zeros_like(data[-1])))
   np.save(engine/(key+'-grid'+str(k)),fallback)
   ok=(trial[:,2]>=-.04)&(trial[:,6]>=72)
   ix=np.argmax(np.where(ok,trial[:,1],-np.inf))
   print(key,k,'seconds',round(time.time()-t,1),'max',trial[ix,1:7],'hit',sum(ok&(trial[:,1]>=.018)),'best',v[ix],policy_name(v[ix,1]),flush=True)
