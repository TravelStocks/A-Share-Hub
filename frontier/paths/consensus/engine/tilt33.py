"""Change only budget on the original R28 decisions. Matched shuffles are retrospective diagnostics."""
from export33 import *
import audit33 as independent
def evaluateTilt(m,s,ex,check):
 make,e,f,sel,ref,walk,static,dynamic=assemble(m)
 p,a,_=make('r0');base=get(pub/f'{names[m]}.json')
 ok=a>=0;ok[:start]=False
 x=extraFilters(e,f);rng=np.random.default_rng(33000+m)
 groups=defaultdict(list)
 for d in np.flatnonzero(ok):groups[(int(np.searchsorted(qs,d,side='right')),int(p[d,6]))].append(int(d))
 check.model=m;check.pool=e
 data={};views={}
 rows=[('原方案',0,0),('所有原信号',0,20),('合并前三轮后仍有两组',3,20),('合并前三轮后仍有两组',3,-15),('至少两种风格同时提名',5,20),('仅本风格提名',6,20),('排除收复后再失守',1,20),('有过再失守才减仓',-1,-15)]
 for i,(title,g,shift) in enumerate(rows):
  hit=ok&(x[g,a] if g>=0 else ~x[1,a])
  b=p.copy();b[hit,6]+=shift
  sim=simulate(b,a,s,ex,detail=True)
  st=stat(sim)
  scen=[metrics26(sim)]+[metrics26(simulate(b,a,s,ex,k)) for k in list(scenes.values())[1:]+[17,18,19]]
  pressure=remove32(sim,b,a,s,ex,start,T)
  original=base['accounts']['r0']
  if not shift:
   for key,seq in [('daily',sim[3]),('orders',sim[4]),('scenario',scen)]:np.testing.assert_allclose(original[key],seq,atol=1.e-10)
  account=dict(plan=b[start:].tolist(),selected=original['selected'],stats=st,scenario=scen,weekly=np.column_stack(sim[1:3]).tolist(),daily=sim[3].tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=dict(signals=int(ok.sum()),entries=int((sim[3][:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum())),pressure=pressure)
  r=independent.verify(account,check,codes,base['symbols'])
  independent.cross_foot(account,check,r)
  data[i]=account
  v=dict(title=title,change=shift,signals=int(hit.sum()) if shift else 0,base=scen[0],minScenario=min(q[0] for q in scen),omit=pressure['omit'][2][0],check=r['sizing'],placebo=None)
  if 0<hit.sum()<ok.sum():
   # Same quarter and original target. Shuffle only for the diagnostic control, never used in decisions.
   results=[]
   for _ in range(500):
    t=p.copy()
    for days0 in groups.values():t[days0,6]=rng.permutation(b[days0,6])
    results.append(simulate(t,a,s,ex)[0][1])
   v['placebo']=np.quantile(results,[.025,.5,.975]).tolist()
  views[i]=v
  print(names[m],i,v['signals'],np.round(np.array(scen[0])[:3]*100,4),np.round(np.array(v['placebo'] or [0])*100,4),flush=True)
 return list(views.values()),list(data.values())
if __name__=='__main__':
 orig=execution();ex=extra();check=independent.ledger.raw();check.smoke=False
 check.bars=independent.lru_cache(maxsize=4096)(lambda d,j: check.tape[d,j].tolist())
 views={};data={}
 for m,n in enumerate(names):views[n],data[n]=evaluateTilt(m,engine33(m,orig),ex,check)
 save(pub/'tilt.json',views);save(pub/'tiltAccounts.json',data)
