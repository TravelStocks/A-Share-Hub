from risk16 import *
@njit(cache=True,parallel=True)
def scaled(lo,h,cfg,picks,size,route,guard,grid,ok,k,ss):
 z=np.empty((len(grid),34))
 for i in prange(len(grid)):
  r,primary,supp,pause,gate,reduced=grid[i]
  plan=budget(cfg,picks[r],size,ss[2],ss[3],ss[7])
  for d in range(lo,h):
   plan[d,5]=supp if route[d] else primary if ok[r,d,gate] else reduced
   plan[d,6]=pause
  z[i]=run(lo,h,plan,guard,k,False,ss[0],picks[r:r+1],*ss[2:])[0]
 return z
def marks(a,v):
 rows,_,_,lookup,_=features(a.m)
 gates,passes,_=caches(a.m)
 return passes[np.maximum(0,lookup[np.maximum(0,v)])]
def maskdata(a,tag,hist,small):
 u=Universe(a)
 # Retrospective application of a size override. All cutoffs apply at 09:35 to the confirmed replacement.
 options=[[0,0,0]]
 for row in [hist,small]:
  for key in ['stable','peak']:
   if row[key]:options.append(row[key]['filter'])
 opts=np.array(list(dict.fromkeys(tuple(q) for q in options)),'i')
 v=u.picks(opts);ok=marks(a,v)
 levels=[(100,45),(100,65),(100,80),(85,45),(90,60),(80,25),(110,50),(120,60),(120,85)]
 levels=levels+[(b,a) for a,b in levels]
 grid=np.array([[i,p,s,l,g,b] for i,g,(p,b),s,l in itertools.product(range(len(v)),range(1,ok.shape[2]),levels,[35,70,100],[150,250,350])],'i')
 def evaluate(p,k):return scaled(start,T,a.cfg,v,a.size,a.route,a.guard,p,ok,k,a.s)
 t=time.time();x=evaluate(grid,0)
 ix=np.flatnonzero((x[:,2]>=-.03)&(x[:,6]>=72))
 ix=ix[np.argsort(-x[ix,1],kind='stable')]
 keep=[];results=[];best=-np.inf
 for j in range(0,len(ix),1250):
  if j>=2500 and x[ix[j],1]<min(.018,best):break
  idx=ix[j:j+1250]
  z=np.stack([x[idx],*[evaluate(grid[idx],k) for k in stress[1:]]],axis=1)
  keep.extend(idx);results.append(z)
  eligible=(z[:,:,2].min(axis=1)>=-.03)&(z[:,:,6].min(axis=1)>=72)
  best=max(best,np.max(z[eligible,:,1].min(axis=1),initial=-np.inf))
 z=np.vstack(results);p=grid[keep]
 safe=(z[:,:,2].min(axis=1)>=-.03)&(z[:,:,6].min(axis=1)>=72)
 floor=z[:,:,1].min(axis=1)
 def pick(mask,obj):
  if not mask.any():return None
  j=np.argmax(np.where(mask,obj,-np.inf));r,primary,supp,pause,gate,reduced=map(int,p[j])
  return dict(tag=tag,filter=opts[r].tolist(),risk=[primary,supp,pause],varGate=gate,alternative=reduced,changed=int((v[r,start:]!=a.orig[start:]).sum()),stats=[describe(row) for row in z[j]],minimum=float(floor[j]))
 it=dict(n=len(grid),options=opts.tolist(),qualified=len(ix),checked=len(z),joint=int(sum(x[ix,1]>=.018)),allJoint=int(sum(safe&(floor>=.018))),
   peak=pick(np.ones(len(z),bool),z[:,0,1]),stable=pick(safe,floor),cautious=pick(safe&(z[:,:,4].min(axis=1)>=-.20),floor))
 def brief(q):return (round(q['stats'][0]['ret']*100,3),round(q['minimum']*100,3),q['filter'],q['risk'],q['varGate'],q['alternative']) if q else '-'
 print(names[a.m],a.tag,len(grid),len(ix),it['allJoint'],brief(it['peak']),brief(it['stable']),round(time.time()-t,1),flush=True)
 return it
def main(m):
 pack=data16(m);ans={};r=old.get(work/(names[m]+'-risk.json'));h=old.get(work/(names[m]+'-hist.json'))
 for tag in ['leader','fine','stable','timed']:
  a=Account(m,tag,pack)
  ans[tag]=maskdata(a,tag,r[tag],h[tag])
  save(work/(names[m]+'-conditional.json'),ans)
if __name__=='__main__':main(int(sys.argv[1]))
