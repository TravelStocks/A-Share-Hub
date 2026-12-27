"""Counterfactual prefix checks. Never modify stored predictions or source data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from policy23 import *
def test(m,eng):
 oldPack=load22(m,eng);p=load23(m,eng);who=names[m]
 plan=baseplan(m)
 for scenario,k in scenes.items():
  a=calc(plan[:,:9],oldPack,k,True)
  b=replay(plan,p,k,True)
  for x,y in zip(a,b):np.testing.assert_array_equal(x,y)
 stats=dict(unchanged=len(scenes),checks=0,changedLater=0,bySlot=[0]*7,byRule=[0]*9)
 # Alter only the later, per-position sell observations, then replay the actual cash account.
 values=p[0][-1];book=get(pub/f'book-{who}.json')
 for tag in ['walk']+['sell'+str(a) for a in range(1,9)]:
  q=report['models'][who]['accounts'][tag]
  config=calendar([a['plan'] for a in q['quarters']])
  sel=assemble23(start,T,config,*p[1:])[3][0]
  full=replay(config,p,0,True)
  cases=[(i,w[-1][0]) for i,(c,g,v,w) in enumerate(book[tag]['evidence']) if w and config[i+start,10]>0]
  assert cases
  # Evaluate each cut at 7 representative entries spread over available years.
  for stop,k in enumerate(checkpoints):
   candidates=[d for d,last in cases if last>=stop]
   stats['bySlot'][stop]+=min(len(candidates),7)
   if not candidates:continue
   for index in np.linspace(0,len(candidates)-1,min(7,len(candidates))).astype(int):
    d=candidates[index]+start
    ix=sel[d];row=p[0][-2][ix]
    rule=config[d,10]
    assert p[0][0][ix,0]==d
    snapshot=values[row].copy()
    values[row,stop:]=[.5,.03,.02,.01] if snapshot[stop,0]<0 else [-.5,-.03,-.04,-.025]
    v=replay(config,p,0,True)
    values[row]=snapshot
    # Same orders through the end of the observation bar, including all earlier fills.
    def prior(run):
     a=run[4]
     return a[a[:,0]*48+a[:,1]<=(d+1)*48+k]
    np.testing.assert_array_equal(prior(full),prior(v))
    np.testing.assert_array_equal(full[3][:d+1-start],v[3][:d+1-start])
    stats['checks']+=1
    stats['byRule'][rule]+=1
    stats['changedLater']+=int(not np.array_equal(full[4],v[4]))
 assert min(stats['bySlot'])>0 and min(stats['byRule'][1:])>0 and stats['changedLater']>0
 print(who,stats,flush=True)
 return stats
if __name__=='__main__':
 eng=execution();report=get(pub/'report.json')
 save(pub/'prefix.json',{who:test(m,eng) for m,who in enumerate(names)})
