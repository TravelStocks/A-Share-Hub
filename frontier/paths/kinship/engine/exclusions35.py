"""Keep fitted forecasts, but replay carrying positions after specified entry exclusions."""
from export35 import *
def exclude(m,s,ex):
 issues=get(pub/'issues.json');bad=set(j for t in issues for j in t['codes'])
 d0=int(ds.searchsorted(issues[0]['date']));d1=begins[block[d0]]
 peers=np.load(work/'peers.npy');z,x=records()
 ix=np.flatnonzero(np.isin(codes,list(bad)))
 assert len(ix)==9 and date(d1)=='2026-11-23'
 # From the ex-date remove issuers and any candidate linked to them by any of the three networks.
 marked=np.zeros(len(z),bool)
 for w in range(block[d0],len(begins)):
  a=np.searchsorted(z[:,0],max(d0,begins[w]));b=np.searchsorted(z[:,0],begins[w+1]) if w+1<len(begins) else len(z)
  forbid=np.isin(peers[w],ix).any((0,2));forbid[ix]=True;marked[a:b]=forbid[z[a:b,2]]
 sel=np.load(work/f'sel{m}.npy')
 make,_,_=schedules(m,sel);out={}
 for tag in labels35:
  p,a=make(tag);entry=(a>=0)&(np.arange(T)>=start)
  sim=simulate(p,a,s,ex,detail=True)
  rec=out[tag]=dict(base=metrics26(sim),tests=[])
  for drop in [weeks==weeks[d0],marked[a],np.arange(T)>=d1]:
   adjusted=a.copy();adjusted[drop]=-1;alt=simulate(p,adjusted,s,ex,detail=True)
   rec['tests'].append(dict(removed=int((entry&drop).sum()),metrics=metrics26(alt),orders=len(alt[4])))
 save(work/f'exclude{m}.json',out)
 print(names[m],np.round([[v['metrics'][0]*100 for v in out[tag]['tests']] for tag in ('robust','balanced','highest')],4),flush=True)
if __name__=='__main__':
 s,ex=engine35()
 for m in range(3):
  while not (work/f'static{m}.json').exists():time.sleep(4)
  time.sleep(1)
  exclude(m,s,ex)
 save(pub/'exclusions.json',dict(variants=['11月23日当周不新开仓','11月26日起跳过九股和所有直接关联候选','11月23日至期末不新开仓'],models={who:get(work/f'exclude{m}.json') for m,who in enumerate(names)}))
