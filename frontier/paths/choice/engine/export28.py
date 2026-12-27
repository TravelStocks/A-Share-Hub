"""Auditable ledgers, same-time nominations, descriptive pair diagnostics and stress runs."""
from switch28 import *
import datetime as dt
methods28={'joint':'逐季 · 股票日加权','legacy':'逐季 · 原合成评分','allScores':'逐季 · 含对照与备选','linear':'逐季 · 股票日线性','raw':'逐季 · 逐次线性','omitted':'逐季 · 去掉难卖行','single':'逐季 · 股票日合成','selective':'逐季 · 限制首选','defense':'逐季 · 25% 上限','early':'逐季 · 早盘','ordinal':'逐季 · 按出现顺序','blended':'逐季 · 顺序合成','first':'逐季 · 首次训练','alternative':'逐季 · 顺序备选','top':'逐季 · 顺序限制首选','ordinalDefense':'逐季 · 顺序限仓'}
variants={f'f{i}':'仅换评分 · '+ranks[i] for i in range(len(ranks))}
post={'highest':'事后 · 基准最高','floor':'事后 · 五情境优先','robust':'事后 · 兼顾稳定性'}
research={**choices,'adaptive':'逐季只换股票'}
modes={**research,**methods28,**variants,**post}
def export(m,s,ex):
 p,aux=load28(m,s)
 check(m,p,ex)
 who=names[m];z0=seq27(m);cases,adaptive,extras=plan(m,p,aux,ex)
 w=dict(get(work/f'walk{m}.json'),**get(work/f'ord{m}.json'))
 out=dict(symbols={},days=[date(d) for d in range(start,T)],accounts={},details={},adaptive=adaptive,quarters=w,post=get(work/f'sweep{m}-{T}.json'),early=get(work/f'sweep{m}-{anchor}.json'))
 it=out['accounts'];sym=out['symbols']
 ids=p[0][0];x=data()[1];ix=aux[4];nth=np.load(work/'nth.npy');keys=ids[:,0]*45+ids[:,1]
 env=market();ref=cases['reference'][-1][0];fieldIds=[fields.index(key) for key in ('ret','vwap','industry','broad','bar','vol','distHigh','sameTotal','eventLift','since','strong','lead')]
 def reg(j):
  j=int(j)
  if j>=0 and str(j) not in sym:sym[str(j)]=[code(j),str(basic.stock_name.iloc[j])]
  return j
 for d,(n,c,other,gap,top,score,votes) in extras.items():
  i=ref[d];k=ids[i,1];r,b=z0[d,1],z0[d,3]
  l,h=np.searchsorted(keys,[d*45+k,d*45+k+1])
  pool=np.arange(l,h);pool=pool[np.argsort(-aux[3][pool,r,b],kind='stable')]
  assert len(pool)==n and i==pool[0]
  sale=cases['reference'][2][0,d,3]
  line=[]
  for q in pool:
   row=[reg(ids[q,2]),int(nth[ix[q]]),int(ids[q,3]),float(aux[3][q,r,b]),float(p[2][q,r,b]),float(p[2][q,22,sale]),votes.count(q),float(p[2][q,20,sale]),float(p[2][q,21,sale])]
   line.append(row)
  out['details'][str(d-start)]=dict(c=c,n=n,gap=gap,pool=line)
 for tag in modes:
  req=None
  if tag in research:z=z0;req=cases[tag]
  elif tag in methods28:z=path([q['plan'] for q in w[tag]])
  elif tag in post:z=plan27(m,out['post'][tag]['plan'])
  else:z=z0.copy();z[:,1]=int(tag[1:])
  if req is None:req=assemble27(z,p)
  sim=sim27(z,p,ex,0,True,orders=req);cur=sim[3];st=stat(sim)
  sc=[metrics26(sim)]+[metrics26(sim27(z,p,ex,k,orders=req)) for k in list(scenes.values())[1:]]
  sel=req[3][0];source=req[2][0,:,3]
  assert (cur[:,6]==sel[start:]).all()
  picks=[];facts=[]
  for d in range(start,T):
   i=sel[d];tm,r,c,b=z[d,:4]
   if i<0:
    picks.append([-1,-1,-1]);facts.append([]);continue
   day,k,j,age=ids[i];reg(j);assert d==day
   assert p[4][d,k,c] and p[5][tm,k]
   sale=source[d]
   picks.append([int(k),int(j),int(sale)])
   vals=x[ix[i],fieldIds]
   fact=[int(nth[ix[i]]),int(age),int(aux[2][d,k]),float(p[2][i,r,b]),float(p[2][i,r,sale]),float(p[2][i,22,sale]),float(ex[0][d-1,j]),p[0][1][d,j,k,3]/100.]
   fact+=[float(u) if np.isfinite(u) else None for u in vals]+[float(env[d,k,h]) for h in (0,1,2,9)]
   facts.append(fact)
  for row in sim[4]:reg(row[2])
  a=sel[start:];b=ref[start:];orig=it.get('reference',{}).get('daily',cur)
  flags=dict(signals=int((a>=0).sum()),entries=int((cur[:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum()),swaps=int(((a>=0)&(b>=0)&(a!=b)).sum()),skipped=int(((a<0)&(b>=0)).sum()),added=int(((a>=0)&(b<0)).sum()),spill=int(((a==b)&(a>=0)&((cur[:,5]==1)!=(np.asarray(orig)[:,5]==1))).sum()))
  it[tag]=dict(plan=z[start:].tolist(),selected=picks,stats=st,scenario=sc,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags,facts=facts)
 print(who,len(it),sum(len(a['orders']) for a in it.values()),flush=True)
 save(pub/f'{who}.json',out)
def summary():
 main=dict(models={},modes=modes,names=names,people=people,conditions=conditions,styles=styles,states=states,climates=labels,special=special27,explain=explain,timing=timing,ranks=ranks,notes=notes,sales=exits,scenes=scLabels,times=times,start=start,reference=research,how=explain28,walk=methods28,post=post,fit=get(pub/'fit.json'),clock=get(pub/'clock.json'))
 fridays=[str(dt.date(2024,1,5)+dt.timedelta(days=i*7)) for i in range(156)]
 main['fridays']=fridays
 scen=[['系统','账户','情境',*metricTitles]];weekly=[['系统','账户','周序号','周末日历日期','周净收益','周内回撤']]
 fills=[['系统','方案','成交时间','证券代码','名称','方向','委托股数','成交股数','均价','模拟费用','现金余额','原开仓日','本次计划执行时点','操作前权益']]
 logs=[['系统','方案','股票代码','名称','开仓日','本次观察截止时间','原定卖出','更新后计划时间','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比截至最晚1445']]
 daily=[['系统','方案','日期','权益','可用现金','当周已发生最大回撤','持仓只数','停买','状态','择时时段','基础排序','市场条件','初选卖点','续持规则','最长期限','单笔上限百分比','持仓上限','停买基点','入选代码','证券简称','观察时点','原排序净分','计划卖点','当日第几次进入公共池']]
 decisions=['执行原方案','续持','未达条件','到期退出','无有效收线']
 allpair=[['系统','日期','时点','共同卖点','顺位','代码','名称','原评分','状态','清仓笔数','独立账户净收益','最大回撤','费用','买入股数','清仓时点']]
 challenger=[['系统','日期','时点','原卖点','原排名','代码','名称','当日公共池出现序数','距板日','排序分','未按期限调整的分数','顺序合成同卖点','得票','顺序线性同卖点','顺序浅树同卖点']]
 mix=[['系统','抽签序号','成交情境','周均净收益','周均回撤']]
 extra=[['系统','情境','首选周均','首选回撤','首选全程最大回撤','备选周均','备选回撤','备选全程最大回撤','随机2.5%分位','随机中位','随机97.5%分位','随机低于或等于首选的比例','随机低于或等于备选的比例','随机达标次数','备选减首选','重抽下界','重抽上界','前104周差值','末52周差值']]
 chosen=[['系统','方案','开始','结束','训练起点','训练终点','最低笔数','规模','合格数','择时','排序','环境','初选卖点','续持','最长期限','单笔百分比','持仓上限','周停买基点']]
 for m,who in enumerate(names):
  person=people[m];pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model
  pairs=get(work/f'pairs{m}.json');roll=pairs.pop('mix')
  main.setdefault('pairs',{})[who]=pairs
  for i,s in enumerate(roll):
   for scene,v in zip(scLabels,s):mix.append([person,i+1,scene,*v])
  for row,boot,name in zip(pairs['rows'],pairs['boot'],scLabels):extra.append([person,name,*row,*boot])
  for e in pairs['events']:
   for h,(j,r,t,count,ret,dd,fees,qty,dt0) in enumerate(e['alternatives']):
    allpair.append([person,e['date'],times[e['k']],exits[e['r']],h+1,*lookup[str(j)],r,states[t],count,ret,dd,fees,qty,dt0])
  for i,v in pack['details'].items():
   k,j,sale=pack['accounts']['reference']['selected'][int(i)]
   for pos,(id0,*cols) in enumerate(v['pool']):challenger.append([person,pack['days'][int(i)],times[k],exits[sale],pos+1,*lookup[str(id0)],*cols])
  for tag,seq in pack['quarters'].items():
   for q in seq:
    tm,r,c,b,rule,n,sz,limit,stop=q['plan']
    chosen.append([person,modes[tag],*[q[k] for k in ['start','end','first','last','minN','number','passed']],timing[tm],ranks[r],labels[c],exits[b],styles[rule],n,sz,limit,stop])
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
   for i,(day,facts,cfg) in enumerate(zip(v['daily'],v['facts'],v['plan'])):
    tm,r,c,b,rule,n,sz,limit,stop=cfg;k,j,sale=v['selected'][i]
    sig=[*lookup[str(j)],times[k],facts[3],exits[sale],facts[0]] if j>=0 else ['']*6
    daily.append([*base,pack['days'][i],*day[:4],int(day[4]),states[int(day[5])],timing[tm],ranks[r],labels[c],exits[b],styles[rule],n,sz,limit,stop,*sig])
  del pack
 save(pub/'summary.json',main)
 for key,rows in [('scenarios',scen),('weekly',weekly),('fills',fills),('reviews',logs),('daily',daily),('pairs',allpair),('candidates',challenger),('mix',mix),('delta',extra),('quarters',chosen)]:
  table(pub/f'{key}.csv',rows);print(key,len(rows)-1,flush=True)
if __name__=='__main__':
 if len(sys.argv)==1:
  s=execution();ex=extra()
  for m in range(3):
   export(m,s,ex);gc.collect()
 summary()
