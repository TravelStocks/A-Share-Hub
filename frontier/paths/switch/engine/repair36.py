"""Recompute the impacted windows from a private, corrected tape. Plans are locked."""
from export36 import *
import patch36
import screen36
from numba import set_num_threads
box=work/'repair2';box.mkdir(exist_ok=True)
def refresh():
 assert get(pub/'patch.json')['version']==2
 a,tape,changes=patch36.patched()
 mt=patch36.market(a,tape,changes)
 print('changed dates',len(changes),[date(d) for d in changes][:17],flush=True)
 base=market34()
 peers=np.load(prior/'build/peers.npy');corr=np.load(prior/'build/corr.npy')
 src=patch36.network_inputs(a)
 impacts=set()
 set_num_threads(3)
 for w,d in enumerate(begins):
  if not any(d-60<=t<d for t in changes):continue
  ix,x,g,groups,n=vectors(d,src)
  tmp=np.full_like(peers[w],-1);sc=np.full_like(corr[w],-2.)
  raw=np.random.default_rng(3500+w).random(19*len(ix)).astype('f')
  top(x@x.T,ix,g,groups,raw,tmp,sc)
  impacted=int(np.count_nonzero((tmp!=peers[w]).any(-1)))
  if impacted or not np.array_equal(sc,corr[w]):impacts.add(w)
  print('week',date(d),impacted,flush=True)
  peers[w]=tmp;corr[w]=sc
 del src
 orig,prev=records();opt=execution()
 econ=patch36.adjust_execution(opt,a,tape)
 # The trait and event calculations can see 20 prior trading days plus the prior close.
 changed=sorted(d for d in range(t0,T) if any(t<=d<=t+21 for t in changes) or block[d] in impacts or not np.array_equal(mt[d],base[d],equal_nan=True))
 diffs=[]
 with (box/'z.bin').open('wb') as oz,(box/'x.bin').open('wb') as ox:
  for d in range(t0,T):
   left,right=np.searchsorted(orig[:,0],[d,d+1])
   z,x=orig[left:right],prev[left:right]
   if d in changed:
    nz,nx=day35(tape[d],d,d+offset,*a,mt[d],45,peers[block[d]],corr[block[d]])
    ix=np.lexsort((nz[:,2],nz[:,1]));nz,nx=nz[ix],nx[ix]
    if not np.array_equal(nz,z) or not np.array_equal(nx,x):
     diffs.append(dict(day=date(d),before=len(z),after=len(nz),sameRows=bool(np.array_equal(nz,z))))
    z,x=nz,nx
   z.tofile(oz);x.tofile(ox)
 z,x=read2()
 rows,v=paired(z,x,tape,*a);np.save(box/'v.npy',v);np.save(box/'rows.npy',rows)
 assert np.isfinite(v).all() and np.isfinite(x).all()
 for who,u in [('y',z),('w',rows[1::2])]:
  labels=targets(np.array(u),*econ[1:7]);np.save(box/(who+'.npy'),labels)
  assert np.isfinite(labels[z[:,0]<T-3]).all()
 info=dict(input=[date(d) for d in changes],dates=len(changed),weeks=[date(begins[q]) for q in sorted(impacts)],diffs=diffs,rows=len(z))
 save(box/'info.json',info)
 np.save(box/'mt.npy',mt)
 print('revisions',len(diffs),len(z),flush=True)
def read2():
 return np.memmap(box/'z.bin',mode='r',dtype='i').reshape(-1,4),np.memmap(box/'x.bin',mode='r',dtype='f').reshape(-1,96)
def oldfit(lo,hi,z,f,y):
 d=z[:,0];a,b,c,e=map(int,np.searchsorted(d,[max(t0,lo-324),lo-5,lo,hi]))
 tr=np.arange(a,b)
 if len(tr)>158000:
  tr=np.sort(np.random.default_rng(3500+int(lo)).choice(tr,158000,replace=False))
 wt=np.power(.5,(lo-d[tr])/200.);cnt=np.bincount(d[tr])[d[tr]]
 eq=wt/cnt;wt*=np.clip(np.sqrt(350/cnt),.45,2.);eq*=wt.sum()/eq.sum()
 train=f[tr];ans=[]
 for h in range(2):
  params=dict(objective='regression',learning_rate=.061,num_leaves=13,min_data_in_leaf=147,lambda_l2=30,feature_fraction=.82,max_bin=39,verbosity=-1,feature_pre_filter=False,seed=3514+h,num_threads=2,deterministic=True,force_col_wise=True)
  model=lgb.train(params,lgb.Dataset(train,label=np.clip(y[tr,h],-.15,.15),weight=eq,params=params),num_boost_round=53)
  ans.append(model.predict(f[c:e],num_threads=2))
 return np.array(ans,'f').T
def reestimate():
 import fit36
 fit36.work=box
 z,x=read2();src,_=records()
 v=np.load(box/'v.npy');y=np.load(box/'y.npy');w=np.load(box/'w.npy')
 f=features(z,x,v)
 prev=np.load(prior/'build/pred.npy',mmap_mode='r');pre=np.load(work/'pred.npy',mmap_mode='r')
 old=np.full((len(z),10),np.nan,'f');pred=np.full((len(z),11),np.nan,'f')
 # R35 and R36 hit the same dates. Retain predictions in unchanged quarters.
 info=get(box/'info.json');first=int(ds.searchsorted(min(info['input'])))-3
 sub=np.r_[np.arange(len(keep)),np.arange(f.shape[1]-16,f.shape[1]-3)]
 f0=np.ascontiguousarray(f[:,sub])
 length=min(np.searchsorted(src[:,0],first),np.searchsorted(z[:,0],first))
 np.testing.assert_array_equal(src[:length],z[:length])
 for q,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  c,e=np.searchsorted(z[:,0],[lo,hi])
  if hi<=first:
   old[c:e,8:]=prev[c:e,8:];pred[c:e]=pre[c:e]
   continue
  if (box/f'q{q}.npz').exists():
   res=np.load(box/f'q{q}.npz');old[c:e,8:]=res['u'];pred[c:e]=res['v']
  else:
   old[c:e,8:]=oldfit(lo,hi,z,f0,y)
   _,_,r,log=models(q,lo,hi,z,f,y,w);pred[c:e]=r
   np.savez(box/f'q{q}.npz',u=old[c:e,8:],v=pred[c:e])
  print('q',q,c,e,flush=True)
  if lo<first:
   n=min(e,length);np.testing.assert_array_equal(old[c:n,8:],prev[c:n,8:]);np.testing.assert_array_equal(pred[c:n],pre[c:n])
 np.save(box/'old.npy',old);np.save(box/'pred.npy',pred)
def rescore():
 z,x=read2();v=np.load(box/'v.npy');pred=np.load(box/'pred.npy');old=np.load(box/'old.npy')
 set_num_threads(3)
 mt=np.load(box/'mt.npy')
 screen36.market34=lambda:mt
 for m in range(3):
  score,who=score36(m,x,v,pred,old)
  assert np.isfinite(score[z[:,0]>=start23]).all()
  cand=leaders(z,flags36(z,m),score,who,start23)
  sel=window(cand,env36(m),axes36,np.array(starts,'i'))
  np.save(box/f'sel{m}.npy',sel)
  print('score',m,flush=True)
def accounts():
 a,tape,changes=patch36.patched()
 eng,env=engine36();new=list(patch36.adjust_execution(eng,a,tape))
 rows=np.load(box/'rows.npy')
 new[0]=rows;new[9]=np.zeros(len(rows),'i1');new[11]=np.arange(len(rows),dtype='i');new[12]=rows[:,1,None].astype('i1')
 mt=np.load(box/'mt.npy');ex=(env[0],np.ascontiguousarray(mt[:,:,0,4]))
 info=get(box/'info.json');info['models']={}
 for m,who in enumerate(names):
  while not (work/f'static{m}.json').exists():time.sleep(3)
  old=np.load(work/f'sel{m}.npy');sel=np.load(box/f'sel{m}.npy')
  make,_,_=schedules(m,old);alter,_,_=schedules(m,sel)
  result=info['models'][who]={}
  for tag in labels36:
   p,o=make(tag);q,a1=alter(tag)
   np.testing.assert_array_equal(p,q)
   y=simulate(p,o,eng,env,detail=True);r=simulate(p,a1,tuple(new),ex,detail=True)
   i=o[start:];j=a1[start:];both=(i>=0)&(j>=0)
   change=both&np.any(eng[0][i,1:3]!=rows[j,1:3],axis=1)
   diff=(i>=0)^(j>=0)|change
   result[tag]=dict(before=metrics26(y),after=metrics26(r),add=int(((i<0)&(j>=0)).sum()),remove=int(((i>=0)&(j<0)).sum()),change=int(change.sum()),dates=[date(k+start) for k in np.flatnonzero(diff)])
  print('result',who,result['balanced']['after'][0],flush=True)
 save(pub/'repair.json',info)
if __name__=='__main__':
 if not (box/'info.json').exists():refresh()
 if not (box/'pred.npy').exists():reestimate()
 if not (box/'sel2.npy').exists():rescore()
 accounts()
