"""Keep the R27 baseline and each control in full. No selection depends on outcome columns."""
from budget29 import *
from price29 import sim29
mth={'joint':'逐季 · 全部新预判','original':'逐季 · 原评分','first':'逐季 · 首次入池','trueFirst':'逐季 · 首次收过昨高','second':'逐季 · 再入池','early':'逐季 · 入池后十分钟内','fresh':'逐季 · 首次预判','strength':'逐季 · 再涨和转弱','nine':'逐季 · 多次入池','holding':'逐季 · 站稳','defense':'逐季 · 25% 限仓','both':'逐季 · 含原评分'}
riskNames={'risk':'逐季 · 原信号再分配','weak':'逐季 · 同段转弱限制','scale':'逐季 · 保留全部原信号','cautious':'逐季 · 原信号最多 45%'}
controlNames={f'{op}{h}{g}':baseNames[h]+' · '+tests29[g]+' · '+v for h in range(2) for op,v in [('cut','不满足则取消'),('trim','不满足则减量')] for g in range(len(tests29))}
frozenNames={f'r{i}':'重扫 · '+s for i,s in enumerate(gates29)}
posts={'highest':'事后 · 全期最高','floor':'事后 · 五情境优先','robust':'事后 · 兼顾分段','posthighest':'事后 · 原信号再分配最高','postfloor':'事后 · 原信号再分配五情境','postrobust':'事后 · 原信号再分配稳健'}
modes29=dict(reference='上轮 · 逐季原首选',**controlNames,**mth,**riskNames,**frozenNames,**posts)
cases29=scLabels+['买入按开价','买卖都按开价','买入取开价与均价较高值']
def risk_gate(risk,tag,d):
 if tag.startswith('post'):return risk['post'][tag[4:]]['plan'][0]
 for row in risk['periods']:
  if row['start']<=date(d)<=row['end']:
   plan=row['methods'][tag]['plan']
   return int(plan[0]) if plan else 0
 return 0
def getcase(m,tag,p,a,w,risk,post):
 if tag=='reference':z=seq27(m)
 elif tag in controlNames:
  h=int(tag[-2]);g=int(tag[-1]);z,req,*_=compareorders(p,a,fixedclock(m,h),g,tag.startswith('trim'))
  return z,req
 elif tag in mth:z=path([q['plan'] for q in w[tag]])
 elif tag in riskNames or tag.startswith('post'):return alloc(m,p,a,risk,tag)
 elif tag in posts:z=plan27(m,post[tag]['plan'])
 elif tag in frozenNames:z=frozen(m,int(tag[1:]))
 else:raise KeyError(tag)
 return z,assemble27(z,p)
def export(m,engine,ex):
 p,a=bundle(m,engine);check(m,p,ex)
 z,ix,tick,birth,pred,hist,valid,idx,sc,rank,chosen=a
 w=get(work/f'walk{m}.json');risk=get(work/f'risk{m}.json');post=get(work/f'sweep{m}-{T}.json')
 who=names[m];keys=z[:,0]*45+z[:,1];ticks=market()
 pack=dict(days=[date(d) for d in range(start,T)],symbols={},accounts={},quarters=w,post=post,early=get(work/f'sweep{m}-{anchor}.json'),risk=risk)
 sym=pack['symbols'];acc=pack['accounts']
 def reg(j):
  j=int(j)
  if j>=0 and str(j) not in sym:sym[str(j)]=[code(j),str(basic.stock_name.iloc[j])]
 events={};ref=assemble27(seq27(m),p)[3][0]
 first=np.load(work/'input.npz')['ix'];x=data()[1];ix0=np.load(work/'input.npz')['src']
 for tag in modes29:
  rule,req=getcase(m,tag,p,a,w,risk,post)
  sim=sim27(rule,p,ex,0,True,orders=req);cur=sim[3];st=stat(sim)
  scens=[metrics26(sim)]+[metrics26(sim27(rule,p,ex,k,orders=req)) for k in list(scenes.values())[1:]]
  for k in [17,18,19]:scens.append(metrics26(sim29(rule,p,ex,k,orders=req)))
  sel=req[3][0];source=req[2][0,:,3]
  assert (cur[:,6]==sel[start:]).all()
  picks=[];facts=[]
  for d in range(start,T):
   i=sel[d];tm,r,c,b=rule[d,:4]
   if i<0:
    picks.append([-1,-1,-1]);facts.append([]);continue
   day,k,j,age=z[i];reg(j)
   assert d==day and p[4][d,k,c] and p[5][tm,k]
   sale=source[d]
   picks.append([int(k),int(j),int(sale)])
   q=int(first[ix[i]])
   if str(q) not in events:
    # Original entry time, subsequent signal, then the outcome: kept logically separate.
    events[str(q)]=[int(d-start),int(j)]
   h=x[ix[i]];l,t=np.searchsorted(keys,[keys[i],keys[i]+1])
   fact=[q,int(age),int(t-l),float(p[2][i,r,b]),float(p[2][i,r,sale]),int((valid[l:t,r]&(p[2][l:t,r,b]>0)).sum()),float(ex[0][d-1,j]),p[0][1][d,j,k,3]/100.]
   fact+=[float(h[fields.index(v)]) for v in ('ret','vwap','industry','broad','bar','vol')]+[float(ticks[d,k,q0]) for q0 in (0,1,2,9)]
   facts.append(fact)
  for row in sim[4]:reg(row[2])
  h=sel[start:];b=ref[start:]
  flags0=dict(signals=int((h>=0).sum()),entries=int((cur[:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum()),swaps=int(((h>=0)&(b>=0)&(h!=b)).sum()),skipped=int(((h<0)&(b>=0)).sum()),added=int(((h>=0)&(b<0)).sum()))
  acc[tag]=dict(plan=rule[start:].tolist(),selected=picks,stats=st,scenario=scens,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags0,facts=facts)
  if len(acc)%20==0:print(who,len(acc),flush=True)
 print(who,len(acc),sum(len(v['orders']) for v in acc.values()),len(events),flush=True)
 pack['keys']=events
 save(pub/f'{who}.json',pack)
def events():
 t=np.load(work/'input.npz');src=t['src'];pred=t['pred'];y=np.load(work/'labels.npy')
 z=data()[0];d,k,j,age=z[src].T
 f=np.load(work/'terminal.npy');sim=np.load(work/'standalone.npy');segments=np.load(work/'segments.npy')
 qi=np.maximum(0,np.searchsorted(qs,d,side='right')-1)
 slot=np.searchsorted(bands29,k,side='right')-1;prior=priors()[qi,slot]
 use=np.flatnonzero(d>=start);gates=np.column_stack([np.isin(src,np.load(old25/'build'/f'policy{m}.npz')['ix']) for m in range(3)])
 book={};symbols={}
 def asvec(a):return [round(float(v),7) if np.isfinite(v) else None for v in a]
 for i in use:
  flag=sum((1<<m) for m in range(3) if gates[i,m])
  day=int(d[i]);stock=int(j[i]);signal,last,hi,count,bars=f[i]
  if str(stock) not in symbols:symbols[str(stock)]=[code(stock),str(basic.stock_name.iloc[stock])]
  book[str(i)]=[day-start,stock,int(k[i]),int(y[i,1]),flag,int(signal),int(hi),int(last) if y[i,2]>=0 else None,int(count) if y[i,2]>=0 else None,int(bars),*asvec(pred[i]),*y[i,2:].tolist(),*asvec(prior[i]),*asvec(segments[i]),int(sim[i,0,2]+sim[i,0,3]),int(sim[i,0,3])]
 save(pub/'events.json',dict(rows=book,symbols=symbols))
 print('all events',len(book),flush=True)
def summary():
 main=dict(models={},modes=modes29,names=names,people=people,conditions=conditions,styles=styles,states=states,climates=labels,special=special27,explain=explain,timing=timing,ranks=gates29,notes=details29,sales=exits,scenes=cases29,times=times,start=start,reference=controlNames,walk=mth,alloc=riskNames,extra=budgetNames,post=posts,fit=get(pub/'fit.json'),segment=bands29,diagnostics=get(pub/'diagnostics.json'),comparison=get(pub/'random.json'))
 fridays=[str(dt.date(2024,1,5)+dt.timedelta(days=i*7)) for i in range(156)]
 main['fridays']=fridays
 scen=[['系统','账户','情境',*metricTitles]];weekly=[['系统','账户','周序号','周末日历日期','周净收益','周内回撤']]
 fills=[['系统','方案','成交时间','证券代码','名称','方向','委托股数','成交股数','均价','模拟费用','现金余额','原开仓日','本次计划执行时点','操作前权益']]
 logs=[['系统','方案','股票代码','名称','开仓日','本次观察截止时间','原定卖出','更新后计划时间','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比截至最晚1445']]
 daily=[['系统','方案','日期','权益','可用现金','当周已发生最大回撤','持仓只数','停买','状态','择时时段','基础排序','市场条件','初选卖点','续持规则','最长期限','单笔上限百分比','持仓上限','停买基点','入选代码','证券简称','观察时点','基础净分','实际计划卖点','首次入池','站稳估计','再涨估计','转弱估计','复现估计','额外筛选']]
 decisions=['执行原方案','续持','未达条件','到期退出','无有效收线']
 chosen=[['系统','方案','开始','结束','训练起点','训练终点','最低笔数','规模','合格数','择时','排序','环境','初选卖点','续持','最长期限','单笔百分比','持仓上限','周停买基点','额外筛选']]
 frozen0=[['系统','组号','独立路径标识','情境','择时','排序','市场条件','初始卖点','续持','单笔上限百分比','持仓上限','停买基点','前104周周均','前104周周均回撤',*metricTitles]]
 inputs=get(pub/'events.json')['rows']
 for m,who in enumerate(names):
  person=people[m];pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model
  for tag,v in pack['accounts'].items():
   base=[person,modes29[tag]]
   model[tag]={k:v[k] for k in ['stats','flags','scenario','weekly']}
   for i,row in enumerate(v['weekly']):weekly.append([*base,i+1,fridays[i],*row])
   for t,row in zip(cases29,v['scenario'],strict=True):scen.append([*base,t,*row])
   for row in v['orders']:
    d,k,j,side,want,take,px,fee,cash,why,buy,t,z,x,nav=row[:15]
    fills.append([*base,at(d*48+k),*lookup[str(int(j))],'卖出' if side else '买入',want,take,px,fee,cash,date(int(buy)),at(t),nav])
   for row in v['reviews']:
    d,k,j,buy,r,orig,new,*rest=row
    logs.append([*base,*lookup[str(int(j))],date(int(buy)),date(int(d))+' '+('15:00' if k==47 else stamp(k+1)),at(orig),at(new),styles[int(r)],decisions[int(rest[-1])],*rest[:-1]])
   for i,(day,facts,cfg) in enumerate(zip(v['daily'],v['facts'],v['plan'])):
    tm,r,c,b,rule,n,sz,limit,stop=cfg;k,j,sale=v['selected'][i]
    if j>=0:
     point=inputs[str(facts[0])]
     sig=[*lookup[str(j)],times[k],facts[3],exits[sale],times[point[2]],*point[10:14]]
    else:sig=['']*10
    gate=budgetNames[risk_gate(pack['risk'],tag,i+start)] if tag in riskNames or tag.startswith('post') else tests29[int(tag[-1])] if tag in controlNames else ''
    daily.append([*base,pack['days'][i],*day[:4],int(day[4]),states[int(day[5])],timing[tm],gates29[r],labels[c],exits[b],styles[rule],n,sz,limit,stop,*sig,gate])
  for tag in [*mth,*riskNames]:
   seq=pack['quarters'][tag] if tag in mth else pack['risk']['periods']
   for q in seq:
    i=pack['days'].index(q['start']);tm,r,c,b,rule,n,sz,limit,stop=pack['accounts'][tag]['plan'][i]
    s=q if tag in mth else q['methods'][tag]
    chosen.append([person,modes29[tag],*[q[k] for k in ['start','end','first','last','minN']],s.get('number',s.get('choices')),s['passed'],timing[tm],gates29[r],labels[c],exits[b],styles[rule],n,sz,limit,stop,budgetNames[risk_gate(pack['risk'],tag,i+start)] if tag in riskNames else ''])
  for i,row in enumerate(get(work/f'hit{m}-{anchor}.json')):
   t,r,c,b,u,h,sz,lim,pause=row['plan']
   for scene,tr,te in zip(scLabels,row['train']['scenario'],row['hold']['scenario'],strict=True):
    frozen0.append([person,i+1,row['train']['digest'],scene,timing[t],gates29[r],labels[c],exits[b],styles[u],sz,lim,pause,*tr[:2],*te])
  del pack
 save(pub/'summary.json',main)
 for key,rows in [('scenarios',scen),('weekly',weekly),('fills',fills),('reviews',logs),('daily',daily),('quarters',chosen),('frozen',frozen0)]:
  table(pub/f'{key}.csv',rows);print(key,len(rows)-1,flush=True)
if __name__=='__main__':
 if len(sys.argv)==1:
  events();s=execution();ex=extra()
  for m in range(3):
   export(m,s,ex);gc.collect()
 summary()
