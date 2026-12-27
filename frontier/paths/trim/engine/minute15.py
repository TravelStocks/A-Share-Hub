"""Refine the sale times around the complementary paths of the delayed-execution account."""
from duration import *
import duration
def expand():
 ids=[0]
 def add(g,w,v):
  row=[g,w,v,0]
  if row not in table:table.append(row)
  ids.append(table.index(row))
 for day in range(7):
  for k in [0,1,2,3,6,12,18,24,36,40,42,43,44,45]:
   add(1,day*48+k,0)
 for w in [0,3,12,42]:
  for d in [1,2,3,4]:
   for k in [0,42,45]:add(3,w,d*48+k)
 return ids
def search(m):
 s,_,_,books=model(m);t0=time.time()
 f=old.get(work/(names[m]+'-refine.json'))
 pts=[f['stableMix'+k][metric]['point'] for k in ['stable','peak'] for metric in ['stable','peak']]
 pts=[list(t) for t in dict.fromkeys(map(tuple,pts))]
 # Preserve previous indices when extending the schedule table.
 ids=expand()
 g=np.array([[a,c,*p] for a,c,p in itertools.product(ids,ids,pts) if a or c],'i')
 tag='stableMix';b=books[tag];ss=setup(s,b)
 x=timing(start,T,b,g,0,ss,prior.offset)
 ix=np.flatnonzero((x[:,2]>=-.04)&(x[:,6]>=72));ix=ix[np.argsort(-x[ix,1],kind='stable')]
 print(names[m],len(g),len(ix),round(time.time()-t0,1),flush=True)
 keep=[];rows=[];best=-1.
 for lo in range(0,len(ix),2500):
  if x[ix[lo],1]<min(best,.018):break
  sel=ix[lo:lo+2500]
  z=np.stack([x[sel],*[timing(start,T,b,g[sel],k,ss,prior.offset) for k in stress[1:]]],axis=1)
  ok=(z[:,:,2].min(axis=1)>=-.04)&(z[:,:,6].min(axis=1)>=72)
  best=max(best,float(np.max(z[ok,:,1].min(axis=1),initial=-1.)))
  keep.append(sel);rows.append(z)
 z=np.vstack(rows);v=g[np.concatenate(keep)]
 ok=(z[:,:,2].min(axis=1)>=-.04)&(z[:,:,6].min(axis=1)>=72)
 floor=z[:,:,1].min(axis=1)
 it=dict(n=len(g),qualified=len(ix),joint=int(sum(x[ix,1]>=.018)),allJoint=int(sum(ok&(floor>=.018))),stress=len(z),
  peak=pick(v,z,np.ones(len(z),bool),z[:,0,1],tag),stable=pick(v,z,ok,floor,tag))
 for k in ['peak','stable']:
  p=it[k]
  if p:print(names[m],tag,k,p['times'],p['point'],round(100*p['stats'][0]['ret'],3),round(100*p['minimum'],3),it['allJoint'],round(time.time()-t0,1),flush=True)
 save(work/(names[m]+'-minute.json'),it)
if __name__=='__main__':search(int(sys.argv[1]))
