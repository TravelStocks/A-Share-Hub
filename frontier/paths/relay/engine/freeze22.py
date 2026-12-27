from budget22 import *
from common18 import basic
import csv
def summary(runs):
 v=np.array([q[0] for q in runs])
 return dict(ret=float(v[0,1]),dd=float(v[0,2]),minimum=float(v[:,1].min()),worst=float(v[:,2].min()),count=int(v[:,6].min()),mdd=float(v[0,4]))
def freeze(m,p,models):
 rows=[]
 for tag,account in models.items():
  for i,row in enumerate(account['policies']):
   budgets=[a['budget'][i] for a in account['calibration']]
   plan=path([[*plans[tag][:6],sz,*plans[tag][7:]] for sz in budgets])
   runs=[calc(plan,p,k,False,start,anchor) for k in scenes.values()]
   np.testing.assert_allclose(np.array(row['weekly'])[:104],np.column_stack(runs[0][1:3]),atol=1.e-10)
   rows.append((tag,i,summary(runs),dict(ret=row['cases'][0]['ret'],count=row['minTrades'],worst=row['worstDD']),plan))
 out={}
 for kind,at,n,l in [('past',2,48,anchor),('full',3,72,start)]:
  ok=[q for q in rows if q[at]['count']>=n and q[at]['worst']>=-.03]
  tag,i,a,stats,plan=max(ok,key=lambda q:q[at]['ret'])
  runs=[calc(plan,p,k,k==0,l,T) for k in scenes.values()]
  seq=models[tag]['calibration']
  key=names[m]+'-budget-'+kind
  result=dict(train=a,mode=tag,ix=i,rule=plans[tag],passed=len(ok),cases=[describe(r[0]) for r in runs],summary=summary(runs),
    budgets=[a['budget'][i] for a in seq],weekly=np.column_stack(runs[0][1:3]).tolist())
  if kind=='full':np.testing.assert_allclose(result['weekly'],models[tag]['policies'][i]['weekly'],atol=1.e-10)
  print(key,tag,i,len(ok),*[round(100*result['summary'][k],3) for k in ('ret','dd','mdd','minimum')],result['budgets'],flush=True)
  out[kind]=result
  with (pub/(key+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
   writer=csv.writer(f)
   writer.writerow('日期 时段 股票代码 简称 方向 股数 均价 费用及滑点 剩余现金 开仓日 原定单笔预算百分数'.split())
   for d,k,j,side,want,amount,px,cost,cash,why,owner,*rest in runs[0][4]:
    writer.writerow([date(int(d)),stamp(k),str(codes[int(j)]),basic.stock_name.iloc[int(j)],['买入','分批卖','清仓'][int(why)],amount,px,cost,cash,date(int(owner)),plan[int(owner),6]])
 out['train']=[s[2] for s in rows]
 return out
if __name__=='__main__':
 s=execution();b=get(pub/'budget.json')
 save(pub/'frozen.json',{who:freeze(m,load22(m,s),b['models'][who]) for m,who in enumerate(names)})
