"""Release quarter policies and paired ledgers without changing any earlier reports."""
from exposure16 import *
from export15 import stamp0,env,mid,close_stamp
import csv
modes={'original':'按原排序','leaders':'强行业优先','confirm':'双参照不通过就跳过','backup':'双参照不通过再选','strong':'行业涨幅与广度','relative':'行业内相对收益','core':'昨日入围与参照代理',
 'choose':'逐季调整行业门槛','strict':'逐季提高换股门槛','size':'逐季分档与换股','mixed':'逐季补选与换股',
 'money':'只调仓位和停买','risk':'行业与仓位联选','safe':'限制风险再选','frozen':'沿用首季参数','budget':'原分档再调仓','port':'含盘中补选再调仓',
 'corrected':'旧优选 · 剔除失效股','screen':'只调行业 · 兼顾延迟','simple':'固定比例 · 兼顾延迟','variable':'行业分档 · 兼顾延迟','peak':'基准收益最高','leader':'五种成交兼顾'}
groups={'固定对照':list(modes)[:7],'逐季检验':list(modes)[7:17],'事后筛选':list(modes)[17:]}
simple=[[0,0,0],[3,0,19],[1,61,0],[2,61,0],[2,74,0],[3,0,9],[3,64,0]]
originalRisk=[100,100,350]
def plans(m):
 name=names[m]
 def get(k):return old.get(work/(name+'-'+k+'.json'))
 roll,adapt,grid,risk,fine=map(get,['roll','adaptive','hist','risk','conditional'])
 assert (len(grid),len(risk),len(fine))==(9,5,4)
 def fixed(tag,f):return tag,[dict(filter=f)]*12,None
 options={t:fixed('walk',f) for t,f in zip(groups['固定对照'],simple,strict=True)}
 for t,b,k in [('choose','walk','choose'),('strict','walk','strict'),('size','walkSize','choose'),('mixed','plain','choose')]:
  options[t]=(b,roll[b][k],None)
 for t,b,k in [('money','walk','money'),('risk','walk','risk'),('safe','walk','limit'),('frozen','walk','frozen'),('budget','walkSize','risk'),('port','plain','risk')]:
  options[t]=(b,adapt[b][k],None)
 options['corrected']=fixed('leader',[0,0,0])
 for t,grids,key in [('screen',[grid],'stable'),('simple',[risk],'stable'),('variable',[fine],'stable'),('peak',[grid,risk,fine],'peak'),('leader',[grid,risk,fine],'stable')]:
  best=max([row[key] for g in grids for row in g.values() if row[key]],key=lambda v:v['minimum'] if key=='stable' else v['stats'][0]['ret'])
  options[t]=(best['tag'],[{k:v for k,v in best.items() if k in ('filter','risk','varGate','alternative')}]*12,best)
 def total(g):return {k:sum(row[k] for row in g.values()) for k in ['n','qualified','joint','allJoint']}
 save(dist/(name+'-search.json'),dict(plain=grid,risk=risk,conditional=fine))
 return options,dict(initial=total(grid),risk=total(risk),final=total(fine),controls=get('check'),prefix=get('prefix'))
@lru_cache(None)
def details(m,p,k,d):
 ix=pool(m,p,k,d);values=features(m)[2];s=ranks(values,ix)
 return ix,s
def amount_factor(a,pick,qs0):
 adj=np.tile(np.array(originalRisk,'i'),(T,1))
 yes=marks(a,pick[None,:])[0]
 for row,h,end in zip(qs0,qs[4:-1],qs[5:],strict=True):
  adj[h:end]=row['risk']
  if row.get('varGate'):
   adj[h:end,0]=np.where(yes[h:end,row['varGate']],row['risk'][0],row['alternative'])
 return adj
def proposals(a,u,items):
 rules=np.array([row['filter'] for row in items],'i')
 f=u.picks(rules);pick=a.orig.copy();quarters=[]
 for i,(r,base,l,h) in enumerate(zip(items,a.q,qs[4:-1],qs[5:],strict=True)):
  pick[l:h]=f[i,l:h]
  q={**base,'risk':originalRisk,**r}
  q['pause']=q['risk'][2]/10000.
  q['pool']=[int(a.pool[0]),int(prev11.effective(a.m,a.pool[1]))]
  q['corrected']=[x for x in u.removed if q['start']<=x<=q['end']]
  if q.get('cutoffRank'):assert q['cutoffRank']<q['start']
  quarters.append(q)
 for d,j in exclusions(a.m).items():assert pick[d]<0 or a.s[2][pick[d],2]!=j
 return pick,quarters
def curve(result):
 x,w,d=result[:3];assert len(w)==156 and abs(np.prod(1+w)-1-x[5])<1.e-9
 return dict(stats=describe(x),weekly=np.column_stack([w,d]).tolist())
def emit(m,tag,setting,acct,missing):
 origin,items,check=setting;ac=acct[origin];u=Universe(ac);s=ac.s
 name=names[m]+'-'+tag
 pick,quarters=proposals(ac,u,items)
 adj=amount_factor(ac,pick,quarters)
 result=ac.eval(pick,0,True,adj)
 daily,orders=result[3:];a=curve(result)
 a['from15']=origin;a['oldName']=original['modes'][origin];a['quarters']=quarters
 a['base']={k:ac.a[k] for k in ['stats','weekly']}
 a['stock']=curve(ac.eval(pick,0))
 a['money']=curve(ac.eval(ac.orig,0,False,amount_factor(ac,ac.orig,quarters)))
 scenes={k:describe(ac.eval(pick,v,False,adj)[0]) for k,v in scenarios.items() if v}
 if check:
  for orig,test in zip(check['stats'],[a['stats'],*[scenes[k] for k in ['buy','sell','both','reset']]],strict=True):
   np.testing.assert_allclose(list(orig.values()),list(test.values()),atol=1.e-10,rtol=1.e-11)
 a['scenario']=scenes
 cfg=ac.b;compare=[]
 previous=old.get(prev.dist/(names[m]+'-'+origin+'.json'))['daily']
 rows,ids,f,rev,sectors=features(m)
 gates,passes,bounds=caches(m)
 def characteristic(idx):
  def val(k):
   v=f[k][idx]
   return round(float(v),6) if np.isfinite(v) else None
  return [code(ids[idx,2]),str(sectors[int(f['sector'][idx])]),*[val(k) for k in ['secN','secBreadth','secExcess','secStrong','secCash20','secVWAP','edge3','leader_ret','core_ret','confirm','cash']]]

 assert len(daily)==723 and daily[:,1].min()>=0
 stocks={};days=[];trades=[];records=[];branches=0;attempts=0;miss=0;active={}
 def code(j):
  if j<0:return ''
  c=str(codes[j]);stocks[c]=str(old.basic.stock_name.iloc[j]);return c
 for day,row in enumerate(daily,start):
  nav,cash,dd,live,locked,state,ix,at,pre,proposed,buycash=row[:11]
  live,locked,state,ix,at,pre=map(int,(live,locked,state,ix,at,pre))
  pos=[[z,code(int(row[11+3*z])),round(row[12+3*z],7),round(row[13+3*z],5)] for z in range(3) if row[11+3*z]>=0]
  assert live==len(pos) and live<=3 and len(set(p[1] for p in pos))==len(pos)
  assert abs(nav-cash-sum(p[3] for p in pos))<.00002
  route=int(ac.route[day])
  assert (ix>=0)==(state not in (0,11))
  ticket='';fields=[]
  if ix>=0:
   _,u,j,mask=s[2][ix];ticket=code(j);branches+=route
   assert (u>0)==bool(route)
   if route:
    assert ix==ac.orig[day]
   forms=[old.titles[4*m+n] for n in range(4) if mask&(1<<(4*m+n))]
   assert len(forms)
   br,avg=env()[day,u,:2]
   trigger=s[3][day,j,at-1] if at>0 else None
   fields=[mid.V[u],forms,round(float(br),6),round(float(avg),6),float(trigger[3]/100) if at>0 else None,float(s[3][day,j,at,0]/100) if at>0 else None]
   if at>=0:attempts+=1
  days.append([round(nav,5),round(cash,5),float(dd),live,locked,state,ticket,stamp(at) if at>=0 else '',pre,round(float(proposed),6),route,pos,round(buycash,5),fields])
  prevday=previous[day-start]
  oldCode=prevday[6]
  assert (oldCode==code(s[2][ac.orig[day],2]) if ac.orig[day]>=0 else not oldCode)
  assert pick[day]==ix
  cards=[];n=passed=0;removed=False
  if ac.primary[day]:
   qi=np.searchsorted(qs[4:],day,side='right')-1
   kind,gate,rank=quarters[qi]['filter']
   poolix,values=details(m,*ac.pool,day)
   n=len(poolix)
   orig=rev[ac.orig[day]]
   yes=passes[poolix,gate]
   passed=int(yes.sum());good=poolix[yes]
   order=good[np.argsort(-values[yes,rank],kind='stable')]
   removed=asday(day) in quarters[qi]['corrected']
   cards0=[orig]+([rev[ix]] if ix>=0 else [])+list(order[:2])
   for i in dict.fromkeys(cards0):
    assert i>=0
    pos=np.flatnonzero(order==i)
    cards.append([*characteristic(i),int(passes[i,gate]),int(pos[0]+1) if len(pos) else 0])
   if kind==1 and ix>=0:assert ix==ac.orig[day] and passes[rev[ix],gate]
   if ix>=0 and ix!=ac.orig[day]:assert len(order)>0 and order[0]==rev[ix]
   if ix>=0 and kind==3:assert order[0]==rev[ix]
  compare.append([oldCode,ticket,route,prevday[5],n,passed,cards,int(adj[day,route]),removed])


 for day,k,j,side,want,amount,p,cost,cash,why,owner,planned,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in orders:
  cause,trigger,deadline,trim=map(int,(cause,trigger,deadline,trim))
  day,k,j,side,why,owner,planned,slot,extra=map(int,(day,k,j,side,why,owner,planned,slot,extra))
  route=int(ac.route[owner]);symbol=code(j);stamp1=stamp0(day*48+k);key=day-start
  if not side:
   assert not symbol in active and owner==day and daily[key,5]==1 and days[key][6]==symbol and days[key][7]==stamp(k)
   assert extra==int(daily[key,8]>0) and int(daily[key,8])<cfg[day,1]
   trade=dict(code=symbol,entry=stamp1,day=key,slot=slot,extra=extra,route=route,n=amount,px=p,cost=cost,plan=stamp0(planned),legs=[],closed=False,net=None,weight=amount*p/nav)
   trades.append(trade);active[symbol]=(trade,-amount*p-cost)
  else:
   trade,net=active[symbol];assert trade['day']==owner-start and trade['slot']==slot
   assert day>owner and (owner+1)*48<=planned<=day*48+k
   net+=amount*p-cost;trade.update(plan=stamp0(deadline),cost=trade['cost']+cost)
   trade['legs'].append([stamp1,amount,p,cost,cause,close_stamp(trigger),stamp0(deadline),trim,peak])
   if why==2:trade.update(closed=True,net=net);del active[symbol]
   else:active[symbol]=(trade,net)
  imputed=int(missing[day,j,k]);miss+=imputed
  rule=asday(owner)[:4]+'Q'+str(int(ds[owner].quarter))+('-补选' if route else '-早盘')
  records.append([stamp1,symbol,'S' if side else 'B',want,amount,p,cost,cash,['开仓','分批','清仓'][why],rule,trade['entry'],stamp0(planned),stamp0(planned),imputed,slot,'buy' if not side else 'half' if trim else 'full',close_stamp(trigger),stamp0(deadline)])
 with (dist/(name+'-fills.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('time code side requested qty price fee cash reason entryrule entry planned earliest imputed slot action trigger deadline'.split());w.writerows(records)
 adj={str(i):{pos[1]:float(s[4][start+i,idx]) for pos in days[i-1][11] if (idx:=lookup[pos[1]])>=0 and s[4][start+i,idx]!=1.} for i in range(1,len(days))}
 adj={k:v for k,v in adj.items() if v}
 save(dist/(name+'.json'),dict(names=stocks,daily=days,trades=trades,adjustments=adj,compare=compare))
 assert len(trades)==a['stats']['count']+a['stats']['open'] and len(active)==a['stats']['open']
 a.update(entries=len(trades),signals=sum(int(bool(e[6])) for e in days),confirmed=attempts,imputed=miss,supplement=branches,lateBuys=sum(t['route'] for t in trades),counts=np.bincount(daily[:,5].astype('i'),minlength=len(states)).tolist())
 return a
lookup={str(c):i for i,c in enumerate(codes)}
def main():
 report=dict(days=original['days'],states=states,modes=modes,groups=groups,models={},limit=-.03,target=.018)
 missing=np.load(prev11.prev.engine/'imputed.npy',mmap_mode='r')
 for m in [0,1,2]:
  model=names[m];options,search=plans(m)
  pack=data16(m);accts={};users={}
  for tag in modes:
   key=options[tag][0]
   if key not in users:users[key]=Account(m,key,pack)
   a=emit(m,tag,options[tag],users,missing);s=a['stats'];accts[tag]=a
   print(model,tag,key,round(s['ret']*100,4),round(s['dd']*100,4),round(min(s['ret'],*[a['scenario'][k]['ret'] for k in ['buy','sell','both','reset']])*100,4),s['count'],flush=True)
  report['models'][model]=dict(accounts=accts,search=search)
  features.cache_clear();caches.cache_clear();details.cache_clear();winlist.cache_clear()
  del pack,users
 save(dist/'report.json',report)
if __name__=='__main__':main()
