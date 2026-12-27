"""Combine R16 opening decisions with ex ante sizing. Multi-scenario retrospective and rolling modes are separate."""
from search16 import *
@njit(cache=True,parallel=True)
def risk_batch(lo,h,cfg,picks,size,route,guard,grid,k,ss):
 z=np.empty((len(grid),34))
 for i in prange(len(grid)):
  r,primary,supp,pause=grid[i]
  plan=budget(cfg,picks[r],size,ss[2],ss[3],ss[7])
  for d in range(lo,h):
   plan[d,5]=supp if route[d] else primary;plan[d,6]=pause
  z[i]=run(lo,h,plan,guard,k,False,ss[0],picks[r:r+1],*ss[2:])[0]
 return z
def simulate_all(a,lo,h,v,p,k):
 return risk_batch(lo,h,a.cfg,v,a.size,a.route,a.guard,p,k,a.s)
def search(a):
 t=time.time();u=Universe(a);grid=methods()
 allp=u.picks(grid)
 _,i=np.unique(allp[:,start:],axis=0,return_index=True);i=np.sort(i)
 picks=allp[i];rules=grid[i]
 # A broad paired scan first. More sizing alternatives only for the strongest observed paths.
 has=bool(a.route[start:].any())
 rates=[(75,75,250),(85,60,200),(100,40,250),(90,90,150),(70,50,300),(85,80,300),(100,100,150)] if has else [(75,100,250),(85,100,200),(60,100,250),(90,100,150)]
 p=np.array([[k,*q] for k in range(len(i)) for q in rates],'i')
 z0=simulate_all(a,start,T,picks,p,0)
 # Second pass varies position scale and the weekly pause independently. Include the original signal.
 bucket=[]
 for crit in [z0[:,1],z0[:,1]+z0[:,2]*.3+z0[:,4]*.025]:
  key=np.where((z0[:,2]>=-.033)&(z0[:,6]>=72),crit,-100.)
  bucket.extend(np.argsort(-key.reshape(-1,len(rates)).max(axis=1),kind='stable')[:80])
 # Additional simple filter rows even if they did not rank first.
 bucket=np.union1d(bucket,np.flatnonzero(rules[:,0]<=1)).astype('i')
 ext=[q for q in itertools.product([60,70,75,80,85,90,95,100,105,110,120],[30,50,70,90,100] if has else [100],[100,150,200,250,300,350]) if q not in rates]
 p2=np.array([[k,*q] for k in bucket for q in ext],'i')
 z1=simulate_all(a,start,T,picks,p2,0)
 p=np.vstack((p,p2));z0=np.vstack((z0,z1))
 ix=np.flatnonzero((z0[:,2]>=-.03)&(z0[:,6]>=72))
 ix=ix[np.argsort(-z0[ix,1],kind='stable')]
 keep=[];results=[];best=-np.inf
 for j in range(0,len(ix),1500):
  if z0[ix[j],1]<min(.018,best) and j>=3000:break
  ids=ix[j:j+1500]
  z=np.stack([z0[ids],*[simulate_all(a,start,T,picks,p[ids],k) for k in stress[1:]]],axis=1)
  keep.extend(ids);results.append(z)
  eligible=(z[:,:,2].min(axis=1)>=-.03)&(z[:,:,6].min(axis=1)>=72)
  best=max(best,np.max(z[eligible,:,1].min(axis=1),initial=-np.inf))
 assert len(ix)>0
 z=np.vstack(results);v=p[keep]
 safe=(z[:,:,2].min(axis=1)>=-.03)&(z[:,:,6].min(axis=1)>=72)
 floor=z[:,:,1].min(axis=1)
 def pick(mask,obj):
  if not mask.any():return None
  j=np.argmax(np.where(mask,obj,-np.inf));w=v[j,0]
  return dict(tag=a.tag,filter=rules[w].tolist(),risk=v[j,1:].tolist(),changed=int(np.sum(picks[w,start:]!=a.orig[start:])),stats=[describe(row) for row in z[j]],minimum=float(floor[j]))
 it=dict(n=len(p),first=len(p)-len(p2),steps=len(bucket),qualified=len(ix),checked=len(z),joint=int(sum(z0[ix,1]>=.018)),allJoint=int(sum(safe&(floor>=.018))),
   peak=pick(np.ones(len(z),bool),z[:,0,1]),stable=pick(safe,floor),
   cautious=pick(safe&(z[:,:,4].min(axis=1)>=-.2),floor))
 def brief(q):return (round(q['stats'][0]['ret']*100,3),round(q['minimum']*100,3),q['filter'],q['risk']) if q else '-'
 print(names[a.m],a.tag,len(p),len(ix),len(z),it['allJoint'],brief(it['peak']),brief(it['stable']),round(time.time()-t,1),flush=True)
 return it
def adaptive(a):
 tick=time.time();u=Universe(a)
 # Fixed industry thresholds and ranking families, identical across years. No full-sample selection.
 g=[3,5,7,13,15,20,27,35,37,43,51,56,58,60,61,62,63,64,66,69,70,71,72,73,74,75,76]
 ranks=[0,3,7,8,9,11,14,17,19,22,24,26]
 q=np.array([(0,0,0)]+[(1,j,0) for j in g]+[(3,0,r) for r in ranks]+[(2,j,r) for j in g for r in [0,7,9,11,14,17]],'i')
 picks=u.picks(q)
 rates=[(100,100,350),(100,50,250),(85,60,200),(70,50,200),(60,40,150),(85,85,300),(100,80,150),(55,55,300)]
 if a.tag!='plain':rates=[(100,100,350),(100,100,250),(85,100,200),(70,100,200),(60,100,150),(85,100,300),(100,100,150),(55,100,300)]
 params=np.array([[i,*r] for i in range(len(q)) for r in rates],'i');path={k:[] for k in ['risk','limit','frozen','money']}
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([simulate_all(a,lo,h,picks,params,k) for k in stress],axis=1)
  ok=(z[:,:,2].min(axis=1)>=-.03)&(z[:,0,6]>=22)&(z[:,:,6].min(axis=1)>=15)
  ret=z[:,:,1];dd=z[:,:,2]
  merit=.50*ret.min(axis=1)+.50*ret.mean(axis=1)+.12*dd.mean(axis=1)+.03*z[:,:,4].min(axis=1)
  points=merit.reshape(-1,len(rates))
  score=(.55*points+.3*np.median(points,axis=1,keepdims=True)+.15*np.median(points,axis=0,keepdims=True)).ravel()
  score[params[:,0]==0]+=.0005
  for tag,mask in [('risk',ok),('limit',ok&(z[:,:,4].min(axis=1)>=-.18)&(params[:,1]<=85)),('frozen',ok),('money',ok&(params[:,0]==0))]:
   if tag=='frozen' and path[tag]:
    path[tag].append(path[tag][0].copy());continue
   i=np.argmax(np.where(mask,score,-np.inf)) if mask.any() else 7
   r=params[i]
   path[tag].append(dict(filter=q[r[0]].tolist(),risk=r[1:].tolist(),sinceRank=asday(lo),cutoffRank=asday(h-1),testedRank=len(params),eligibleRank=int(mask.sum()),fallbackRank=not mask.any(),trainRetRank=ret[i].tolist(),trainOldRank=ret[0].tolist()))
 print(names[a.m],a.tag,'adaptive',len(params),time.time()-tick,flush=True)
 return path
def main(m):
 pack=data16(m);hist={};rolls={}
 for tag in ['leader','fine','stable','walk','walkSize','plain','defense','timed']:
  a=Account(m,tag,pack)
  if tag in ['walk','walkSize','plain']:
   rolls[tag]=adaptive(a)
   save(work/(names[m]+'-adaptive.json'),rolls)
  else:
   hist[tag]=search(a)
   save(work/(names[m]+'-risk.json'),hist)
if __name__=='__main__':main(int(sys.argv[1]))
