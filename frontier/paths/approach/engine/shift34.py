"""Separate the effect of crowding on a signal average, portfolio, and re-fit."""
from export34 import *
import audit34 as audit
types=['原预测','交易日等权','日等权后再看同刻超额','两种预测等权']
names0=['全部候选','预估收益不为正','预估介于 0 和 0.5%','预估超过 0.5%','预估超过 1%']
def diagnose(m,z,pr):
 label=np.load(work/'labels.npy');days=z[:,0];valid=(days>=start)&(flags34(z,m)>0)&np.isfinite(label[:,0])
 est=pr[:,:2].mean(1);ret=label[:,:2].mean(1).astype(float)
 result=[]
 for ok in (valid,est<=0,(est>0)&(est<=.005),est>.005,est>.01):
  idx=valid&ok;ds0=days[idx];c=np.bincount(ds0,minlength=T);pnl=np.bincount(ds0,ret[idx],minlength=T)
  count=c.sum();avg=pnl[c>0]/c[c>0];top=c.argmax()
  result.append(dict(rows=int(count),daily=int((c>0).sum()),raw=float(pnl.sum()/count),mean=float(avg.mean()),median=float(np.median(avg)),date=date(top),number=int(c[top]),without=float((pnl.sum()-pnl[top])/(count-c[top])),filled=float(label[idx,4].mean())))
 return result
def calc(m,z,x,pr,eq,s,ex,rep):
 origin=pr[:,:2].mean(1);damp=eq[:,:2].mean(1);resid=eq[:,2:].mean(1)
 sc=np.stack([origin,damp,np.where(damp>0,resid,-1.),(origin+damp)/2],axis=1)
 axes=axes34[axes34[:,3]<4].copy();idx=np.flatnonzero(axes34[:,3]<4)
 sel=np.full((len(axes34),T),-1,'i')
 sel[idx]=window(leaders(z,flags34(z,m),sc,start23),env34(m),axes,np.array(starts,'i'))
 ref=np.load(work/f'sel{m}.npy')
 np.testing.assert_array_equal(sel[idx[::4]],ref[idx[::4]])
 tag=names[m];res=dict(distribution=diagnose(m,z,pr),samples=[],choices={},walk=[],plans=[])
 logs={};rep.pool=z;rep.model=m
 book=get(pub/f'{tag}.json');book['symbols']={str(j):[code(j),str(basic.stock_name.iloc[j])] for j in range(len(codes))}
 def describe(k):
  mode,tm,g,r=map(int,axes34[k])
  return dict(mode=mode,time=times[starts[tm]],gate=g,rank=r)
 def run(key,p,a):
  sim=simulate(p,a,s,ex,detail=True)
  u=sim[3];picks=[];stats=stat(sim)
  for d in range(start,T):
   if a[d]<0:picks.append([-1,-1,-1]);continue
   q=a[d];k,j=map(int,z[q,1:3]);assert z[q,0]==d and (flags34(z[q:q+1],m)[0]&(1<<p[d,0])) and sc[q,p[d,11]]>0
   picks.append([k,j,int(p[d,3])])
  results=[metrics26(sim)]+[metrics26(simulate(p,a,s,ex,k)) for k in list(scenes.values())[1:]+[17,18,19]]
  entry=dict(selected=picks,stats=stats,scenario=results,plan=p[start:].tolist(),orders=sim[4].tolist(),daily=u.tolist(),weekly=np.column_stack(sim[1:3]).tolist(),reviews=sim[5].tolist())
  check=audit.verify(entry,rep,codes,book['symbols']);audit.cross_foot(entry,rep,check);logs[key]=entry
  return dict(signals=int((a[start:]>=0).sum()),entries=check['entries'],metrics=results[0],omit=remove34(sim,p,a,s,ex,start,T)['omit'][2][0],floor=min(v[0] for v in results),unfilled=scorecard(simulate(p,contest(a,s,start,T)[1],s,ex))[0])
 for mode in range(10):
  sample=[]
  for variant in range(4):
   key=int(np.ravel_multi_index((mode,0,0,variant),(10,len(starts),len(gates),len(ranks))))
   p,a=fixed34([key,1,0,45],sel)
   v=run(f'm{mode}v{variant}',p,a)
   if not variant:np.testing.assert_allclose(v['metrics'],book['accounts'][f'g1m{mode}']['scenario'][0],atol=1.e-10)
   sample.append(v)
  res['samples'].append(sample)
 save(work/f'daily{m}.json',res)
 def grid(ids,b,r,amount):return np.array(list(product(ids,b,r,amount)),'i')
 searchIDs=idx[(axes[:,3]>0)&(axes[:,0]!=8)]
 keys=grid(searchIDs,range(4),[0,1,3,6],[25,45,65,85,95])
 for stage,hi,cut in [('front',anchor,48),('full',T,72)]:
  avail=((sel[:,start:hi]>=0).sum(1)>=cut)[keys[:,0]];v=np.zeros((len(keys),10))
  v[avail]=sweep(keys[avail],sel,start,hi,s,ex,0);ok=(v[:,1]>=-.03)&(v[:,3]>=cut)
  group=[]
  for option in range(1,4):
   mask=ok&(axes34[keys[:,0],3]==option);k=int(np.argmax(np.where(mask,v[:,0],-1000.)))
   if not mask.any():
    group.append(dict(eligible=0,hits=0,train=None));continue
   assert mask[k]
   q=assess(keys[k],sel,s,ex,start,hi,True)
   np.testing.assert_allclose(q['base'],v[k],atol=1.e-10)
   item=dict(eligible=int(mask.sum()),hits=int((mask&(v[:,0]>=.018)).sum()),train=q)
   if hi<T:item['hold']=assess(keys[k],sel,s,ex,hi,T,True)
   group.append(item)
  res['choices'][stage]=dict(grid=len(keys),tested=int(avail.sum()),rows=group)
  print(tag,stage,len(keys),int(avail.sum()),[round(t['train']['base'][0]*100,3) if t['train'] else None for t in group],flush=True)
 indices=idx[(axes[:,0]!=8)&np.isin(axes[:,1],[0,2,3,5,8,10])&np.isin(axes[:,2],[0,1,3,6,7,8])]
 keys=grid(indices,range(4),[0,1,6],[25,45,65]);rank=axes34[keys[:,0],3]
 plans=np.zeros((4,T,12),'i');plans[:,:,5]=5;plans[:,:,7]=2;plans[:,:,8]=300;plans[:,:,10:]=-1
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(start23,lo-360);cut=max(12,round(.08*(lo-pre)))
  avail=((sel[:,pre:lo]>=0).sum(1)>=cut)[keys[:,0]]
  v=np.zeros((len(keys),10));v[avail]=sweep(keys[avail],sel,pre,lo,s,ex,0)
  ok=(v[:,1]>=-.03)&(v[:,3]>=cut);score=balanced(v)
  for option in range(4):
   valid=ok&(rank==option)
   if not valid.any():continue
   best=np.argmax(np.where(valid,score,-1.e9));p=daily34(keys[best]);plans[option,lo:hi]=p
   res['plans'].append(dict(rank=option,first=date(pre),last=date(lo-1),begin=date(lo),end=date(hi-1),eligible=int(valid.sum()),plan=p,train=v[best].tolist()))
 for variant,p in enumerate(plans):
  a=sel[p[:,10],np.arange(T)].copy();a[p[:,6]==0]=-1
  res['walk'].append(run(f'walk{variant}',p,a))
 print(tag,'walk',np.round(100*np.array([r['metrics'][0] for r in res['walk']]),3),flush=True)
 save(work/f'shift{m}.json',res);save(work/f'logs{m}.json',logs)
if __name__=='__main__':
 set_num_threads(7);s,ex=engine34();z,x=records();pr=np.load(work/'pred.npy');eq=np.load(work/'equal.npy')
 rep=audit.ledger.raw();rep.smoke=False;rep.bars=audit.lru_cache(maxsize=4096)(lambda d,j:rep.tape[d,j].tolist())
 rep.market=np.ascontiguousarray(ex[1][:,:,None])
 for m in range(3):
  if not (work/f'logs{m}.json').exists():calc(m,z,x,pr,eq,s,ex,rep)
 save(pub/'shift.json',dict(types=types,bands=names0,models={who:get(work/f'shift{m}.json') for m,who in enumerate(names)}))
 save(pub/'shiftAccounts.json',{who:get(work/f'logs{m}.json') for m,who in enumerate(names)})
