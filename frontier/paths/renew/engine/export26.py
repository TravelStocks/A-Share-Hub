"""Keep entry evidence and every decision to renew. High numbers from full-history searches are diagnostics."""
from research26 import *
from collections import Counter
modes={'r0':'原计划卖出','r1':'仅在封板时续持',**{f'r{i}':t for i,t in enumerate(styles) if i>=2},'walk':'逐季选续持条件','joint':'逐季联合选参','defense':'逐季限制仓位','direct':'逐季只选入场与原卖点','extend':'逐季强制考虑续持','highest':'事后基准最高','lowest':'事后五种情境最低值较高','robust':'事后兼顾分段'}
def code(j):return str(codes[int(j)])
def stamp(k):
 t=570+int(k)*5+(90 if k>=24 else 0)
 return f'{t//60:02d}:{t%60:02d}'
def at(t):
 d,k=divmod(int(t),48)
 return (date(d)+' '+stamp(k)) if d<T else '样本期后'
def table(file,rows):
 with file.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
def ledger(m,s,ex):
 who=names[m];p=getpack(m,s)
 arrays=p[0];ids=arrays[0];_,x=data();ix=np.load(old25/'build'/f'policy{m}.npz')['ix']
 env=market()
 post=get(work/f'search{m}-{T}.json');ho=get(work/f'search{m}-{anchor}.json');seq=get(work/f'walk{m}.json')
 out=dict(days=[date(d) for d in range(start,T)],accounts={},post=post,holdout=ho,quarters=seq,symbols={})
 result=out['accounts']
 def reg(j):
  j=int(j)
  if j>=0 and str(j) not in out['symbols']:out['symbols'][str(j)]=[code(j),str(basic.stock_name.iloc[j])]
 def evidence(z,days):
  answer=[]
  for d,row in enumerate(days,start):
   tm,rank,c,b,rule,n,sz,limit,stop=z[d]
   i=int(row[6]);scanned=passed=hits=0;last=-1
   if sz>0:
    for k in searches[tm]:
     scanned+=1;last=k
     if not p[4][d,k,c]: continue
     passed+=1
     v=p[1][d,k,0,rank,b]
     if v<0:continue
     hits+=1
     if p[2][v,rank,b]>0:
      assert i==v
      break
   q=[scanned,passed,hits,int(last),*([round(float(env[d,last,t]),7) for t in (0,1,2,9)] if last>=0 else [0]*4)]
   if i>=0:
    day,k,j,age=ids[i];reg(j)
    assert day==d and k==last
    h=b if b<4 else p[3][i,rank];v=x[ix[i]]
    q+=[int(j),int(age),round(float(p[2][i,rank,b]),9),int(h),float(ex[0][d-1,j]),float(arrays[1][d,j,k,3]/100)]+[round(float(v[fields.index(t)]),7) for t in ('ret','vwap','industry','broad','bar','vol')]
   answer.append(q)
  return answer
 ref=None
 for tag,title in modes.items():
  if tag.startswith('r') and tag[1:].isdigit():plan=fixed[:4]+[int(tag[1:])]+fixed[5:]
  elif tag in seq:plan=path([q['plan'] for q in seq[tag]])
  else:plan=post[tag]['plan']
  z=daily(m,p,plan);sim=replay(m,p,ex,z)
  stat0=stat(sim);cur=sim[3]
  for row in sim[4]:reg(row[2])
  sc=[metrics26(sim)]+[metrics26(replay(m,p,ex,z,k,False)) for k in list(scenes.values())[1:]]
  entered=np.flatnonzero(cur[:,5]==1).tolist()
  if tag=='r0':
   ref=cur.copy();refset=set(entered);ev=evidence(z,cur)
   v=baseline(m)[1]
   np.testing.assert_allclose(v['stats'],sc,atol=1.e-11)
   np.testing.assert_allclose(v['weekly'],np.column_stack(sim[1:3]),atol=1.e-11)
  isfixed=tag[1:].isdigit()
  if isfixed:np.testing.assert_array_equal(ref[:,6],cur[:,6])
  if tag in ['highest','lowest','robust']:
   for row,t in zip(sc,post[tag]['train']):
    np.testing.assert_allclose(row[:5],[t[i] for i in (0,1,2,5,3)],atol=1e-10)
  skip=sorted(refset-set(entered));new=sorted(set(entered)-refset)
  r=sim[5]
  flags=dict(signals=int((cur[:,6]>=0).sum()),entries=len(entered),kept=int((r[:,14]==1).sum()),renewed=len(set(r[r[:,14]==1,3])),delayed=len(set(row[10] for row in sim[4] if row[3]==1 and int(row[0])*48+int(row[1])>row[11])),missed=skip,extra=new,reason=dict(Counter(str(int(cur[i,5])) for i in skip)))
  ans=dict(plan=z[start:].tolist(),stats=stat0,scenario=sc,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=r.tolist(),flags=flags,signals=ev if isfixed else evidence(z,cur))
  result[tag]=ans
 print(who,len(result),sum(len(v['orders']) for v in result.values()),flush=True)
 save(pub/f'{who}.json',out)
 return out
def summary():
 main=dict(models={},modes=modes,names=names,people=people,conditions=conditions,styles=styles,states=states,climates=gates20,special=rules20,definitions=definitions,timing=timing,methods=multipliers,sales=exits,scenes=scLabels,times=times,start=start)
 scen=[['系统','账户','情境','周均净收益','周均回撤','全程最大回撤','累计净收益','清仓数','最差周回撤','末52周周均净收益','末52周周均回撤']]
 weekly=[['系统','账户','周序号','周末日历日期','周净收益','周内回撤']]
 fills=[['系统','方案','成交时间','证券代码','名称','方向','委托股数','成交股数','均价','模拟费用','现金余额','原开仓日','本次计划执行时点','操作前权益']]
 logs=[['系统','方案','股票代码','名称','开仓日','本次观察截止时间','原定卖出','更新后计划时间','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比']]
 byday=[['系统','方案','日期','权益','可用现金','当周已发生最大回撤','持仓只数','停买','状态','择时时段','分歧扣分','市场条件','初选卖点','续持规则','最长期限','单笔上限百分比','持仓上限','停买基点','首选代码','证券简称','观察时点','净分','原定卖点']]
 decisions=['执行原方案','续持','未达条件','到期退出','无有效收线']
 import datetime as dt
 weeks26=[str(dt.date(2024,1,5)+dt.timedelta(days=i*7)) for i in range(156)]
 main['fridays']=weeks26
 for m,who in enumerate(names):
  person=people[m]
  pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model
  for tag,v in pack['accounts'].items():
   base=[person,modes[tag]]
   model[tag]={k:v[k] for k in ['stats','flags','scenario','weekly']}
   for i,row in enumerate(v['weekly']):weekly.append([*base,i+1,weeks26[i],*row])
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
    byday.append([*base,pack['days'][i],*day[:4],int(day[4]),states[int(day[5])],timing[tm],multipliers[r],rules20[m] if c==3 else gates20[c],exits[b],styles[rule],n,sz,limit,stop,*sig])
  del pack
 save(pub/'summary.json',main)
 for key,rows in [('scenarios',scen),('weekly',weekly),('fills',fills),('reviews',logs),('daily',byday)]:
  table(pub/f'{key}.csv',rows);print(key,len(rows)-1,flush=True)
if __name__=='__main__':
 if len(sys.argv)==1:
  s=execution();ex=extra()
  for m in range(3):
   ledger(m,s,ex);gc.collect()
 summary()
