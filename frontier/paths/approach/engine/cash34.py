"""Hold clock, rank, exit, size and universe fixed apart from yesterday's amount floor."""
from screen34 import *
from collections import Counter
def run():
 args=raw34();s,ex=engine34();tape=s[1];mt=market34();tic=time.time();z,x=records()
 bands=[4e7,8e7,16e7];counts=np.zeros((3,3,10),'i')
 days=np.zeros((3,3,10,T),'i');winners=np.full((3,3,10,T),-1,'i')
 events=[];offsets=[0];case=[];seen0=0
 jcase=int(np.where(np.array(codes)=='000070')[0][0])
 for d in range(start,T):
  rows,feats=day34(tape[d],d,d+offset,*args,mt[d],45,4e7)
  idx=np.lexsort((rows[:,2],rows[:,1]));rows=rows[idx];feats=feats[idx]
  amt=args[4][d+offset-1,rows[:,2]]
  left,right=np.searchsorted(z[:,0],[d,d+1])
  np.testing.assert_array_equal(z[left:right],rows[amt>=8e7])
  np.testing.assert_array_equal(x[left:right],feats[amt>=8e7]);seen0+=right-left
  events.append(rows)
  for m in range(3):
   mask=flags34(rows,m)
   for mode in range(10):
    eligible=(mask&(1<<mode))>0
    for g,mincash in enumerate(bands):
     ids=np.flatnonzero(eligible&(amt>=mincash));counts[m,g,mode]+=len(ids)
     if not len(ids):continue
     days[m,g,mode,d]=1
     first=ids[rows[ids,1]==rows[ids[0],1]]
     best=first[np.argmax(feats[first,28])];winners[m,g,mode,d]=offsets[-1]+best
     if date(d)=='2024-01-22' and m==2 and g==0:
      for i in ids[rows[ids,2]==jcase]:
       k=int(rows[i,1]);case.append(dict(mode=mode,k=k,winner=best==i,price=float(round(float(feats[i,0]),2)),amount=round(float(amt[i]),2),nextOpen=float(tape[d,jcase,k+1,0])/100.,first=times[rows[best,1]],leader=code(rows[best,2]),amountRank=int(1+(amt[first]>amt[i]).sum()) if k==rows[best,1] else None))
  offsets.append(offsets[-1]+len(rows))
  if (d-start)%200==0:print(d,offsets[-1],round(time.time()-tic,1),flush=True)
 events=np.vstack(events);s=list(s);s[0]=events;s[9]=np.zeros(len(events),'i1');s[11]=np.arange(len(events),dtype='i');s[12]=events[:,1,None].astype('i1');s=tuple(s)
 for v in case:v['winner']=bool(v['winner'])
 summary=dict(prior=int(seen0),bands=bands,models={},case=case)
 plan=np.tile(np.array(daily34([6,1,1,45]),'i'),(T,1))
 for m,who in enumerate(names):
  sel=np.load(work/f'sel{m}.npy');ref=winners[m,1]
  results=[]
  for mode in range(10):
   key=np.ravel_multi_index((mode,0,0,6),(10,12,9,14))
   a0=sel[key,start:];b0=ref[mode,start:]
   assert np.array_equal(a0>=0,b0>=0)
   np.testing.assert_array_equal(z[a0[a0>=0]],events[b0[b0>=0]])
   group=[]
   for g in range(3):
    a=winners[m,g,mode];v=simulate(plan,a,s,ex,detail=True)
    group.append(dict(n=int(counts[m,g,mode]),signals=int(days[m,g,mode].sum()),entries=int((v[3][:,5]==1).sum()),added=int(((a>=0)&(ref[mode]<0)).sum()),removed=int(((a<0)&(ref[mode]>=0)).sum()),changed=int(((a>=0)&(ref[mode]>=0)&(a!=ref[mode])).sum()),result=metrics26(v)))
   results.append(group)
  summary['models'][who]=results
 save(pub/'liquidity.json',summary)
 print(seen0,len(events),case,flush=True)
if __name__=='__main__':run()
