"""Only trade when the model's relative score clears a floor selected strictly before each year."""
from optimize import *
floors=[.001,.0015,.002,.0025,.003,.0035]
def subset(m):
 return np.array(list(itertools.product([0,1,2,3],[m],[0],range(4),[0,1,2,3],[0,1,3],[0,1,2,3,4,6,7,9],[[0,2,3],[0,2,6],[0,2,3,4,5]][m],[1,2,3])),np.int32)
@lru_cache(None)
def proxy():
 a=np.load(out/'ranking.npy',mmap_mode='r')
 p=data()[1]
 return np.where(p>=0,a[p,3],-np.inf)
def elements(threshold):
 inp=data();p=inp[1];r=proxy()
 return (inp[0],np.where(r>=threshold,p,-1),*inp[2:])
def tuned(m):
 key=names[m];v=subset(m);t=time.time()
 vals=[];elig=[];history=[];plans=np.full((T,9),-1,np.int32);flo=np.zeros(T)
 for year in (2023,2024,2025):
  l=int(ds.searchsorted(str(year)));h=int(ds.searchsorted(str(year+1)))
  stops=int(ds.searchsorted(str(year+2)))
  scen=[]
  for floor in floors:
   settings=elements(floor)
   scen.append(np.array([sweep(l,h,v,k,settings) for k in [0,1,2,3]]))
  z=np.concatenate(scen,axis=1)
  q=np.stack([target(a) for a in z])
  vals.append(.5*q.min(axis=0)+.5*q.mean(axis=0))
  elig.append((z[0,:,7]>=16)&(z[0,:,2]>=-.04))
  a=np.array(vals)
  grade=.5*a.min(axis=0)+.5*a.mean(axis=0)
  shape=grade.reshape(len(floors),-1)
  grade=.75*grade+.25*np.tile(np.median(shape,axis=0),len(floors))
  grade[~np.all(elig,axis=0)]=-np.inf
  assert np.isfinite(grade).any()
  win=int(np.argmax(grade));floor=floors[win//len(v)];rule=v[win%len(v)]
  plans[h:stops]=rule;flo[h:stops]=floor
  history.append(dict(year=year+1,asof=str(ds[h-1].date()),effective=str(ds[h].date()),rule=rule.tolist(),description=describe(rule),lastYear=metrics(z[0,win]),fitQuality=float(grade[win]),floor=floor,eligible=int(np.isfinite(grade).sum()),tests=len(grade)))
  print(key,year+1,len(grade),floor,describe(rule),round(grade[win],6),round(time.time()-t,2),flush=True)
 np.savez(out/(key+'-refined'),plan=plans,minimum=flo)
 (out/(key+'-refined.json')).write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf8')
def ruledata(m):
 inp=data()
 z=np.load(out/(names[m]+'-refined.npz'))
 flo=z['minimum'];plan=z['plan']
 return plan,(inp[0],np.where(proxy()>=flo[:,None,None,None,None,None,None],inp[1],-1),*inp[2:]),flo
if __name__=='__main__':
 for m in range(3):tuned(m)
 for m,key in enumerate(names):
  v,ins,_=ruledata(m)
  a=np.array([run(start,T,v,scenario,True,*ins)[0] for scenario in range(5)])
  print(key,'weekly',a[:,1].round(5),'dd/worst/mdd/count',a[0,[2,4,5,7]].round(5),flush=True)

