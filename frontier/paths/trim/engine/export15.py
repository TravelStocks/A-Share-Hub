"""R15 reports. Store full cash path, reductions, execution timing and two matched counterfactuals."""
from study import *
import csv,collections,duration,learn15,minute15
from export14 import stamp0,env,offset,mid
modes={'plain':'原补选 · 按期退出','half':'浮盈 5% · 减半','all':'浮盈 5% · 全卖','trail':'浮盈 5% · 回落 3 点全卖','halfTrail':'先减半 · 回落再卖','stop':'亏损 4% · 连续两根',
 'walk':'原排序 · 逐季选卖点','walk2':'双持 · 逐季选卖点','walkSize':'分档 · 逐季选卖点','walkMix':'补选 · 逐季选卖点','strict':'补选 · 提高门槛','light':'补选 · 只选减半','clock':'补选 · 逐季选持有期',
 'peak':'提前卖 · 基准最高','stable':'提前卖 · 兼顾延迟','reduce':'提前卖 · 至少 15 次减仓','defense':'提前卖 · 限全程回撤','timed':'调期限 · 基准最高','lasting':'调期限 · 兼顾延迟','fine':'细化退出 · 基准最高','leader':'细化退出 · 兼顾延迟'}
groups={'固定卖法':list(modes)[:6],'逐季检验':list(modes)[6:13],'事后筛选':list(modes)[13:]}
fixed=[[0,0,0,0,0,1,0,0],[0,500,2,0,1,1,0,0],[0,500,1,0,1,1,0,0],[0,500,3,300,1,1,0,0],[0,500,4,300,1,1,0,0],[400,0,0,0,1,2,0,0]]
def close_stamp(t):
 if t<0:return ''
 return asday(t//48)+' '+('11:30' if t%48==23 else '15:00' if t%48==47 else stamp(t%48+1))
def profiles(m):
 name=names[m]
 rolled=old.get(work/(name+'-rolling.json'));grid=old.get(work/(name+'-grid.json'));timed=old.get(work/(name+'-duration.json'))
 rolled['clock']=timed.pop('walk')
 assert len(grid)==10 and len(timed)==4
 books={tag:('overlay',[dict(point=row)]*12,None) for tag,row in zip(groups['固定卖法'],fixed,strict=True)}
 for tag,path in rolled.items():books[tag]=(learn15.walks.get(tag,'overlay'),path,None)
 def choose(test,field):
  return max((v[field] for v in test.values() if v[field]),key=lambda v:v['stats'][0]['ret'] if field=='peak' else v['minimum'])
 chosen={t:choose(grid,k) for t,k in [('peak','peak'),('stable','stable'),('reduce','half'),('defense','defensive')]}
 chosen.update(timed=choose(timed,'peak'),lasting=choose(timed,'stable'))
 extra=old.get(work/(name+'-refine.json'))
 extra['minutes']=old.get(work/(name+'-minute.json'))
 alltests={**{('early'+t):item for t,item in grid.items()},**timed,**extra}
 chosen['leader']=choose(alltests,'stable')
 chosen['fine']=choose(alltests,'peak')
 for tag,c in chosen.items():
  books[tag]=(c['tag'],[dict(point=c['point'],times=c.get('times',[0,0]))]*12,c)
 def summary(g):
  return {k:sum(v[k] for v in g.values()) for k in ['n','joint','qualified','allJoint']}
 save(dist/(name+'-search.json'),dict(early=grid,duration=timed,extra=extra))
 return books,summary(grid),summary({**timed,**extra})
def snapshot(s,cfg,guard,kind=0,detail=False):
 x,w,d,daily,orders=run(start,T,cfg,guard,kind,detail,*s)
 assert len(w)==156 and abs(np.prod(1+w)-1-x[5])<1.e-9
 return dict(stats=describe(x),weekly=np.column_stack([w,d]).tolist()),daily,orders
def emit(m,tag,setting,trace,s,oldtrace,missing):
 origin,overlay,check=setting
 name=names[m]+'-'+tag;cfg,base,quarters=prior.setup(m,trace[origin],s,oldtrace)
 protect=np.tile(none,(T,1))
 indices=np.zeros((T,2),'i')
 for q,r,l,h in zip(quarters,overlay,qs[4:-1],qs[5:],strict=True):
  q.update(r)
  assert not r.get('cutoffExit') or r['cutoffExit']<q['start']
  protect[l:h]=r['point'];indices[l:h]=r.get('times',[0,0])
  q['times']=indices[l].tolist()
  q['schedule']=[duration.text_rule(i) for i in q['times']]
 plan=duration.replace(cfg,indices);ss=duration.setup(s,cfg)
 a,daily,orders=snapshot(ss,plan,protect,0,True)
 a['base']=snapshot(s,cfg,none)[0]
 a['scheduled']=snapshot(ss,plan,none)[0]
 full=protect.copy();hmask=np.isin(full[:,2],[2,4]);full[hmask,2]=1;full[hmask,3]=0
 a['full']=snapshot(ss,plan,full)[0]
 a.update(quarters=quarters,origin=origin,original=prior.modes[origin])
 old0=baseline['models'][names[m]]['accounts'][origin]
 np.testing.assert_allclose(a['base']['weekly'],old0['weekly'],atol=1.e-10,rtol=1.e-11)
 scenes={k:describe(run(start,T,plan,protect,v,False,*ss)[0]) for k,v in scenarios.items() if v}
 if check:
  for orig,test in zip(check['stats'],[a['stats'],*[scenes[k] for k in ['buy','sell','both','reset']]],strict=True):
   np.testing.assert_allclose(list(orig.values()),list(test.values()),atol=1.e-10,rtol=1.e-11)
 a['scenario']=scenes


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
  route=int(cfg[day,0]>=offset)
  assert (ix>=0)==(state not in (0,11))
  ticket='';fields=[]
  if ix>=0:
   _,u,j,mask=s[2][ix];ticket=code(j);branches+=route
   assert (u>0)==bool(route)
   if route:
    source=base[day,0];assert source>=0 and s[1][s[0][source,day,0],day]<0
   forms=[old.titles[4*m+n] for n in range(4) if mask&(1<<(4*m+n))]
   assert len(forms)
   br,avg=env()[day,u,:2]
   trigger=s[3][day,j,at-1] if at>0 else None
   fields=[mid.V[u],forms,round(float(br),6),round(float(avg),6),float(trigger[3]/100) if at>0 else None,float(s[3][day,j,at,0]/100) if at>0 else None]
   if at>=0:attempts+=1
  days.append([round(nav,5),round(cash,5),float(dd),live,locked,state,ticket,stamp(at) if at>=0 else '',pre,round(float(proposed),6),route,pos,round(buycash,5),fields])
 for day,k,j,side,want,amount,p,cost,cash,why,owner,planned,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in orders:
  cause,trigger,deadline,trim=map(int,(cause,trigger,deadline,trim))
  day,k,j,side,why,owner,planned,slot,extra=map(int,(day,k,j,side,why,owner,planned,slot,extra))
  route=int(cfg[owner,0]>=offset);symbol=code(j);stamp1=stamp0(day*48+k);key=day-start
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
 save(dist/(name+'.json'),dict(names=stocks,daily=days,trades=trades,adjustments=adj))
 assert len(trades)==a['stats']['count']+a['stats']['open'] and len(active)==a['stats']['open']
 a.update(entries=len(trades),signals=sum(int(bool(e[6])) for e in days),confirmed=attempts,imputed=miss,supplement=branches,lateBuys=sum(t['route'] for t in trades),counts=np.bincount(daily[:,5].astype('i'),minlength=len(states)).tolist())
 return a
lookup={str(c):i for i,c in enumerate(codes)}
def main():
 minute15.expand()
 report=dict(days=[asday(i) for i in range(start,T)],states=states,modes=modes,groups=groups,models={})
 missing=np.load(prev11.prev.engine/'imputed.npy',mmap_mode='r')
 for m in [1,2,0]:
  id0=names[m];s,prev,traces,_=model(m)
  for wait in range(250):
   if (work/(id0+'-duration.json')).exists() and len(old.get(work/(id0+'-duration.json')))==5 and len(old.get(work/(id0+'-grid.json')))==10:break
   time.sleep(3)
  options,grid,periods=profiles(m)
  accounts={}
  for t in modes:
   a=emit(m,t,options[t],traces,s,prev,missing)
   accounts[t]=a
   print(id0,t,*[round(100*a['stats'][k],4) for k in ['ret','dd','mdd']],a['stats']['halves'],a['stats']['accelerated'],round(100*min(a['scenario'][k]['ret'] for k in ['buy','sell','both','reset']),4),flush=True)
  report['models'][id0]=dict(accounts=accounts,grid=grid,periods=periods)
 save(dist/'report.json',report)
if __name__=='__main__':main()
