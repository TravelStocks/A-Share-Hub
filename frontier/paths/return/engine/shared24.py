"""Exploratory joint confirmation search. Common calendar, identical parameters, three cash ledgers."""
from confirm24 import *
from numba import set_num_threads
space=[[12,13,14,15,16,17],[10,11,12,13,14,15],[0,2,5],[2,3,4],[0,1,3],[0,2,4],[25,40,55]]
def run():
 set_num_threads(5)
 grid=np.array([[t,p,r,b,c,a,v,300,2] for t,p,r,b,c,a,v in itertools.product(*space)],'i')
 begin=time.time();s=execution()
 for m in range(3):
  pack=loadExtra(m,s)
  series=[]
  for lo in list(qs[4:-1])+[T]:
   pre=start if lo==T else max(lo-360,start23)
   z=np.stack([evaluate(pre,lo,grid,*pack,k) for k in primary],axis=1)
   series.append(z)
   print(names[m],date(lo-1),len(grid),round(time.time()-begin,1),flush=True)
  np.save(work/f'joint{m}',np.stack(series));del pack,series
 z0=[np.load(work/f'joint{m}.npy',mmap_mode='r') for m in range(3)]
 choices={'shared':[],'sharedBreak':[]}
 for j,lo in enumerate(list(qs[4:-1])+[T]):
  prior=start if lo==T else max(lo-360,start23)
  n=72 if lo==T else max(16,round((lo-prior)*.08))
  v=np.stack([z[j] for z in z0])
  r,d,md,num,vol,_,_,_,trim,half,_=v.transpose(3,0,1,2)
  eligible=(num.min((0,2))>=n)&(d.min((0,2))>=-.03)
  raw=.26*r.min((0,2))+.25*r.mean((0,2))+.22*trim.min((0,2))+.27*half.mean((0,2))+.05*d.mean((0,2))+.009*md.min((0,2))-.02*vol.mean((0,2))
  cube=raw.reshape(tuple(map(len,space)))
  score=.4*raw+.1*sum(np.broadcast_to(np.median(cube,axis=t,keepdims=True),cube.shape).ravel() for t in (0,2,3,4,5,6))
  if lo==T:
   target=eligible&(r.min((0,2))>=.018)
   floor=np.where(eligible,r.min((0,2)),-np.inf)
   assert eligible.any()
   k=int(np.argmax(floor));out=dict(grid=len(grid),qualified=int(eligible.sum()),hit=int(target.sum()),plan=grid[k].tolist(),floor=float(floor[k]),example=v[:,k].tolist(),variants=choices)
   print('shared',out['grid'],out['qualified'],out['hit'],out['floor'],out['plan'],flush=True)
   save(pub/'shared.json',out);return
  for tag,mask in [('shared',np.ones(len(grid),bool)),('sharedBreak',np.isin(grid[:,1],[11,14]))]:
   ok=eligible&mask; i=int(np.argmax(np.where(ok,score,-np.inf)))
   b=dict(start=date(lo),end=date(qs[j+5]-1),first=date(prior),last=date(lo-1),minimum=n,eligible=int(ok.sum()),tested=int(mask.sum()),fallback=not ok.any(),plan=grid[i].tolist() if ok.any() else idle,training=[])
   if ok.any():b.update(value=float(score[i]),training=v[:,i].tolist())
   choices[tag].append(b)
if __name__=='__main__':run()
