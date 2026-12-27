"""Paired presets, time-ordered quarterly optimization, and fixed historical searches."""
from screen34 import *
def gridwalk():
 use=np.isin(axes34[:,1],[0,1,2,3,5,8,10,11])&np.isin(axes34[:,2],[0,1,2,6,7,8])
 return np.array(list(product(np.where(use)[0],range(4),[0,1,6],[25,45,65])),'i')
def scorecard(q):
 a,w=q[0],q[1]
 return [float(a[1]),float(a[2]),float(a[4]),int(a[6]),float(a[8]),float(a[3]),float(a[5]),float(min(t.mean() for t in np.array_split(w,3))),float((w.sum()-np.sort(w)[-3:].sum())/(len(w)-3)),float(w[-52:].mean())]
def moves32(q):
 acc={};result=[]
 for row in q[4]:
  d,j,side=int(row[0]),int(row[2]),int(row[3])
  if not side:acc[d]=[j,row[14],-(row[5]*row[6]+row[7])]
  else:
   e=int(row[10]);v=acc[e];assert v[0]==j
   v[2]+=row[5]*row[6]-row[7]
   if row[9]==2:result.append((e,float(v[2]/v[1]),j))
 return sorted(result,key=lambda v:-v[1])
def remove34(sim,p,a,s,ex,lo,hi):
 moves=moves32(sim);top=[b for b in moves if b[1]>0][:3];by=defaultdict(float)
 for d,v,j in moves:by[j]+=v
 ids=sorted([j for j in by if by[j]>0],key=lambda j:-by[j])[:3]
 days=[d for d in range(lo,hi) if a[d]>=0 and s[0][a[d],2] in ids]
 sets=[[d for d,v,j in top[:1]],[d for d,v,j in top],days];omit=[]
 for skip in sets:
  b=a.copy();b[skip]=-1
  omit.append(scorecard(simulate(p,b,s,ex,lo=lo,hi=hi)))
 return dict(codeTop=ids,ids=[[int(d-lo) for d in group] for group in sets],winners=[[int(d-lo),j,v] for d,v,j in top],base=scorecard(sim),omit=omit)
def contest(a,s,lo,hi):
 trials=[];indices=np.flatnonzero(a[lo:hi]>=0)+lo
 k,j=s[0][a[indices],1:3].T
 b=s[1][indices,j,k+1];top=s[5][indices,j]
 for rejected in (b[:,3]/100.>=top-.001,b[:,1]/100.>=top-.001):
  other=a.copy();other[indices[rejected]]=-1;trials.append(other)
 return trials
def assess(row,sel,s,ex,lo,hi,deep=False):
 p,a=fixed34(row,sel)
 q=simulate(p,a,s,ex,detail=True,lo=lo,hi=hi)
 test=remove34(q,p,a,s,ex,lo,hi)
 cases=(list(scenes.values())+[17,18,19]) if deep else [0,10,11,3,2,6]
 stress=[test['base']]+[scorecard(simulate(p,a,s,ex,k,lo=lo,hi=hi)) for k in cases[1:]]
 friction=[scorecard(simulate(p,other,s,ex,lo=lo,hi=hi)) for other in contest(a,s,lo,hi)]
 v=np.array(stress+friction);r=test['base'];om=test['omit']
 worst=float(v[:,1].min());floor=float(v[:,0].min())
 value=.17*r[0]+.18*r[7]+.17*r[8]+.23*floor+.25*min(om[1][0],om[2][0])+.045*worst+.012*float(v[:,2].min())-.025*r[4]
 return dict(plan=daily34(row),value=value,worst=worst,floor=floor,minN=int(v[:,3].min()),stress=stress,queue=friction,**test)
def balanced(t):
 return .3*t[:,0]+.27*t[:,7]+.43*t[:,8]+.04*t[:,1]+.01*t[:,2]-.03*t[:,4]
def shortlist(x,v,eligible,n):
 use=np.flatnonzero(eligible)
 if not len(use):return []
 return use[np.argsort(-v[use],kind='stable')[:n]].tolist()
def walk(m,sel,s,ex):
 keys=gridwalk();modes0=axes34[keys[:,0],0]
 plans=[];tick=time.time()
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(lo-360,start23);cut=max(12,round(.08*(lo-pre)))
  temp=work/f'train{m}-{lo}.json'
  if temp.exists():plans.append(get(temp));continue
  available=((sel[:,pre:lo]>=0).sum(1)>=cut)[keys[:,0]]&(modes0!=8)
  t=np.zeros((len(keys),10));t[available]=sweep(keys[available],sel,pre,lo,s,ex,0);ok=(t[:,3]>=cut)&(t[:,1]>=-.03)
  assert ok.any()
  score=balanced(t)
  choices=set()
  for k in range(10):
   group=ok&(modes0==k)
   choices.update(shortlist(keys,score,group,9))
   choices.update(shortlist(keys,t[:,0],group,2))
  for f in (score,t[:,0],t[:,7],t[:,8]):choices.update(shortlist(keys,f,ok,12))
  checked={}
  for key in sorted(choices):
   r=assess(keys[key],sel,s,ex,pre,lo)
   np.testing.assert_allclose(r['base'],t[key],atol=1.e-11)
   checked[key]=r
  def safe(r):return bool(r['worst']>=-.03 and r['minN']>=max(6,cut*.6) and min(r['omit'][1][0],r['omit'][2][0],r['queue'][1][0])>0)
  stable=sorted([i for i in checked if safe(checked[i])],key=lambda k:-checked[k]['value'])
  record=dict(first=date(pre),last=date(lo-1),start=date(lo),end=date(hi-1),begin=int(lo-start),stop=int(hi-start),tested=int(available.sum()),cut=int(cut),eligible=int(ok.sum()),reviewed=len(checked),safe=len(stable),results={})
  def savekey(tag,key):
   if key is None:record['results'][tag]=None
   else:record['results'][tag]=checked[key]
  savekey('aggressive',shortlist(keys,t[:,0],ok,1)[0])
  savekey('balanced',shortlist(keys,score,ok,1)[0])
  savekey('robust',stable[0] if stable else None)
  for j in range(10):
   use=shortlist(keys,score,ok&(modes0==j),1)
   savekey('walk'+str(j),use[0] if use else None)
  plans.append(record);save(temp,record)
  print('quarter',m,lo,len(keys),len(checked),len(stable),round(time.time()-tick,1),flush=True)
 save(work/f'walk{m}.json',plans)
def static(m,sel,s,ex):
 keys=configs();mode=axes34[keys[:,0],0];result={}
 for key,cut,hi in [('front',48,anchor),('full',72,T)]:
  t=np.load(work/f'{key}{m}.npy')
  passed=(t[:,3]>=cut)&(t[:,1]>=-.03)
  a=result[key]=[]
  for kind in [-1]+list(range(10)):
   scope=(mode==kind) if kind>=0 else np.ones(len(t),bool)
   valid=scope&passed
   if not valid.any():
    a.append(dict(mode=kind,all=int(scope.sum()),eligible=0,hits=0,train=None));continue
   idx=shortlist(keys,t[:,0],valid,1)[0]
   r=assess(keys[idx],sel,s,ex,start,hi,True)
   np.testing.assert_allclose(r['base'],t[idx],atol=1.e-11)
   b=dict(mode=kind,all=int(scope.sum()),eligible=int(valid.sum()),hits=int(np.count_nonzero(valid&(t[:,0]>=.018))),train=r)
   if hi<T:b['hold']=assess(keys[idx],sel,s,ex,hi,T,True)
   a.append(b)
  trials=[]
  for ix in np.flatnonzero(passed&(t[:,0]>=.018)):
   res={'train':assess(keys[ix],sel,s,ex,start,hi,True)}
   if hi<T:res['hold']=assess(keys[ix],sel,s,ex,hi,T,True)
   trials.append(res)
  save(work/f'hits{m}-{key}.json',trials)
  print(m,key,a[0]['hits'],np.round(np.array(a[0]['train']['base'][:3])*100,3),flush=True)
 save(work/f'static{m}.json',result)
if __name__=='__main__':
 set_num_threads(4);s,ex=engine34()
 for m in range(3):
  sel=np.load(work/f'sel{m}.npy')
  if not (work/f'walk{m}.json').exists():walk(m,sel,s,ex)
  if (work/f'full{m}.npy').exists() and not (work/f'static{m}.json').exists():static(m,sel,s,ex)
