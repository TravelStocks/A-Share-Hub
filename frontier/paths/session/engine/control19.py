"""Replace the winner with a random eligible member at the same timestamp, then replay end-to-end."""
from sim19 import *
trials=512
@njit(cache=True,parallel=True)
def repeat(cfg,protect,src,picks,s):
 z=np.empty((len(picks),4))
 for i in prange(len(picks)):
  v=run(start,T,cfg,protect,0,False,src,picks[i:i+1],*s)[0]
  z[i,0]=v[1];z[i,1]=v[2];z[i,2]=v[4];z[i,3]=v[6]
 return z
def main():
 r=get(dest/'report.json')
 result=dict(trials=trials,seed=1919,quantiles=[.05,.25,.5,.75,.95],accounts={})
 s=execution();ids=s[0];cash=np.load(out/'stock.npz')['cash']
 t=time.time()
 for m,name in enumerate(names):
  v=np.load(out/f'pick{m}.npz');ix=v['ix'];ok=v['ok'];flags=v['flags']
  positions=ids[ix,0]*12+ids[ix,1]
  n=v['qty']
  _,w,allow,order=data(m,s)
  for tag,acc in r['models'][name]['accounts'].items():
   plan=path([q['plan'] for q in acc['quarters']])
   cfg,prot,src,win=prepare(start,T,plan,w,allow,order)
   picks=np.repeat(win,trials+1,axis=0);counts=[]
   # Common random numbers by date across all arms, preserving each arm's choice set.
   gen=np.random.default_rng(np.random.SeedSequence([1919,m]))
   rand=gen.uniform(size=(T-start,trials))
   for d in range(start,T):
    i=win[0,d]
    if i<0:continue
    tm,p,rk,f,c,u,sz,b,z=plan[d]
    assert ids[i,0]==d
    key=d*12+ids[i,1]
    lo,hi=np.searchsorted(positions,[key,key+1])
    pool=ix[lo:hi]
    mask=ok[lo:hi,f]&(cash[pool]>=sizes[p])
    if p==3:mask&=(flags[lo:hi]&1)>0
    pool=pool[mask]
    assert i in pool and len(pool)==n[d,slots.index(ids[i,1]),p,f]
    picks[1:,d]=pool[(rand[d-start]*len(pool)).astype(int)]
    counts.append(len(pool))
   z=repeat(cfg,prot,src,picks,s)
   np.testing.assert_allclose(z[0],[acc['stats'][k] for k in ['ret','dd','mdd','count']],atol=1.e-11)
   base=z[1:]
   q=np.quantile(base,result['quantiles'],axis=0)
   record=dict(days=len(counts),multiple=sum(c>1 for c in counts),medianPool=float(np.median(counts)),mean=base.mean(0).tolist(),quantile=q.tolist(),rank=float(np.mean(z[0,0]>base[:,0])),diff=float(z[0,0]-base[:,0].mean()),hits=int(((base[:,0]>=.018)&(base[:,1]>=-.03)).sum()),returns=base[:,0].tolist())
   result['accounts'][name+'-'+tag]=record
   print(name,tag,round(z[0,0]*100,3),round(record['mean'][0]*100,3),round(record['diff']*100,3),record['multiple'],record['rank'],round(time.time()-t,1),flush=True)
 save(dest/'control.json',result)
if __name__=='__main__':main()
