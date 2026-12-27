"""Only the preceding 360 sessions may influence next quarter. Fixed axes are declared here."""
from rank28 import *
def grid(axes):
 return np.array([[t,r,c,s,u,5,b,2,300] for t,r,c,s,u,b in itertools.product(*axes)],'i')
# All material changes in picking keep the same timing universe and cost assumptions.
axes=[[0,3,4,5,9,10,14],list(range(20)),[0,3,4,6,7,10,14,15,21,22,28],[0,1,2,4],[0,1,6],[25,45]]
def learn(m,p,ex,clock=False):
 tic=time.time();basis=[ax for ax in axes]
 if clock:basis[1]=list(range(20,32))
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
  pool=dict(joint=(g[:,1]>=4)&(g[:,1]!=5)&(g[:,1]!=6)&(g[:,1]!=19),
    legacy=g[:,1]<4,allScores=g[:,1]>=0,linear=g[:,1]==4,raw=g[:,1]==5,omitted=g[:,1]==6,
    single=g[:,1]==8,selective=(g[:,1]>=15)&(g[:,1]<19),defense=(g[:,1]>=7)&(g[:,1]<19)&(g[:,6]==25),
    early=(g[:,1]>=7)&(g[:,1]<19)&np.isin(g[:,0],[3,4,14]))
  if clock:
   r=g[:,1]
   pool=dict(ordinal=r<31,blended=r==22,first=r==26,alternative=r==31,top=(r>=28)&(r<=30),ordinalDefense=(r<31)&(g[:,6]==25))
  for tag,cand in pool.items():
   valid=ok&cand;i=int(np.argmax(np.where(valid,score,-np.inf)))
   plan=g[i].tolist() if valid.any() else [0,0,0,0,0,5,0,2,300]
   row=dict(start=date(lo),end=date(hi-1),first=date(pre),last=date(lo-1),minN=cutoff,number=int(cand.sum()),passed=int(valid.sum()),plan=plan,train=u[i].tolist() if valid.any() else [])
   seq.setdefault(tag,[]).append(row)
  print(names[m],date(lo),len(g),int(ok.sum()),round(time.time()-tic,1),flush=True)
 save(work/(('ord' if clock else 'walk')+str(m)+'.json'),seq)
 for tag,ls in seq.items():
  z=path([x['plan'] for x in ls])
  a=metrics26(sim27(z,p,ex))
  print(names[m],tag,np.round(np.array(a)[[0,1,2,6,7]]*100,3),a[4],flush=True)
if __name__=='__main__':
 s=execution();ex=extra()
 clock='clock' in sys.argv
 for m in range(3):
  p,aux=load28(m,s,clock);learn(m,p,ex,clock)
  del p,aux;gc.collect()
