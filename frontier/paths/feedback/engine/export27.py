"""Entry decisions backed by contemporaneous cohort observations and complete self-financed ledgers."""
from flow27 import *
from export26 import code,stamp,at,table
from compare27 import metricTitles,actionList,fixedNames
import datetime as dt,hashlib
methods27={'joint':'逐季联合选择','walk':'逐季只选环境','noFlow':'逐季不加新条件','defense':'逐季限制仓位','morning':'逐季仅早盘','consistent':'逐季双段筛选'}
constants={f'f{i}':v for i,v in enumerate(labels)}
controls={how+str(i):f'{k} · {labels[i]}' for i in [3,4,6] for how,k in [('drop','只取消'),('reduce','减半')]}
postNames={'highest':'事后 · 主搜索最高','floor':'事后 · 五情境优先','balanced':'事后 · 兼顾分段','cross':'追加 · 15 分钟改善','tight':'追加 · 2% 停买'}
modes={**constants,**controls,**methods27,**postNames}
modes['f0']='上轮 · 封板续持对照'
def whole():
 st=bars();a=market();meta=get(pub/'calendar.json')
 def trim(x):
  ar=np.round(x,9)
  return [[float(v) if np.isfinite(v) else None for v in y] for y in ar]
 meta['values']=np.round(st[start:],10).tolist()
 meta['original']=np.round(a[start:,:,0],10).tolist()
 meta['passes']={};meta['style']={}
 for i,who in enumerate(names):
  p,t=flags(i,st,a[:,:,0])
  meta['passes'][who]=np.sum(p[start:]*np.left_shift(np.int64(1),np.arange(len(labels))),axis=2).tolist()
  meta['style'][who]=t[start:,:,0].astype(int).tolist()
  if i==0:
   meta['cashHistory']=trim(t[start:,:,1]);meta['priorPremium']=trim(t[start:,:,2])
 save(pub/'intraday.json',meta)
def ledger(m,engine,ex):
 who=names[m];p,lev=get27(m,engine)
 post=get(work/f'sweep{m}-{T}.json');ho=get(work/f'sweep{m}-{anchor}.json');seq=get(work/f'walk{m}.json')
 comp=get(pub/'comparison.json')['models'][who]
 out=dict(days=[date(d) for d in range(start,T)],accounts={},post=post,holdout=ho,quarters=seq,symbols={})
 result=out['accounts'];ids=p[0][0];_,x=data();ix=np.load(old25/'build'/f'policy{m}.npz')['ix'];env=market()
 def reg(j):
  j=int(j)
  if j>=0 and str(j) not in out['symbols']:out['symbols'][str(j)]=[code(j),str(basic.stock_name.iloc[j])]
 def proof(z,days,how):
  answer=[]
  for d,row in enumerate(days,start):
   tm,rank,c,b,rule,n,sz,limit,stop=z[d]
   i=int(row[6]);scanned=passed=hits=0;last=-1;gate=c if how=='scan' else 0
   if sz>0:
    for k in searches[tm]:
     scanned+=1;last=k
     if not p[4][d,k,gate]:continue
     passed+=1
     v=p[1][d,k,0,rank,b]
     if v<0:continue
     hits+=1
     if p[2][v,rank,b]>0:
      assert (i<0 and how=='drop' and not p[4][d,k,c]) or i==v
      break
   q=[scanned,passed,hits,int(last),*([round(float(env[d,last,t]),8) for t in (0,1,2,9)] if last>=0 else [0]*4)]
   if i>=0:
    day,k,j,age=ids[i];reg(j)
    assert day==d and k==last
    h=b if b<4 else p[3][i,rank];v=x[ix[i]]
    q+=[int(j),int(age),round(float(p[2][i,rank,b]),10),int(h),float(ex[0][d-1,j]),float(p[0][1][d,j,k,3]/100)]+[round(float(v[fields.index(t)]),7) for t in ('ret','vwap','industry','broad','bar','vol')]
   answer.append(q)
  return answer
 for tag,title in modes.items():
  how='scan';req=None
  if tag in constants or tag in controls:
   if tag in controls:how='drop' if tag.startswith('drop') else 'reduce'
   gate=int(tag[1:] if how=='scan' else tag[len(how):])
   z,req=change(plan27(m,baseline27),p,gate,how)
   z[:,2]=gate
  elif tag in methods27:z=plan27(m,path([q['plan'] for q in seq[tag]]))
  elif tag in post:z=plan27(m,post[tag]['plan'])
  else:z=plan27(m,[3,0,21,2,6,5,90,3,200 if tag=='tight' else 300])
  sim=sim27(z,p,ex,detail=True,orders=req);cur=sim[3];st=stat(sim)
  sc=[metrics26(sim)]+[metrics26(sim27(z,p,ex,k,orders=req)) for k in list(scenes.values())[1:]]
  for row in sim[4]:reg(row[2])
  opened=set(np.flatnonzero(cur[:,5]==1).tolist())
  if tag=='f0':ref=cur.copy();refset=opened
  if tag in constants or tag in controls:
   check=comp['filters'][gate]['cases'][actionList.index(how)]
   np.testing.assert_allclose(check['metrics'],sc,atol=1.e-10)
  if tag in ['highest','floor','balanced']:
   for row,t in zip(sc,post[tag]['train']):
    np.testing.assert_allclose(row[:5],[t[i] for i in (0,1,2,5,3)],atol=1e-10)
  flags0=dict(signals=int((cur[:,6]>=0).sum()),entries=len(opened),kept=int((sim[5][:,14]==1).sum()),missed=sorted(refset-opened),extra=sorted(opened-refset),different=np.flatnonzero(cur[:,6]!=ref[:,6]).tolist(),turns=sum(int(cur[i,6]!=ref[i,6]) for i in refset&opened))
  result[tag]=dict(plan=z[start:].tolist(),stats=st,action=how,scenario=sc,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags0,signals=proof(z,cur,how))
 print(who,len(result),sum(len(v['orders']) for v in result.values()),flush=True)
 save(pub/f'{who}.json',out)
def summary():
 main=dict(models={},modes=modes,names=names,people=people,conditions=conditions,styles=styles,states=states,climates=labels,special=special27,explain=explain,timing=timing,scans=[list(map(int,u)) for u in searches],methods=multipliers,sales=exits,scenes=scLabels,times=times,start=start)
 scen=[['系统','账户','情境',*metricTitles]]
 weekly=[['系统','账户','周序号','周末日历日期','周净收益','周内回撤']]
 fills=[['系统','方案','成交时间','证券代码','名称','方向','委托股数','成交股数','均价','模拟费用','现金余额','原开仓日','本次计划执行时点','操作前权益']]
 logs=[['系统','方案','股票代码','名称','开仓日','本次观察截止时间','原定卖出','更新后计划时间','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比']]
 byday=[['系统','方案','日期','权益','可用现金','当周已发生最大回撤','持仓只数','停买','状态','择时时段','分歧扣分','市场条件','初选卖点','续持规则','最长期限','单笔上限百分比','持仓上限','停买基点','首选代码','证券简称','观察时点','净分','原定卖点']]
 decisions=['执行原方案','续持','未达条件','到期退出','无有效收线']
 fridays=[str(dt.date(2024,1,5)+dt.timedelta(days=i*7)) for i in range(156)]
 main['fridays']=fridays
 for m,who in enumerate(names):
  person=people[m];pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model
  for tag,v in pack['accounts'].items():
   base=[person,modes[tag]]
   model[tag]={k:v[k] for k in ['stats','flags','scenario','weekly']}
   for i,row in enumerate(v['weekly']):weekly.append([*base,i+1,fridays[i],*row])
   for t,row in zip(scLabels,v['scenario']):scen.append([*base,t,*row])
   for row in v['orders']:
    d,k,j,side,want,take,px,fee,cash,why,buy,t,z,x,nav=row[:15]
    fills.append([*base,at(d*48+k),*lookup[str(int(j))],'卖出' if side else '买入',want,take,px,fee,cash,date(int(buy)),at(t),nav])
   for row in v['reviews']:
    d,k,j,buy,r,orig,new,*rest=row
    logs.append([*base,*lookup[str(int(j))],date(int(buy)),date(int(d))+' '+('15:00' if k==47 else stamp(k+1)),at(orig),at(new),styles[int(r)],decisions[int(rest[-1])],*rest[:-1]])
   for i,(day,facts,plan) in enumerate(zip(v['daily'],v['signals'],v['plan'])):
    tm,r,c,b,rule,n,sz,limit,stop=plan
    sig=[*lookup[str(facts[8])],times[facts[3]],facts[10],exits[facts[11]]] if len(facts)>8 else ['']*5
    byday.append([*base,pack['days'][i],*day[:4],int(day[4]),states[int(day[5])],timing[tm],multipliers[r],labels[c],exits[b],styles[rule],n,sz,limit,stop,*sig])
  del pack
 save(pub/'summary.json',main)
 for key,rows in [('scenarios',scen),('weekly',weekly),('fills',fills),('reviews',logs),('daily',byday)]:
  table(pub/f'{key}.csv',rows);print(key,len(rows)-1,flush=True)
if __name__=='__main__':
 if len(sys.argv)==1:
  whole();s=execution();ex=extra()
  for m in range(3):
   ledger(m,s,ex);gc.collect()
 summary()
