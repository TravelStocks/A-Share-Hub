from books13 import *
scenes=[0,10,11,3,12]
def choices(pools,exits0,sizes0,bands0=[3]):
 return np.array(list(itertools.product(pools,[0],bands0,exits0,sizes0)),dtype='i')
def history(m,data):
 tic=time.time()
 # In the retrospective screen only, identical candidate paths are a single experiment.
 paths=data[0][:len(grid),start:];enough=np.count_nonzero(paths>=0,axis=1)>=72
 _,ix=np.unique(paths[enough],axis=0,return_index=True)
 poolx=np.flatnonzero(enough)[np.sort(ix)]
 v=choices(poolx,range(8),[0,2,4,6,8,9],[1,3])
 print(names[m],'retrospective',len(v),flush=True)
 normal=batch(start,T,v,0,data);ok=(normal[:,6]>=72)&(normal[:,2]>=-.04)
 def pack(rows):
  if len(rows)==0:return None
  return dict(rule=v0[rows[0]].tolist(),stats=[stats(item) for item in a[rows[0]]])
 nall=len(v)
 v0=v[ok]
 a=[normal[ok]]
 for k in scenes[1:]:
  a.append(batch(start,T,v0,k,data))
  print(names[m],k,len(v0),round(time.time()-tic,1),flush=True)
 a=np.stack(a,axis=1)
 robust=((a[:,:,6]>=72)&(a[:,:,2]>=-.04)).all(axis=1)
 floor=a[:,:,1].min(axis=1)
 def top(mask,x):
  rows=np.flatnonzero(mask)
  return pack(rows[np.argsort(-x[rows],kind='stable')])
 ans=dict(n=nall,books=len(poolx),qualified=int(ok.sum()),joint=int((a[:,0,1]>=.018).sum()),allQualified=int(robust.sum()),allJoint=int((robust&(floor>=.018)).sum()),
   high=top(np.ones(len(a),bool),a[:,0,1]),steady=top(robust,floor),
   cautious=top(robust&(v0[:,4]<=4)&(a[:,:,4].min(axis=1)>=-.20),floor),
   later=top(robust&np.array([min(windows[grid[p][-1]])>=5 for p in v0[:,0]]),floor))
 for tag in ('high','steady','cautious','later'):
  row=ans[tag];print(names[m],tag,row['rule'],[(round(x['ret']*100,4),round(x['dd']*100,4)) for x in row['stats']],flush=True)
 save(work/(names[m]+'-hist.json'),ans)
def rolling(m,data):
 tic=time.time()
 # Subset fixed independently of full-period counts, returns and path duplication.
 pp=[i for i,(p,f,c,a,u) in enumerate(grid) if p in [0,1,4] and f in [0,2] and c in [0,2,4] and a in [0,1,3,5] and u in [0,2,4,6,9,11,12,14,17]]
 v=choices(pp,[0,1,4,5],[2,4,6]);assert len(v)==7776
 times0=np.array([grid[p][-1] for p in v[:,0]])
 fixed=(v[:,4]==2)&(v[:,3]==5)
 core=fixed&np.array([grid[p][:4]==(4,0,0,0) for p in v[:,0]])
 poolmask=dict(rotate=np.ones(len(v),bool),locked=times0==0,late=np.isin(times0,[6,9,11,14]),constant=fixed,clock=core)
 paths={t:[] for t in poolmask}
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  a=np.stack([batch(lo,h,v,k,data) for k in scenes],axis=1)
  r=a[:,:,1];risk=a[:,:,2]
  good=(a[:,0,6]>=22)&(a[:,:,6].min(axis=1)>=15)&(risk.min(axis=1)>=-.04)
  value=.5*r.min(axis=1)+.5*r.mean(axis=1)+.15*risk.mean(axis=1)+.025*a[:,:,4].min(axis=1)
  for tag,mask in poolmask.items():
   eligible=np.flatnonzero(good&mask)
   z=eligible[np.argmax(value[eligible])] if len(eligible) else -1
   rule=v[z].tolist() if z>=0 else [-1,0,3,5,2]
   paths[tag].append(dict(start=asday(h),end=asday(end-1),cutoff=asday(h-1),begin=asday(lo),grid=int(mask.sum()),eligible=len(eligible),
    score=float(value[z]) if z>=0 else None,rule=rule))
  print(names[m],'forward',asday(h),round(time.time()-tic,1),flush=True)
 save(work/(names[m]+'-roll.json'),paths)
if __name__=='__main__':
 for x in sys.argv[2:]:
  m=int(x)
  if sys.argv[1] in ('all','forward'):rolling(m,inputs13(m))
  if sys.argv[1] in ('all','history'):history(m,inputs13(m))
