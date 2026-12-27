"""Keep each quarter's selection rule fixed and vary risk independently."""
from walk20 import *
from copy import deepcopy
cashgrid=[15,20,25,30,35,40,45,50,55,60,65,70,75,80,85,90,95]
def budget(m,pack):
 result={}
 archive=get(work/f'walk{m}.json')
 for label in ['walk','short','selective','carry','positive']:
  seq=archive[label] if label!='positive' else [dict(plan=baseplan,start=date(l),end=date(h-1)) for l,h in zip(qs[4:-1],qs[5:])]
  a=path([q['plan'] for q in seq]);tests=[]
  for sz in cashgrid:
   p=a.copy();p[:,6]=np.where(p[:,6],sz,0)
   stats=[]
   for k in primary+[1,15]:
    z=calc(p,pack,k)
    w=z[1]
    stats.append([*z[0][[1,2,4,6,5]],(w.sum()-np.convolve(w,np.ones(4),'valid').max())/152,min(x.mean() for x in np.split(w,3))])
   tests.append(dict(budget=sz,stats=np.array(stats).tolist()))
  result[label]=tests
  if label=='walk':
   for tag in ['target','capped','confirm']:
    result[tag]=deepcopy(seq)
   for i,(lo,hi) in enumerate(zip(qs[4:-1],qs[5:])):
    pre=max(first,lo-360)
    g=np.tile(a[lo],(len(cashgrid),1));g[:,6]=cashgrid
    z=np.stack([batch20(pre,lo,g,*pack,k) for k in primary],axis=1)
    for tag,limit in [('target',.025),('capped',.015),('confirm',.025)]:
     q=result[tag][i]
     ok=(z[:,:,1].min(1)>=-limit)&(z[:,:,2].min(1)>=-.25)&(z[:,:,3].min(1)>=q['minimum'])
     if tag=='confirm':
      ok&=z[:,:,0].min(1)>0
      for l,h in [(pre,(pre+lo)//2),((pre+lo)//2,lo)]:
       ok&=batch20(l,h,g,*pack,0)[:,0]>0
     if q['fallback']:ok[:]=False
     idx=np.flatnonzero(ok)
     # Require every smaller size to pass the drawdown bounds as well.
     risk=(z[:,:,1].min(1)>=-limit)&(z[:,:,2].min(1)>=-.25)
     idx=idx[np.logical_and.accumulate(risk)[idx]]
     chosen=int(idx[-1]) if len(idx) else -1
     sz=0 if chosen<0 else cashgrid[chosen]
     q['budgetTest']=dict(limit=limit,original=q['plan'][6],eligible=len(idx),tested=len(g),selected=z[chosen].tolist() if chosen>=0 else [])
     q['plan'][6]=sz
 save(work/f'risk{m}.json',result)
 for tag in ['target','capped','confirm']:
  a=path([q['plan'] for q in result[tag]])
  r=calc(a,pack)
  print(names[m],tag,np.round(r[0][[1,2,4,6]]*[100,100,100,1],3),[q['plan'][6] for q in result[tag]],flush=True)
if __name__=='__main__':
 s=execution()
 for m in range(3):budget(m,load20(m,s))
