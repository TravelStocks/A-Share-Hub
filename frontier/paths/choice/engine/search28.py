"""Separate first-104-week and full-period searches, all hits stressed without filtering."""
from walk28 import *
import hashlib
def sweep(m,p,ex,end):
 tic=time.time();cut=72 if end==T else 48;dyn=baseline(m)[0]
 axes0=[[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25],
  [4,5,7,8,9,10,13,14,15,16,17,18,19]+list(range(20,32)),
  [0,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,28,29,30,31,32],
  [0,1,2,3,4],[0,1,6],[45]]
 g=grid(axes0)
 def assess(g):
  a=[]
  for j in range(0,len(g),45000):
   a.append(rungrid(g[j:j+45000],p,ex,dyn,start,end,[0])[:,0])
   if j%90000==0:print('running',names[m],end,j,len(g),round(time.time()-tic,2),flush=True)
  return np.vstack(a)
 u=assess(g)
 eligible=u[:,3]>=cut
 val=u[:,0]+1.8*np.minimum(0,u[:,1]+.03)
 options=[np.argsort(np.where(eligible,a,-np.inf))[-1800:] for a in [val,val+.13*u[:,1]+.009*u[:,2],u[:,8]+.4*u[:,9]+np.minimum(0,u[:,1]+.03)]]
 for r in axes0[1]:
  idx=np.flatnonzero(eligible&(g[:,1]==r));options.append(idx[np.argsort(val[idx])[-90:]])
 idx=np.unique(np.concatenate(options))
 x=np.array([[*q[:6],amt,cap,stop] for q in g[idx] for amt,(cap,stop) in itertools.product([25,35,50,60,70,80,90],[(1,300),(2,200),(2,350),(3,300)])],'i')
 total=len(g);u=np.vstack([u,assess(x)]);g=np.vstack([g,x])
 ok=(u[:,3]>=cut)&(u[:,1]>=-.03)
 hits=np.flatnonzero(ok&(u[:,0]>=.018))
 keep=[hits]
 for a in [u[:,0],u[:,0]+.15*u[:,1]+.01*u[:,2],u[:,8]+.4*u[:,9]]:
  keep.append(np.argsort(np.where(ok,a,-np.inf))[-3000:])
 idx=np.unique(np.concatenate(keep));v=rungrid(g[idx],p,ex,dyn,start,end,primary)
 np.testing.assert_allclose(v[:,0],u[idx],atol=1e-11)
 accepted,robust=tests(v,cut)
 def profile(plan,lo,hi):
  z=plan27(m,plan);base=assemble27(z,p)
  a=[sim27(z,p,ex,k,i==0,lo,hi,orders=base) for i,k in enumerate(scenes.values())]
  return dict(scenario=[metrics26(j) for j in a],digest=hsh(a[0][4]))
 out=dict(first=date(start),last=date(end-1),minN=cut,base=total,refine=len(x),qualified=int(ok.sum()),stress=len(idx),hits=len(hits),groups={})
 for r in axes0[1]:
  rr=g[:,1]==r;ix=np.flatnonzero(rr&ok)
  out['groups'][int(r)]=[int(rr.sum()),len(ix),int((rr&ok&(u[:,0]>=.018)).sum()),u[ix,0].max() if len(ix) else None]
 for tag,a in [('highest',v[:,0,0]),('floor',np.where(accepted,v[:,:,0].min(1),-np.inf)),('robust',np.where(accepted,robust,-np.inf))]:
  i=int(np.argmax(a));assert np.isfinite(a[i])
  plan=g[idx[i]].tolist()
  row=dict(plan=plan,train=profile(plan,start,end))
  if end<T:row['hold']=profile(plan,end,T)
  out[tag]=row
  print(names[m],end,tag,plan,np.round(v[i,0,:3]*100,3),len(hits),round(time.time()-tic,1),flush=True)
 tests0=[]
 for i in hits:
  plan=g[i].tolist();tr=profile(plan,start,end)
  np.testing.assert_allclose(tr['scenario'][0][:3],u[i,:3],atol=1.e-11)
  row=dict(plan=plan,train=tr)
  if end<T:row['hold']=profile(plan,end,T)
  tests0.append(row)
 out['paths']=len(set(j['train']['digest'] for j in tests0))
 def nsuccess(x):return sum(z[0]>=.018 and z[1]>=-.03 for z in x['scenario'])
 out['all12']=sum(nsuccess(j['train'])==12 for j in tests0)
 if end<T:
  a=np.array([j['hold']['scenario'][0] for j in tests0]).reshape(-1,8)
  out['next']=[int((a[:,0]>0).sum()),int((a[:,1]>=-.03).sum()),int(((a[:,0]>=.018)&(a[:,1]>=-.03)).sum()),sum(nsuccess(j['hold'])==12 for j in tests0)]
 save(work/f'hit{m}-{end}.json',tests0)
 save(work/f'sweep{m}-{end}.json',out)
 print('finished',names[m],end,out['paths'],out['all12'],out.get('next'),round(time.time()-tic,1),flush=True)
if __name__=='__main__':
 s=execution();ex=extra()
 for m in range(3):
  p,aux=load28(m,s)
  for end in [anchor,T]:
   if not (work/f'sweep{m}-{end}.json').exists():sweep(m,p,ex,end)
  del p,aux;gc.collect()
