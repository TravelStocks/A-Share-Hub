from engine import *
def target(x):
 return x[:,1]+.07*x[:,2]+.012*x[:,5]-.02*x[:,10]+.01*x[:,9]
def tune(m):
 key=names[m];v=grid(m);live=data()
 schedule=np.full((T,9),-1,np.int32);decisions=[];scores=[];allowed=[]
 for yr in (2023,2024,2025):
  t0=time.time();l=int(ds.searchsorted(str(yr)));h=int(ds.searchsorted(str(yr+1)))
  a,b,c=[sweep(l,h,v,mode,live) for mode in (0,2,3)]
  q=.5*target(a)+.25*target(b)+.25*target(c)
  scores.append(q);allowed.append((a[:,7]>=20)&(a[:,2]>=-.04))
  w=np.array(scores)
  quality=.45*w.mean(axis=0)+.3*w.min(axis=0)+.25*w[-1]
  # Adjacent choices of exit and budget receive a single vote. Prefer robust neighborhoods.
  nf=len(budgets)*(5 if m==2 else 4)
  local=np.repeat(np.median(quality.reshape((-1,nf)),axis=1),nf)
  score=.55*quality+.45*local
  score[~np.all(allowed,axis=0)]=-np.inf
  ix=int(np.argmax(score));assert np.isfinite(score[ix])
  plan=v[ix]
  last=int(ds.searchsorted(str(yr+2)))
  schedule[h:last]=plan
  print(key,yr+1,len(v),np.isfinite(score).sum(),describe(plan),round(score[ix],5),'pre',a[ix,[1,2,7]].round(5),round(time.time()-t0,1),flush=True)
  np.savez(out/(key+str(yr)+'-fit'),a=a,b=b,c=c,grid=v,score=score)
  decisions.append(dict(year=yr+1,asof=str(ds[h-1].date()),effective=str(ds[h].date()),rule=plan.tolist(),description=describe(plan),lastYear=metrics(a[ix]),fitQuality=float(score[ix]),eligible=int(np.isfinite(score).sum()),index=ix,tests=len(v)))
 np.save(out/(key+'-plan'),schedule)
 (out/(key+'-plan.json')).write_text(json.dumps(decisions,indent=2,ensure_ascii=False),encoding='utf8')
 return decisions
def hist(m,ext):
 key=names[m];v=grid(m,ext)
 t0=time.time()
 a=sweep(start,T,v,0,data())
 passed=(a[:,1]>=.018)&(a[:,2]>=-.04)
 ok=(a[:,7]>=72)&(a[:,2]>=-.04)
 i=np.argmax(np.where(ok,a[:,1],-np.inf))
 print('hist',key,ext,len(v),sum(ok),sum(passed),describe(v[i]),np.round(a[i,:8],6),round(time.time()-t0,1),flush=True)
 np.savez(out/(key+('-wider' if ext else '-hist')),a=a,grid=v)
 ix=np.unique(np.r_[i,np.flatnonzero(passed)])
 tests={}
 for s in (1,2,3,4):tests['s'+str(s)]=sweep(start,T,v[ix],s,data())
 np.savez(out/(key+('-ext' if ext else '')+'-stresses'),ix=ix,**tests)
 print('stress',key,ext,np.array([z[ix==i,1][0] for z in tests.values()]).round(5),flush=True)
if __name__=='__main__':
 for m in range(3):tune(m)
 for m,key in enumerate(names):
  s=np.load(out/(key+'-plan.npy'))
  for mode in range(5):
   stats=run(start,T,s,mode,True,*data())[0]
   print('forward',key,mode,stats[[1,2,3,4,5,6,7,15,18,19]].round(5),flush=True)
 for m in range(3):hist(m,False)
 for m in (1,2):hist(m,True)

