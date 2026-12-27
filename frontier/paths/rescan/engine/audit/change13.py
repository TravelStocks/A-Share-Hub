"""Paired differences in percentage units. Keep fixed paths and the same block draw for all comparisons."""
from pathlib import Path
import json
import numpy as np
dist=Path(__file__).resolve().parents[1]/'release'
def get(path):return json.loads((dist/path).read_text(encoding='utf8'))
def test():
 r=get('report.json');p=get('decomposition.json')
 rng=np.random.default_rng(13015)
 idx=((rng.integers(0,156,(10000,39,1))+np.arange(4))%156).reshape(10000,-1)
 out={}
 for key,system in r['models'].items():
  weeks={t:np.array(a['weekly']) for t,a in system['accounts'].items()}
  for t,i in [('previous',0),('adaptive',7)]:weeks[t]=np.array(p['models'][key]['rows'][i]['weekly'])
  rows={}
  for x,y in [('rotate','locked'),('rotate','adaptive'),('rotate','previous'),('fresh','wait'),('pairFresh','pairWait'),('wait','prior')]:
   delta=weeks[x]-weeks[y]
   assert delta.shape==(156,2)
   sample=delta[idx].mean(axis=1);ci=np.percentile(sample,[2.5,97.5],axis=0)
   rows[x+'-'+y]=dict(ret=float(delta[:,0].mean()),dd=float(delta[:,1].mean()),ret95=ci[:,0].tolist(),dd95=ci[:,1].tolist())
  out[key]=rows
  print(key,rows['rotate-adaptive'],rows['pairFresh-pairWait'])
 payload=dict(meta=dict(seed=13015,weeks=156,width=4,draws=10000,notes='逐周配对，前项减后项。previous、adaptive 分别是第十二轮原排序与分档仓位。收益、回撤为小数。循环区块重抽样，未纠正多次尝试。'),models=out)
 (dist/'changes.json').write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding='utf8')
if __name__=='__main__':test()
