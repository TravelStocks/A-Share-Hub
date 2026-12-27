"""Concentration risk and all full-search survivors.
Remove the relevant signal on its original date and recompute every subsequent fill from cash."""
from export30 import *
labels30=['全交易','去掉最大盈利一笔','去掉盈利前三笔','去掉盈利前五笔','去掉最大亏损一笔']
def ranking(a):
 orders=np.asarray(a)
 if not len(orders):return []
 result=[]
 for row in orders[orders[:,3]==0]:
  d,j=int(row[0]),int(row[2]);sales=orders[(orders[:,3]==1)&(orders[:,10]==d)]
  if not len(sales) or sales[-1,9]!=2:continue
  pnl=(sales[:,5]*sales[:,6]-sales[:,7]).sum()-row[5]*row[6]-row[7]
  result.append([d-start,code(j),str(basic.stock_name.iloc[j]),float(pnl),float(pnl/row[14]),int(sales[-1,0])-start])
 return sorted(result,key=lambda z:-z[4])
def stress(m,p,a,ex,lines,allrows):
 who=names[m];pack=get(pub/f'{who}.json')
 select,*_=prepare(m,p,a)
 def omit(z,req,buys,title,expected):
  out=[];ref=p[0][0]
  for ix,block in enumerate([[],buys[:1],buys[:3],buys[:5],buys[-1:]]):
   new=[v.copy() for v in req]
   for i,stock,*_ in block:
    assert code(ref[new[3][0,i+start],2])==stock
    new[3][0,i+start]=-1
   v=metrics26(sim27(z,p,ex,orders=new));out.append(v)
   if not ix:np.testing.assert_allclose(v,expected,atol=1e-11)
   lines.append([people[m],title,labels30[ix],'、'.join(date(d+start)+' '+c+' '+s for d,c,s,*_ in block),*v])
  return out
 obj=dict(tests={},hits=[])
 for tag,item in pack['accounts'].items():
  z,req=select(tag)
  trades=ranking(item['orders']);assert len(trades)==item['stats']['count']
  obj['tests'][tag]=dict(top=trades[:5],bottom=trades[-1:],stats=omit(z,req,trades,modes30[tag],item['scenario'][0]))
 for i,row in enumerate(get(work/f'hit{m}-{T}.json')):
  z=plan27(m,row['plan']);req=assemble27(z,p)
  q=sim27(z,p,ex,detail=True,orders=req)
  digest=hsh(q[4]);assert digest==row['train']['digest']
  b=ranking(q[4]);seq=row['train']['scenario']+[metrics26(sim29(z,p,ex,k,orders=req)) for k in (17,18,19)]
  tests0=omit(z,req,b,'全期达标组 '+str(i+1),seq[0])
  smaller=[]
  for size in [25,45,65,80,90,95]:
   alt=z.copy();alt[:,6]=size;smaller.append(metrics26(sim27(alt,p,ex)))
  quarters=[metrics26(sim27(z,p,ex,0,False,lo,hi,req)) for lo,hi in [(start,anchor),(anchor,T)]]
  obj['hits'].append(dict(plan=row['plan'],path=digest,scenario=seq,top=b[:5],test=tests0,sizing=smaller,windows=quarters))
  for label,stats in zip(cases29,seq,strict=True):
   tm,r,c,e,rule,h,sz,slots,stop=row['plan']
   allrows.append([people[m],i+1,digest,label,timing[tm],titles[r],labels[c],exits[e],styles[rule],h,sz,slots,stop,*stats])
  print(who,i+1,round(seq[0][0]*100,3),sum(t[0]>=.018 and t[1]>=-.03 for t in seq),np.round(np.array(tests0)[:,0]*100,3),flush=True)
 return obj
if __name__=='__main__':
 lines=[['策略','账户','对照','事后跳过的开仓日与股票',*metricTitles]]
 allrows=[['系统','组号','独立路径标识','情境','择时','排序','市场条件','初始卖点','续持','最长期限','单笔上限百分比','持仓上限','停买基点',*metricTitles]]
 engine=execution();ex=extra();obj=dict(labels=labels30,sizes=[25,45,65,80,90,95],models={})
 for m,who in enumerate(names):
  p,a=bundle30(m,engine)
  obj['models'][who]=stress(m,p,a,ex,lines,allrows)
  del p,a;gc.collect()
 save(pub/'stress.json',obj);table(pub/'stress.csv',lines);table(pub/'hits.csv',allrows)
