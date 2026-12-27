"""Check the quarter boundaries and reconstruct the selections from raw scores, not winner caches."""
from rank28 import *
from collections import defaultdict
from functools import lru_cache
def folds():
 z,_=data();d,k,j,_=z.T
 e=np.load(work/'nth.npy');last={}
 for i,(_,_,stock,_) in enumerate(z):
  if i==0 or d[i]!=d[i-1]:last={}
  last[stock]=last.get(stock,0)+1
  assert e[i]==last[stock]
 for src,file in [('fit','rated'),('clock','clock')]:
  mat=np.load(work/(file+'.npy'),mmap_mode='r')
  for q,l,h in zip(get(pub/(src+'.json'))['folds'],qs[:-1],qs[1:],strict=True):
   tr=np.flatnonzero((d>=max(21,l-484))&(d<l-7))
   te=np.flatnonzero((d>=l)&(d<h))
   assert date(d[tr[-1]]+7)==q['mature']<q['start']==date(l)
   assert q['training']==hsh(tr) and q['signature']==hsh(mat[te])
   assert q['last']==date(d[tr[-1]]) and q['end']==date(h-1)
 return len(e)
def check_picks(m):
 name=names[m];a=get(pub/(name+'.json'));main=get(pub/'summary.json');old=get(r27/'release'/f'{name}.json')['accounts']['joint']
 ref=a['accounts']['reference']
 for col in ('orders','daily','weekly','reviews','scenario'):np.testing.assert_allclose(ref[col],old[col],atol=1.e-11)
 ix=np.load(old25/'build'/f'policy{m}.npz')['ix'];rows,features=data()
 valid=allowed(m,rows,features)[0][:,0]
 assert np.array_equal(np.flatnonzero(valid),ix)
 z=rows[ix];d,u,j,_=z.T;keys=d*45+u
 low=np.searchsorted(keys,np.arange(T*45+1))
 legacyFile=np.load(old25/'build'/'alpha.npz')
 prior=legacyFile['prior'][keys]
 x,y,_=legacyFile['pred'][ix].transpose(1,0,2);a1=.36*x+.64*y
 lin,tree,repeat,clean,bear=np.load(work/'rated.npy',mmap_mode='r')[ix].transpose(1,0,2)
 lin1,tree1,first=np.load(work/'clock.npy',mmap_mode='r')[ix].transpose(1,0,2)
 a2=.36*lin+.64*tree;a3=.36*lin1+.64*tree1
 def four(base,x,y):return [base-b*np.abs(x-y) for b in (0.,.5,1.,1.5)]
 views=four(a1,x,y)+[lin,repeat,clean,tree]+four(a2,lin,tree)+[a2-.25*np.maximum(bear,0),.5*(a1+a2),.5*(a1+a2)-np.abs(a2-a1)]+[a2]*5+[lin1,tree1]+four(a3,lin1,tree1)+[first,.5*(a3+a1)]+[a3]*4
 est=np.stack(views,1)+prior[:,None,:]
 amt=est/np.sqrt(np.array([1,1,1,2],'f'))
 h=np.argmax(amt,axis=2);score=np.concatenate([est,np.max(amt,axis=2,keepdims=True)],2)
 # The 33 gates are read from the previous independently checked environment export.
 word=np.array(get(r27/'release'/'intraday.json')['passes'][name],dtype=np.int64)
 @lru_cache(None)
 def rank(key,r,b):
  l,t=low[key:key+2]
  if t==l:return -1
  a=score[l:t,r,b];order=np.argsort(-a,kind='stable')
  top=l+order[0]
  if not a[order[0]]>0:return -1
  positive=len(order)>1 and a[order[1]]>0
  if r in (15,28) and len(order)>1 and a[order[0]]-a[order[1]]<.0025:return -1
  if r==16 and rank(key,0,b)!=top:return -1
  if r==17 and not positive:return -1
  if r in (18,30) and positive:return -1
  if r in (19,31) and positive:return l+order[1]
  if r==29:
   top=rank(key,20,b)
   if top!=rank(key,21,b):return -1
  return top
 @lru_cache(None)
 def find(di,t,r,c,b,sz):
  if sz<=0:return -1
  for k in searches[t]:
   if (int(word[di,k])>>c)&1:
    i=rank((di+start)*45+k,r,b)
    if i>=0:return i
  return -1
 totals=Counter()
 for tag,v in a['accounts'].items():
  for di,cfg in enumerate(v['plan']):
   t,r,c,b,_,_,sz,_,_=cfg
   i=find(di,t,r,c,b,sz)
   sale=b if b<4 or i<0 else h[i,r]
   if tag in main['reference'] and i>=0:
    assert i==ref['daily'][di][6]
    k=keys[i];lo,hi=low[k:k+2];l=np.arange(lo,hi)
    pool=l[np.argsort(-score[l,r,b],kind='stable')];pp=pool[score[pool,r,b]>0]
    assert i==pool[0]
    v0=a['details'][str(di)]
    assert len(pp)==v0['c'] and len(pool)==v0['n'] and [int(j[t1]) for t1 in pool]==[t1[0] for t1 in v0['pool']]
    run=tag
    if tag=='adaptive':run=next(u0['choice'] for u0 in a['adaptive'] if u0['start']<=a['days'][di]<=u0['end'])
    def best_of(v):return pp[np.argmax(est[pp,v,sale])]
    if run=='runner' and len(pp)>1:i=pp[1]
    if run=='only' and len(pp)>1:i=-1
    if run=='many' and len(pp)==1:i=-1
    if run=='gap' and len(pool)>1 and score[i,r,b]-score[pool[1],r,b]<.0025:i=-1
    if run=='veto' and est[i,22,sale]<=0:i=-1
    if run=='same' and rank(k,22,sale)!=i:i=-1
    if run=='vote':
     ratings=Counter(best_of(b1) for b1 in [0,8,20,21,26])
     i=next(q for q in pp if ratings[q]==max(ratings.values()))
    for alt,f in zip(['seq','first2','tree2','linear2','day2'],[22,26,21,20,8]):
     if run==alt:i=best_of(f)
   assert i==v['daily'][di][6],(name,tag,di,i,v['daily'][di][6])
   if i>=0:assert v['selected'][di]==[u[i],j[i],sale]
   else:assert v['selected'][di]==[-1,-1,-1]
   totals['days']+=1;totals['signals']+=int(i>=0)
  if tag in a['quarters']:
   for q in a['quarters'][tag]:
    assert q['last']<q['start']
    day=a['days'].index(q['start']);end=a['days'].index(q['end'])
    assert all(t==q['plan'] for t in v['plan'][day:end+1])
    totals['quarterPlans']+=1
 totals.update(dict(pool=len(ix),sameTime=sum(v['n'] for v in a['details'].values()),gates=len(word)*45,pairs=main['pairs'][name]['n']))
 print(name,dict(totals),flush=True)
 return dict(totals)
if __name__=='__main__':
 assert __debug__
 n=folds()
 r=[check_picks(m) for m in range(3)]
 save(pub/'verify.json',dict(ok=True,checkedRows=n,periods=32,models=r))
