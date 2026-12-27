"""Publish a history of simulated orders, including missed buys, for all controls."""
from roll13 import *
from baseline import scenario
import csv
modes={'rotate':'逐季选股与择时','locked':'逐季只用开盘','late':'逐季只用10:15后','constant':'逐季固定仓位和卖点','clock':'逐季只调时点',
 'prior':'09:35 当即尝试','wait':'10:30 等原票','fresh':'10:30 重新选股','pairWait':'同日等原票','pairFresh':'同日重新选股',
 'high':'事后最高','steady':'事后兼顾五种成交','later':'事后仅10:15及以后','cautious':'事后限仓与总回撤'}
states=['无信号','开仓','原仓未清','周内暂停','停牌或开价触限','开价超出价带','可成交数量不足','现金不足','无有效时点']
def datestr(t):
 return '' if t<0 else '样本期后' if t>=48*T else asday(t//48)+' '+stamp(t%48)
def frozen(p,s=0):return [p,s,3,5,2]
def plans(m):
 key=names[m];traces=old.get(work/(key+'-roll.json'));record=old.get(work/(key+'-hist.json'))
 fixed=dict(prior=frozen(pool(0)),wait=frozen(pool(0),6),fresh=frozen(pool(6)),pairWait=frozen(len(grid),6),pairFresh=frozen(len(grid)+1))
 for tag in modes:
  if tag in traces:continue
  rule=fixed[tag] if tag in fixed else record[tag]['rule']
  traces[tag]=[dict(start=asday(a),end=asday(b-1),rule=rule,cutoff=None) for a,b in zip(qs[4:-1],qs[5:])]
 for q in traces.values():
  for row in q:row.update(describe(m,row['rule']))
 return traces,record
def path(trace):
 cfg=np.zeros((T,5),dtype='i')
 for a,b,row in zip(qs[4:-1],qs[5:],trace,strict=True):cfg[a:b]=row['rule']
 return cfg
def pairdata(m,data):
 picks,ids=data[:2];ix=picks[pool(0),start:];rows=[];all_rows=[];order=[]
 for u in range(12):
  p=picks[pool(u),start:];both=(ix>=0)&(p>=0)
  mask=(ids[:,3]>>(4*m))&15
  forig=(ids[:,0]>=start)&(ids[:,1]==u)&(mask>0)
  c=ids[forig,:3];stampcode=c[:,0]*10000+c[:,2];assert ids[:,2].max()<10000
  if u==0:original=stampcode
  count=int((~np.isin(stampcode,original)).sum())
  rows.append(dict(at=V[u],events=len(c),new=count,days=int((p>=0).sum()),common=int(both.sum()),different=int((ids[ix[both],2]!=ids[p[both],2]).sum()),added=int(((p>=0)&(ix<0)).sum()),lost=int(((p<0)&(ix>=0)).sum())))
  order.extend([frozen(pool(0),u),frozen(pool(u))])
 result=batch(start,T,np.array(order,dtype='i'),0,data)
 for i,row in enumerate(rows):row.update(wait=stats(result[2*i]),fresh=stats(result[2*i+1]))
 return rows
def account(m,tag,trace,data,missing,env):
 key=names[m]+'-'+tag;cfg=path(trace);picks,ids,tape=data[:3];sym={}
 def stock(j):
  if j<0:return ''
  code=str(codes[j]);sym[code]=str(old.basic.stock_name.iloc[j]);return code
 def which(ix):
  return [old.titles[4*m+i] for i in range(4) if (ids[ix,3]>>(m*4+i))&1]
 def quarter(d):return trace[np.searchsorted(qs[4:],d,side='right')-1]
 tests={}
 for label,k in scenario.items():
  x,w,d,daily,orders=simulate(start,T,cfg,k,k==0,*data)
  assert len(w)==156 and abs(np.prod(1+w)-1-x[5])<1.e-8
  if k==0:
   st=stats(x);wk=np.column_stack([w,d]).tolist();ledger=daily;fills=orders
  else:tests[label]=stats(x)
 assert len(ledger)==723 and ledger[:,1].min()>=0
 records=[];trades=[]
 for day,k,j,s,want,n,p,fee_,cash,why,entered,scheduled,trigger,reason,good,earliest in fills:
  day,k,j,s,why,entered,scheduled,trigger,reason,good,earliest=map(int,(day,k,j,s,why,entered,scheduled,trigger,reason,good,earliest))
  t=day*48+k;desc=quarter(entered)['description'];imputed=int(missing[day,j,k])
  code=stock(j)
  if not s:
   ix=picks[cfg[day,0],day];assert ids[ix,2]==j and entered==day and k==data[-2][ids[ix,1],cfg[day,1]]+1
   assert not trades or trades[-1]['closed']
   trade=dict(code=code,day=day-start,entry=datestr(t),which=which(ix),price=p,size=n,weight=float(weights[cfg[day,4]]),plan=datestr(scheduled),closed=False,cost=fee_,net=None,legs=[])
   trades.append(trade);opening=cash+fee_+n*p
  else:
   assert day>entered and t>=earliest and scheduled>=48*(entered+1)
   trade.update(plan=datestr(scheduled),closed=why==2,cost=trade['cost']+fee_,net=cash-opening if why==2 else None)
   trade['legs'].append(dict(at=datestr(t),n=n,px=p,fee=fee_))
  records.append([datestr(t),code,'S' if s else 'B',want,n,p,fee_,cash,['开仓','分批','清仓'][why],desc,trade['entry'],datestr(scheduled),datestr(earliest) if scheduled>=0 else '',imputed])
 with (dist/(key+'-fills.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('time code side requested qty price fee cash reason entryrule entry planned earliest imputed'.split());w.writerows(records)
 days=[];snap={};counts={}
 for d,row in enumerate(ledger,start):
  p,s,b,r,z=cfg[d];ix=picks[p,d] if p>=0 else -1
  status=states[int(row[5])] if p>=0 else '本季暂停'
  assert bool(ix>=0)==bool(row[5]) and row[5]!=8
  counts[status]=counts.get(status,0)+1
  opening=picks[pool(0),d];late=picks[pool(6),d]
  days.append([round(row[0],5),round(row[1],5),float(row[2]),stock(int(row[3])),bool(row[4]),stock(ids[ix,2]) if ix>=0 else '',status,stock(ids[opening,2]) if opening>=0 else '',stock(ids[late,2]) if late>=0 else ''])
  if ix<0:continue
  day,u,j,_=ids[ix];k=int(data[-2][u,s]);assert day==d and (s==0 or u==0) and k>=clock[u] and data[11][ix]>=0
  sig=tape[day,j,k];fill=tape[day,j,k+1]
  snap[d-start]=[V[u],stamp(k+1),which(ix),sig[3]/100.,fill[0]/100.,round(float(env[d,u,0]),6),round(float(env[d,u,1]),7),int(sig[5])/100.,float(weights[z]),float(bands[b]),int(data[11][ix]) if r==0 else -1]
 assert len(trades)==st['count']+st['open']
 save(dist/(key+'.json'),dict(names=sym,daily=days,observations=snap,trades=trades))
 return dict(stats=st,weekly=wk,scenario=tests,quarters=trace,entries=len(trades),signals=len(snap),counts=counts,imputed=sum(r[-1] for r in records))
def produce():
 report=dict(modes=modes,days=[asday(i) for i in range(start,T)],models={},states=states)
 missing=np.load(prev11.prev.engine/'imputed.npy',mmap_mode='r')
 env=np.load(old.out/'state.npz')['env']
 for m in [2,0,1]:
  name=names[m]
  for attempt in range(180):
   if (work/(name+'-hist.json')).exists():break
   time.sleep(5)
  traces,summary=plans(m);data=inputs13(m);curve=pairdata(m,data)
  ac={}
  for tag in modes:
   a=account(m,tag,traces[tag],data,missing,env)
   tests=[a['stats']]+[a['scenario'][lab] for lab in ['buy','sell','both','reset']]
   if tag in summary:
    for x,y in zip(tests,summary[tag]['stats']):np.testing.assert_allclose(list(x.values()),list(y.values()),atol=1.e-10)
   ac[tag]=a
   print(name,tag,*(round(a['stats'][f]*100,3) for f in ['ret','dd','worst','mdd']),a['stats']['count'],round(a['scenario']['both']['ret']*100,3),flush=True)
  assert ac['pairWait']['signals']==ac['pairFresh']['signals']==curve[6]['common']
  assert ac['fresh']['stats']==curve[6]['fresh'] and ac['wait']['stats']==curve[6]['wait']
  report['models'][name]=dict(accounts=ac,curve=curve,grid={k:summary[k] for k in ['n','qualified','books','joint','allQualified','allJoint']})
 save(dist/'report.json',report)
if __name__=='__main__':produce()
