"""Use a fixed grid for quarterly selection. Every evaluation reinvests net proceeds."""
from sim18 import *
versions=['base','fix','clean']
def grid18():
 # Last five fields are entry, sale target, first-order share, pause in bps, concurrent positions.
 timing=[(0,0,45,300,1),(0,3,40,250,1),(0,4,40,250,1),(0,7,35,250,1),
         (0,5,30,200,2),(1,3,45,300,1),(2,4,40,250,1),(3,6,30,200,2),(4,3,40,250,1)]
 grid=[]
 for p,r,(g,c),x in itertools.product([0,2,3],[0,1,4,5,8,9,12,13,14,15,16,17,18,20,22,23],[(0,1),(0,2),(0,5),(0,6),(1,1),(2,2),(4,2),(7,2),(8,1)],timing):
  grid.append([p,r,g,c,*x])
 return np.array(grid,'i')
def choose(score,gate,params):
 # Smooth over neighboring policies and score families. Avoid any test-quarter selection.
 values=score.reshape(3,16,9,9)
 stable=.45*score+.25*np.broadcast_to(np.median(values,axis=3,keepdims=True),values.shape).ravel()+.2*np.broadcast_to(np.median(values,axis=1,keepdims=True),values.shape).ravel()+.1*np.broadcast_to(np.median(values,axis=2,keepdims=True),values.shape).ravel()
 return np.argmax(np.where(gate,stable,-np.inf)) if gate.any() else None
def play(snap,m):
 t=time.time()
 a=data(snap,m);grid=grid18();src=a[0]
 result={}
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(lo-360,qs[0])
  z=np.stack([batch(pre,lo,grid,a[1],a[2],src,k)[:,[1,2,4,6,8]] for k in primary],axis=1)
  np.save(work/f'q-{snap}-{m}-{lo}.npy',z)
  ret,dd,mdd,count,vol=z.transpose(2,0,1)
  valid=(dd.min(1)>=-.03)&(count[:,0]>=22)&(count.min(1)>=15)
  score=.55*ret.min(1)+.45*ret.mean(1)+.12*dd.mean(1)+.022*mdd.min(1)-.025*vol.mean(1)
  for key,mask in [('roll',valid),('cautious',valid&(mdd.min(1)>=-.16)&(grid[:,6]<=40)),('linear',valid&np.isin(grid[:,1],[1,4])),('vote',valid&(grid[:,1]>=12)&(grid[:,1]!=20))]:
   idx=choose(score,mask,grid)
   sel=grid[idx].tolist() if idx is not None else [0,4,0,1,0,0,25,200,1]
   result.setdefault(key,[]).append(dict(plan=sel,first=date(pre),last=date(lo-1),start=date(lo),end=date(hi-1),tested=len(grid),eligible=int(mask.sum()),fallback=idx is None,train=z[idx].tolist() if idx is not None else []))
  print(snap,m,date(lo),valid.sum(),round(time.time()-t,1),flush=True)
 save(work/f'roll-{snap}-{m}.json',result)
def common(m):
 grid=grid18();result=[]
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(lo-360,qs[0])
  # Historical sensitivity to data revisions. Not used to alter any observation in the coming quarter.
  z=np.stack([np.load(work/f'q-{snap}-{m}-{lo}.npy') for snap in versions],axis=2)
  ret,dd,mdd,count,vol=z.transpose(3,0,1,2)
  valid=(dd.min((1,2))>=-.03)&(count[:,0].min(1)>=22)&(count.min((1,2))>=15)
  score=.60*ret.min((1,2))+.40*ret.mean((1,2))+.10*dd.mean((1,2))+.025*mdd.min((1,2))-.08*np.ptp(ret[:,0],axis=1)
  idx=choose(score,valid,grid)
  sel=grid[idx].tolist() if idx is not None else [0,4,0,1,0,0,25,200,1]
  result.append(dict(plan=sel,first=date(pre),last=date(lo-1),start=date(lo),end=date(hi-1),tested=len(grid),eligible=int(valid.sum()),fallback=idx is None,train=z[idx].tolist() if idx is not None else []))
 save(work/f'common-{m}.json',result)
if __name__=='__main__':
 for snap in sys.argv[1:] or versions:
  for m in range(3):
   if snap=='common':common(m)
   else:play(snap,m)
