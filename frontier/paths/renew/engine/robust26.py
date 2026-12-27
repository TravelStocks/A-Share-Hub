"""Paired moving blocks keep the two accounts on exactly the same calendar weeks."""
import numpy as np,json,csv
from pathlib import Path as P
d=P('release')
def load(k):return json.loads((d/(k+'.json')).read_text(encoding='utf8'))
r=load('summary');m=load('matched')
out={'draws':10000,'seed':2626,'models':{}}
rng=np.random.default_rng(out['seed'])
sets={n:(rng.integers(0,157-n,(10000,156//n,1))+np.arange(n)).reshape(10000,156) for n in (4,13)}
rows=[['系统','规则','原开仓数','卖出发生变化','净增益为正的笔数','净增益为负的笔数','锁定买入后净差额','扣去最大单笔增益后','扣去最大五笔增益后','连续账户周均收益差','4周重抽2.5%分位','4周重抽97.5%分位','13周重抽2.5%分位','13周重抽97.5%分位']]
for i,who in enumerate(r['names']):
 a=r['models'][who];b=m['models'][who];orig=a['r0']
 res=[]
 for k,v in enumerate(b['rules']):
  z=a['r'+str(k)]
  gain=np.array([x[7] for x in v['rows']])
  assert len(gain)==orig['flags']['entries']
  np.testing.assert_allclose(gain.sum(),v['total'],atol=1e-6)
  g=np.sort(gain);delta=np.array(z['weekly'])[:,0]-np.array(orig['weekly'])[:,0]
  intervals=[np.percentile(delta[s].mean(1),[2.5,97.5]).tolist() for s in sets.values()]
  stats=dict(delta=float(delta.mean()),drop1=float(g[:-1].sum()),drop5=float(g[:-5].sum()),ranges=intervals)
  res.append(stats)
  rows.append([r['people'][i],r['styles'][k],len(g),v['changed'],v['gains'],v['losses'],v['total'],stats['drop1'],stats['drop5'],stats['delta'],*intervals[0],*intervals[1]])
 out['models'][who]=res
 print(who,'seal',res[1],'positive lower',[[k for k,z in enumerate(res) if z['ranges'][j][0]>0] for j in (0,1)])
(d/'uncertainty.json').write_text(json.dumps(out,allow_nan=False),encoding='utf8')
with (d/'concentration.csv').open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
