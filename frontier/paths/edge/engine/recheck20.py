"""Select only the policy family and position size over weeks 1-104. All policy updates stay causal."""
from budget20 import *
def budget_split(m,pack):
 rules=get(work/f'walk{m}.json')
 full=[]
 for label in ['walk','short','selective','carry','positive']:
  q=path([z['plan'] for z in rules[label]]) if label!='positive' else np.tile(np.array(baseplan,'i'),(T,1))
  for sz in cashgrid:
   p=q.copy();p[:,6]=np.where(p[:,6],sz,0)
   z=[]
   for k in primary:
    r=calc(p,pack,k,False,start,anchor)
    a=r[0]
    z.append([a[1],a[2],a[4],int(a[6]),*r[1].reshape(2,-1).mean(1).tolist(),(r[1].sum()-np.convolve(r[1],np.ones(4),'valid').max())/100])
   full.append((label,sz,p,z))
 z=np.array([q[3] for q in full])
 ok=(z[:,:,1].min(1)>=-.03)&(z[:,:,3].min(1)>=48)
 objective=.5*z[:,:,0].min(1)+.25*z[:,:,4:6].min((1,2))+.25*z[:,:,6].min(1)
 if not ok.any():raise ValueError(m)
 i=np.argmax(np.where(ok,objective,-np.inf))
 label,sz,p,prior=full[i]
 report=dict(family=label,budget=sz,eligible=int(ok.sum()),tested=len(full),train=prior,begin=date(anchor),end=date(T-1),chosen=int(i),
             candidates=[dict(family=a,budget=b,score=float(e),passed=bool(f)) for (a,b,_,_),e,f in zip(full,objective,ok)])
 report['validation']=[]
 for k in scenes.values():
  r=calc(p,pack,k,False,anchor,T)
  report['validation'].append(describe(r[0]))
  if k==0:report['weekly']=np.column_stack(r[1:3]).tolist()
 print(names[m],label,sz,int(ok.sum()),[round(100*v,4) for v in [prior[0][0],report['validation'][0]['ret'],report['validation'][0]['dd'],report['validation'][0]['total']]],flush=True)
 save(work/f'split{m}.json',report)
if __name__=='__main__':
 s=execution()
 for m in range(3):budget_split(m,load20(m,s))
