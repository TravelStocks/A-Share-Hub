"""Only the preceding 360 sessions may influence next quarter. Fixed axes are declared here."""
from pick30 import *
axes=[[0,3,4,5,9,10,14],list(range(44)),[0,2,3,4,6,7,14,15,21,22,28],[0,2,4],[0,1,6],[25,45]]
def learn(m,p,ex):
 tic=time.time();basis=axes
 g=grid(basis);q,pr=prepare_grid(g,p)
 seq={};dyn=baseline(m)[0]
 assert np.all(g[:,6]>0)
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(start23,lo-360);cutoff=max(12,round(.08*(lo-pre)))
  u=trial(pre,lo,q,pr,p[0],ex,dyn,np.array(primary,'i'))
  ok,score=tests(u,cutoff)
  surface=score.reshape(*map(len,basis))
  smooth=.40*surface+sum(.10*np.median(surface,axis=i,keepdims=True) for i in range(6))
  score=smooth.ravel()
  r=g[:,1]
  pool=dict(joint=r>=4,original=r<=3,tail=np.isin(r,[4,11,12,13,19,20,22,23,25,28,31,33,34,37,43]),
   relative=np.isin(r,[7,26]),edge=np.isin(r,[5,7,8,9,10,14,15,16,17,21,24,26,27,29,30,32,35,36,38,39]),
   timing=np.isin(r,[34,35,36,37,38,39]),opening=np.isin(r,[14,15,16,27,30,36,39,40]),rank=(r>=24)&(r<=31),defense=(r>=4)&(g[:,6]==25),both=r>=0)
  for tag,cand in pool.items():
   valid=ok&cand;i=int(np.argmax(np.where(valid,score,-np.inf)))
   plan=g[i].tolist() if valid.any() else [0,0,0,0,0,5,0,2,300]
   row=dict(start=date(lo),end=date(hi-1),first=date(pre),last=date(lo-1),minN=cutoff,number=int(cand.sum()),passed=int(valid.sum()),plan=plan,train=u[i].tolist() if valid.any() else [])
   seq.setdefault(tag,[]).append(row)
  print(names[m],date(lo),len(g),int(ok.sum()),round(time.time()-tic,1),flush=True)
 save(work/('walk'+str(m)+'.json'),seq)
 for tag,ls in seq.items():
  z=path([x['plan'] for x in ls])
  a=metrics26(sim27(z,p,ex))
  print(names[m],tag,np.round(np.array(a)[[0,1,2,6,7]]*100,3),a[4],flush=True)
if __name__=='__main__':
 s=execution();ex=extra()
 for m in range(3):
  p,aux=bundle30(m,s);learn(m,p,ex)
  del p,aux;gc.collect()
