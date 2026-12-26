"""Retrospective sensitivity screen. Reuse the R9 opening pattern/rank, vary amount and market gates."""
from universe import *
def listed(m):
 cubes=np.stack([np.load(engine/(names[m]+'-closing'+str(k)+'.npy')) for k in kinds])
 return grid(range(26)),cubes
def leaders(v,z):
 ok=(z[:,:,2]>=-.04)&(z[:,:,6]>=72)
 hit=(z[:,:,1]>=.018)&(z[:,:,2]>=-.04)
 def top(mask,score):
  if not mask.any():return None
  i=int(np.argmax(np.where(mask,score,-np.inf)))
  return dict(index=i,rule=v[i].tolist(),results=[stats(s[i]) for s in z])
 return dict(total=int(len(v)),qualified=ok.sum(axis=1).tolist(),hit=hit.sum(axis=1).tolist(),qualifiedHit=(ok&hit).sum(axis=1).tolist(),
  raw=top(ok[0],z[0,:,1]),steady=top(ok.all(axis=0),z[:,:,1].min(axis=0)),
  smallSample=top(z[0,:,2]>=-.04,z[0,:,1]))
def extra(m):
 v,z=listed(m)
 ref=POL[v[:,1],0];ok=(z[:,:,2]>=-.04)&(z[:,:,6]>=72)
 choices=[0,policy(1,186,186)]
 choices.extend(policy(1,a,a) for a in sources)
 # Separate family winners are chosen with knowledge of the complete sample.
 for g in range(6):
  for cond,score in [(ok[0],z[0,:,1]),(ok.all(axis=0),z[:,:,1].min(axis=0))]:
   keep=cond&(ref==g)
   assert keep.any()
   choices.append(int(v[np.argmax(np.where(keep,score,-np.inf)),1]))
 return list(dict.fromkeys(choices))
def expand(m):
 choices=extra(m)
 meta,base=corpus(m);picks=old.variant(m)[1][0]
 v=np.array(list(itertools.product(range(len(picks)),choices,range(len(weights)))),np.int32)
 return v,(picks,*base[1:])
def line(m,cfg,more=False):
 i,r,w=cfg
 if i<0:return '本季度暂停新开仓'
 if more:
  entry=' · '.join(old.detail(m,i*len(old.amounts))['description'].split(' · ')[:4])
 else:entry=corpus(m)[0][i]['description']
 return entry+' · '+policy_name(r)+f' · 预算{weights[w]:.0%}'
def estimate(m):
 key=names[m];v,z=listed(m)
 res=leaders(v,z)
 changes=[]
 for k,s in zip(kinds,z):
  legacy=np.load(engine/(key+'-grid'+str(k)+'.npy'))
  mask=POL[v[:,1],0]<4
  np.testing.assert_array_equal(legacy[mask],s[mask])
  diff=s[:,1]-legacy[:,1]
  changes.append(dict(changed=int((np.abs(diff)>1.e-9).sum()),total=int((~mask).sum()),maxChange=float(abs(diff).max())))
 res['sourceSensitivity']=changes
 print(key,'main',res['raw']['results'][0]['ret'],line(m,res['raw']['rule']),flush=True)
 v,data=expand(m)
 z=np.stack([batch(start,T,v,k,data) for k in kinds])
 more=leaders(v,z)
 np.save(engine/(key+'-extra'),z)
 for k in ('raw','steady','smallSample'):
  print(key,k,np.round([a['ret']*100 for a in more[k]['results']],4),line(m,more[k]['rule'],True),more[k]['results'][0]['count'],flush=True)
 print(key,more['hit'],more['qualifiedHit'],flush=True)
 old.write(engine/(key+'-analysis.json'),dict(main=res,extra=more,policies=extra(m)))
if __name__=='__main__':
 for m in range(3):estimate(m)
