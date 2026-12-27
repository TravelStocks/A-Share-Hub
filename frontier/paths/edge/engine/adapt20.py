"""Replay the locked families with 52-week cash restarts and only lagged risk budgets."""
from recheck20 import *
import csv
modes20={'frozen':'前段选定预算','half':'预算减半','lag':'按前 8 周和 26 周调节','tight':'按前 4 周和 13 周调节'}
def main(m,p,report):
 who=names[m]
 ref=get(work/f'split{m}.json')
 tag=ref['family'];budget=ref['budget']
 q=path([x['plan'] for x in report['models'][who]['accounts'][tag]['quarters']])
 assert (q[start:,6]>0).all()
 options=[size for size in cashgrid if size<=budget]
 old=np.empty((len(options),5,156,2))
 for i,size in enumerate(options):
  tmp=q.copy();tmp[:,6]=size
  for j,k in enumerate(primary):
   result=calc(tmp,p,k)
   old[i,j]=np.column_stack(result[1:3])
   got=report['models'][who]['budget'][tag][cashgrid.index(size)]['stats'][j]
   np.testing.assert_allclose(old[i,j].mean(0),got[:2],atol=1.e-10)
 output=dict(family=tag,limit=budget,options=options,riskDD=old[:,:,:,1].tolist(),variants={})
 for mode in modes20:
  plan=q.copy()
  clockbud=[];checks=[]
  for w in range(104,156):
   short,long,threshold=(4,13,-.02) if mode=='tight' else (8,26,-.025)
   past=old[:,:,w-long:w,1]
   # Only completed weeks. Use the most negative of the five average drawdowns at each span.
   bounds=np.column_stack([past[:,:,-short:].mean(2).min(1),past.mean(2).min(1)])
   ok=(bounds>=threshold).all(1)
   if mode=='frozen':sz=budget
   elif mode=='half':sz=budget//2
   else:sz=options[int(np.logical_and.accumulate(ok).sum()-1)] if ok[0] else 0
   checks.append(bounds.tolist());clockbud.append(sz)
   plan[weeks==w+weeks[start],6]=sz
  validation={};days=[];fills=[]
  for label,k in scenes.items():
   a=calc(plan,p,k,not k,anchor,T)
   stat=describe(a[0]);validation[label]=stat
   if mode=='frozen':
    for f,v in ref['validation'][list(scenes).index(label)].items():
     assert abs(stat[f]-v)<1.e-8
   if k:continue
   weekly=np.column_stack(a[1:3]).tolist()
   if mode=='frozen':np.testing.assert_allclose(weekly,ref['weekly'],atol=1e-12)
   def code(j):return str(codes[int(j)]) if j>=0 else ''
   def mark(k):
    minute=570+5*k+(90 if k>=24 else 0)
    return f'{minute//60:02}:{minute%60:02}'
   for d,row in enumerate(a[3],anchor):
    nav,balance,dd,live,locked,status,i,at,pre,weight,avail=row[:11]
    i=int(i)
    c=code(p[0][0][i,2]) if i>=0 else ''
    holdings=[[code(row[j]),float(row[j+1]),float(row[j+2])] for j in [11,14,17] if row[j]>=0]
    assert abs(sum(t[2] for t in holdings)+balance-nav)<1.e-6
    days.append([date(d),int(plan[d,6]),c,mark(int(at)) if at>=0 else '',int(status),float(nav),float(balance),float(dd),holdings])
   for d,k,j,side,want,qty,px,cost,cash,why,owner,at,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in a[4]:
    fills.append([modes20[mode],date(int(d)),mark(int(k)),code(j),basic.stock_name.iloc[int(j)],['买入','分批卖','清仓'][int(why)],float(qty),float(px),float(cost),float(cash),date(int(owner)),int(plan[int(owner),6])])
  print(who,mode,min(clockbud),max(clockbud),round(np.mean(clockbud),1),*[round(validation['normal'][x]*100,4) for x in ('ret','dd','mdd','total')],validation['normal']['count'],flush=True)
  output['variants'][mode]=dict(validation=validation,weekly=weekly,budgets=clockbud,checks=checks,days=days,fills=fills)
 with (pub/f'{who}-check.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('预算方法 日期 时段 代码 简称 操作 股数 均价 费用及滑点 剩余现金 开仓日 预算百分数'.split())
  for b in output['variants'].values():w.writerows(b['fills'])
 return output
if __name__=='__main__':
 r=get(pub/'report.json')
 s=execution()
 obj=dict(modes=modes20,first=date(anchor),last=date(T-1),models={})
 for m in range(3):obj['models'][names[m]]=main(m,load20(m,s),r)
 save(pub/'adapt.json',obj)
