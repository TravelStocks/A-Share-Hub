"""Identical ranking and exit, one clock and one sizing change only."""
from walk22 import *
import csv
sizes=list(range(15,96,5))
def replay(m,s):
 p=load22(m,s)
 rows=np.array([[t,*fixed[1:6],b,*fixed[7:]] for t,b in itertools.product(range(12),sizes)],'i')
 lookup=get(pub/'report.json')['models'][names[m]]['accounts']
 tables={}
 selected={}
 for h,n in [(anchor,48),(T,72)]:
  v=np.stack([evaluate(start,h,rows,*p,k) for k in primary],axis=1)
  r,dd,mdd,count,vol,tot,win,worst,drop,sub,trim=v.transpose(2,0,1)
  ok=(count.min(1)>=n)&(dd.min(1)>=-.03)
  score=.5*r.min(1)+.25*drop.min(1)+.25*sub.min(1)
  assert ok.any()
  i=int(np.argmax(np.where(ok,score,-np.inf)))
  metric='full' if h==T else 'train'
  b=rows[i]
  tables[metric]=v.reshape(12,len(sizes),5,11).tolist()
  selected[metric]=dict(clock=int(b[0]),size=int(b[6]),score=float(score[i]),eligible=int(ok.sum()),hits=int((ok&(r.min(1)>=.018)).sum()))
  if h==T:
   for t,name in enumerate(times):
    a=lookup['time'+str(t)]
    zs=[a['stats']]+[a['scenario'][u] for u in ['buy','sell','both','reset']]
    for f,q in zip(tables[metric][t][sizes.index(45)],zs):
     np.testing.assert_allclose(f[:4],[q[k] for k in ['ret','dd','mdd','count']],atol=1.e-10)
  results={};l=anchor if h==anchor else start
  for label,k in scenes.items():
   curve=calc(b[None,:],p,k,k==0,l,T)
   results[label]=describe(curve[0])
   if not k:
    selected[metric]['weekly']=np.column_stack(curve[1:3]).tolist()
    with (pub/f'{names[m]}-size-{metric}.csv').open('w',encoding='utf-8-sig',newline='') as handle:
     csvout=csv.writer(handle);csvout.writerow('规则区间 观察时点 单笔预算 交易日 时段 代码 方向 股数 均价 费用及滑点 剩余现金 开仓日'.split())
     for d,k2,j,side,want,n1,px,fee,left,why,owner,*_ in curve[4]:
      csvout.writerow(['前段选定后段重启' if h==anchor else '全期事后选择',times[b[0]],str(b[6])+'%',date(int(d)),stamp(k2),str(codes[int(j)]),['买入','分批卖','清仓'][int(why)],n1,px,fee,left,date(int(owner))])
  selected[metric]['cases']=results
  print(names[m],metric,times[b[0]],b[6],int(ok.sum()),np.round(v[i,0,:2]*100,3),np.round([100*results['normal'][k] for k in ['ret','dd','total','mdd']],3),flush=True)
 return dict(tables=tables,selected=selected)
if __name__=='__main__':
 s=execution()
 obj=dict(times=times,sizes=sizes,fields=['ret','dd','mdd','count','vol','total','win','worst','without4','minYear','without1'],models={k:replay(m,s) for m,k in enumerate(names)})
 save(pub/'size.json',obj)
