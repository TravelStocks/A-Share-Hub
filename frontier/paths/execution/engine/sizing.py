"""Pre-committed two-level budgets, based on the 09:35 snapshot only."""
from forward12 import *
cuts=[
 ('上涨占比',[.5,.55,.6,.65,.7,.75,.8,.85]),
 ('市场均涨',[0,.0025,.005,.0075,.01,.0125]),
 ('较昨上涨占比变化',[-.2,-.1,0,.1,.2,.3]),
 ('沪深300昨收相对20日线',[-.02,0,.01,.02,.04]),
 ('昨日封板股今早均涨',[0,.005,.01,.015,.02,.03]),
 ('开盘涨跌幅离散度',[.01,.0125,.015,.0175]),
 ('首根收盘偏离均价',[-.005,0,.0025,.005,.0075,.01,.0125,.015,.02]),
 ('首根振幅（高低比减一）',[.01,.02,.03,.04,.05,.06]),
 ('首根涨幅（相对开盘）',[0,.005,.01,.02,.03,.04]),
 ('首根收盘距涨停价',[.02,.03,.04,.05,.06,.08])]
cutoffs=[(i,v) for i,(_,values) in enumerate(cuts) for v in values]
def cutoff(j):
 f,value=cutoffs[j]
 return cuts[f][0]+'≥'+('%g'%(100*value))+'%'
def raw_inputs(data,pool):
 env=np.load(old.out/'state.npz')['env'][:,0].astype(float)
 raw=data[0][pool]
 pos=np.flatnonzero(raw>=0)
 js=data[1][raw[pos],2];tape=data[2]
 b=tape[pos,js,0].astype('d')
 o,h,l,c,vol,amt=b.T
 assert (vol>0).all() and (l>0).all()
 vwap=np.clip(amt*10000/vol,l,h)
 x=np.zeros((T,len(cuts)),'d')
 x[:,:6]=env[:,[0,1,2,3,6,7]]
 x[pos,6:]=np.column_stack([c/vwap-1,h/l-1,c/o-1,data[6][pos,js]*100./c-1])
 return x
def build_flags(data,base):
 allflags=np.zeros((len(base),len(cutoffs),T),np.bool_)
 for p,pool in enumerate(base[:,0]):
  x=raw_inputs(data,pool)
  for j,(col,value) in enumerate(cutoffs):
   allflags[p,j]=x[:,col]>=value
 return allflags
@njit(cache=True,parallel=True)
def assess(l,h,v,base,flags,kind,data):
 z=np.empty((len(v),20))
 for i in prange(len(v)):
  q,key,w0,w1=v[i]
  cfg=np.empty((h,5),np.int32)
  for d in range(l,h):
   for n in range(4):cfg[d,n]=base[q,n]
   cfg[d,4]=w1 if flags[q,key,d] else w0
  z[i]=simulate(l,h,cfg,kind,False,*data)[0]
 return z
def describe(base,row):
 q,j,w0,w1=map(int,row)
 return dict(rule=[*map(int,base[q,:4]),w0],feature=j,trueIndex=w1,predicate=cutoff(j),trueWeight=float(weights[w1]))
def params(base,sz,feat):
 return np.array([(p,k,a,b) for p,k,a,b in itertools.product(range(len(base)),feat,sz,sz) if a!=b or k==0],'i')
def retrospect(m,data):
 key=names[m];prior=old.get(work12/(key+'-search.json'))
 seeds=[prior[q]['rule'][:4] for q in ['best','lower','robust','safer'] if prior[q]]
 seeds.extend(prior['anchors'][q]['best']['rule'][:4] for q in ['prior','best','compact','robust'] if prior['anchors'][q]['best'])
 seeds+=list([z[0],0,3,z[1]] for z in [oldrule(m,k) for k in ['best','compact','robust']])
 base=np.array(list(dict.fromkeys(tuple(x) for x in seeds)),'i')
 flags=build_flags(data,base)
 v=params(base,range(len(weights)),range(len(cutoffs)))
 z=np.stack([assess(start,T,v,base,flags,k,data) for k in scene])
 np.save(work12/(key+'-sizes'),z)
 for k,c in enumerate(scene):
  ids=v[:,2]==v[:,3]
  static=np.column_stack([base[v[ids,0]],v[ids,2]]).astype('i')
  np.testing.assert_allclose(batch(start,T,static,c,data),z[k,ids],atol=1e-10,rtol=1e-9)
 eligible=(z[:,:,6]>=72)&(z[:,:,2]>=-.04)
 good=(z[:,:,2]>=-.04)&(z[:,:,1]>=.018)
 stable=(z[:,:,2]>=-.04).all(axis=0)&(z[:,:,6]>=45).all(axis=0)&eligible[0]
 def best(mask,objective):
  if not mask.any():return None
  i=int(np.argmax(np.where(mask,objective,-np.inf)))
  return dict(**describe(base,v[i]),id=i,stats=[stats(r[i]) for r in z])
 r=z[:,:,1];floor=r.min(axis=0)
 result=dict(n=len(v),bases=base.tolist(),met=good.sum(axis=1).tolist(),qualified=(good&eligible).sum(axis=1).tolist(),joint=int((good.all(axis=0)&stable).sum()),
   top=best(eligible[0],r[0]),low=best(eligible[0]&(v[:,2:].max(axis=1)<=4),r[0]),steady=best(stable,floor),
   strict=best(eligible.all(axis=0),floor),cautious=best(stable&(z[:,:,4].min(axis=0)>=-.20)&(v[:,2:].max(axis=1)<=4),floor))
 print(key,len(v),result['qualified'],result['joint'],flush=True)
 for label0 in ['top','low','steady','strict','cautious']:
  item=result[label0]
  if item:print(key,label0,item['rule'],item['predicate'],item['trueWeight'],[round(t['ret']*100,3) for t in item['stats']],item['stats'][0]['dd'],item['stats'][0]['mdd'],item['stats'][0]['count'],flush=True)
 save(work12/(key+'-budgets.json'),result)
def sizeplan(q,data):
 cfg=plan(q)
 for h,end,row in zip(qs[4:-1],qs[5:],q,strict=True):
  if 'feature' not in row:continue
  pool=row['rule'][0];col,value=cutoffs[row['feature']]
  x=raw_inputs(data,pool)
  cfg[h:end,4]=np.where(x[h:end,col]>=value,row['trueIndex'],row['rule'][4])
 return cfg
def rolling(m,data):
 key=names[m]
 base=np.array([[0,t,b,0] for t,b in [(0,3),(0,6),(1,6),(conditions.index((13,11,2)),6),(conditions.index((4,11,1)),6)]],'i')
 flags=build_flags(data,base)
 v=params(base,[0,2,4,6],[0,2,5,9,11,16,22,28,33,37,40,43,47,52,56,60])
 assert v[:,1].max()<len(cutoffs)
 q=[]
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.stack([assess(lo,h,v,base,flags,k,data) for k in rollscene])
  ok=(z[0,:,6]>=22)&(z[3,:,6]>=15)&(z[0,:,2]>=-.04)
  grade=score(z).reshape(len(base),-1)
  value=(.50*grade+.30*np.median(grade,axis=0,keepdims=True)+.20*np.median(grade,axis=1,keepdims=True)).ravel()
  i=int(np.argmax(np.where(ok,value,-np.inf))) if ok.any() else -1
  rule=describe(base,v[i]) if i>=0 else dict(rule=[-1,0,3,0,0])
  q.append(dict(start=asday(h),end=asday(end-1),first=asday(lo),cutoff=asday(h-1),tested=len(v),eligible=int(ok.sum()),train=stats(z[0,i]) if i>=0 else None,**rule))
 save(work12/(key+'-sizeplan.json'),q)
 cfg=sizeplan(q,data)
 print(key,'roll size',[round(simulate(start,T,cfg,k,False,*data)[0][1]*100,3) for k in rollscene],flush=True)
if __name__=='__main__':
 for m in range(3):
  data,_=corpus(m)
  retrospect(m,data);rolling(m,data)
