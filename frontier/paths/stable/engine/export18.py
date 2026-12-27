"""Release completely separate paths for each vintage and each rule."""
from roll18 import *
import csv
labels=dict(joint='三版联合选参',roll='各版逐季选参',vote='只用综合排序',linear='只用岭回归',cautious='限制回撤再选',
            form='原形态分',ridge='岭回归合成',tree='浅树合成',recent='近期表现分',balanced='五项等权',agreement='分歧扣分',quick='短线表决',hold='持有表决',
            maxRet='事后 · 基准最高',floor='事后 · 兼顾延迟',robust='事后 · 兼顾三版')
fixed=dict(form=0,ridge=4,tree=8,recent=9,balanced=15,agreement=23,quick=12,hold=13)
families={'逐季检验':list(labels)[:5],'固定对照':list(fixed),'事后筛选':list(labels)[-3:]}
def stamp(k):
 n=570+k*5+(90 if k>=24 else 0)
 return f'{n//60:02d}:{n%60:02d}'
def when(i):
 if i<0:return ''
 d,k=divmod(i,48)
 return date(d+start)+' '+stamp(k) if d+start<T else '样本期后'
def quarter(plan):
 return [dict(plan=plan,start=date(l),end=date(h-1)) for l,h in zip(qs[4:-1],qs[5:])]
def plans(m,snap,post):
 a=get(work/f'roll-{snap}-{m}.json')
 a['joint']=get(work/f'common-{m}.json')
 for k,r in fixed.items():a[k]=quarter([0,r,0,1,0,3,45,300,1])
 if post is not None:
  for tag in families['事后筛选']:
   a[tag]=quarter(post[tag]['plan'])
 return a
def code(j):return str(codes[int(j)]) if j>=0 else ''
def auditpaths(book,snap):
 for z in book[snap]['orders']:
  assert z[8]>=-1.e-7
def evidence(grid,d,pick,w,env,state,m):
 p,r,f,c,t,u,s,b,z=grid
 ids,factors,cash,*_=state
 i,j=np.searchsorted(ids[:,0],[d,d+1])
 ix=pool(np.arange(i,j),ids,cash,m,p)
 info=[int(len(ix)),0,[]]
 if len(ix):
  scores_,ok,parts=scores(m,ix,state)
  order=np.argsort(-scores_[:,r],kind='stable')
  passed=order[ok[order,f]]
  info[1]=int(len(passed))
  if pick>=0:assert pick==ix[passed[0]]
  else:assert len(passed)==0 or not climate(env)[d,c]
  for k in list(dict.fromkeys([*passed[:2],*order[:2]]))[:3]:
   row=ix[k]
   def fmt(x):return round(float(x),6) if np.isfinite(x) else None
   info[2].append([code(ids[row,2]),int(ok[k,f]),fmt(scores_[k,r]),*[fmt(v) for v in parts[k]],fmt(cash[row]),fmt(factors['ret'][row]),fmt(factors['secBreadth'][row]),fmt(factors['secExcess'][row]),int(factors['confirm'][row])])
 return info
def emit(m,a,seq,tag,snap,post,v,cache):
 plan=path([q['plan'] for q in seq])
 curve=simulate(a,plan,0,True)
 stat=describe(curve[0]);weekly=np.column_stack(curve[1:3])
 scenarios0={s:describe(simulate(a,plan,k)[0]) for s,k in scenarios.items() if k}
 results=[stat]+[scenarios0[k] for k in ['buy','sell','both','reset']]
 assert weekly.shape==(156,2)
 if tag in families['事后筛选']:
  ref=post[tag]['tests'][versions.index(snap)]
  np.testing.assert_allclose([[z[k] for k in ('ret','dd','mdd','count')] for z in results],ref,rtol=1e-11,atol=1e-10)
 pack=dict(stats=stat,scenario=scenarios0,weekly=weekly.tolist(),quarters=seq,minimum=min(z['ret'] for z in results),worstMean=min(z['dd'] for z in results),passes=sum(1 for z in results if z['ret']>=.018 and z['dd']>=-.03))
 days=[];adj={};orders=[];detail=[]
 s,w,allow,env=a
 for d,row in enumerate(curve[3],start):
  nav,balance,dd,live,locked,status,ix,at,pre,weight,avail=row[:11]
  live,locked,status,ix,at,pre=map(int,(live,locked,status,ix,at,pre))
  pos=[[z,code(row[11+3*z]),round(row[12+3*z],7),round(row[13+3*z],5)] for z in range(3) if row[11+3*z]>=0]
  assert len(pos)==live and abs(balance+sum(p[3] for p in pos)-nav)<.00002
  if d>start:
   ratios={c:float(s[2][d,codes.get_loc(c)]) for _,c,n,_ in days[-1][11] if s[2][d,codes.get_loc(c)]!=1}
   if ratios:adj[str(d-start)]=ratios
  ticket=code(s[0][ix,2]) if ix>=0 else ''
  assert bool(ticket)==(status not in (0,11))
  p,r,f,c,t,u,share,b,z=plan[d]
  assert ix==(w[d,p,r,f] if allow[d,c] else -1)
  days.append([round(nav,5),round(balance,5),float(dd),live,locked,status,ticket,stamp(at) if at>=0 else '',pre,round(float(weight),6),0,pos,round(float(avail),5)])
  if snap=='clean':
   key=(int(d),int(p),int(r),int(f),int(c))
   # Do not expose the ranking as a trade if market timing did not permit a choice.
   if not allow[d,c]:detail.append(None);continue
   if key not in cache:cache[key]=evidence(plan[d],d,ix,w,env,v,m)
   card=cache[key];bar=[]
   if at>=0:
    j=s[0][ix,2];tape=s[1][d,j]
    bar=[float(tape[at-1,3]/100),float(tape[at,0]/100),float(tape[at-1,4]),float(tape[at,4])]
   mask=int((s[0][ix,3]>>(4*m))&15) if ix>=0 else 0
   detail.append(card+[bar,mask])
 for d,k,j,side,want,amount,price,cost,cash,why,owner,at,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in curve[4]:
  d,k,j,side,why,owner,slot,cause,trigger,deadline,trim=map(int,(d,k,j,side,why,owner,slot,cause,trigger,deadline,trim))
  orders.append([d-start,k,code(j),side,float(want),float(amount),float(price),float(cost),float(cash),why,owner-start,slot,0 if side else amount*price/nav,cause,trigger-start*48 if trigger>=0 else -1,deadline-start*48 if deadline>=0 else -1,trim])
 pack['signals']=sum(bool(d[6]) for d in days)
 pack['entries']=sum(d[5]==1 for d in days)
 assert pack['entries']==stat['count']+stat['open']
 book=dict(daily=days,orders=orders,adjustments=adj)
 if detail:book['evidence']=detail
 return pack,book
def csvfile(name,book):
 with (dist/(name+'-fills.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('数据版本 日期 时段 证券代码 证券简称 方向 委托股数 成交股数 价格 费用及滑点 剩余现金 开仓日期 资金槽 成交占开仓前权益 触发时段起点 原定退出'.split())
  for snap in versions:
   for d,k,c,side,want,n,px_,fee,cash,why,own,slot,weight,cause,trigger,deadline,trim in book[snap]['orders']:
    w.writerow([dict(base='原始',fix='修正行业',clean='修正行业与量')[snap],date(start+d),stamp(k),c,basic.stock_name.iloc[codes.get_loc(c)],['买入','分批卖','清仓'][why],want,n,px_,fee,cash,date(start+own),slot+1,weight if not side else '',when(trigger),when(deadline)])
def compare(p,b):
 for left,right,key in [('base','fix','industry'),('fix','clean','units'),('base','clean','both')]:
  x=b[left]['daily'];y=b[right]['daily']
  prev=[d[6] if d[5]==1 else '' for d in x]
  after=[d[6] if d[5]==1 else '' for d in y]
  p[key]=dict(pick=sum(i[6]!=j[6] for i,j in zip(x,y)),buy=sum(i!=j for i,j in zip(prev,after)),ret=p[right]['stats']['ret']-p[left]['stats']['ret'],dd=p[right]['stats']['dd']-p[left]['stats']['dd'])
def release(m,withpost=True):
 name=names[m];t=time.time();q=dist/(name+'.json')
 post=get(work/f'post-{m}.json') if withpost else None
 study={};books={};cache={}
 for snap in versions:
  a=data(snap,m);pol=plans(m,snap,post)
  v=state(snap) if snap=='clean' else None
  if snap=='clean' and m==0:save(dist/'market.json',a[3][start:].tolist())
  for tag in pol:
   x,b=emit(m,a,pol[tag],tag,snap,post,v,cache)
   study.setdefault(tag,{})[snap]=x
   books.setdefault(tag,{})[snap]=b
  del a,v
  print(name,snap,round(time.time()-t,1),flush=True)
 for tag,p in study.items():
  k=name+'-'+tag;b=books[tag]
  compare(p,b)
  save(dist/(k+'.json'),b)
  csvfile(k,b)
  print(name,tag,p['both']['pick'],round(p['clean']['stats']['ret']*100,3),round(p['clean']['stats']['dd']*100,3),round(p['clean']['minimum']*100,3),flush=True)
 save(work/(name+'-report.json'),dict(accounts=study,post=post))
def finish():
 chart=dict(days=[date(d) for d in range(start,T)],states=states,modes=labels,groups=families,methods=methods,pools=pools,gates=gates,filters=filters,buys=buys,sales=sales,models={},forms=get(parent/'round17/build/names.json')['features'][-12:])
 for m in names:chart['models'][m]=get(work/(m+'-report.json'))
 assert all(set(j['accounts'])==set(labels) for j in chart['models'].values())
 save(dist/'report.json',chart)
 save(dist/'names.json',dict(zip(list(codes),[str(s) for s in basic.stock_name])))
if __name__=='__main__':
 if sys.argv[1:]:
  for m in sys.argv[1:]:
   if m=='finish':finish()
   else:release(int(m))
 else:
  for m in range(3):release(m)
  finish()
