from study import *
walks={'walk':'prior','walk2':'prior2','walkSize':'size','walkMix':'overlay','strict':'overlay','light':'overlay'}
def choices():
 rows=[nothing]
 for start0,loss in itertools.product([0,1,6,24],[0,200,400,600]):
  conf=2 if loss else 1
  if loss:rows.append([loss,0,0,0,start0,conf,0,0])
  for gain in [300,500,800,1200,1500]:
   for action in [1,2,3,4]:
    for trail in ([150,300,500] if action>2 else [0]):
     rows.append([loss,gain,action,trail,start0,conf,0,0])
  for cut in [24,48]:
   if cut>start0:rows.append([loss,0,0,0,start0,conf,cut,0])
 return np.array(rows,'i')
def rolling(m):
 s,_,_,books=model(m);pool=choices()
 ans={k:[] for k in walks}
 for tag in ['prior','prior2','size','overlay']:
  cfg=books[tag].copy()
  cfg[:start]=[prior.reference,2 if tag=='prior2' else 1,-1,-1,0]
  for h,end in zip(qs[4:-1],qs[5:]):
   lo=max(qs[0],h-360)
   z=np.stack([batch(lo,h,cfg,pool,k,s) for k in stress],axis=1)
   r=z[:,:,1];risk=z[:,:,2];active=z[:,:,29:31].sum(axis=2)
   ok=(z[:,0,6]>=22)&(z[:,:,6].min(axis=1)>=15)&(risk.min(axis=1)>=-.04)&(active.min(axis=1)>=4)
   score=.6*r.min(axis=1)+.4*r.mean(axis=1)+.15*risk.mean(axis=1)+.025*z[:,:,4].min(axis=1)
   delta=r-r[0];score[0]+=0.0005
   for label,source in walks.items():
    if source!=tag:continue
    mask=ok.copy()
    if label=='strict':mask&=(delta.min(axis=1)>=.001)&(risk.min(axis=1)>=risk[0].min())&(z[:,:,4].min(axis=1)>=z[0,:,4].min())
    if label=='light':mask&=(z[:,:,29].min(axis=1)>=5)&(pool[:,0]==0)&(pool[:,2]==2)
    mask[0]=True
    i=np.argmax(np.where(mask,score,-np.inf))
    ans[label].append(dict(since=asday(lo),cutoffExit=asday(h-1),eligibleExit=int(mask.sum()),testedExit=len(pool),point=pool[i].tolist(),trainRet=r[i].tolist(),trainBase=r[0].tolist()))
  print(names[m],tag,len(pool),sum(x['point']!=nothing for x in ans[next(k for k,v in walks.items() if v==tag)]),flush=True)
 save(work/(names[m]+'-rolling.json'),ans)
if __name__=='__main__':
 for m in [2,1,0]:rolling(m)
