"""Reschedule original dispositions independently for the two purchase routes."""
from study import *
table=[[0,0,0,0]]+[[1,x,0,0] for x in [0,1,3,6,12,24,36,42,44,48,54,90,96,138,144,186,192,234,288,330]]+[[3,lo,hi,0] for lo in [0,3,12,42,48] for hi in [42,48,90,138,144,186,234,330,474] if hi>lo]
def text_rule(i):
 g,u,v,_=table[i]
 def day(k):return 'T+'+str(k//48+1)+' '+stamp(k%48)
 return '原定时间' if not g else day(u) if g==1 else '入场日收盘高于买价用 '+day(v)+'，其余用 '+day(u)
def setup(s,b):
 x=s[0][np.maximum(0,b[:,0]),np.arange(T)]
 src=np.tile(x,(len(table),1,1))
 src[1:,:,3]=np.arange(len(s[12]),len(s[12])+len(table)-1)[:,None]
 pol=np.vstack([s[12],np.array(table[1:],s[12].dtype)])
 assert np.array_equal(pol[len(s[12]):],table[1:])
 return (src,*s[1:12],pol,*s[13:])
def replace(b,ids):
 cfg=b.copy()
 cfg[:,0]=np.where(b[:,0]<0,-1,np.where(b[:,0]>=prior.offset,ids[:,1],ids[:,0]))
 return cfg
@njit(cache=True,parallel=True)
def timing(l,h,b,g,kind,data,off):
 out=np.empty((len(g),34))
 for i in prange(len(g)):
  cfg=b.copy()
  for d in range(l,h):
   if cfg[d,0]>=0:cfg[d,0]=g[i,1 if cfg[d,0]>=off else 0]
  out[i]=run(l,h,cfg,g[i:i+1,2:],kind,False,*data)[0]
 return out
def points():
 return [nothing,[0,500,2,0,1,1,0,0],[0,800,3,300,1,1,0,0],[0,1200,3,500,1,1,0,0],[0,1500,3,500,0,1,0,0],[0,1200,3,700,0,1,0,0],[0,1500,4,500,6,1,0,0],[500,0,0,0,12,3,0,0],[800,0,0,0,48,3,0,0],[600,1500,3,500,6,3,0,0]]
def pick(g,z,mask,x,tag):
 if not mask.any():return None
 i=np.argmax(np.where(mask,x,-np.inf))
 return dict(tag=tag,times=g[i,:2].tolist(),point=g[i,2:].tolist(),stats=[describe(v) for v in z[i]],minimum=float(min(z[i,:,1])))
def test(m,tag,b,s):
 tt=time.time();ss=setup(s,b)
 g=np.array([[a,c,*p] for a,c,p in itertools.product(range(len(table)),range(len(table)),points()) if a or c],'i')
 z0=timing(start,T,b,g,0,ss,prior.offset)
 ix=np.flatnonzero((z0[:,2]>=-.04)&(z0[:,6]>=72))
 # Normal score is an upper bound on the worst of five. Test high normal returns first.
 ix=ix[np.argsort(-z0[ix,1],kind='stable')]
 keep=[];allz=[];best=-1.
 for lo in range(0,len(ix),2500):
  if z0[ix[lo],1]<min(.018,best):break
  sel=ix[lo:lo+2500]
  z=np.stack([z0[sel],*[timing(start,T,b,g[sel],k,ss,prior.offset) for k in stress[1:]]],axis=1)
  ok=(z[:,:,2].min(axis=1)>=-.04)&(z[:,:,6].min(axis=1)>=72)
  best=max(best,float(np.max(z[ok,:,1].min(axis=1),initial=-1.)))
  keep.append(sel);allz.append(z)
 print(names[m],tag,'eligible',len(ix),round(time.time()-tt,1),flush=True)
 if not len(ix):return dict(n=len(g),qualified=0,joint=0,allJoint=0,stress=0,stable=None,peak=None)
 z=np.vstack(allz);v=g[np.concatenate(keep)]
 ok=(z[:,:,2].min(axis=1)>=-.04)&(z[:,:,6].min(axis=1)>=72)
 floor=z[:,:,1].min(axis=1)
 it=dict(n=len(g),qualified=len(ix),joint=int(sum(z0[ix,1]>=.018)),allJoint=int(sum(ok&(floor>=.018))),stress=len(z),
  peak=pick(v,z,np.ones(len(z),bool),z[:,0,1],tag),stable=pick(v,z,ok,floor,tag))
 for k in ['peak','stable']:
  p=it[k]
  if p:print(names[m],tag,k,p['times'],p['point'],round(100*p['stats'][0]['ret'],3),round(100*p['minimum'],3),flush=True)
 return it
def walk(m,s,books):
 tt=time.time()
 b=books['overlay'].copy();b[:start]=[prior.reference,1,-1,-1,0]
 ss=setup(s,b)
 g=np.array([[a,c,*p] for a,c,p in itertools.product([0,1,5,8,12,14,16,18,22,26,35,50],[0,2,5,8,12,14,23,26],points())],'i')
 ans=[]
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([timing(lo,h,b,g,k,ss,prior.offset) for k in stress],axis=1)
  r=z[:,:,1];risk=z[:,:,2]
  ok=(z[:,0,6]>=22)&(z[:,:,6].min(axis=1)>=15)&(risk.min(axis=1)>=-.04)
  # Do not learn a supplementary exit before any supplementary routes have been available.
  if not np.any(b[lo:h,0]>=prior.offset):ok&=g[:,1]==0
  score=.6*r.min(axis=1)+.4*r.mean(axis=1)+.15*risk.mean(axis=1)+.025*z[:,:,4].min(axis=1)
  score[0]+=.0005;ok[0]=True
  i=np.argmax(np.where(ok,score,-np.inf))
  ans.append(dict(since=asday(lo),cutoffExit=asday(h-1),eligibleExit=int(ok.sum()),testedExit=len(g),point=g[i,2:].tolist(),times=g[i,:2].tolist(),trainRet=r[i].tolist(),trainBase=r[0].tolist()))
 print(names[m],'walk',len(g),round(time.time()-tt,1),flush=True)
 return ans
def main(m):
 s,_,_,books=model(m)
 out={'walk':walk(m,s,books)}
 for tag in ['stableMix','top','both','simple']:
  out[tag]=test(m,tag,books[tag],s)
  save(work/(names[m]+'-duration.json'),out)
if __name__=='__main__':
 for m in map(int,sys.argv[1:]):main(m)
