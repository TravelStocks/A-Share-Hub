"""Weekly paired comparisons and a within-day test of the sparse seal-money feed."""
from walk22 import *
def summarize(x,block,seed):
 r=np.random.default_rng(seed);n=len(x)
 a=(r.integers(n,size=(4000,(n+block-1)//block,1))+np.arange(block))%n
 b=x[a.reshape((4000,-1))[:,:n]].mean(1)
 return [float(v) for v in np.percentile(b,[2.5,97.5])]
def differences(model):
 ac=model['accounts']
 output=[]
 for tag,prior in [('linear','noSequence'),('fixed','p0')]+[('p'+str(p),'p0') for p in range(2,10)]+[('sale'+str(h),'sale0') for h in [1,2,3]]+[('market','fixed'),('walk','fixed')]:
  a,b=ac[tag],ac[prior]
  delta=(np.array(a['weekly'])-np.array(b['weekly']))[:,0]
  assert abs(delta.mean()-a['stats']['ret']+b['stats']['ret'])<1.e-10
  v=[delta.mean()]+[a['scenario'][k]['ret']-b['scenario'][k]['ret'] for k in ['buy','sell','both','reset']]
  output.append(dict(tag=tag,prior=prior,diff=v,annual=delta.reshape(3,52).mean(1).tolist(),intervals={str(n):summarize(delta,n,2200+n) for n in [2,4,8,13]}))
 return output
def sparse(m,Y):
 # Never used to choose an account. Only compare observed, sealed, cross-checked records.
 ix=np.load(work/f'policy{m}.npz')['ix'];z,x=data();z=z[ix];x=x[ix]
 d,u,j,cat=z.T;cv=np.load(work/'channel.npz')
 s=cv['seal'][d-1,j]/(x[:,34]*1.e8)
 assert factors[34]=='yAmount'
 out=[]
 for k in [0,4,11]:
  ok=(d>=start)&(u==k)&(cat<=2)&(x[:,11]>=.08)
  usable=ok&np.isfinite(s)&np.isfinite(Y[ix,0]).all(1)
  days=[];hi=[];lo=[];count=0
  for day in np.unique(d[usable]):
   ii=np.flatnonzero(usable&(d==day))
   if len(ii)<4:continue
   mid=np.median(s[ii]);small=ii[s[ii]<mid];big=ii[s[ii]>mid]
   if min(len(small),len(big))<2:continue
   days.append(date(day));count+=len(small)+len(big)
   hi.append(Y[ix[big]].mean(0));lo.append(Y[ix[small]].mean(0))
  a=np.array(hi,dtype=float);b=np.array(lo,dtype=float)
  result=dict(time=times[k],all=int(ok.sum()),available=int(usable.sum()),rows=count,days=days)
  if days:
   diff=a-b
   result.update(high=a.mean(0).tolist(),low=b.mean(0).tolist(),delta=diff.mean(0).tolist(),ci=[summarize(diff[:,0,h],10,2204+h) for h in range(4)],daily=diff[:,0,:].tolist())
  out.append(result)
 return out
if __name__=='__main__':
 report=get(pub/'report.json')
 y=np.load(work/'y.npy')
 result={}
 for m,who in enumerate(names):
  a=differences(report['models'][who]);b=sparse(m,y)
  result[who]=dict(rows=a,money=b)
  print(who,len(a),[len(q['days']) for q in b],np.round(np.array(a[0]['diff'])*100,4))
 save(pub/'effects.json',result)
