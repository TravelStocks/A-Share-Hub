"""Use all eligible rows in each rolling 324-session window. Lock previously chosen trading plans."""
from repair36 import *
import gc,sys
correct=int(sys.argv[1])
where=work/('whole'+str(correct));where.mkdir(exist_ok=True)
source=box if correct else work
def models(q,lo,hi,z,f,y,w,hold=None):
 d=z[:,0];a=int(np.searchsorted(d,max(t0,lo-324)));b=int(np.searchsorted(d,lo-5))
 c=int(np.searchsorted(d,lo));e=int(np.searchsorted(d,hi))
 assert d[b-1]+3<lo and d[c]==lo and d[e-1]<hi
 tr=np.arange(a,b)
 days=d[tr];wt=np.power(.5,(lo-days)/200.)
 # Repeated peer names on the same trading day are not independent firm-days.
 counts=np.bincount(days)[days]
 peer=np.load(source/'rows.npy',mmap_mode='r')[1::2,2][tr]
 dup=np.unique(days.astype('i8')*len(codes)+peer,return_counts=True,return_inverse=True)
 inv=1./dup[2][dup[1]];adj=inv/np.bincount(days,inv)[days]
 norm=lambda u:u/u.mean()
 weights=[norm(wt*np.clip(np.sqrt(350/counts),.45,2.)),norm(wt/counts),norm(wt*adj)]
 train=f[tr];sample=f[c:e] if hold is None else hold
 o=y[tr,:2].mean(1);p=w[tr,:2].mean(1);delta=p-o
 pred=np.empty((len(sample),11),'f')
 def task(h):
  values=[o,p,delta,o,p,delta,p,delta,y[tr,2],w[tr,2],w[tr,4]][h]
  prob=h>=8;wt=weights[[0,0,0,1,1,1,2,2,1,2,2][h]]
  params=dict(objective='binary' if prob else 'regression',learning_rate=.062,num_leaves=13,min_data_in_leaf=160,lambda_l2=35,feature_fraction=.83,max_bin=39,bin_construct_sample_cnt=1000000,verbosity=-1,feature_pre_filter=False,seed=3609+h%3,num_threads=2,deterministic=True,force_col_wise=True)
  label=values if prob else np.clip(values,-.15,.15)
  model=lgb.train(params,lgb.Dataset(train,label=label,weight=wt,params=params),num_boost_round=56)
  return model.predict(sample,num_threads=2)
 with ThreadPoolExecutor(4) as pool:
  for h,m in enumerate(pool.map(task,range(pred.shape[1]))):pred[:,h]=m
 assert np.isfinite(pred).all()
 log=dict(train=date(d[tr[0]]),last=date(d[tr[-1]]),labelThrough=date(d[tr[-1]]+3),begin=date(lo),end=date(hi-1),rows=len(tr),test=len(pred),peerDays=len(dup[0]),days=len(np.unique(days)))
 return c,e,pred,log
def oldfit(lo,hi,z,f,y):
 d=z[:,0];a,b,c,e=map(int,np.searchsorted(d,[max(t0,lo-324),lo-5,lo,hi]))
 tr=np.arange(a,b)
 wt=np.power(.5,(lo-d[tr])/200.);cnt=np.bincount(d[tr])[d[tr]]
 eq=wt/cnt;wt*=np.clip(np.sqrt(350/cnt),.45,2.);eq*=wt.sum()/eq.sum()
 train=f[tr];ans=[]
 for h in range(2):
  params=dict(objective='regression',learning_rate=.061,num_leaves=13,min_data_in_leaf=147,lambda_l2=30,feature_fraction=.82,max_bin=39,bin_construct_sample_cnt=1000000,verbosity=-1,feature_pre_filter=False,seed=3514+h,num_threads=2,deterministic=True,force_col_wise=True)
  model=lgb.train(params,lgb.Dataset(train,label=np.clip(y[tr,h],-.15,.15),weight=eq,params=params),num_boost_round=53)
  ans.append(model.predict(f[c:e],num_threads=2))
 return np.array(ans,'f').T
def allrows():
 z,x=read2() if correct else records()
 v=np.load(source/'v.npy')
 y=np.load(source/'y.npy' if correct else prior/'build/labels.npy');w=np.load(source/'w.npy' if correct else work/'peerY.npy')
 f=features(z,x,v)
 old=np.full((len(z),10),np.nan,'f');pred=np.full((len(z),11),np.nan,'f')
 sub=np.r_[np.arange(len(keep)),np.arange(f.shape[1]-16,f.shape[1]-3)]
 f0=np.ascontiguousarray(f[:,sub])
 logs=[];tick=time.time()
 for q,(lo,hi) in enumerate(zip(qs[4:-1],qs[5:])):
  c,e=np.searchsorted(z[:,0],[lo,hi]);file=where/f'{lo}.npz'
  if file.exists():
   data=np.load(file);old[c:e,8:]=data['u'];pred[c:e]=data['v'];log=json.loads(str(data['log']))
  else:
   old[c:e,8:]=oldfit(lo,hi,z,f0,y)
   _,_,r,log=models(q,lo,hi,z,f,y,w);pred[c:e]=r
   np.savez(file,u=old[c:e,8:],v=r,log=json.dumps(log))
  assert log['rows']==int(np.sum((z[:,0]>=max(t0,lo-324))&(z[:,0]<lo-5)))
  logs.append(log);print(correct,q,lo,log['rows'],round(time.time()-tick,1),flush=True)
 del f,f0;gc.collect()
 save(where/'logs.json',logs)
 mt=np.load(box/'mt.npy') if correct else market34()
 screen36.market34=lambda:mt
 for m in range(3):
  score,who=score36(m,x,v,pred,old)
  assert np.isfinite(score[z[:,0]>=start]).all()
  cand=leaders(z,flags36(z,m),score,who,start)
  sel=window(cand,env36(m),axes36,np.array(starts,'i'))
  np.save(where/f'sel{m}.npy',sel)
 print('done',correct,flush=True)
def compare():
 a,tape,changes=patch36.patched()
 eng,env=engine36();new=list(patch36.adjust_execution(eng,a,tape))
 rows=np.load(box/'rows.npy')
 new[0]=rows;new[9]=np.zeros(len(rows),'i1');new[11]=np.arange(len(rows),dtype='i');new[12]=rows[:,1,None].astype('i1')
 mt=np.load(box/'mt.npy');ex=(env[0],np.ascontiguousarray(mt[:,:,0,4]))
 info=dict(train=[get(work/f'whole{q}'/'logs.json') for q in range(2)],models={})
 ref=get(pub/'repair.json')
 for m,who in enumerate(names):
  old,sel=[np.load(work/f'whole{q}'/f'sel{m}.npy') for q in range(2)]
  make,_,_=schedules(m,old);alter,_,_=schedules(m,sel)
  result=info['models'][who]={}
  for tag in labels36:
   p,o=make(tag);q,a1=alter(tag)
   np.testing.assert_array_equal(p,q)
   y=simulate(p,o,eng,env,detail=True);r=simulate(p,a1,tuple(new),ex,detail=True)
   i=o[start:];j=a1[start:];both=(i>=0)&(j>=0)
   change=both&np.any(eng[0][i,1:3]!=rows[j,1:3],axis=1)
   before=ref['models'][who][tag]
   result[tag]=dict(before=metrics26(y),after=metrics26(r),add=int(((i<0)&(j>=0)).sum()),remove=int(((i>=0)&(j<0)).sum()),change=int(change.sum()),prior=sum(before[k] for k in ['add','remove','change']))
  print('result',who,result['balanced'],flush=True)
 save(pub/'whole.json',info)
if __name__=='__main__':
 set_num_threads(3)
 if correct in (0,1):allrows()
 else:compare()
