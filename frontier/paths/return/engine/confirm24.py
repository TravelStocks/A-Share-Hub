"""Additional cross-system confirmation checks. These are exploratory and never enter the quarterly selectors."""
from walk24 import *
import gc
common=['均价上方收阳','突破昨日高点','收复涨停价','同时过两道价位','突破且同行扩散','收复且同行扩散']
confirmNames={'c'+str(i):c for i,c in enumerate(common)}
for pool in pools:pool.extend(common)
for i,k in enumerate(confirmNames):
 plan=fixed.copy();plan[1]=10+i;plans[k]=plan
labels.update(confirmNames);groups['补充确认实验']=list(confirmNames)
def compileExtra(m):
 v=np.load(work/f'policy{m}.npz')
 ix=v['ix'];score=v['scores'];choice=v['choice']
 z,x=data();z=z[ix];d,u,j,age=z.T
 f={k:x[ix,fields.index(k)] for k in ['ret','since','vwap','change','distHigh','vwPeers','broad','strong']}
 ok=(f['vwap']>=0)&(f['change']>0)
 high=f['distHigh']>0
 recover=(f['since']<0)&((1+f['since'])*(1+f['ret'])>=1-1.e-6)
 strong=(f['vwPeers']>=.5)&(f['broad']>=.5)&(f['strong']>=2)
 cond=np.column_stack([ok,ok&high,ok&recover,ok&recover&high,ok&high&strong,ok&recover&strong])
 bet=score.copy()
 bet[:,:,4]/=np.where(choice==3,np.sqrt(2.),1)
 bet[:,4,:]=v['style'][:,None]
 w,alt,n=best(z,cond,bet,score,v['style'],start23,T)
 np.savez(work/f'extra{m}.npz',win=w,alt=alt,count=n)
 print(names[m],n[start:].sum((0,1)),flush=True)
def loadExtra(m,engine):
 s,w,*other=load24(m,engine);e=np.load(work/f'extra{m}.npz')
 return s,np.concatenate((w,e['win']),axis=2),*other
def check():
 s=execution();res={}
 # Fixed parameters only. Same budgets on each side of each contrast.
 matrix=np.array([[tm,p,0,4,1,2,size,300,2] for p,tm,size in itertools.product(range(10,16),[12,13,14,15,16,17],[25,35,45])],'i')
 for m in range(3):
  compileExtra(m);pack=loadExtra(m,s)
  if m!=2:
   v=np.load(work/f'extra{m}.npz')
   np.testing.assert_array_equal(pack[1][start23:,:,9],v['win'][start23:,:,m+1])
  res[names[m]]={}
  for i,plan in enumerate(matrix):
   row=dict(plan=plan.tolist());v=calc(plan[None,:],pack)
   row['weekly']=np.column_stack(v[1:3]).tolist();row['stats']=describe(v[0]);row['limits']=[describe(calc(plan[None,:],pack,k)[0]) for k in primary[1:]]
   res[names[m]][str(i)]=row
  print(names[m],[(k,round(100*v['stats']['ret'],3)) for k,v in res[names[m]].items() if int(k)%18==2],flush=True)
  del pack;gc.collect()
 save(pub/'contrast.json',res)
if __name__=='__main__':check()
