from study import *
bases=['stableMix','top','steady','high','both','simple','prior','prior2','size','overlay']
def grid0():
 q=[nothing]
 for begin in [0,1,3,6,12,24,48]:
  for loss in [0,100,150,200,250,300,400,500,600,800]:
   for confirm in ([1,2,3] if loss else [1]):
    for cut in [0,3,6,12,24,40,48,60,90]:
     if not cut and not loss or cut and cut<=begin:continue
     q.append([loss,0,0,0,begin,confirm,cut,0])
    for t in [100,150,200,250,300,400,500,600,750,800,1000,1200,1500,2000]:
     for action in [1,2,3,4]:
      for trail in ([100,150,200,300,400,500,700] if action>2 else [0]):
       if confirm==3 and action>2 and trail not in [150,300,500]:continue
       q.append([loss,t,action,trail,begin,confirm,0,0])
 for scope in [1,2]:
  for l,t,a,b in itertools.product([0,200,400,600],[0,300,500,800,1200],[1,2,3,4],[0,1,6,24]):
   if not t and (a>1 or not l):continue
   q.append([l,t,a if t else 0,300 if a>2 else 0,b,1,0,scope])
 return np.array(q,'i')
def test(m,tag,cfg,s,g):
 t0=time.time()
 x=batch(start,T,cfg,g,0,s)
 ok=(x[:,2]>=-.04)&(x[:,6]>=72)
 idx=np.flatnonzero(ok)
 z=np.stack([x[idx],*[batch(start,T,cfg,g[idx],k,s) for k in stress[1:]]],axis=1)
 passed=(z[:,:,2].min(axis=1)>=-.04)&(z[:,:,6].min(axis=1)>=72)
 r=z[:,:,1];floor=r.min(axis=1)
 def pick(mask,v):
  if not mask.any():return None
  i=np.argmax(np.where(mask,v,-np.inf))
  return dict(tag=tag,point=g[idx[i]].tolist(),stats=[describe(xx) for xx in z[i]],minimum=float(floor[i]))
 any5=(floor>=.018)&passed
 it=dict(n=len(g),qualified=len(idx),joint=int(sum(r[:,0]>=.018)),allQualified=int(sum(passed)),allJoint=int(sum(any5)),activeJoint=int(sum(any5&(z[:,:,29:31].sum(axis=2).min(axis=1)>0))),
  peak=pick(r[:,0]>-np.inf,r[:,0]),stable=pick(passed,floor),half=pick(passed&(z[:,:,29].min(axis=1)>=15),floor),
  defensive=pick(passed&(z[:,:,4].min(axis=1)>=-.20),floor))
 def label(k):
  p=it[k]
  return '-' if p is None else str([round(100*p['stats'][0]['ret'],4),round(100*p['minimum'],4),p['point']])
 print(names[m],tag,len(g),len(idx),it['allJoint'],label('peak'),label('stable'),label('half'),round(time.time()-t0,1),flush=True)
 return it
def study(m):
 s,_,_,books=model(m);g=grid0()
 ans={}
 for tag in bases:
  ans[tag]=test(m,tag,books[tag],s,g)
  save(work/(names[m]+'-grid.json'),ans)
if __name__=='__main__':study(int(sys.argv[1]))
