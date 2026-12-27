"""Compare 104+52 week time split with a separate retrospective optimization."""
from policy23 import *
from numba import set_num_threads
def rawgrid():
 # Isolate a change of exit from a change of clock, ranker, or entry gate.
 times=[0,1,2,3,4,6,8,9,10,11,12,13,15,16,17]
 pools=range(10)
 rg=[(0,0),(0,1),(0,2),(0,4),(0,5),(0,7),(0,8),(6,0),(6,1),(7,0),(7,4),(8,0),(9,0),(10,0),(10,8),(2,1),(3,1),(3,4)]
 bs=[(0,0),(2,0),(2,1),(2,2),(2,3),(2,4),(2,5),(2,6),(2,7),(3,1),(3,2),(4,0),(4,1),(4,4),(4,5)]
 return np.array([[tm,p,r,b,c,a,45,300,2,g,s] for tm,p,(r,g),(b,s),c,a in itertools.product(times,pools,rg,bs,[0,1,3,5],[0,2,4])],'i')
def values(grid,p,h,case):
 return np.vstack([batch23(start,h,a,*p,case) for a in np.array_split(grid,max(1,(len(grid)+9999)//10000))])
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
   acc.update(map(tuple,x[best(np.flatnonzero(ok&mask),score,count)][:,[0,1,2,3,4,5,9,10]]))
  add(ok,1250);add(a[:,1]>=-.03,900)
  for j in [0,1,2,3,5,9,10]:
   for val in np.unique(x[:,j]):add(x[:,j]==val,20)
 addgrid=np.array([[*r[:6],sz,pause,cap,*r[6:]] for r in sorted(acc) for sz,pause,cap in itertools.product([20,30,40,50,60,70,80,90,95],[150,250,350],[1,2])],'i')
 b=values(addgrid,p,h,0)
 z=np.vstack([a,b]);x=np.vstack([x,addgrid]);valid=(z[:,1]>=-.03)&(z[:,3]>=n)
 hit=valid&(z[:,0]>=.018)
 keep=set(np.flatnonzero(hit))
 for score in [z[:,0],z[:,0]*.35+z[:,8]*.4+z[:,9]*.25+.2*z[:,1]+.025*z[:,2]]:
  keep.update(best(np.flatnonzero(valid),score,2400))
  for j in [0,1,2,3,5,9,10]:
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
    curve=replay(plan[None,:],p,k,False,h,T)
    if not k:item['weekly']=np.column_stack(curve[1:3]).tolist()
    item['validation'].append(describe(curve[0]))
  entry[tag]=item
  print(names[m],h,len(x),tag,entry['both'],entry['bothFive'],plan.tolist(),*[round(v*100,4) for v in [cases[i,0,0],cases[i,0,1],floor[i],trimmed[i],stable[i],item['validation'][0]['ret'] if h==anchor else 0]],round(time.time()-t,1),flush=True)
 save(work/f'search{m}-{h}.json',entry)
if __name__=='__main__':
 set_num_threads(4)
 s=execution()
 for h in [anchor,T]:
  for m in [1,0,2]:
   search(m,load23(m,s),h)
