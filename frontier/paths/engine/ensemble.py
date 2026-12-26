"""Consensus is established at a single completed bar. No vote is pulled from a later time."""
from engine import *
def make(m,k=2):
 key=names[m];inp=data();picks=inp[1];gates=inp[2]
 plans=np.full((T,9),-1,np.int32);votes=np.zeros((T,3),np.int32)
 decisions=[]
 for yr in (2024,2025,2026):
  first=int(ds.searchsorted(str(yr)));last=int(ds.searchsorted(str(yr+1)))
  z=np.load(out/(key+str(yr-1)+'-fit.npz'));v=z['grid'];score=z['score']
  ix=np.argsort(-score,kind='stable')
  ids=[];seen=set()
  # One vote per shape and time. The four remaining scoring families cannot accumulate duplicate votes.
  for r in ix:
   if not np.isfinite(score[r]):break
   u,_,b,p,q,s,e,exit_,sz=v[r]
   if (u,p) in seen:continue
   ids.append(r);seen.add((u,p))
   if len(seen)==24:break
  decisions.append(dict(year=yr,asof=str(ds[first-1].date()),experts=[dict(rule=v[r].tolist(),score=float(score[r]),index=int(r)) for r in ids]))
  for d in range(first,last):
   for u in range(4):
    ballot={}
    for r in ids:
     t,_,b,p,q,s,e,exit_,sz=v[r]
     if t!=u or not gates[d,u,e]:continue
     row=picks[d,u,m,b,p,q,s]
     if row>=0:ballot.setdefault(int(row),[]).append(r)
    if not ballot:continue
    row=max(ballot,key=lambda key:len(ballot[key]));w=ballot[row]
    if len(w)<k:continue
    plans[d]=v[w[0]];votes[d]=[row,len(w),len(ballot)]
    break
 return plans,votes,decisions
def main():
 for m,key in enumerate(names):
  for n in [2,3]:
   v,votes,dec=make(m,n);code=key+'-vote'+str(n)
   np.savez(out/code,plans=v,votes=votes)
   if n==2:(out/(key+'-voters.json')).write_text(json.dumps(dec,indent=2),encoding='utf8')
   results=[metrics(run(start,T,v,mode,True,*data())[0]) for mode in range(5)]
   print(key,n,(votes[start:,1]>0).sum(),'trades',results[0]['trades'],'ret',np.round([v['ret'] for v in results],5),'dd',round(results[0]['dd'],5),'MDD',round(results[0]['mdd'],5),flush=True)
if __name__=='__main__':main()
