"""Matched event and capital counterfactuals, using full account paths."""
from liquidity import *
import csv
def readcsv(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def pricegrid(m):
 k=names[m]
 model=get(release/'report.json')['models'][k]
 target=model['liquidity']['best']
 a=np.load(build/(k+'-liquidity.npy'))
 first=np.arange(len(filters9)).reshape(2,len(lower),len(upper),len(yuan))
 span=first[int(target['trend']),lower.index(target['lower']),upper.index(target['upper'])]
 cells=[]
 for i in span:
  for j in range(len(amounts)):
   ix=i*len(amounts)+j
   vals=a[:,ix]
   cells.append(dict(n=int(vals[0,6]),ret=float(vals[0,1]),dd=float(vals[0,2]),worst=float(vals[0,3]),mdd=float(vals[0,4]),total=float(vals[0,5]),
       stress=vals[:,1].tolist(),qualified=bool((vals[:,6]>=72).all() and (vals[:,2]>=-.04).all()),hit=bool(vals[0,1]>=.018 and vals[0,2]>=-.04)))
 idx=target['index']%len(cells)
 assert abs(cells[idx]['ret']-model['accounts']['ceiling']['stats']['ret'])<1e-9
 return dict(chosen=idx,cells=cells)
def main():
 report=get(release/'report.json')
 data={}
 for m,k in enumerate(names):
  price=pricegrid(m)
  cases=report['models'][k]['accounts']
  compare={}
  target={t:np.array(cases[t]['weekly'])[:,0] for t in fixed}
  effect=[]
  # Same 09:35 rule and 50% budget, changing only the ranking. Paired weekly blocks across all models.
  rng=np.random.default_rng(9019)
  draws=((rng.integers(0,156,(20000,39,1))+np.arange(4))%156).reshape(-1,156)
  tests=[('capital','base'),('peer','base'),('both','base'),('style','base'),('rank','base'),('mean','base'),('vote','base'),('both','prior')]
  delta=np.column_stack([target[r]-target[l] for r,l in tests]);mean=delta.mean(axis=0)
  boot=np.column_stack([col[draws].mean(axis=1) for col in delta.T])
  # Joint unstudentized max absolute deviation band, conditional on these eight contrasts.
  half=float(np.quantile(np.abs(boot-mean).max(axis=1),.95))
  for u,(right,left) in enumerate(tests):
   effect.append(dict(right=right,left=left,delta=mean[u],marginal=np.quantile(boot[:,u],[.025,.975]).tolist(),simultaneous=[mean[u]-half,mean[u]+half]))
  for t in fixed:
   book=readcsv(release/(k+'-'+t+'-daily.csv'))
   traded=readcsv(release/(k+'-'+t+'-fills.csv'))
   selected={v['date']:v['selected'] for v in book if v['selected']}
   orders={v['time'][:10]:v['code'] for v in traded if v['side']=='B'}
   if t=='prior':original=selected;buys=orders
   assert original.keys()==selected.keys()
   changed=sum(c!=original[date] for date,c in selected.items())
   same=sum(buys.get(date)==code for date,code in orders.items())
   compare[t]=dict(days=len(selected),changed=changed,sameBought=same)
  data[k]=dict(budget=price,contrasts=effect,compare=compare)
  print(k,'matched budget',[(amounts[i%9],round(v['ret']*100,3),round(v['dd']*100,3)) for i,v in enumerate(price['cells']) if i//9==price['chosen']//9 and i%9 in (0,1,4,6,8)])
  print('contrasts',[(x['right'],round(x['delta']*100,3),np.round(np.array(x['simultaneous'])*100,2).tolist()) for x in effect])
 write(release/'matched.json',data)
if __name__=='__main__':main()
