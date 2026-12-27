"""Quarterly rule bank. Each record contains evaluation only for the strictly earlier period.
Selection cannot read trades from the quarter in which the rule will be used."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round30'))
from pick30 import *
from export29 import cases29
from collections import defaultdict
root=Path(__file__).resolve().parent
work=root/'build';pub=root/'release';r30=root.parent/'round30'
axes=[[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,17,18,19,21,25],list(range(44)),[0,2,3,4,5,6,7,8,10,11,14,15,18,21,22,24,26,28,29,31],[0,1,2,3,4],[0,1,6],[45]]
def windows():
 for lo,hi in zip(qs[4:-1],qs[5:]):
  yield 'Q'+str(lo),int(max(start23,lo-360)),int(lo),int(hi)
 yield 'front',start,anchor,T
 yield 'full',start,T,T
def file(m,key):return work/f'bank{m}-{key}.json'
def path31(row):
 return np.tile(np.asarray(row,'i'),(T,1))
def contributions(orders):
 acc={};result=[]
 for row in orders:
  d,j,side=int(row[0]),int(row[2]),int(row[3])
  if not side:acc[d]=[j,row[14],-(row[5]*row[6]+row[7])]
  else:
   start0=int(row[10]);q=acc[start0];assert q[0]==j
   q[2]+=row[5]*row[6]-row[7]
   if row[9]==2:result.append((start0,float(q[2]/q[1]),j))
 return sorted(result,key=lambda v:-v[1])
def scorecard(v):
 y=v[0];wr=v[1]
 return [float(y[1]),float(y[2]),float(y[4]),int(y[6]),float(y[8]),float(y[3]),float(y[5]),float(min(t.mean() for t in np.array_split(wr,3))),float((wr.sum()-np.sort(wr)[-3:].sum())/(len(wr)-3))]
def replay(m,p,ex,raw,lo,hi,expected=None):
 z=path31(raw);req=assemble27(z,p)
 v=sim27(z,p,ex,0,True,lo,hi,req)
 moves=contributions(v[4]);assert len(moves)==v[0][6]
 base=scorecard(v)
 if expected is not None:np.testing.assert_allclose(base[:4],expected[:4],atol=1.e-11)
 # A winner chosen ex post may be removed only inside the training window.
 removed=[]
 winners=[b for b in moves if b[1]>0][:3]
 for n in (1,3):
  order=[a.copy() for a in req]
  for d,ret,j in winners[:n]:
   assert lo<=d<hi and p[0][0][order[3][0,d],2]==j
   order[3][0,d]=-1
  removed.append(scorecard(sim27(z,p,ex,0,False,lo,hi,order)))
 stress=[scorecard(sim27(z,p,ex,k,False,lo,hi,req)) for k in (10,11,3,12,2,6,1)]
 mats=np.array([base]+stress)
 floor=float(mats[:,0].min());peak=float(mats[:,2].min())
 worstDD=float(mats[:,1].min())
 stable=.12*base[0]+.23*floor+.20*removed[0][0]+.25*removed[1][0]+.12*base[7]+.08*base[8]+.045*worstDD+.01*peak-.02*base[4]
 anti=.35*removed[1][0]+.20*removed[0][0]+.20*base[7]+.25*floor+.01*peak
 accepted=bool(worstDD>=-.03 and mats[:,3].min()>=max(6,round(.04*(hi-lo))))
 return dict(plan=list(map(int,raw)),base=base,omit=removed,winners=[[int(a),int(j),q] for a,q,j in winners],
  path=hsh(v[4]),floor=floor,worstDD=worstDD,peak=peak,stable=stable,anti=anti,accepted=accepted,stress=stress)
def bank(m,p,ex,grid0,q,pr,key,lo,hi,end):
 tic=time.time()
 cut=(48 if key=='front' else 72 if key=='full' else max(12,round(.08*(hi-lo))))
 dyn=baseline(m)[0]
 u=np.vstack([trial(lo,hi,q[k:k+45000],pr,p[0],ex,dyn,np.array([0],'i'))[:,0] for k in range(0,len(q),45000)])
 ok=(u[:,3]>=cut)&(u[:,1]>=-.03)
 # Walk-forward scores have no final-period participation or win-rate information.
 eligible=np.flatnonzero(ok)
 assert len(eligible)>100
 blend=.18*u[:,0]+.47*u[:,8]+.35*u[:,9]+.045*u[:,1]+.009*u[:,2]-.03*u[:,4]
 selected=[]
 for attr in [u[:,0],blend,u[:,9],u[:,8],u[:,0]+.34*u[:,1]+.03*u[:,2]]:
  selected.extend(eligible[np.argsort(-attr[eligible],kind='stable')[:220]])
 for axis in [0,1,2,3,4]:
  for c in np.unique(grid0[:,axis]):
   ids=eligible[grid0[eligible,axis]==c]
   selected.extend(ids[np.argsort(-blend[ids],kind='stable')[:5]])
 # Equivalent nomination schedules may use different filters. Deduplicate strictly in-sample.
 seen=set();kept=[]
 for i in selected:
  k=q[i,0];valid=pr[0][k,lo:hi]>=0
  code0=(int(q[i,1]),pr[0][k,lo:hi].tobytes(),pr[1][k,lo:hi][valid].tobytes())
  if code0 not in seen:seen.add(code0);kept.append(i)
 # Inspect at most 500 distinct schedules, distributed across criteria and axes.
 if len(kept)>500:
  rng=np.random.default_rng(31000+m);kept=kept[:100]+sorted(rng.choice(kept[100:],400,replace=False).tolist())
 rows=[replay(m,p,ex,grid0[i],lo,hi,u[i]) for i in kept]
 for row in rows:row['passed']=bool(row['accepted'] and row['omit'][1][0]>0 and row['omit'][1][1]>=-.03)
 record=dict(key=key,lo=lo,hi=hi,end=end,trainStart=date(lo),trainEnd=date(hi-1),testStart=date(hi) if hi<T else None,testEnd=date(end-1) if hi<T else None,
  n=len(grid0),cut=cut,eligible=len(eligible),short=len(rows),paths=len(set(row['path'] for row in rows)),screened=sum(x['accepted'] for x in rows),survive=sum(x['passed'] for x in rows),rows=rows)
 assert np.isclose(max(row['base'][0] for row in rows),u[eligible,0].max())
 save(file(m,key),record)
 print(names[m],key,len(grid0),len(rows),record['paths'],record['survive'],round(record['rows'][0]['base'][0]*100,3),round(time.time()-tic,1),flush=True)
def generate():
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle30(m,engine);check(m,p,ex)
  g=grid(axes);q,pr=prepare_grid(g,p)
  print(names[m],len(g),pr[0].shape,flush=True)
  for spec in windows():
   if not file(m,spec[0]).exists():bank(m,p,ex,g,q,pr,*spec)
  del p,a,g,q,pr;gc.collect()
if __name__=='__main__':generate()
