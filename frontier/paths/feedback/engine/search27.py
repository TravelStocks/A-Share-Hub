"""Search and walk-forward evaluation. A horizon is a hard cut for the simulator."""
from flow27 import *
def stats_for(m,p,ex,plan,k,startAt,end):
 z=plan27(m,plan)
 return metrics26(sim27(z,p,ex,k,False,startAt,end))
def rungrid(g,p,ex,dyn,lo,hi,cases):
 q,pr=prepare_grid(g,p)
 return trial(lo,hi,q,pr,p[0],ex,dyn,np.array(cases,'i'))
def freeze(m,p,ex,plan,end):
 z=plan27(m,plan);a=[sim27(z,p,ex,k,False,end,T) for k in scenes.values()]
 return dict(metrics=[metrics26(u) for u in a],weekly=np.column_stack(a[0][1:3]).tolist())
def search(m,p,ex,dyn,end):
 tic=time.time()
 cells=itertools.product(range(26),[0,2,4,6,7,8,9],range(len(labels)),range(5),[0,1,3,6,7],[30,55])
 g=np.array([[t,r,c,s,u,5,b,2,300] for t,r,c,s,u,b in cells],'i')
 cutoff=72 if end==T else 48
 part=[]
 for low in range(0,len(g),50000):
  part.append(rungrid(g[low:low+50000],p,ex,dyn,start,end,[0])[:,0])
  print('grid',names[m],end,min(low+50000,len(g)),round(time.time()-tic,1),flush=True)
 u=np.concatenate(part)
 base=len(g)
 # Only simulations up to the split participate in the refinement.
 eligible=u[:,3]>=cutoff
 val=u[:,0]+2*np.minimum(0,u[:,1]+.03)
 high=[]
 for arr in [val,val+.19*u[:,1]+.012*u[:,2],u[:,8]+.4*u[:,9]+1.5*np.minimum(0,u[:,1]+.03)]:
  high.append(np.argsort(np.where(eligible,arr,-np.inf))[-2500:])
 for c in range(len(labels)):
  high.append(np.argsort(np.where(eligible&(g[:,2]==c),val,-np.inf))[-100:])
 top=np.unique(g[np.concatenate(high),:5],axis=0)
 more=np.array([[*x,5,b,k,w] for x in top for b,(k,w) in itertools.product([20,25,35,40,45,50,60,70,80,90],[(1,300),(2,250),(2,400),(3,300)])],'i')
 print('refine',names[m],end,len(more),round(time.time()-tic,1),flush=True)
 v=rungrid(more,p,ex,dyn,start,end,[0])[:,0]
 u=np.vstack([u,v]);g=np.vstack([g,more])
 ok=(u[:,3]>=cutoff)&(u[:,1]>=-.03)
 final=[]
 for arr in [u[:,0],u[:,0]+.15*u[:,1]+.01*u[:,2],u[:,8]+.4*u[:,9]]:
  final.extend(np.argsort(np.where(ok,arr,-np.inf))[-3500:].tolist())
 hit=np.flatnonzero(ok&(u[:,0]>=.018))
 ix=np.unique(np.r_[final,hit]).astype(int);short=g[ix]
 w=rungrid(short,p,ex,dyn,start,end,primary)
 np.testing.assert_allclose(w[:,0],u[ix],atol=1.e-11)
 allow,rank=tests(w,cutoff)
 out=dict(start=date(start),end=date(end-1),minN=cutoff,base=base,refine=len(more),qualified=int(ok.sum()),hits=len(hit),stress=len(w),accepted=int(allow.sum()),hits5=int(np.sum(allow&(w[:,:,0].min(1)>=.018))))
 for tag,metric in [('highest',w[:,0,0]),('floor',np.where(allow,w[:,:,0].min(1),-np.inf)),('balanced',np.where(allow,rank,-np.inf))]:
  i=int(np.argmax(metric));assert np.isfinite(metric[i])
  choice=short[i].tolist()
  row=dict(train=w[i].tolist(),plan=choice)
  if end<T:row['hold']=freeze(m,p,ex,choice,end)
  out[tag]=row
  print(names[m],end,tag,choice,np.round(w[i,0,:2]*100,3),'hits',len(hit),row.get('hold',{}).get('metrics',[[None]])[0][0],round(time.time()-tic,1),flush=True)
 if len(hit):
  progress=[]
  pred=w[np.searchsorted(ix,hit)]
  for i,v in zip(hit,pred):
   unit=dict(plan=g[i].tolist(),train=v.tolist())
   if end<T:unit['hold']=freeze(m,p,ex,g[i],end)['metrics']
   progress.append(unit)
  save(work/f'hit{m}-{end}.json',progress)
 save(work/f'sweep{m}-{end}.json',out)
def learn(m,p,ex,dyn):
 tic=time.time()
 seq={}
 gates=[[0,9,c,4,1,5,-1,2,300] for c in range(len(labels)) if c!=1]
 cells=itertools.product([0,2,3,4,5,9,10,14],[0,4,7,9],[0,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,28,29,30,31,32],[0,2,4],[0,1],[25,45])
 g=np.array([[t,r,c,s,u,5,b,2,300] for t,r,c,s,u,b in cells]+gates,'i')
 q,pr=prepare_grid(g,p);pool=g[:,6]>0
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(start23,lo-360);cutoff=max(12,round(.08*(lo-pre)))
  u=trial(pre,lo,q,pr,p[0],ex,dyn,np.array(primary,'i'))
  ok,score=tests(u,cutoff)
  grid=score[pool].reshape(8,4,31,3,2,2)
  smooth=.40*grid+sum(.10*np.median(grid,axis=i,keepdims=True) for i in range(6))
  score[pool]=smooth.ravel()
  for tag,cand in dict(walk=~pool,joint=pool,noFlow=pool&(g[:,2]==0),defense=pool&(g[:,6]==25)&(u[:,:,0].min(1)>0),morning=pool&np.isin(g[:,0],[3,4,14]),consistent=pool&(u[:,:,9].min(1)>0)&(u[:,:,8].min(1)>0)).items():
   feasible=ok&cand
   best=int(np.argmax(np.where(feasible,score,-np.inf)))
   plan=g[best].tolist() if feasible.any() else baseline27[:6]+[0,2,300]
   row=dict(start=date(lo),end=date(hi-1),first=date(pre),last=date(lo-1),minN=cutoff,number=int(cand.sum()),passed=int(feasible.sum()),plan=plan,train=u[best].tolist() if feasible.any() else [])
   seq.setdefault(tag,[]).append(row)
  print(names[m],date(lo),len(g),int(ok.sum()),round(time.time()-tic,1),flush=True)
 save(work/f'walk{m}.json',seq)
 for tag,ls in seq.items():
  z=plan27(m,path([x['plan'] for x in ls]))
  a=metrics26(sim27(z,p,ex))
  print(names[m],tag,np.round(np.array(a)[[0,1,2,6,7]]*100,3),flush=True)
if __name__=='__main__':
 s=execution();ex=extra()
 for m in ([int(x) for x in sys.argv[2:]] or range(3)):
  p,lev=get27(m,s);dyn=baseline(m)[0]
  if sys.argv[1]=='train':learn(m,p,ex,dyn)
  elif sys.argv[1]=='search':
   for end in [anchor,T]:
    if not (work/f'sweep{m}-{end}.json').exists():search(m,p,ex,dyn,end)
  del p;gc.collect()
