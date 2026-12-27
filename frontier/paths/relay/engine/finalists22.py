"""Compare previous and new reproducible policies. Historic selection is kept distinct from the earlier cutoff."""
from walk22 import *
import policy20,policy21,csv
from common18 import basic
def performance(runs,tag):
 base=runs[0][0];w=runs[0][1]
 stats=np.array([run[0] for run in runs])
 trimmed=(w.sum()-np.convolve(w,np.ones(4),'valid').max())/(len(w)-4)
 metrics=dict(ret=float(base[1]),dd=float(base[2]),mdd=float(base[4]),total=float(base[5]),trades=int(base[6]),weak5=float(stats[:5,1].min()),weak12=float(stats[:,1].min()),lowestDD=float(stats[:,2].min()),minClosed=int(stats[:,6].min()),trim=float(trimmed),annual=w.reshape(-1,52).mean(1).tolist())
 metrics['pass']=bool(metrics['weak12']>0 and metrics['lowestDD']>=-.03 and metrics['minClosed']>=24*len(w)//52 and min(metrics['annual'])>0 and trimmed>0)
 return metrics
def run_all(m,s):
 rows=[];key=names[m];source=[];hold=[]
 for version,folder,load,sim in [(20,past/'round20/release',policy20.load20,policy20.calc),(21,past/"round21/release",policy21.load21,calc),(22,pub,load22,calc)]:
  report=get(folder/'report.json')
  accounts=report['models'][key]['accounts']
  pack=load(m,s)
  for tag,name in report['modes'].items():
   if tag in ['maxRet','floor','trimmed']:continue
   a=accounts[tag]
   plan=path([q['plan'] for q in a['quarters']])
   item=dict(version=version,mode=tag,label=name)
   for label,h in [('train',anchor),('full',T)]:
    runs=[sim(plan,pack,k,False,start,h) for k in scenes.values()]
    cmp=np.column_stack(runs[0][1:3])
    np.testing.assert_allclose(cmp,a['weekly'][:len(cmp)],atol=1.e-10)
    if h==T:
     for k,b in zip(scenes,runs):
      summary=a['stats'] if k=='normal' else a['scenario'][k]
      for field,value in describe(b[0]).items():assert abs(value-summary[field])<1.e-9
    item[label]=performance(runs,tag)
   rows.append(item)
   # Restart with cash at the holdout boundary. Do not rank on these outcomes.
   rr=[sim(plan,pack,k,k==0,anchor,T) for k in scenes.values()]
   hold.append(dict(stats=performance(rr,tag),weekly=np.column_stack(rr[0][1:3]).tolist(),cases=[describe(b[0]) for b in rr]))
   source.append(rr[0][4].copy())
  del pack
 def select(window):
  return sorted([i for i,r in enumerate(rows) if r[window]['pass']],key=lambda i:-rows[i][window]['weak5'])
 early=select('train');retrospect=select('full')
 result=dict(rows=rows,train=early,full=retrospect,forward=None)
 if early:
  i=early[0];result['forward']=hold[i]
  with (pub/(key+'-freeze.csv')).open('w',encoding='utf-8-sig',newline='') as f:
   writer=csv.writer(f);writer.writerow('日期 时段 股票代码 简称 方向 股数 均价 费用及滑点 剩余现金 开仓日'.split())
   for d,k,j,side,want,n,px,cost,cash,why,owner,*rest in source[i]:
    writer.writerow([date(int(d)),stamp(k),str(codes[int(j)]),basic.stock_name.iloc[int(j)],['买入','分批卖','清仓'][int(why)],n,px,cost,cash,date(int(owner))])
 for label,ix in [('train',early),('full',retrospect)]:
  if ix:
   a=rows[ix[0]]
   print(key,label,len(ix),a['version'],a['mode'],*[round(100*a[label][v],4) for v in ('ret','dd','weak5','weak12')],flush=True)
  else:print(key,label,0,flush=True)
 if early:print(key,'forward',*[round(100*result['forward']['stats'][v],4) for v in ('ret','dd','mdd','weak12')],flush=True)
 return result
if __name__=='__main__':
 s=execution()
 result=dict(models={names[m]:run_all(m,s) for m in range(3)})
 save(pub/'finalists.json',result)
