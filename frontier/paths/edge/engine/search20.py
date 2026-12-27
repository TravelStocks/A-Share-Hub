"""Compare 104+52 week time split with a separate retrospective optimization."""
from walk20 import *
from numba import set_num_threads
@njit(cache=True,parallel=True)
def stress20(lo,hi,grid,s,w,score,chosen,passed,mask,kind):
 z=np.empty((len(grid),11))
 for i in prange(len(grid)):
  cfg,protect,src,sel=prep20(lo,hi,grid[i:i+1],w,score,chosen,passed,mask)
  path=run(lo,hi,cfg,protect,kind,False,src,sel,*s)
  a=path[0];weekly=path[1]
  for j in range(8):z[i,j]=a[(1,2,4,6,8,5,7,3)[j]]
  best=-1.e5
  for j in range(len(weekly)-3):
   best=max(best,weekly[j]+weekly[j+1]+weekly[j+2]+weekly[j+3])
  z[i,8]=(weekly.sum()-best)/(len(weekly)-4)
  z[i,9]=min(weekly[:52].mean(),weekly[52:104].mean())
  if len(weekly)>104:z[i,9]=min(z[i,9],weekly[104:].mean())
  z[i,10]=(weekly.sum()-weekly.max())/(len(weekly)-1)
 return z
def rawgrid():
 b=np.indices((6,5,10,5,7,6),dtype='i').reshape(6,-1).T
 return np.ascontiguousarray(np.column_stack([b,np.tile([45,300,2],(len(b),1))]),dtype='i')
def values(grid,p,h,case):
 return np.vstack([stress20(start,h,a,*p,case) for a in np.array_split(grid,max(1,(len(grid)+9999)//10000))])
def simple(v):
 return dict(ret=float(v[0]),dd=float(v[1]),mdd=float(v[2]),count=int(v[3]),vol=float(v[4]),total=float(v[5]),win=float(v[6]),worst=float(v[7]),without4=float(v[8]),minYear=float(v[9]),without1=float(v[10]))
def search(m,p,h):
 t=time.time();n=48 if h==anchor else 72
 x=rawgrid();a=values(x,p,h,0)
 orig=len(x);acc=set()
 def best(idx,score,limit):
  return idx[np.argsort(-score[idx],kind='stable')[:limit]]
 ok=(a[:,1]>=-.048)&(a[:,3]>=n*.72)
 for score in [a[:,0],a[:,0]*.35+a[:,8]*.4+a[:,9]*.25+.2*a[:,1]+.025*a[:,2]]:
  def add(mask,count):
   acc.update(map(tuple,x[best(np.flatnonzero(ok&mask),score,count),:6]))
  add(ok,900);add(a[:,1]>=-.03,650)
  for j in [2,3,5]:
   for val in np.unique(x[:,j]):add(x[:,j]==val,20)
 addgrid=np.array([[*r,sz,pause,cap] for r in sorted(acc) for sz,pause,cap in itertools.product([20,30,40,50,60,70,80,90,95],[150,250,350],[1,2])],'i')
 b=values(addgrid,p,h,0)
 z=np.vstack([a,b]);x=np.vstack([x,addgrid]);valid=(z[:,1]>=-.03)&(z[:,3]>=n)
 hit=valid&(z[:,0]>=.018)
 keep=set(np.flatnonzero(hit))
 for score in [z[:,0],z[:,0]*.35+z[:,8]*.4+z[:,9]*.25+.2*z[:,1]+.025*z[:,2]]:
  keep.update(best(np.flatnonzero(valid),score,2400))
  for j in [2,3,5]:
   for val in np.unique(x[:,j]):keep.update(best(np.flatnonzero(valid&(x[:,j]==val)),score,80))
 ix=np.array(sorted(keep))
 cases=np.stack([z[ix],*[values(x[ix],p,h,k) for k in primary[1:]]],axis=1)
 good=(cases[:,:,1].min(1)>=-.03)&(cases[:,:,3].min(1)>=n)
 floor=cases[:,:,0].min(1)
 trimmed=cases[:,:,8].min(1)
 stable=cases[:,:,9].min(1)
 assert good.any()
 top=dict(maxRet=int(np.argmax(cases[:,0,0])),floor=int(np.argmax(np.where(good,floor,-np.inf))),trimmed=int(np.argmax(np.where(good,.45*trimmed+.4*stable+.15*floor,-np.inf))))
 entry=dict(end=date(h-1),initial=orig,extended=len(b),qualified=int(valid.sum()),both=int(hit.sum()),tested=len(ix),qualifiedFive=int(good.sum()),bothFive=int((good&(floor>=.018)).sum()),sameYears=int((good&(stable>=.018)).sum()),minTrades=n)
 for tag,i in top.items():
  plan=x[ix[i]]
  item=dict(plan=plan.tolist(),train=[simple(r) for r in cases[i]])
  if h==anchor:
   item['validation']=[]
   for label,k in scenes.items():
    curve=calc(plan[None,:],p,k,False,h,T)
    if not k:item['weekly']=np.column_stack(curve[1:3]).tolist()
    item['validation'].append(describe(curve[0]))
  entry[tag]=item
  print(names[m],h,len(x),tag,entry['both'],entry['bothFive'],plan.tolist(),*[round(v*100,4) for v in [cases[i,0,0],cases[i,0,1],floor[i],trimmed[i],stable[i],item['validation'][0]['ret'] if h==anchor else 0]],round(time.time()-t,1),flush=True)
 save(work/f'search{m}-{h}.json',entry)
if __name__=='__main__':
 set_num_threads(5)
 s=execution()
 for h in [anchor,T]:
  for m in range(3):
   search(m,load20(m,s),h)
