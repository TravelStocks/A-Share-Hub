"""Rules independently nominate one stock per session. A vote is counted only at or after its timestamp."""
from pool31 import *
from research26 import inbound
kinds=['raw','stable','anti','three','floor','spread']
labels31=['原收益领先','综合稳健','盈利分散','去前三优先','成交压力优先','减少重叠']
threshold=.65
N=12
def different(picks,lo,hi,p,rows,order):
 # Compare stock and day, including days with different times of choice.
 out=[];accepted=[];seen=set()
 for i in order:
  ix=picks[i,lo:hi]
  sequence=set(zip(np.where(ix>=0)[0].tolist(),p[0][0][ix[ix>=0],2].tolist()))
  if rows[i]['path'] in seen:continue
  if all(len(a&sequence)<=threshold*len(a|sequence) for a in accepted):
   accepted.append(sequence);seen.add(rows[i]['path']);out.append(i)
  if len(out)==N:break
 return out
def shortlist(m,key,p):
 bank=get(file(m,key));rows=bank['rows']
 g=np.array([q['plan'] for q in rows],'i')
 # Only nominations before the decision date may count towards the overlap filter.
 pre=inbound(g[:,:4],*p[1:],bank['lo'])[0]
 def ranking(kind):
  if kind=='raw':return sorted(range(len(rows)),key=lambda i:-rows[i]['base'][0])
  def score(r):
   return r['omit'][1][0] if kind=='three' else r['stable'] if kind=='spread' else r[kind]
  return sorted([i for i,r in enumerate(rows) if r['passed']],key=lambda i:-score(rows[i]))
 selected={}
 for kind in kinds:
  order0=ranking(kind)
  if kind=='spread':order0=different(pre,bank['lo'],bank['hi'],p,rows,order0)
  ids=[];seen=set()
  for i in order0:
   if rows[i]['path'] in seen:continue
   ids.append(i);seen.add(rows[i]['path'])
   if len(ids)==N:break
  selected[kind]=ids
 unique=sorted(set(i for arr in selected.values() for i in arr))
 keep={str(i):rows[i] for i in unique}
 summary={k:v for k,v in bank.items() if k!='rows'}
 summary.update(members=keep,lists=selected)
 return summary
def panel(m,p):
 result={key:shortlist(m,key,p) for key,*_ in windows()}
 save(work/f'team{m}.json',result)
 return result
def market31(m):
 # The feedback cohort was fixed before the open. The observations are made after the signal bar.
 state=bars();old=state[:,:,1];allm=state[:,:,0];a=market()[:,:,0]
 flags0,extra0=flags(m,state,a)
 prior=np.maximum(0,np.arange(45)-3)
 broad=a>=.5
 repair=(old[:,:,0]>=5)&(old[:,:,1]>0)&(old[:,:,3]>0)
 rising=(a>=a[:,prior])&(old[:,:,1]>old[:,prior,1])&(old[:,:,0]>=5)
 own=extra0[:,:,0]>0
 score=broad.astype('i')+repair+rising+own
 assert score.min()>=0 and score.max()<=4
 data0=np.stack([score,broad,repair,rising,own,a,old[:,:,0],old[:,:,1],old[:,:,3],a-a[:,prior],old[:,:,1]-old[:,prior,1]],axis=2)
 return data0
def requests(bank,p):
 key=list(bank['members']);plans=np.array([v['plan'] for v in bank['members'].values()],'i')
 picks,sales=inbound(plans[:,:4],*p[1:],start23)
 ids={int(q):i for i,q in enumerate(key)}
 v={}
 for kind in kinds:
  sel=np.array([ids[i] for i in bank['lists'][kind]],'i')
  v[kind]=(plans[sel],picks[sel],sales[sel])
 return v
@njit(cache=True)
def vote(z,plans,picks,sales,state,lo,hi,num,required,gap,minimum,maximum):
 # fact = leader ordinal, recent votes for chosen stock, same-bar votes for chosen stock,
 # number of rules that have already signalled, environment points, time, largest support seen, count of stocks
 fact=np.full((T,8),-1,'i');selected=np.full(T,-1,'i');exit0=np.zeros(T,'i')
 for d in range(lo,hi):
  n=min(len(plans),num)
  bestK=100;bestVotes=0;bestId=-1;bestSame=0;bestNum=0;bestStocks=0;maxSeen=0
  for i in range(n):
   a=picks[i,d]
   if a<0:continue
   k=z[a,1];j=z[a,2]
   if not minimum<=state[d,k,0]<=maximum:continue
   count=0;same=0;prior=0;stocks=0
   for r in range(n):
    b=picks[r,d]
    if b<0 or z[b,1]>k:continue
    prior+=1
    new=True
    for t in range(r):
     c=picks[t,d]
     if c>=0 and z[c,1]<=k and z[c,2]==z[b,2]:new=False;break
    if new:stocks+=1
    if z[b,2]==j and z[b,1]>=k-gap:
     count+=1
     if z[b,1]==k:same+=1
   maxSeen=max(maxSeen,count)
   if count<required:continue
   if k<bestK or (k==bestK and count>bestVotes):
    bestK=k;bestVotes=count;bestId=i;bestSame=same;bestNum=prior;bestStocks=stocks
  if bestId>=0:
   selected[d]=picks[bestId,d];exit0[d]=sales[bestId,d]
   fact[d,0]=bestId;fact[d,1]=bestVotes;fact[d,2]=bestSame
   fact[d,3]=bestNum;fact[d,4]=int(state[d,bestK,0]);fact[d,5]=bestK
   # Nothing later than the triggering timestamp is exposed at the decision.
   fact[d,6]=bestVotes;fact[d,7]=bestStocks
  else:fact[d,6]=maxSeen
 return selected,exit0,fact
def order31(plans,raw,sz,cap,stop,lo,hi):
 sel,sales,fact=raw
 z=np.tile(np.array([0,0,0,0,0,5,0,2,300],'i'),(T,1));cut=fact[:,0]>=0
 if len(plans):
  z[lo:hi]=plans[0];z[cut]=plans[fact[cut,0]]
  z[lo:hi,6]=sz;z[lo:hi,7]=cap;z[lo:hi,8]=stop
 src=np.zeros((1,T,5),'i');src[0,:,3]=sales
 cfg=np.zeros((T,7),'i');cfg[:,1]=z[:,7];cfg[:,2:4]=-1;cfg[:,5]=z[:,6];cfg[:,6]=z[:,8];cfg[z[:,6]==0,0]=-1
 protect=np.zeros((1,8),'i');protect[0,5]=1
 return z,(cfg,protect,src,sel[None,:].copy()),fact.copy()
if __name__=='__main__':
 engine=execution()
 for m in range(3):
  if (work/f'team{m}.json').exists():continue
  p,a=bundle30(m,engine)
  assert all(file(m,key).exists() for key,*_ in windows()),names[m]
  outcome=panel(m,p)
  print(names[m],{key:len(b['lists']['spread']) for key,b in outcome.items()},flush=True)
  del p,a;gc.collect()
