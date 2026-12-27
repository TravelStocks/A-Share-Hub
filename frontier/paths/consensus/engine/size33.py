"""Signal strength can change order budget, decided before next interval."""
from search33 import *
extraNames=['不再过滤','排除收复后再失守','至少两轮','合并前三轮后仍达两组','前四轮与回落组同刻','至少两种风格','只有当前风格','没有回落组','至少两种风格且未失守']
def extraFilters(e,f):
 raw=e[:,3:8]>0;prior=raw[:,:4].any(1);own=e[:,18:21].sum(1);ok=f[:,7]==0
 return np.array([raw.any(1),ok,raw.sum(1)>=2,raw[:,:3].any(1).astype(int)+raw[:,3:].sum(1)>=2,prior&raw[:,4],own>=2,own==1,~raw[:,4],ok&(own>=2)])
sizes33=['未出现收复后再失守','合并前三轮后仍达两组','多个风格同选','仅本风格','当时仅一轮提名','当时共五条或更多规则','策略环境通过','上涨占比改善且未失守','涨幅不足 3%','昨封板股修复且未失守']
def strengths(m):
 e=np.load(work/f'events{m}.npy');f=np.load(work/f'features{m}.npy')
 x=extraFilters(e,f)
 gate=np.load(work/f'gate{m}.npy')
 return np.ascontiguousarray(np.vstack([x[[1,3,5,6]],gate[:,[4,14,19,17,23,18]].T]))
def gridSize():
 return np.array([[32*k,b,r,i,l,h] for k in range(297) for b,r in [(0,0),(1,0),(1,1),(1,6),(2,0),(2,1),(2,6),(3,1),(3,6)] for i in range(10) for l,h in [(15,45),(25,65),(25,95),(45,85),(65,95),(65,25),(95,45)]],'i')
def moving(row,sel,x):
 key,b,r,i,l,h=map(int,row)
 p,a=fixed33([key,b,r,l],sel);p[(a>=0)&x[i,a],6]=h
 return p,a

@njit(cache=True,parallel=True)
def sizeSweep(keys,x,sel,lo,hi,s,ex,kind):
 out=np.empty((len(keys),10))
 for i in prange(len(keys)):
  key,b,r,g,amt,boost=keys[i]
  cfg=np.zeros((hi,7),'i');cfg[:,1]=2;cfg[:,2:4]=-1;cfg[:,6]=300;cfg[:,5]=amt
  for d in range(lo,hi):
   z=sel[key,d]
   if z>=0 and x[g,z]:cfg[d,5]=boost
  src=np.zeros((1,hi,5),'i');src[0,:,3]=b
  review=np.empty((hi,2),'i');review[:,0]=r;review[:,1]=5
  protect=np.zeros((1,8),'i');protect[0,5]=1
  sim=run26(lo,hi,cfg,review,ex[0],ex[1],protect,kind,False,src,sel[key:key+1],*s)
  a,w=sim[0],sim[1];n=len(w)
  for j in range(7):out[i,j]=a[(1,2,4,6,8,3,5)[j]]
  left=(n+2)//3;right=n-n//3
  out[i,7]=min(w[:left].mean(),w[left:right].mean(),w[right:].mean())
  out[i,8]=(w.sum()-np.sort(w)[-3:].sum())/(n-3)
  out[i,9]=w[-min(52,n):].mean()
 return out
def size33(m,s,ex):
 sel=np.load(work/f'policy{m}.npy');x=strengths(m)
 keys=gridSize();tic=time.time();data={}
 windows=[('front',start,anchor,48),('full',start,T,72)]+[(date(lo),max(lo-360,start),lo,max(12,round(.08*min(lo-start,360)))) for lo in qs[6:-1]]
 for tag,lo,hi,cut in windows:
  fname=work/f'size{m}-{tag}.json'
  if fname.exists():data[tag]=get(fname);continue
  allowed=(sel[:,lo:hi]>=0).sum(1)[keys[:,0]]>=cut
  if tag not in ('front','full'):allowed&=np.isin(keys[:,1],[1,2])&np.isin(keys[:,4],[15,25,65])&(keys[:,5]<=65)
  u=np.zeros((len(keys),10));u[allowed]=sizeSweep(keys[allowed],x,sel,lo,hi,s,ex,0)
  ok=(u[:,1]>=-.03)&(u[:,3]>=cut)
  assert ok.any()
  def test(i):
   p,a=moving(keys[i],sel,x);q=simulate(p,a,s,ex,detail=True,lo=lo,hi=hi)
   v=remove32(q,p,a,s,ex,lo,hi);np.testing.assert_allclose(v['base'],u[i],atol=1.e-10)
   if tag=='front':v['hold']=scorecard(simulate(p,a,s,ex,lo=hi,hi=T))
   if tag in ('front','full'):
    v['stress']=[v['base']]+[scorecard(simulate(p,a,s,ex,k,lo=lo,hi=hi)) for k in list(scenes.values())[1:]+[17,18,19]]
   return dict(key=keys[i].tolist(),path=digest(q),**v)
  hits=np.flatnonzero(ok&(u[:,0]>=.018))
  v=dict(start=date(lo),end=date(hi-1),cut=cut,tried=int(allowed.sum()),eligible=int(ok.sum()),hits=len(hits),profit=test(shortlist(keys,u[:,0],ok,1)[0]),balance=test(shortlist(keys,balanced(u),ok,1)[0]))
  if tag in ('front','full'):
   np.save(work/f'dynamic{m}-{tag}.npy',u)
   results=[test(i) for i in hits]
   v['summary']=dict(paths=len({r['path'] for r in results}),stress=sum(all(map(meets,r['stress'])) for r in results),omit=sum(meets(r['omit'][2]) for r in results),hold=(sum(meets(r['hold']) for r in results) if tag=='front' else None))
   save(work/f'sizeHits{m}-{tag}.json',results)
  data[tag]=v;save(fname,v)
  print(m,tag,v['tried'],v['eligible'],len(hits),round(v['profit']['base'][0]*100,4),round(time.time()-tic,1),flush=True)
 save(work/f'size{m}.json',data)
if __name__=='__main__':
 set_num_threads(8);s=execution();ex=extra()
 for m in range(3):size33(m,engine33(m,s),ex)
