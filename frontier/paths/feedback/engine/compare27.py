"""Matched entry opportunities versus rescanning, with equal-clock, earlier-date environmental controls."""
from flow27 import *
from export26 import table,stamp
fixedNames=['不通过再扫描','只取消原信号','不通过减半']
actionList=['scan','drop','reduce']
metricTitles=['周均净收益','周均回撤','全程最大回撤','累计净收益','清仓笔数','最差周回撤','末52周周均净收益','末52周周均回撤']
def screens(m,p,ex):
 z=plan27(m,baseline27)
 orig=sim27(z,p,ex,detail=True)
 previous=get(r26/'release'/f'{names[m]}.json')['accounts']['r1']
 for idx,key in enumerate(['daily','orders','reviews']):np.testing.assert_array_equal(orig[3+idx],previous[key])
 orders=orig[4];I=orig[3][:,6].astype(int);codes0=p[0][0]
 tickets=[]
 for o in orders[orders[:,3]==0]:
  d=int(o[0]);i=d-start;b=orders[(orders[:,3]==1)&(orders[:,10]==d)]
  closed=bool(len(b) and b[-1,9]==2)
  pnl=float((b[:,5]*b[:,6]-b[:,7]).sum()-o[5]*o[6]-o[7])
  if not closed:
   q=list(orig[3][-1,11::3]);pnl+=orig[3][-1,13+3*q.index(o[2])]
  u=int(o[1]-1)
  assert u==codes0[I[i],1]
  tickets.append(dict(d=i,slot=u,code=str(codes[int(o[2])]),name=str(basic.stock_name.iloc[int(o[2])]),qty=int(o[5]),price=float(o[6]),nav=float(o[14]),pnl=float(pnl),bp=float(1.e4*pnl/o[14]),closed=closed))
 np.testing.assert_allclose(sum(t['pnl'] for t in tickets),orig[3][-1,0]-100000.,atol=1.e-5)
 # Original positions are assigned to the quarter of entry. Count only completed round-trips for attribution.
 period=[]
 for lo,hi in ((start,anchor),(anchor,T),(start,T)):
  groups=[]
  for r,l in [(0,1),(1,6),(6,24),(24,45),(0,45)]:
   subset=[t for t in tickets if lo<=t['d']+start<hi and r<=t['slot']<l]
   a=np.array([t['bp'] for t in subset if t['closed']]);pnl=sum(t['pnl'] for t in subset if t['closed'])
   groups.append(dict(total=len(subset),n=len(a),positive=int((a>0).sum()),median=float(np.median(a)) if len(a) else None,mean=float(a.mean()) if len(a) else None,sum=float(a.sum()),pnl=float(pnl)))
  period.append(groups)
 results=[];allrows=[];details=[]
 for gate,title in enumerate(labels):
  cases=[]
  failed=[i for i,t in enumerate(tickets) if not p[4][start+t['d'],t['slot'],gate]]
  for op,how in enumerate(actionList):
   plan,req=change(z,p,gate,how)
   curve=sim27(plan,p,ex,detail=True,orders=req)
   J=curve[3][:,6].astype(int)
   if how=='drop':assert ((I==J)|(J<0)).all()
   if how=='reduce':assert (I==J).all()
   changed=int(((J>=0)&(I>=0)&(I!=J)).sum());lost=int(((J<0)&(I>=0)).sum());new=int(((J>=0)&(I<0)).sum())
   data=[metrics26(curve)]+[metrics26(sim27(plan,p,ex,k,orders=req)) for k in list(scenes.values())[1:]]
   if gate==0:np.testing.assert_allclose(previous['scenario'],data,atol=1.e-10)
   prevset=set(int(x[0]) for x in orig[4] if not x[3]);nextset=set(int(x[0]) for x in curve[4] if not x[3])
   flipped=int(sum(I[d-start]!=J[d-start] for d in prevset&nextset))
   count=int((I>=0).sum())
   cases.append(dict(action=how,lost=lost,new=new,replace=changed,unchanged=count-changed-lost,entries=len(nextset),less=len(prevset-nextset),extra=len(nextset-prevset),flipped=flipped,metrics=data))
   for i,row in enumerate(data):allrows.append([people[m],gate,title,fixedNames[op],scLabels[i],count,lost,new,changed,len(nextset),len(prevset-nextset),len(nextset-prevset),flipped,*row])
  for j in failed:
   a=tickets[j];details.append([people[m],gate,title,date(a['d']+start),times[a['slot']],a['name'],a['code'],a['qty'],a['price'],a['nav'],a['pnl'],a['bp'],int(a['closed'])])
  results.append(dict(gate=gate,failed=failed,cases=cases))
 # Time-placebo: retain today's original market gate, replace only the additional test by a prior day's
 # test at exactly the same time. First six observations remain distinct from later sessions.
 controls={}
 st=bars();origBreadth=market()[:,:,0]
 neutral=np.ones_like(origBreadth)
 raw,_=flags(m,st,neutral)
 q=list(p)
 for g in (3,4,7,8,9,10,11,12,13,14,16,17,18,19,20,22,25,26,28,29,30,31,32):
  mask=np.zeros_like(origBreadth,dtype=bool);out=[]
  for lag in range(61):
   mask[start:]=(origBreadth[start:]>=.45)&raw[start-lag:T-lag,:,g]
   if lag==0:np.testing.assert_array_equal(mask[start:],p[4][start:,:,g])
   q[4]=mask[:,:,None]
   v=sim27(z,q,ex)
   out.append(metrics26(v))
  np.testing.assert_allclose(out[0],results[g]['cases'][0]['metrics'][0],atol=1e-11)
  controls[g]=out
 return dict(base=tickets,period=period,filters=results,controls=controls),allrows,details
def main():
 s=execution();ex=extra();tic=time.time()
 report=dict(models={},labels=labels,how=fixedNames,description=explain,special=special27,metrics=metricTitles)
 rows=[['系统','条件编号','环境','处理','成交情境','原信号数','原信号取消','新增信号','股票或时点替换','开仓数','少买天数','多买天数','同日换股或换时点成交',*metricTitles]]
 examples=[['系统','条件编号','条件','买入日','原信号时刻','名称','代码','数量','买入均价','前权益','原净损益','相对买前权益的基点','已清仓']]
 placebo=[['系统','条件','环境提前交易日数',*metricTitles]]
 slots=[['系统','区间','时段','开仓数','平仓数','盈利数','平均基点','中位基点','合计净损益元']]
 for m,who in enumerate(names):
  p,lev=get27(m,s);ans,logs,fail=screens(m,p,ex)
  rows+=logs;examples+=fail;report['models'][who]=ans
  for key,values in ans['controls'].items():
   for lag,v in enumerate(values):placebo.append([people[m],labels[key],lag,*v])
  for seg,groups in zip(['前104周','末52周','全部'],ans['period']):
   for t,g in zip(['09:35','09:40至10:00','10:05至11:30','13:05至14:45','全日'],groups):
    slots.append([people[m],seg,t,g['total'],g['n'],g['positive'],g['mean'],g['median'],g['pnl']])
  print(who,len(logs),len(fail),round(time.time()-tic,1),flush=True)
  del p;gc.collect()
 save(pub/'comparison.json',report)
 for key,v in zip(['actions','removed','lagged','slots'],[rows,examples,placebo,slots]):table(pub/f'{key}.csv',v)
if __name__=='__main__':main()
