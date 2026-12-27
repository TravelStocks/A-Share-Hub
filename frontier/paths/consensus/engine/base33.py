"""Read the actual pre-committed nominations from five earlier experiments.
Do not treat repeated post-filters or in-sample leaders as new voices.
"""
from pathlib import Path
import sys,os
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round32'))
from export32 import *
from pivot32 import classify
from collections import Counter
root=Path(__file__).resolve().parent;work=root/'build';pub=root/'release'
old=root.parent
rounds=['同刻择股','首次突破','隔夜预估','规则投票','回落与收复']
route=['choice','follow','gap','vote','reclaim']
def sources():
 catalog=[];sizes=[];skips=[]
 for n in range(28,33):
  db=get(old/f'round{n}/release/summary.json')
  used=0;drop=Counter()
  for k,label in db['modes'].items():
   if '事后' in label:drop['post']+=1;continue
   if n in (29,30) and k.startswith(('cut','trim')):drop['variant']+=1;continue
   if n>28 and k=='reference':drop['same']+=1;continue
   assert k not in db.get('post',{}) and k not in db.get('rolling',{})
   catalog.append(dict(n=n,tag=k,label=label))
   used+=1
  sizes.append(used);skips.append(dict(drop))
 assert sizes==[62,60,58,65,52] and len(catalog)==297
 return catalog,sizes,skips
def stream33():
 cat,sizes,skip=sources()
 frames=[];tally=[];daylist=[date(d) for d in range(start,T)]
 rounds0=np.array([r['n']-28 for r in cat],dtype='i')
 for m,nm in enumerate(names):
  routes=np.full((len(cat),T,4),-1,'i')
  ref=None
  for n in range(28,33):
   pack=get(old/f'round{n}/release/{nm}.json')
   assert pack['days']==daylist
   if n<=31:
    base=pack['accounts']['reference']
    if ref is not None:assert ref==base['selected']
    else:ref=base['selected']
   for k in np.flatnonzero(rounds0==n-28):
    a=pack['accounts'][cat[k]['tag']]
    d=np.array(a['daily']);v=np.array(a['selected'],'i');p=np.array(a['plan'],'i')
    active=v[:,1]>=0
    assert np.array_equal(active,d[:,6]>=0)
    assert (v[active,0]>=0).all() and (v[active,0]<45).all() and (v[active,2]>=0).all() and (v[active,2]<4).all()
    assert np.all(p[active,6]>0) and np.all(p[active,5]==5)
    assert np.all(d[active,7]==v[active,0]+1)
    for j in np.unique(v[active,1]):assert pack['symbols'][str(j)][0]==code(j)
    routes[k,start:,:3]=v
    routes[k,start:,3]=p[:,4]
   del pack
  frames.append(routes)
  tally.append([int(np.sum(routes[rounds0==n,:,1]>=0)) for n in range(5)])
  np.save(work/f'orders{m}.npy',routes)
  print(nm,tally[-1],flush=True)
 # Each record is one date/timestamp/ticker. Rolling counts are per round, not per copy.
 events=[defaultdict(lambda:np.zeros(5,'i')) for _ in range(3)]
 for m,z in enumerate(frames):
  for r,d in zip(*np.where(z[:,:,1]>=0)):
   k,j=z[r,d,:2]
   events[m][(d,k,j)][rounds0[r]]+=1
 for m,z in enumerate(frames):
  raw=events[m]
  e=np.zeros((len(raw),24),'i')
  index={}
  for h,key in enumerate(sorted(raw)):
   d,k,j=key
   e[h,:3]=d,k,j
   e[h,3:8]=raw[key]
   index[key]=h
   for i,gap in enumerate([3,6]):
    for a in range(max(0,k-gap),k+1):
     if (d,a,j) in raw:e[h,8+5*i:13+5*i]+=raw[d,a,j]
   for p,other in enumerate(events):
    e[h,18+p]=int(key in other)
    e[h,21+p]=int(any((d,a,j) in other for a in range(max(0,k-6),k+1)))
  a=np.full(z.shape[:2],-1,'i')
  for r,d in zip(*np.where(z[:,:,1]>=0)):
   k,j=z[r,d,:2];a[r,d]=index[d,k,j]
  assert (e[:,3:8]<=e[:,8:13]).all() and (e[:,8:13]<=e[:,13:18]).all()
  assert (e[:,13:18]<=sizes).all() and int(e[:,3:8].sum())==sum(tally[m])
  print('events',names[m],len(raw),np.bincount((e[:,3:8]>0).sum(1)),np.bincount(e[:,18:21].sum(1)),flush=True)
  np.save(work/f'events{m}.npy',e);np.save(work/f'source{m}.npy',a)
 save(pub/'sources.json',dict(catalog=cat,sizes=sizes,skip=skip,tally=tally,unique=[len(v) for v in events],dates=daylist,first=start))
def features33(m,s,ex):
 e=np.load(work/f'events{m}.npy')
 z=s[1];mt=market32()
 f=np.zeros((len(e),30))
 for i,row in enumerate(e):
  d,k,j=row[:3]
  b=z[d,j,:k+1]
  v=classify(b.tolist());mkt=mt[d,k];g=mkt[0];board=mkt[1]
  close=b[-1,3]/100.;op=b[0,0]/100.;avg=v['vwap']
  assert op>0 and avg>0 and close>0
  f[i,:]=[close,op,avg,close/avg-1.,close/op-1.,close/s[4][d-1,j]-1.,
    v['eligible'],v['changes']['lost'],v['dipped'],v['crossed'],v['under'],
    g[4],g[4]-mt[d,max(0,k-3),0,4],g[5],g[1],board[1],board[3],mkt[2,1],mkt[3,1],mkt[4,3],
    float(b[-1,5])/1e6,b[:,5].sum()/1e6,ex[0][d-1,j],s[4][d-1,j],s[5][d,j],
    close*100./b[:,1].max()-1.,close*100./b[:,2].min()-1.,close*100/b[max(k-3,0),3]-1.,(close/s[4][d-1,j]-1.)-g[1],b[-1,4]/10000.]
 assert np.isfinite(f).all()
 np.save(work/f'features{m}.npy',f)
def engine33(m,orig):
 s=list(orig);z=np.load(work/f'events{m}.npy');s[0]=np.ascontiguousarray(z[:,:4])
 s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=z[:,1,None].astype('i1')
 return tuple(s)
if __name__=='__main__':
 stream33()
 s=execution();ex=extra()
 for m in range(3):features33(m,s,ex)
