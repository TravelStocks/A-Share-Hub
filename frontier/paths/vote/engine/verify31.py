"""Independent calculation from first-event timestamps and probabilities, no winner tables or submitted orders."""
from fit30 import *
from collections import Counter
from functools import lru_cache
from pathlib import Path
r30=Path(__file__).resolve().parent.parent/'round30';work=Path(__file__).resolve().parent/'build';pub=work.parent/'release'
families=['raw','stable','anti','three','floor','spread']
def verify(m):
 who=names[m];book=get(pub/f'{who}.json')
 a=book['accounts'];ref=a['reference'];old=get(r27/'release'/f'{who}.json')['accounts']['joint']
 for col in ['daily','orders','reviews','weekly']:np.testing.assert_array_equal(ref[col],old[col])
 np.testing.assert_allclose(ref['scenario'][:12],old['scenario'],atol=1.e-12)
 v=get(r27/'release'/'intraday.json');bits=np.array(v['passes'][who]);del v
 z,x=data();ix=np.flatnonzero(allowed(m,z,x)[0][:,0])
 np.testing.assert_array_equal(ix,np.load(old25/'build'/f'policy{m}.npz')['ix'])
 d,k,j,age=z[ix].T;loc=np.searchsorted(d*45+k,np.arange(T*45+1))
 t=np.load(r30/'build'/'fc.npz');q=t['ix'][ix];init=t['src'][q];birth=x[init,fields.index('firstAbove')].astype('i')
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
 env=bars();pct=market()[:,:,0]
 def cycle(day,t):
  all0,f0,f1,f2,f3=env[day,t]
  before=max(0,t-3)
  own=(f0[0]>=5 and f0[1]>0 and f0[3]>0) if m==0 else (f1[0]>=5 and f1[1]>0 and f2[0]>=2 and f2[6]<=.2) if m==1 else (f3[0]>=5 and f3[3]>0 and all0[5]>=.50)
  return list(map(int,[pct[day,t]>=.5,f0[0]>=5 and f0[1]>0 and f0[3]>0,pct[day,t]>=pct[day,before] and f0[0]>=5 and f0[1]>env[day,before,1,1],own]))
 for key,groups in book['packets'].items():
  bank=book['banks'][key];lo,hi=(start,T) if key=='full' else (bank['hi'],bank['end'])
  if key!='full':assert bank['trainEnd']<date(lo)
  for family,arr in groups.items():
   members=[bank['members'][str(v)] for v in bank['lists'][family]]
   assert len(set(x1['path'] for x1 in members))==len(members)
   if family!='raw':
    assert all(row['passed'] and row['omit'][1][0]>0 for row in members)
   for di in range(lo-start,hi-start):
    signals=[]
    for place,row in enumerate(members):
     tm,g,b,sale,r0,maxage,sz,cap,stop=row['plan']
     i=nominate(di,tm,g,sale,b,sz)
     if i>=0:signals.append([int(k[i]),place,int(j[i]),int(sale if sale<4 else target[i,base(g)]),int(i)])
    assert sorted(signals)==arr.get(str(di),[]),(key,family,di)
    count['individual']+=len(signals)
    count['proposals']+=len(members)
 for tag,acct in a.items():
  for di,p in enumerate(acct['plan']):
   settings=next((t for t in acct['settings'] if t['begin']<=di<t['end']),None)
   tm,g,b,sale,r0,maxage,sz,cap,stop=p
   i=-1
   if not settings or settings.get('fallback'):
    i=nominate(di,tm,g,sale,b,sz)
    if settings and settings.get('fallback'):assert p==ref['plan'][di]
   elif settings['plan'] is None:assert sz==0
   else:
    h,n,required,lag,mn,mx,cold,hot,limit,pause=settings['plan']
    key=settings['key'];family=families[h]
    assert [limit,pause]==[cap,stop]
    bank=book['banks'][key]
    if key!='full':assert bank['hi']<=di+start
    if tag.startswith('o_') and di+start>=qs[8]:
     r2=book['choices']['a'+key]['leaders'][tag[2:]]['winner']
     assert settings['plan']==r2['plan']
    arr=book['packets'][key][family].get(str(di),[])
    a0=[r for r in arr if r[1]<n];expect=acct['signals'][di]
    high=0
    for t0 in sorted({r[0] for r in a0}):
     state=cycle(di+start,t0)
     if not mn<=sum(state)<=mx:continue
     prior=[r for r in a0 if r[0]<=t0];at=[r for r in prior if r[0]==t0]
     support=Counter(r[2] for r in prior if r[0]>=t0-lag)
     firstrow=min(at,key=lambda r:(-support[r[2]],r[1]))
     kk,ord0,j0,exit0,ix0=firstrow
     number=support[j0];high=max(high,number)
     if number<required:continue
     i=ix0
     assert expect==[ord0,number,sum(r[2]==j0 for r in at),len(prior),sum(state),t0,number,len(set(r[2] for r in prior))],(di,tag)
     chosen=bank['members'][str(bank['lists'][family][ord0])]
     assert p[:6]==chosen['plan'][:6] and sz==(hot if sum(state)>=2 else cold)
     assert acct['facts'][di][19:23]==state
     count['agreed']+=1
     break
    if i<0:assert expect[6]==high and expect[0]==-1
   assert i==acct['daily'][di][6],(tag,di,i,acct['daily'][di][6])
   count['days']+=1
   if i<0:
    assert acct['selected'][di]==[-1,-1,-1] and not acct['facts'][di]
    continue
   assert acct['selected'][di]==[k[i],j[i],sale if sale<4 else target[i,base(g)]]
   assert acct['facts'][di][0]==q[i] and d[i]==di+start
   count['nominations']+=1
  for r in acct['settings']:
   if r['key']!='full':assert book['banks'][r['key']]['trainEnd']<book['days'][r['begin']]
   count['segments']+=1
 print(who,dict(count),flush=True)
 return dict(count)
if __name__=='__main__':
 assert __debug__
 results=[verify(m) for m in range(3)]
 save(pub/'verify.json',dict(ok=True,models=results))
