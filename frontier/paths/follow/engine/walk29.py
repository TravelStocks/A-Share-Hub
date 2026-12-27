"""Only the preceding 360 sessions may influence next quarter. Fixed axes are declared here."""
from decision29 import *
def grid(axes):
 return np.array([[t,r,c,s,u,5,b,2,300] for t,r,c,s,u,b in itertools.product(*axes)],'i')
# All material changes in picking keep the same timing universe and cost assumptions.
axes=[[0,3,4,5,9,10,14],[0,1,2,3,4,5,6,7,8,9,10,11,12,13,15,16,17,18,19,20,21,22,23,24,25,27,28,29,30,31,33,34,35,36,37,38,39,40,41,42,43],[0,2,3,4,6,7,14,15,21,22,28],[0,2,4],[0,1,6],[25,45]]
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
  pool=dict(joint=r>=8,original=r<=3,first=r==4,trueFirst=r==5,second=r==7,early=r==6,
   fresh=np.isin(r,[8,9,10,11,12,13,15,16,17,18,19,20,21,22,23,32,33,34,35,36,37,38,39,41,42,43]),
   strength=np.isin(r,[10,11,13,15,17,18,20,21,22,23,24,25,27,30,31,33,36,37,38,39,41]),
   nine=np.isin(r,[12,19,29,34,43]),holding=np.isin(r,[8,9,16,26,28,35,42]),
   defense=(r>=8)&(g[:,6]==25),both=r>=0)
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
  p,aux=bundle(m,s);learn(m,p,ex)
  del p,aux;gc.collect()
