"""No post-fill replacement. Conditional randomisation uses common draw matrix for 12 executions."""
from switch28 import *
@njit(cache=True,parallel=True)
def randomize(z,orders,s,ex,draws,days,cases,lo,hi):
 cfg,protect,src,arr=orders
 a=np.empty((len(draws),len(cases),3))
 for i in prange(len(draws)):
  mix=arr[:1].copy()
  for j in range(len(days)):
   d=days[j];mix[0,d]=arr[draws[i,j],d]
  for k in range(len(cases)):
   v=run26(lo,hi,cfg,z[:,4:6].copy(),ex[0],ex[1],protect,cases[k],False,src,mix,*s)
   a[i,k,0]=v[0][1];a[i,k,1]=v[0][2];a[i,k,2]=v[0][4]
 return a
def compare(m,p,aux,ex):
 who=names[m];z=seq27(m);orders,rec=permutations(p,aux,z)
 days=np.flatnonzero((orders[-1][0]!=orders[-1][1])&(np.arange(T)>=start))
 n=len(days);rng=np.random.default_rng(2801+m)
 u=rng.integers(0,2,size=(2000,n),dtype='i')
 mat=np.vstack([np.zeros(n,'i'),np.ones(n,'i'),u])
 results=randomize(z,orders,p[0],ex,mat,days,np.array(list(scenes.values()),'i'),start,T)
 out=dict(n=n,seed=2801+m,rows=[],events=[],boot=[],mix=results[2:,:,:2].tolist())
 samples=rng.integers(0,153,size=(10000,39))[:,:,None]+np.arange(4)
 for k,(key,kind) in enumerate(scenes.items()):
  real=[sim27(z,p,ex,kind,orders=(*orders[:3],orders[-1][i:i+1])) for i in range(2)]
  for i,a in enumerate(real):np.testing.assert_allclose(metrics26(a)[:3],results[i,k],atol=1.e-13)
  mix=results[2:,k]
  out['rows'].append([*results[0,k],*results[1,k],*np.quantile(mix[:,0],[.025,.5,.975]),float((mix[:,0]<=results[0,k,0]).mean()),float((mix[:,0]<=results[1,k,0]).mean()),int(((mix[:,0]>=.018)&(mix[:,1]>=-.03)).sum())])
  diff=real[1][1]-real[0][1]
  out['boot'].append([diff.mean(),*np.quantile(diff[samples].mean((1,2)),[.025,.975]),float(diff[:104].mean()),float(diff[-52:].mean())])
 # Replay each choice independently in a fresh account until common first liquidation or horizon.
 for d in days:
  row=dict(date=date(d),i=int(d-start),k=int(p[0][0][orders[-1][0,d],1]),r=int(orders[2][0,d,3]),alternatives=[])
  for h in range(2):
   i=orders[-1][h,d];j=int(p[0][0][i,2]);sel=np.full((1,T),-1,'i');sel[0,d]=i
   a=sim27(z,p,ex,0,True,d,min(T,d+11),orders=(*orders[:3],sel))
   vals=[j,float(p[2][i,z[d,1],z[d,3]]),int(a[3][0,5]),int(a[0][6]),float(a[0][5]),float(a[0][4]),float(a[0][18]),int(a[4][0,5]) if len(a[4]) else 0,at(int(a[4][-1,0]*48+a[4][-1,1])) if a[0][6] else '']
   row['alternatives'].append(vals)
  out['events'].append(row)
 out['unclosed']=sum(v[2]==1 and v[3]==0 for e in out['events'] for v in e['alternatives'])
 save(work/f'pairs{m}.json',out)
 print(who,n,out['unclosed'],np.round(np.array(out['boot'][0])*100,3),np.round(out['rows'][0][6:11],4),flush=True)
if __name__=='__main__':
 s=execution();ex=extra()
 for m in range(3):
  p,aux=load28(m,s);compare(m,p,aux,ex);del p,aux;gc.collect()
