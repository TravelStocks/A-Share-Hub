"""Independent calculation from first-event timestamps and probabilities, no winner tables or submitted orders."""
from fit30 import *
from collections import Counter
from functools import lru_cache
def check_inputs():
 t=np.load(work/'fc.npz');z,x=data();src=t['src'];y=np.load(work/'observed.npz')['y']
 keys=z[:,0].astype('i8')*10000+z[:,2];index=t['ix'];pred=t['pred']
 np.testing.assert_array_equal(src,np.sort(np.unique(keys,return_index=True)[1]))
 assert np.array_equal(keys[src[index]],keys) and np.all(src[index]<=np.arange(len(keys)))
 np.testing.assert_allclose(y[:,0],np.load(work/'gapcheck.npz')['gapCent'],equal_nan=True,rtol=0,atol=1.e-11)
 fit=get(pub/'fit.json');d,k,j,_=z[src].T
 prior=t['prior'];edges=buckets
 for n,(q,lo,hi) in enumerate(zip(fit['folds'],qs[:-1],qs[1:],strict=True)):
  assert q['start']==date(lo) and q['end']==date(hi-1)
  for h,task in enumerate(q['models']):
   use=(d>=max(21,lo-484))&(d+7<lo)&np.isfinite(y[:,h])
   te=(d>=lo)&(d<hi)
   assert task['train']==hsh(src[use]) and task['forecast']==hsh(pred[te,h])
   assert task['mature']==date(d[use].max()+7)<q['start'] and task['number']==int(use.sum())
   for b,(l,r) in enumerate(zip(edges[:-1],edges[1:])):
    g=use&(k>=l)&(k<r)
    expected=y[g,h].mean() if g.any() else -1
    assert abs(expected-task['prior'][b])<1.e-12 and (prior[te&(k>=l)&(k<r),h]==np.float32(expected)).all()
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
 t=np.load(work/'fc.npz');q=t['ix'][ix];init=t['src'][q];birth=x[init,fields.index('firstAbove')].astype('i')
 tick=z[init,1];first=tick==k;true=k==birth;two=k-tick<=2
 scores=t['pred'][q];f=t['prior'][q];g0,l,u0,c0,o,v=scores.T;G,L,U,C,O,V=f.T
 weak=np.load(r29/'build/input.npz')['pred'][q,2]
 before=get(r29/'release/priors.json');wprior=np.asarray(before['priors'],'f')[np.maximum(0,np.digitize(d,qs)-1),np.digitize(tick,before['edges'])-1,2]
 good=weak<=wprior
 assert (birth<=tick).all() and (tick<=k).all()
 u=np.load(old25/'build'/'alpha.npz')
 orig=u['prior'][d*45+k];lin,tree,_=u['pred'][ix].transpose(1,0,2);blend=.36*lin+.64*tree
 val=np.stack([blend-i*np.abs(lin-tree)+orig for i in [0.,.5,1.,1.5]]+[np.load(r28/'build'/'clock.npy',mmap_mode='r')[ix,2]+orig],1)
 adj=val/np.sqrt(np.array([1.,1.,1.,2.],'f'))
 target=adj.argmax(2);rank=np.concatenate([val,adj.max(2,keepdims=True)],axis=2)
 allow=np.ones(len(d),bool)
 tail=l<=L;positive=g0>=G;strong=c0>=C;total=c0+g0+o;gain=total>C+G+O
 gates=np.broadcast_to(allow,(44,len(d))).copy()
 gates[4:24]=[tail,positive,u0-l>=U-L,v>=V,strong&positive,strong|positive,g0>=-.0025,l<=.10,l<=.2,l<=.3,g0+o>=0,total>0,gain,g0>=-.0075,strong,good&tail,good|tail,good&positive,u0*2>=l,u0+l<=U+L]
 gates[32:40]=[positive,tail,first&tail,first&positive,first&gain,~first&tail,~first&positive,~first&gain]
 gates[43]=good&(l<=.30)
 special={24:g0,25:-l,26:v,27:total,28:u0-l,40:o,41:c0,42:u0}
 extra={29:(g0-G),30:total-(C+G+O),31:.03*(L-l).astype('d')}
 def base(t):return t if t<=3 else int(t in [32,33])
 mo=bars()[d,k,1];hot=(mo[:,0]>=5)&(mo[:,1]>0)&(mo[:,3]>0);wide=market()[d,k,0]>=.50;votes=hot.astype(int)+wide+tail
 cond=[tail,positive,gates[7],gain,gates[12],gates[17],good,gates[19],gates[20],gates[6],hot,wide,votes>=2,votes>=3,votes>=1,hot&wide,gates[21],gates[14],strong,gates[13],allow]
 for i0,item in enumerate(ref['daily']):
  i=int(item[6])
  assert book['passes'][i0]==([int(c[i]) for c in cond] if i>=0 else [])
 @lru_cache(None)
 def win(at,g,s):
  lo,hi=loc[at:at+2];a1=base(g)
  ids=lo+np.flatnonzero(gates[g,lo:hi]&(rank[lo:hi,a1,s]>0))
  if not len(ids):return -1
  v=special[g][ids] if g in special else rank[ids,a1,s].astype('d')
  if g in extra:v=v+extra[g][ids]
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
   if tag in meta['reference'] or tag in meta['alloc'] or tag.startswith('post'):
    original=ref['plan'][di];xid=int(ref['daily'][di][6]);row=None
    if tag in meta['reference']:row=[int(tag.lstrip('cutrim')),0 if tag.startswith('cut') else -1,0,0,0]
    elif tag in meta['alloc']:
     dt=book['days'][di];row=next((p1['methods'][tag]['plan'] for p1 in book['risk']['periods'] if p1['start']<=dt<=p1['end']),None)
    else:row=book['risk']['post'][tag[4:]]['plan']
    expected=original[6];targetid=xid
    if row and xid>=0:
     expected=(row[2] or expected) if cond[row[0]][xid] else (row[1] if row[1]>=0 else max(1,expected//2))
     if expected==0:targetid=-1
    assert expected==sz and i==targetid and p[:6]==original[:6],(tag,di,i,targetid,sz,expected)
    assert p[7:]==(row[3:] if row and row[3] else original[7:])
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
 save(pub/'verify.json',dict(ok=True,inputs=n,folds=96,models=q))
