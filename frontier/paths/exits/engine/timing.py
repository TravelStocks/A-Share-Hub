"""Two sale clocks or a single dated deadline. This grid uses the full-period entry winner."""
from extension import *
def timing(m):
 summary=old.get(engine/(names[m]+'-analysis.json'))['extra']['raw']
 pool,r,budget=summary['rule']
 g,weak,strong,stop=POL[r]
 assert not stop and g==[0,3,1][m]
 # Keep the last five-minute slot free for the delayed-execution scenario.
 a=list(range(47)) if g!=1 else list(range(7))
 b=list(range(47))
 policies=np.array([(g,day*48+k,day*48+k,0) if g==1 else (g,day,(0 if g==0 else 144)+k,0)
  for day,k in itertools.product(a,b)],'i')
 i={0:0,1:42,2:3}[m];ref=(i*47+42)*len(weights)+budget
 v=np.array(list(itertools.product([pool],range(len(policies)),range(len(weights)))),np.int32)
 _,base=expand(m)
 data=(*base[:-3],policies,*base[-2:])
 return v,data,ref,summary
def describe(m,rule):
 pool,r,w=rule
 first,last=divmod(r,47)
 if m==0:return f'按预测天数，次开改在 {stamp(first)}，其余在 {stamp(last)}'
 if m==1:return f'收盘价高于买入均价则第4日 {stamp(last)}，否则次日 {stamp(first)}'
 return time_name(first*48+last)
def scan(m):
 key=names[m];t=time.time()
 v,data,ref,summary=timing(m)
 z=np.stack([batch(start,T,v,k,data) for k in kinds])
 for row,expect in zip(z[:,ref],summary['results']):
  np.testing.assert_allclose(row,[expect[k] for k in metrics],rtol=1.e-8,atol=1.e-9)
 np.save(engine/(key+'-timing'),z)
 info=leaders(v,z)
 print(key,len(v),time.time()-t,info['hit'],info['qualifiedHit'],flush=True)
 for k in ['raw','steady','smallSample']:
  leader=info[k]
  if leader is None:continue
  print(key,k,leader['rule'],describe(m,leader['rule']),[round(100*x['ret'],3) for x in leader['results']],leader['results'][0]['dd'],leader['results'][0]['mdd'],leader['results'][0]['count'],flush=True)
 # A 5x5 neighbourhood around each timing, keeping the same budget. No padding at the edges.
 rows=7 if m==2 else 47
 table=z[0,:,1].reshape(rows,47,-1)
 spread=np.full_like(table,np.nan)
 for i,j in itertools.product(range(rows),range(47)):
  box=table[max(0,i-2):i+3,max(0,j-2):j+3]
  spread[i,j]=np.median(box,axis=(0,1))
 ok=(z[0,:,6]>=72)&(z[0,:,2]>=-.04)
 k=int(np.argmax(np.where(ok,spread.ravel(),-np.inf)))
 info['neighborhood']=dict(index=k,rule=v[k].tolist(),results=[stats(s[k]) for s in z])
 for mode in ['raw','steady','neighborhood']:
  c=info[mode]
  if c is None:continue
  i,j=divmod(c['rule'][1],47);w=c['rule'][2]
  box=np.arange(len(v)).reshape(rows,47,-1)[max(0,i-2):i+3,max(0,j-2):j+3,w].ravel()
  c['around']=dict(n=len(box),positive=int((z[0,box,1]>0).sum()),met=int(((z[0,box,1]>=.018)&(z[0,box,2]>=-.04)).sum()),eligible=int(ok[box].sum()),ret=np.quantile(z[0,box,1],[0,.5,1]).tolist())
  c['around']['n']=int(c['around']['n'])
  print(mode,c['around'],flush=True)
 old.write(engine/(key+'-clock.json'),info)
if __name__=='__main__':
 for m in range(3):
  verify(m);scan(m)
