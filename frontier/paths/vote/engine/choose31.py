"""Inner search of vote/size policies, followed by disjoint-quarter execution. All grid trials start in cash."""
from panel31 import *
recipes=[(1,1,0),(4,1,0),(4,2,0),(4,2,3),(4,3,3),(8,2,0),(8,3,0),(8,3,3),(8,4,6),(8,5,6),(12,1,0),(12,2,0),(12,3,3),(12,4,0),(12,5,3),(12,6,6),(12,8,6)]
climates=[(0,4),(1,4),(2,4),(3,4),(0,1),(0,2),(1,3),(2,3)]
keys31=[(h,*r,*c) for h,r,c in itertools.product(range(len(kinds)),recipes,climates)]
# low and high are target % equity when environment score <2 and >=2 respectively.
weights=[(25,25),(35,35),(45,45),(55,55),(65,65),(75,75),(85,85),(95,95),(10,45),(15,65),(25,75),(35,95),(45,20),(70,25),(90,40)]
limits=[(1,300),(2,200),(2,300),(2,450),(3,250),(3,400)]
def timetable(m,p,bank,state,lo,hi):
 groups=requests(bank,p);z=p[0][0];raw=[]
 for key in keys31:
  family,num,req,lag,mi,ma=key
  data=groups[kinds[family]]
  v=vote(z,*data,state,lo,hi,num,req,lag,mi,ma)
  selected,sale,fact=v
  rules=np.zeros(T,'i');ids=np.flatnonzero(selected>=0)
  if len(ids):rules[ids]=data[0][fact[ids,0],4]
  raw.append(np.stack([selected,sale,rules,fact[:,4]]))
 return np.asarray(raw),groups
def execute(p,bank,state,groups,row,lo,hi):
 family,num,req,lag,mi,ma,cold,hot,cap,stop=row
 data=groups[kinds[family]]
 raw=vote(p[0][0],*data,state,lo,hi,num,req,lag,mi,ma)
 z,req0,f=order31(data[0],raw,hot,cap,stop,lo,hi)
 chosen=(f[:,0]>=0)&(f[:,4]<2)
 z[chosen,6]=cold;req0[0][chosen,5]=cold
 return z,req0,f
@njit(cache=True,parallel=True)
def trials31(lo,hi,grid,bank,s,ex,cases):
 out=np.empty((len(grid),len(cases),11))
 for j in prange(len(grid)):
  idx,cold,hot,cap,stop=grid[j]
  a=bank[idx]
  cfg=np.zeros((hi,7),'i');cfg[:,1]=cap;cfg[:,2]=-1;cfg[:,3]=-1;cfg[:,6]=stop
  for t in range(lo,hi):cfg[t,5]=cold if a[3,t]<2 else hot
  src=np.zeros((1,hi,5),'i');src[0,:,3]=a[1,:hi]
  review=np.empty((hi,2),'i');review[:,0]=a[2,:hi];review[:,1]=5
  protect=np.zeros((1,8),'i');protect[0,5]=1
  for h in range(len(cases)):
   sim=run26(lo,hi,cfg,review,ex[0],ex[1],protect,cases[h],False,src,a[:1],*s)
   b,wr=sim[0],sim[1]
   for c in range(7):out[j,h,c]=b[(1,2,4,6,8,3,5)[c]]
   n=len(wr);left=(n+2)//3;right=n-n//3
   out[j,h,7]=min(wr[:left].mean(),wr[left:right].mean(),wr[right:].mean())
   out[j,h,8]=(wr.sum()-np.sort(wr)[-3:].sum())/(n-3)
   out[j,h,9]=wr[-min(52,n):].mean();out[j,h,10]=sim[2][-min(52,n):].mean()
 return out
def policy(i):return [*keys31[i[0]],*i[1:].tolist()]
def drop(req,days):
 a=[q.copy() for q in req]
 for d in days:a[3][0,d]=-1
 return a
def score_policy(p,ex,z,req,lo,hi,deep=False):
 sim=sim27(z,p,ex,0,True,lo,hi,req)
 res=scorecard(sim);moves=contributions(sim[4]);top=[v for v in moves if v[1]>0][:3]
 # Rank codes by sum of returns on equity before each entry. Skip all signals for each named code.
 codes0=defaultdict(float)
 for d,r,j in moves:codes0[j]+=r
 topcodes=sorted([j for j,v in codes0.items() if v>0],key=lambda j:-codes0[j])[:3]
 ids=req[3][0];stock=p[0][0][:,2]
 excluded=[int(d) for d in range(lo,hi) if ids[d]>=0 and stock[ids[d]] in topcodes]
 sets=[[d for d,r,j in top[:1]],[d for d,r,j in top],excluded]
 removed=[scorecard(sim27(z,p,ex,0,False,lo,hi,drop(req,ds))) for ds in sets]
 cases=[0,10,11,3,12,2,6,1] if not deep else list(scenes.values())+[17,18,19]
 details=[res]+[scorecard((sim27 if k<17 else sim29)(z,p,ex,k,False,lo,hi,req)) for k in cases[1:]]
 u=np.array(details[:8])
 floor=u[:,0].min();mdd=u[:,2].min();dd=u[:,1].min();trades=u[:,3].min()
 honest=.12*res[0]+.24*floor+.15*removed[1][0]+.15*removed[2][0]+.22*res[7]+.12*res[8]+.05*dd+.012*mdd-.02*res[4]
 return dict(base=res,stress=details,omit=removed,ids=sets,codeTop=[int(j) for j in topcodes],path=hsh(sim[4]),score=float(honest),floor=float(floor),worst=float(dd),minN=int(trades))
def stitched(p,banks,groups,state,plan,start0,end0):
 base=path31([0,0,0,0,0,5,0,2,300]);req=assemble27(base,p);facts=np.full((T,8),-1,'i')
 for key in groups:
  lo=max(banks[key]['hi'],start0);hi=min(banks[key]['end'],end0)
  if lo>=hi:continue
  z,order,f=execute(p,banks[key],state,groups[key],plan,lo,hi)
  base[lo:hi]=z[lo:hi]
  for target,source in zip([req[0],req[2][0],req[3][0],facts],[order[0],order[2][0],order[3][0],f]):target[lo:hi]=source[lo:hi]
 return base,req,facts
def evaluate(m,p,ex,state,bank):
 lo,hi,end=(bank[k] for k in ('lo','hi','end'));key=bank['key'];tic=time.time()
 full=key in ['front','full']
 cut=bank['cut'] if full else max(10,round(.06*(hi-lo)))
 if 'rolling' in bank:
  raw=np.zeros((len(keys31),4,T),'i');raw[:,0]=-1
  groups={}
  for tag,item in bank['rolling'].items():
   if not tag.startswith('Q'):continue
   x0,y0=item['hi'],item['end']
   part,g=timetable(m,p,item,state,x0,y0)
   raw[:,:,x0:y0]=part[:,:,x0:y0];groups[tag]=g
 else:raw,groups=timetable(m,p,bank,state,lo,hi)
 def perform(plan,start0,end0):
  if 'rolling' not in bank:return execute(p,bank,state,groups,plan,start0,end0)
  return stitched(p,bank['rolling'],groups,state,plan,start0,end0)
 g=np.array([[i,*w,*c] for i,w,c in itertools.product(range(len(raw)),weights,limits)],'i')
 probe=trials31(lo,hi,g,raw,p[0],ex,np.array([0],'i'))[:,0]
 passed=(probe[:,3]>=cut)&(probe[:,1]>=-.03)
 hits=np.flatnonzero(passed&(probe[:,0]>=.018));idx=np.flatnonzero(passed)
 family,nn,need,lag,mi,ma=np.array(keys31,'i')[g[:,0]].T
 cold,hot=g[:,1],g[:,2]
 blend=.22*probe[:,0]+.40*probe[:,7]+.38*probe[:,8]+.05*probe[:,1]+.014*probe[:,2]-.04*probe[:,4]
 filters=dict(flex=need>=1,one=nn==1,agree=need>=2,dispersed=(family==5)&(need>=2),base=family==0,regime=cold!=hot,limit=(hot<=45)&(cold<=45),noHot=mi==0,noGate=(mi==0)&(ma==4))
 # Build a small shortlist of distinct paths within each family. Identical entry rules with
 # different post-period behaviour are not compared using the next quarter's trade tape.
 candidate=[];repetitions=set()
 def take(eligible,quantity,metric):
  use=np.flatnonzero(passed&eligible)
  ids=use[np.argsort(-metric[use],kind='stable')]
  count=0
  for i in ids:
   row=g[i];tag=(int(row[0]),int(row[1]),int(row[2]))
   if tag in repetitions:continue
   repetitions.add(tag);candidate.append(int(i));count+=1
   if count>=quantity:break
 for subset in filters.values():take(subset,12,blend)
 take(family>=0,35,probe[:,0])
 for v in range(6):take(family==v,9,blend)
 for col in [7,8]:take(family>=0,15,probe[:,col])
 # When the test is retrospective, every return and drawdown hit also gets a full audit.
 winners=set(map(int,hits)) if full else set()
 if full:candidate.extend(sorted(winners))
 candidate=list(dict.fromkeys(candidate))
 if len(idx):candidate.append(int(idx[np.argmax(probe[idx,0])]))
 candidate=list(dict.fromkeys(candidate))
 records=[]
 for i in candidate:
  plan=policy(g[i])
  z,req,f=perform(plan,lo,hi)
  v=score_policy(p,ex,z,req,lo,hi,deep=i in winners)
  np.testing.assert_allclose(v['base'],probe[i,:9],atol=1e-10)
  v.update(plan=plan,idx=i)
  records.append(v)
 out=dict(key=key,n=len(g),minN=cut,eligible=len(idx),tested=len(records),hits=len(hits),representatives={},leaders={})
 order=sorted(records,key=lambda v:-v['score'])
 if not order:raise ValueError((names[m],key,'no eligible'))
 for name,subset in filters.items():
  options=[v for v in order if subset[v['idx']] and v['minN']>=max(6,round(cut*.65)) and v['worst']>=-.03 and min(v['omit'][1][0],v['omit'][2][0])>0]
  out['leaders'][name]=dict(n=int(subset.sum()),accepted=len(options),winner=options[0] if options else None)
 for name,attr in [('highest',lambda v:v['base'][0]),('balanced',lambda v:v['score']),('spread',lambda v:min(v['omit'][1][0],v['omit'][2][0])),('floor',lambda v:v['floor'])]:
  best=max(records,key=attr)
  out['representatives'][name]=dict(train=best)
  if key=='front':
   z,req,_=perform(best['plan'],hi,end)
   out['representatives'][name]['hold']=score_policy(p,ex,z,req,hi,end,True)
 if full:
  tests0=[]
  for v in records:
   if v['idx'] not in winners:continue
   rr=dict(train=v)
   if key=='front':
    z,req,_=perform(v['plan'],hi,end)
    rr['hold']=score_policy(p,ex,z,req,hi,end,True)
   tests0.append(rr)
  def ok(s):return bool(s[0]>=.018 and s[1]>=-.03)
  out['paths']=len({r['train']['path'] for r in tests0})
  out['scenarios']=sum(all(map(ok,r['train']['stress'])) for r in tests0)
  out['survived']=sum(ok(r['train']['omit'][2]) for r in tests0)
  out['hold']=sum(ok(r['hold']['base']) for r in tests0) if key=='front' else None
  assert len(tests0)==len(hits)
  save(work/(('rolling' if 'rolling' in bank else '')+f'hits{m}-{key}.json'),tests0)
 save(work/(('rolling' if 'rolling' in bank else '')+f'choose{m}-{key}.json'),out)
 print(names[m],key,len(g),len(idx),len(records),len(hits),round(out['representatives']['highest']['train']['base'][0]*100,3),round(time.time()-tic,1),flush=True)
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle30(m,engine);state=market31(m)
  if not (work/f'team{m}.json').exists():panel(m,p)
  for key,bank in get(work/f'team{m}.json').items():
   if not (work/f'choose{m}-{key}.json').exists():evaluate(m,p,ex,state,bank)
  del p,a;gc.collect()
