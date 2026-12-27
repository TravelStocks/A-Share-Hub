"""Fixed-interval and time-ordered selection. Use complete accounts throughout."""
from policy33 import *
import hashlib
spec=specifications()
families=np.searchsorted(np.cumsum([62,60,58,65,52]),spec[:,0],side='right')
def makeplan(row):
 key,b,r,size=map(int,row)
 src,g,t,k=map(int,spec[key])
 return [src,g,t,b,r,5,size,2,300,k,key]
def fixed33(row,sel):
 return np.tile(np.array(makeplan(row),'i'),(T,1)),sel[row[0]].copy()
def digest(q):
 return hashlib.sha256(q[4][:,:9].copy().tobytes()).hexdigest()[:24]
def check33(row,sel,s,ex,lo,hi,deep=False):
 p,a=fixed33(row,sel)
 q=simulate(p,a,s,ex,detail=True,lo=lo,hi=hi)
 view=remove32(q,p,a,s,ex,lo,hi)
 cases=(list(scenes.values())+[17,18,19]) if deep else [0,10,11,3,2,6]
 stress=[view['base']]+[scorecard(simulate(p,a,s,ex,k,lo=lo,hi=hi)) for k in cases[1:]]
 v=np.array(stress);r=view['base'];om=view['omit']
 worst=float(v[:,1].min());floor=float(v[:,0].min())
 value=.17*r[0]+.18*r[7]+.17*r[8]+.23*floor+.25*min(om[1][0],om[2][0])+.045*worst+.012*float(v[:,2].min())-.025*r[4]
 return dict(plan=makeplan(row),value=value,worst=worst,floor=floor,minN=int(v[:,3].min()),stress=stress,path=digest(q),**view)
def meets(v):return v[0]>=.018 and v[1]>=-.03
def view33(x,details=False):
 return {k:v for k,v in x.items() if k in ('plan','base','floor','worst','value','minN','path','omit','codeTop') or details}
def sections(keys):
 g=spec[keys[:,0],1];f=families[keys[:,0]]
 return dict(all=g>=0,origin=(g==0)&(f<=4),family=(f<=4)&np.isin(g,[2,3,6,7,12,29]),single=(f<=4)&np.isin(g,[4,5,13,16]),styles=(f<=4)&np.isin(g,[8,10,11,29]),mixed=f==5,lost=(f<=4)&(g==1),small=keys[:,3]<=45)
def static33(m,sel,s,ex,keys):
 for scope,cut,hi in [('front',48,anchor),('full',72,T)]:
  path=work/f'static{m}-{scope}.json'
  if path.exists():continue
  u=np.load(work/f'{scope}{m}.npy')
  ok=(u[:,3]>=cut)&(u[:,1]>=-.03)
  result={}
  for tag,mask in sections(keys).items():
   use=np.flatnonzero(ok&mask)
   best=use[np.argmax(u[use,0])];row=keys[best]
   v=check33(row,sel,s,ex,start,hi,True)
   np.testing.assert_allclose(v['base'],u[best],atol=1.e-10)
   result[tag]=dict(all=int(mask.sum()),eligible=len(use),hits=int(np.count_nonzero(u[use,0]>=.018)),train=v)
   if hi<T:result[tag]['hold']=check33(row,sel,s,ex,hi,T,True)
  cand=np.flatnonzero(ok&(u[:,0]>=.018));final=[]
  for key in cand:
   v=check33(keys[key],sel,s,ex,start,hi,True)
   np.testing.assert_allclose(v['base'],u[key],atol=1.e-10)
   r=dict(train=v)
   if hi<T:r['hold']=check33(keys[key],sel,s,ex,hi,T,True)
   final.append(r)
  assert len(final)==result['all']['hits']
  summary=dict(paths=len({r['train']['path'] for r in final}),stress=sum(all(map(meets,r['train']['stress'])) for r in final),omit=sum(meets(r['train']['omit'][2]) for r in final),hold=(sum(meets(r['hold']['base']) for r in final) if hi<T else None))
  print(names[m],scope,len(cand),summary,flush=True)
  save(work/f'hits{m}-{scope}.json',final)
  save(path,dict(table=result,summary=summary))
def walkkeys():
 single=(spec[:,0]<297)&np.isin(spec[:,1],[0,1,2,3,4,6,8,9,12,14,17,19,25,28])
 merged=(spec[:,0]>=297)&np.isin(spec[:,3],[0,11,38])&np.isin(spec[:,2],[0,1,4,6])&np.isin(spec[:,1],[0,1,2,8,12,19])
 return np.array(list(product(np.flatnonzero(single|merged),[0,1,2,3],[0,1,6],[25,45,65])),'i')
def robust33(v,cut):return v['worst']>=-.03 and min(v['omit'][1][0],v['omit'][2][0])>0 and v['minN']>=max(6,round(cut*.6))
def walk33(m,sel,s,ex):
 keys=walkkeys();tic=time.time();qrows=[];parts=sections(keys)
 for lo,hi in zip(qs[6:-1],qs[7:]):
  pre=max(lo-360,start);cut=max(12,round(.08*(lo-pre)))
  path=work/f'train{m}-{lo}.json'
  if path.exists():qrows.append(get(path));continue
  use=np.flatnonzero((sel[:,pre:lo]>=0).sum(1)[keys[:,0]]>=cut)
  t=np.zeros((len(keys),10));t[use]=sweep(keys[use],sel,pre,lo,s,ex,0)
  ok=(t[:,3]>=cut)&(t[:,1]>=-.03)
  score=balanced(t);winners=set();nominees={}
  for tag,scope in parts.items():
   allowed=ok&scope
   candidate=[]
   for values,num in [(score,14),(t[:,0],4),(t[:,8],4)]:
    pool=shortlist(keys,values,allowed,100)
    seen=set()
    for i in pool:
     key,b,r,size=keys[i];k=(sel[key,pre:lo].tobytes(),b,r)
     if k in seen:continue
     seen.add(k);candidate.append(i)
     if len(seen)==num:break
   nominees[tag]=list(dict.fromkeys(candidate));winners.update(candidate)
  checked={}
  for i in sorted(winners):
   v=check33(keys[i],sel,s,ex,pre,lo)
   np.testing.assert_allclose(v['base'],t[i],atol=1.e-10);checked[i]=v
  record=dict(begin=int(lo-start),stop=int(hi-start),trainStart=date(pre),trainEnd=date(lo-1),start=date(lo),end=date(hi-1),tested=len(keys),tried=len(use),cut=int(cut),eligible=int(ok.sum()),reviewed=len(checked),safe=sum(robust33(v,cut) for v in checked.values()),results={})
  for tag,lst in nominees.items():
   safe=[checked[i] for i in lst if robust33(checked[i],cut)]
   best=max(safe,key=lambda q:q['value']) if safe else None
   record['results'][tag]=view33(best) if best else None
  for tag,val in [('profit',t[:,0]),('balance',score)]:
   i=shortlist(keys,val,ok,1)[0]
   record['results'][tag]=view33(checked[i])
  print('walk',m,date(lo),len(keys),len(use),int(ok.sum()),len(winners),record['safe'],round(time.time()-tic,2),flush=True)
  save(path,record);qrows.append(record)
 save(work/f'walk{m}.json',qrows)
if __name__=='__main__':
 set_num_threads(7)
 orig=execution();ex=extra();keys=grid33()
 for m in range(3):
  sel=np.load(work/f'policy{m}.npy');s=engine33(m,orig)
  walk33(m,sel,s,ex)
  if (work/f'full{m}.npy').exists():static33(m,sel,s,ex,keys)
