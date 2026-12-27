from ranks16 import *
kinds=['保留原首选','不合格空仓','不合格时改选，无人合格则空仓','直接重排，无人合格则空仓','直接重排，无人合格则沿用原首选','不合格时改选，无人合格则沿用原首选']
backbones=['walk','walkSize','plain','clock','leader','fine','stable','timed','defense']
research=backbones[4:]
def methods():
 # The grid is specified independently of any test returns.
 scores=len(scoreNames)
 gates=len(old.get(dist/'screen.json')['gates'])
 return np.array([(0,0,0)]+[(1,g,0) for g in range(1,gates)]+[(u,g,r) for u in [2,3,4,5] for g in range(gates) for r in range(scores) if g or u==3],'i')
@lru_cache(None)
def winlist(m,p,k):
 data=np.load(work/f'{names[m]}-{p}-{k}.npz')
 return data['win'],data['counts']
class Universe:
 def __init__(self,a):
  m=a.m;rows,ids,f,lookup,sector=features(m);gates,passes,bounds=caches(m)
  b,c=winlist(m,*a.pool)
  self.a=a;self.b=b;self.c=c;self.gates=gates
  self.base=a.orig.copy()
  self.removed=[]
  for d,j in exclusions(m).items():
   if a.primary[d] and a.s[2][a.orig[d],2]==j:
    self.base[d]=-1;self.removed.append(asday(d))
  self.accept=np.zeros((T,len(gates)),bool)
  v=a.primary&(self.base>=0)
  assert (lookup[self.base[v]]>=0).all()
  self.accept[v]=passes[lookup[self.base[v]]]
  self.mask=np.flatnonzero(a.primary)
 def picks(self,grid):
  p=np.tile(self.base,(len(grid),1))
  for d in self.mask:
   if d<start and self.a.pool!=(0,1200):continue
   orig=self.base[d]
   kind,g,r=grid.T
   accepted=self.accept[d,g]
   best=self.b[d,g,r]
   held=(kind==0)|(((kind==1)|(kind==2)|(kind==5))&accepted)|(((kind==4)|(kind==5))&(best<0))
   p[:,d]=np.where(held,orig,np.where(kind==1,-1,best))
  return p
def winner(mask,value,grid,idx,z,tag,diff):
 if not mask.any():return None
 i=int(np.argmax(np.where(mask,value,-np.inf)));j=idx[i]
 return dict(tag=tag,filter=grid[j].tolist(),changed=int(diff[j]),stats=[describe(row) for row in z[i]],minimum=float(min(z[i,:,1])))
def history(a,grid):
 t=time.time()
 u=Universe(a);full=u.picks(grid);diff=(full[:,start:]!=a.orig[start:]).sum(axis=1)
 # Exact duplicates removed only for the retrospective scan. Do not use this for rolling selection.
 _,j=np.unique(full[:,start:],axis=0,return_index=True)
 j=np.sort(j);out={}
 normal=a.batch(full[j],start,T,0)
 passed=(normal[:,2]>=-.03)&(normal[:,6]>=72)
 ii=j[passed];x=full[ii]
 z=np.stack([normal[passed],*[a.batch(x,start,T,k) for k in stress[1:]]],axis=1)
 safe=(z[:,:,2].min(axis=1)>=-.03)&(z[:,:,6].min(axis=1)>=72)
 floor=z[:,:,1].min(axis=1)
 def best(mask,v):return winner(mask,v,grid,ii,z,a.tag,diff)
 active=(diff[ii]>=10)
 return_data=dict(n=len(full),paths=len(j),qualified=len(ii),joint=int(sum(z[:,0,1]>=.018)),allQualified=int(safe.sum()),allJoint=int((safe&(floor>=.018)).sum()),
  peak=best(active,z[:,0,1]),stable=best(active&safe,floor),caution=best(active&safe&(z[:,:,4].min(axis=1)>=-.20),floor),
  hard=best(active&safe&(grid[ii,0]==1),floor),swap=best(active&safe&np.isin(grid[ii,0],[2,5]),floor))
 msg=[(k,round(v['stats'][0]['ret']*100,3),round(v['minimum']*100,3),v['filter']) for k,v in return_data.items() if k in ['peak','stable'] and v]
 print(names[a.m],a.tag,len(ii),len(j),return_data['allJoint'],msg,round(time.time()-t,1),flush=True)
 return return_data
def rolling_set(gates):
 keys=[0,3,5,7,13,15,20,22,27,29,30,35,37,43,51,56]
 keys.extend(range(58,77))
 keys=sorted(set(keys))
 ranks=[0,3,7,8,9,10,11,13,14,17,19,22,26,27]
 v=[(0,0,0)]+[(1,g,0) for g in keys if g]+[(3,0,r) for r in ranks if r]+[(u,g,r) for g,r,u in itertools.product(keys,ranks,[2,5]) if g]
 return np.array(v,'i')
def roll(a):
 t=time.time()
 u=Universe(a);q=rolling_set(u.gates)
 v=u.picks(q)
 assert np.array_equal(v[0],a.orig)
 seq={k:[] for k in ['choose','strict','veto','only','replace']}
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([a.batch(v,lo,h,k) for k in stress],axis=1)
  r=z[:,:,1];risk=z[:,:,2];dr=r-r[0]
  change=(v[:,lo:h]!=a.orig[None,lo:h]).sum(axis=1)
  eligible=(z[:,0,6]>=22)&(z[:,:,6].min(axis=1)>=15)&(risk.min(axis=1)>=-.03)&(change>=10)
  score=.55*r.min(axis=1)+.45*r.mean(axis=1)+.15*risk.mean(axis=1)+.025*z[:,:,4].min(axis=1)
  # Shrink each alternative toward the median of the same gate and the same ranking family.
  common=score.copy()
  for c in [1,2]:
   effect=np.zeros(q[:,c].max()+1)
   for j in np.unique(q[:,c]):effect[j]=np.median(score[q[:,c]==j])
   common=.75*common+.25*effect[q[:,c]]
  common[0]=score[0]+.0005
  for label,mask in [('choose',eligible),('strict',eligible&(dr.min(axis=1)>.001)&(z[:,:,4].min(axis=1)>=z[0,:,4].min())),
    ('veto',eligible&(q[:,0]==1)),('only',eligible&(q[:,0]==3)),('replace',eligible&(q[:,0]==5))]:
   take=mask.copy();take[0]=True
   i=np.argmax(np.where(take,common,-np.inf))
   seq[label].append(dict(filter=q[i].tolist(),sinceRank=asday(lo),cutoffRank=asday(h-1),testedRank=len(q),eligibleRank=int(take.sum()),
      trainRetRank=r[i].tolist(),trainOldRank=r[0].tolist(),changedRank=int(change[i])))
 print(names[a.m],a.tag,'rolling',len(q),[sum(x['filter'][0]>0 for x in t) for t in seq.values()],round(time.time()-t,1),flush=True)
 return seq
def main(m):
 p=data16(m);grid=methods();hist={};plans={}
 for tag in research+backbones[:4]:
  a=Account(m,tag,p)
  hist[tag]=history(a,grid)
  save(work/(names[m]+'-hist.json'),hist)
  if tag not in research:
   plans[tag]=roll(a);save(work/(names[m]+'-roll.json'),plans)
if __name__=='__main__':
 if len(sys.argv)==1:
  save(dist/'screen.json',dict(gates=caches(2)[0],scores=scoreNames,kinds=kinds))
 else:main(int(sys.argv[1]))
