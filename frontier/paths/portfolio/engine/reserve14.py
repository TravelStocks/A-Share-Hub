"""A second search on sessions with NO 09:35 candidate. No rescue after a failed fill."""
from sweep14 import *
sys.path.insert(0,str(root.parent/'round13'))
import books13 as mid
reference=len(base_tags)+combos.index(((0,0,0),0,3,0))
offset=len(base_tags)+len(combos)
@lru_cache(None)
def merge(m):
 data,traces=model(m)
 primary,picks,ids,tape,ratio,lot,cl,up,dn,week,sizes,due,policies,event_row,triggers,bands,sector,br=data
 # R13 layouts exclude all plans beginning at 09:35.
 extra=np.load(root.parent/'round13/build'/(names[m]+'-picks13.npy'),mmap_mode='r')[:len(mid.grid)]
 mapping=event_row.copy()
 later=ids[:,1]!=0
 mapping[later]=len(triggers)+ids[later,1]
 flags=np.full((12,triggers.shape[1]),-1,dtype='i1');flags[:,0]=mid.clock
 out=np.full((len(extra),T,5),0,'i')
 out[:,:,0]=np.arange(len(extra))[:,None]+len(picks)
 out[:,:,2:]=[3,1,2] # 1% gap, next open, 50% default overridden by the supplement
 before=primary[base_tags.index('prior'),start:]
 assert np.array_equal(before,primary[reference,start:])
 for i,key in enumerate(mid.grid):
  if min(mid.windows[key[-1]])==0:continue
  rows=extra[i,extra[i]>=0]
  assert (ids[rows,1]>0).all()
 return (np.concatenate([primary,out]),np.vstack([picks,extra]),ids,tape,ratio,lot,cl,up,dn,week,sizes,due,policies,mapping,np.vstack([triggers,flags]),bands,sector,br),traces
def mix(s,v):
 # A zero supplement is represented by q=-1.
 a,b,w,slots0,first=v
 cfg=np.tile(np.array([a,slots0,first,first,0],'i'),(T,1))
 if b>=0:
  main=s[0][a,:,0]
  take=(main>=0)&(s[1][main,np.arange(T)]<0)
  cfg[take]=[offset+b,slots0,w,w,0]
 return cfg
@njit(cache=True,parallel=True)
def joint(l,h,grid,k,s,base):
 out=np.empty((len(grid),30))
 for i in prange(len(grid)):
  a,b,w,slots0,first=grid[i]
  cfg=np.empty((h,5),'i')
  for d in range(l,h):
   p=s[0][a,d,0];late=b>=0 and p>=0 and s[1][p,d]<0
   cfg[d,0]=base+b if late else a
   cfg[d,1]=slots0;cfg[d,2]=w if late else first;cfg[d,3]=cfg[d,2];cfg[d,4]=0
  row=run(l,h,cfg,k,False,*s)[0]
  out[i,:29]=row
  count=0
  for d in range(l,h):
   if cfg[d,0]>=base and s[1][s[0][cfg[d,0],d,0],d]>=0:count+=1
  out[i,29]=count
 return out
def retrospective_mix(m,data):
 tick=time.time()
 pots=[i for i,g in enumerate(mid.grid) if mid.windows[g[-1]][0]!=0]
 # Identical candidate sequences count only once. Never use this screen in the quarterly branch.
 px=data[1][len(model(m)[0][1])+np.array(pots),start:]
 _,ix=np.unique(px,axis=0,return_index=True)
 pots=np.asarray(pots)[np.sort(ix)]
 q=[]
 for tag in ['prior','size','high','resilient','caution']:
  src=base_tags.index(tag)
  for cap,w in [(1,-1),(2,-1)]:
   for b in [0,3,6]:
    q.extend([[src,k,b,cap,w] for k in pots])
 q=np.array(q,'i')
 normal=joint(start,T,q,0,data,offset)
 ok=(normal[:,6]>=72)&(normal[:,2]>=-.04)&(normal[:,29]>=40)
 v=q[ok];base=normal[ok]
 print(names[m],'second',len(q),len(v),time.time()-tick,flush=True)
 # Full delayed study of high-return paths and best in each sleeve. Retrospective only.
 strata=[]
 for a in np.unique(v[:,0]):
  for cap in [1,2]:
   idx=np.flatnonzero((v[:,0]==a)&(v[:,3]==cap))
   strata.extend(idx[np.argsort(-base[idx,1],kind='stable')[:3000]])
 # Screening by normal return cannot remove a joint hit if we retain every base hit.
 ii=np.union1d(strata,np.flatnonzero(base[:,1]>=.018))
 count_base=len(v);v=v[ii]
 z=np.stack([base[ii],*[joint(start,T,v,k,data,offset) for k in stress[1:]]],axis=1)
 guard=((z[:,:,6]>=72)&(z[:,:,2]>=-.04)).all(axis=1)
 floor=z[:,:,1].min(axis=1)
 def pick(mask,obj):
  j=np.flatnonzero(mask);i=j[np.argmax(obj[j])]
  return dict(mix=v[i].tolist(),offers=int(z[i,0,-1]),stats=[describe(x) for x in z[i]])
 dst=dict(n=len(q),qualified=count_base,stress=len(v),joint=int((z[:,0,1]>=.018).sum()),allJoint=int((guard&(floor>=.018)).sum()),allQualified=int(guard.sum()),
    top=pick(z[:,0,1]>=-np.inf,z[:,0,1]),steady=pick(guard,floor),both=pick(guard&(v[:,3]==2),floor),simple=pick(guard&(v[:,0]==0),floor))
 for tag0 in ['top','steady','both','simple']:
  item=dst[tag0]
  print(names[m],tag0,item['mix'],[round(x['ret']*100,3) for x in item['stats']],item['offers'],flush=True)
 save(work/(names[m]+'-supp.json'),dst)
def test_mix(m,data):
 # Predeclared pools, identical with and without an extra position. Retain a no-supplement option.
 pots=[i for i,(p,f,c,a,u) in enumerate(mid.grid) if p in [0,1,4] and f in [0,2] and c in [0,2,4] and a in [0,1,3,5] and u in [2,4,6,9,10,11,14]]
 grid=np.array([[reference,-1,2,l,-1] for l in [1,2]]+[[reference,b,w,l,-1] for b,w,l in itertools.product(pots,[0,2,4],[1,2])],'i')
 paths={t:[] for t in ['overlay','selective','hybrid']}
 t0=time.time()
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([joint(lo,h,grid,k,data,offset) for k in stress],axis=1)
  ok=(z[:,0,6]>=22)&(z[:,:,6].min(axis=1)>=15)&(z[:,:,2].min(axis=1)>=-.04)&((z[:,0,29]>=24)|(grid[:,1]<0))
  r=z[:,:,1];risk=z[:,:,2]
  value=.5*r.min(axis=1)+.5*r.mean(axis=1)+.14*risk.mean(axis=1)+.025*z[:,:,4].min(axis=1)
  delta=r-r[grid[:,3]-1]
  both=value.copy();both[2:]=(.50*value[2:].reshape(-1,6)+.50*np.median(value[2:].reshape(-1,6),axis=1,keepdims=True)).ravel()
  for tag in paths:
   good=ok.copy()
   if tag=='selective':good&=(delta.min(axis=1)>=.001)|(grid[:,1]<0)
   avail=np.flatnonzero(good)
   index=avail[np.argmax(both[avail])] if len(avail) else -1
   row=grid[index].tolist() if index>=0 else [-1,-1,2,1,2]
   if tag=='hybrid' and row[0]>=0:row[0]=base_tags.index('size')
   paths[tag].append(dict(start=asday(h),end=asday(end-1),cutoff=asday(h-1),begin=asday(lo),tested=len(grid),eligible=len(avail),mix=row))
  print(names[m],asday(h),round(time.time()-t0,1),flush=True)
 save(work/(names[m]+'-walksup.json'),paths)
if __name__=='__main__':
 for m in [2,0,1]:
  ctx,_=merge(m)
  test_mix(m,ctx);retrospective_mix(m,ctx)
