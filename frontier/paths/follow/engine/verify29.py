"""Independent calculation from first-event timestamps and probabilities, no winner tables or submitted orders."""
from fit29 import *
from collections import Counter
from functools import lru_cache
def check_inputs():
 t=np.load(work/'input.npz');z,x=data();src=t['src'];y=np.load(work/'labels.npy')
 keys=z[:,0].astype('i8')*10000+z[:,2];index=t['ix'];pred=t['pred']
 np.testing.assert_array_equal(src,np.sort(np.unique(keys,return_index=True)[1]))
 assert np.array_equal(keys[src[index]],keys) and np.all(src[index]<=np.arange(len(keys)))
 assert get(pub/'labels_audit.json')['sha256']==hsh(y)
 fit=get(pub/'fit.json');d,k,j,_=z[src].T
 prior=get(pub/'priors.json');edges=prior['edges']
 for n,(q,lo,hi) in enumerate(zip(fit['folds'],qs[:-1],qs[1:],strict=True)):
  assert q['start']==date(lo) and q['end']==date(hi-1)
  for h,task in enumerate(q['models']):
   use=(d>=max(21,lo-484))&(d+7<lo)&(y[:,h+2]>=0)
   te=(d>=lo)&(d<hi)&((k<=36)|(h!=3))
   assert task['train']==hsh(src[use]) and task['forecast']==hsh(pred[te,h])
   assert task['mature']==date(d[use].max()+7)<q['start'] and task['number']==int(use.sum())
   for b,(l,r) in enumerate(zip(edges[:-1],edges[1:])):
    g=use&(k>=l)&(k<r)
    expected=y[g,2+h].mean() if g.any() else -1
    assert abs(expected-prior['priors'][n][b][h])<1.e-12
 assert np.isfinite(pred[d>=start23,:3]).all()
 return len(src)
def verify(m):
 who=names[m];book=get(pub/f'{who}.json');meta=get(pub/'summary.json')
 a=book['accounts'];ref=a['reference'];old=get(r27/'release'/f'{who}.json')['accounts']['joint']
 for col in ['daily','orders','reviews','weekly']:np.testing.assert_array_equal(ref[col],old[col])
 np.testing.assert_allclose(ref['scenario'][:12],old['scenario'],atol=1.e-12)
 v=get(r27/'release'/'intraday.json');bits=np.array(v['passes'][who]);del v
 z,x=data();ix=np.flatnonzero(allowed(m,z,x)[0][:,0])
 np.testing.assert_array_equal(ix,np.load(old25/'build'/f'policy{m}.npz')['ix'])
 d,k,j,age=z[ix].T;loc=np.searchsorted(d*45+k,np.arange(T*45+1))
 t=np.load(work/'input.npz');q=t['ix'][ix];init=t['src'][q];birth=x[init,fields.index('firstAbove')].astype('i')
 tick=z[init,1];first=tick==k;true=k==birth;two=k-tick<=2
 scores=t['pred'][q];h,r,w,n=scores.T
 f=get(pub/'priors.json')
 pre=np.asarray(f['priors'],'f')[np.maximum(0,np.digitize(d,qs)-1),np.digitize(tick,f['edges'])-1]
 edge=r-w;diff=edge-(pre[:,1]-pre[:,2])
 assert (birth<=tick).all() and (tick<=k).all()
 u=np.load(old25/'build'/'alpha.npz')
 orig=u['prior'][d*45+k];lin,tree,_=u['pred'][ix].transpose(1,0,2);blend=.36*lin+.64*tree
 val=np.stack([blend-i*np.abs(lin-tree)+orig for i in [0.,.5,1.,1.5]]+[np.load(r28/'build'/'clock.npy',mmap_mode='r')[ix,2]+orig],1)
 adj=val/np.sqrt(np.array([1.,1.,1.,2.],'f'))
 target=adj.argmax(2);rank=np.concatenate([val,adj.max(2,keepdims=True)],axis=2)
 allow=np.ones(len(d),bool)
 H=h>=.5;R=r>=.3;W=w<=.4;N=n>=.4;E=edge>=-.1
 ordinary=[H,R,W,N,w<=pre[:,2],diff>=0,E,tick==birth]
 budget=[allow,*ordinary,*[w<=v for v in [.3,.35,.45,.5,.55,.6]],*[w-pre[:,2]<=x0 for x0 in [-.1,-.05,.05,.1]],diff>=.05,diff>=.1,ordinary[4]&ordinary[5],ordinary[4]|ordinary[5],r>=pre[:,1],n>=pre[:,3],first,~first,k>0,two,h>=pre[:,0],r>=.25,r>=.35,edge>=-.2,edge>=0,ordinary[4]&(n>=pre[:,3]),ordinary[4]&(h>=pre[:,0])]
 special={8:H,9:h>=.60,10:R,11:W,12:N,13:E,14:edge>0,15:H&R,19:np.isfinite(n),24:E,25:W,26:H,28:H,29:N,30:E,32:R,33:W,34:N,35:H,36:r>=pre[:,1],37:w<=pre[:,2],38:diff>=0,42:H,43:N}
 def base(t):
  return t if t<=3 else 1 if t in [22,32,33,34,35] else 4 if t in [40,41] else 0
 def timegate(t):
  if t in [5,23,42,43]:return true
  if t in [6,24,25,26,27]:return two
  if t==7:return ~first
  if t<4 or t in [28,29,30,31]:return allow
  return first
 gates=np.stack([timegate(q1)&special.get(q1,allow) for q1 in range(44)])
 @lru_cache(None)
 def win(at,g,s):
  lo,hi=loc[at:at+2];a1=base(g)
  ids=lo+np.flatnonzero(gates[g,lo:hi]&(rank[lo:hi,a1,s]>0))
  if not len(ids):return -1
  if g in [16,17,18,19]:
   v=scores[ids,g-16]*(-1 if g==18 else 1)
  elif g in [20,23,31]:v=edge[ids]
  else:
   v=rank[ids,a1,s].astype('d')
   if g in [21,22,27,39,41]:v+=.02*(diff[ids] if g==39 else edge[ids]).astype('d')
  return ids[np.argmax(v)]
 @lru_cache(None)
 def nominate(di,tm,g,b,c,size):
  if not size:return -1
  for kk in searches[tm]:
   if bits[di,kk]&(1<<c):
    idx=win((start+di)*45+kk,g,b)
    if idx>=0:return idx
  return -1
 count=Counter()
 for tag,acct in a.items():
  for di,p in enumerate(acct['plan']):
   tm,g,b,sale,u,maxage,sz,cap,stop=p
   i=nominate(di,tm,g,sale,b,sz)
   if i>=0 and tag in meta['reference']:
    fail=not ordinary[int(tag[-1])][i];oldtag='reference' if tag[-2]=='0' else 'r4'
    assert i==a[oldtag]['daily'][di][6]
    expect=a[oldtag]['plan'][di][6]
    if fail and tag.startswith('cut'):i=-1
    if fail and tag.startswith('trim'):expect=max(1,expect//2)
    assert sz==expect
   if tag in meta['alloc'] or tag.startswith('post'):
    if tag in meta['alloc']:
     dt=book['days'][di];row=next((p1['methods'][tag]['plan'] for p1 in book['risk']['periods'] if p1['start']<=dt<=p1['end']),None)
    else:row=book['risk']['post'][tag[4:]]['plan']
    if row:
     assert row[1:]==p[4:]
     if i>=0 and not budget[row[0]][i]:i=-1
   assert i==acct['daily'][di][6],(tag,di,i,acct['daily'][di][6])
   count['days']+=1
   if i<0:
    assert acct['selected'][di]==[-1,-1,-1] and not acct['facts'][di]
    continue
   assert acct['selected'][di]==[k[i],j[i],sale if sale<4 else target[i,base(g)]]
   assert acct['facts'][di][0]==q[i] and d[i]==di+start
   count['nominations']+=1
  if tag in book['quarters']:
   for q0 in book['quarters'][tag]:
    lo=book['days'].index(q0['start']);hi=book['days'].index(q0['end'])
    assert q0['last']<q0['start'] and all(p==q0['plan'] for p in acct['plan'][lo:hi+1])
    count['quarterly']+=1
 for row in book['risk']['periods']:assert row['last']<row['start']
 print(who,dict(count),flush=True)
 return dict(count)
if __name__=='__main__':
 assert __debug__
 n=check_inputs();q=[verify(m) for m in range(3)]
 save(pub/'verify.json',dict(ok=True,inputs=n,folds=64,models=q))
