"""Account artifacts and matched counterfactuals. Filtered calendar paths are never spliced at test boundaries."""
from reserve14 import *
import csv,collections
modes={
 'size':'原分档 · 单持','two':'原分档 · 双持','cross':'双持 · 避开同行','profit':'双持 · 只加盈利仓之外的新股','three':'三持 · 40% 与 30%','project':'按项目仓位近似',
 'prior':'原排序 · 单持','prior2':'原排序 · 双持',
 'flex':'逐季选持仓上限','single':'逐季只选单持','double':'逐季只选双持','protect':'逐季增加风控','priorFlex':'逐季只调仓位',
 'overlay':'逐季盘中补选','selective':'逐季提高补选门槛','hybrid':'逐季分档加补选',
 'high':'并持 · 事后最高','steady':'并持 · 兼顾延迟','cautious':'并持 · 限仓限回撤',
 'top':'补选 · 事后最高','stableMix':'补选 · 兼顾延迟','both':'补选 · 兼顾延迟与双持','simple':'补选 · 仅原排序'}
groups={'持仓对照':list(modes)[:8],'逐季检验':list(modes)[8:16],'事后筛选':list(modes)[16:]}
def stamp0(t):
 return '' if t<0 else '样本期后' if t>=48*T else asday(t//48)+' '+stamp(t%48)
def fixed_path(row):
 return [dict(start=asday(a),end=asday(b-1),cutoff=None,**row) for a,b in zip(qs[4:-1],qs[5:])]
def load_paths(m):
 name=names[m];walk=old.get(work/(name+'-walk.json'));hist=old.get(work/(name+'-hist.json'))
 walk.update(old.get(work/(name+'-walksup.json')))
 ext=old.get(work/(name+'-supp.json'))
 profiles={'prior':control('prior'),'size':control('size'),'two':control('size',2),'cross':control('size',2,-1,-1,1),'profit':control('size',2,-1,-1,2),
   'three':control('size',3,1,0,0),'project':control('prior',[3,3,2][m],[15,16,10][m],[15,16,10][m],8+m),'prior2':control('prior',2)}
 for t,q in profiles.items():walk[t]=fixed_path(dict(rule=q))
 winners={}
 for tag in ['high','steady','cautious']:
  winners[tag]=hist[tag];walk[tag]=fixed_path(dict(rule=hist[tag]['rule']))
 for tag in ['top','stableMix','both','simple']:
  value=ext['steady' if tag=='stableMix' else tag]
  winners[tag]=value;walk[tag]=fixed_path(dict(mix=value['mix']))
 return walk,winners,hist,ext
def fmt_budget(k):
 return f'{budgets[k]:.0%}'
def policy(m,ti,row,s,prev):
 def underlying(a):
  if a<0:return '本季暂停',None,''
  if a<len(base_tags):
   oldrow=prev[base_tags[a]][ti]
   if 'source' not in oldrow:return '本季暂停',oldrow.get('cutoff'),''
   return ' · '.join([oldrow[k] for k in ['source','timing','limit','exit']]),oldrow.get('cutoff'),oldrow['budget']
  p,t,b,r,w=s[0][a,0];desc=prev11.info(m,[int(p),int(r),int(w)])
  return ' · '.join([desc['pattern'],desc['climate'],f"首根≥{desc['liquidity']}万元",desc['rank'],v12.label(m,int(t)),f"开价偏离≤{100*v12.bands[b]:g}%",desc['exit']]),None,'预算50%'
 if 'mix' in row:
  a,p,k,limit,w=row['mix'];b=w;guard=0
 else:a,limit,w,b,guard=row['rule'];p=-1
 text,cutoff,base=underlying(a)
 if a>=0:
  if w<0 and b<0:budget=base
  else:budget='空仓'+(fmt_budget(w) if w>=0 else base)+'，已有持仓时'+(fmt_budget(b) if b>=0 else base)
  if guard>=8:budget+=['，下单前总仓按30%估算，避同行','，下单前总仓按20%估算','，下单前总仓按35%估算，避同行'][m]
  text+=' · '+budget
  if limit>1 and guard<8:text+=' · '+gate_names[guard]
 supplement=mid.describe(m,[p,0,3,1,k])['description'] if p>=0 else ''
 final={key:value for key,value in row.items() if key!='training'}
 final.update(description=text,limit=limit,add=supplement,source=base_tags[a] if 0<=a<len(base_tags) else 'fixed' if a>=0 else 'off',sourceCutoff=cutoff)
 if cutoff is not None:assert cutoff<row['start']
 return final
def setup(m,trace,s,previous):
 cfg=np.full((T,5),-1,'i');base=cfg.copy();quarters=[]
 for i,(a,b,row) in enumerate(zip(qs[4:-1],qs[5:],trace,strict=True)):
  assert asday(a)==row['start'] and (not row.get('cutoff') or row['cutoff']<asday(a))
  quarters.append(policy(m,i,row,s,previous))
  if 'rule' in row:base[a:b]=cfg[a:b]=row['rule']
  else:
   x,p,k,l,w=row['mix'];cfg[a:b]=mix(s,row['mix'])[a:b]
   base[a:b]=[x,l,w,w,0]
 return cfg,base,quarters
def snapshot(s,cfg,kind=0,detail=False):
 x,w,d,daily,orders=run(start,T,cfg,kind,detail,*s)
 assert len(w)==156 and abs(np.prod(1+w)-1-x[5])<1.e-9
 result=dict(stats=describe(x),weekly=np.column_stack([w,d]).tolist())
 return result,daily,orders
def emit(m,tag,trace,s,oldtrace,missing,check):
 name=names[m]+'-'+tag;cfg,base,quarters=setup(m,trace,s,oldtrace)
 a,daily,orders=snapshot(s,cfg,0,True)
 solo=cfg.copy();solo[:,1]=1
 a['solo']=snapshot(s,solo)[0]
 a['without']=snapshot(s,base)[0] if not np.array_equal(base,cfg) else None
 a['quarters']=quarters
 scenes={k:describe(run(start,T,cfg,v,False,*s)[0]) for k,v in scenarios.items() if v}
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
 for day,k,j,side,want,amount,p,cost,cash,why,owner,planned,slot,extra,nav,ratio in orders:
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
   net+=amount*p-cost;trade.update(plan=stamp0(planned),cost=trade['cost']+cost)
   trade['legs'].append([stamp1,amount,p,cost])
   if why==2:trade.update(closed=True,net=net);del active[symbol]
   else:active[symbol]=(trade,net)
  imputed=int(missing[day,j,k]);miss+=imputed
  rule=asday(owner)[:4]+'Q'+str(int(ds[owner].quarter))+('-补选' if route else '-早盘')
  records.append([stamp1,symbol,'S' if side else 'B',want,amount,p,cost,cash,['开仓','分批','清仓'][why],rule,trade['entry'],stamp0(planned),stamp0(planned),imputed,slot])
 with (dist/(name+'-fills.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('time code side requested qty price fee cash reason entryrule entry planned earliest imputed slot'.split());w.writerows(records)
 save(dist/(name+'.json'),dict(names=stocks,daily=days,trades=trades))
 assert len(trades)==a['stats']['count']+a['stats']['open'] and len(active)==a['stats']['open']
 a.update(entries=len(trades),signals=sum(int(bool(e[6])) for e in days),confirmed=attempts,imputed=miss,supplement=branches,lateBuys=sum(t['route'] for t in trades),counts=np.bincount(daily[:,5].astype('i'),minlength=len(states)).tolist())
 if check and 'offers' in check:assert a['supplement']==check['offers']
 return a
@lru_cache(None)
def env():return np.load(old.out/'state.npz')['env']
def main():
 report=dict(days=[asday(i) for i in range(start,T)],states=states,modes=modes,groups=groups,models={})
 missing=np.load(prev11.prev.engine/'imputed.npy',mmap_mode='r')
 for m in [2,0,1]:
  id0=names[m];s,prev=merge(m)
  for wait in range(90):
   if (work/(id0+'-supp.json')).exists():break
   time.sleep(4)
  profiles,winners,hist,ext=load_paths(m)
  def scalar(d):return {k:v for k,v in d.items() if isinstance(v,int)}
  accounts={}
  for t in modes:
   a=emit(m,t,profiles[t],s,prev,missing,winners.get(t))
   accounts[t]=a
   print(id0,t,*[round(100*a['stats'][k],4) for k in ['ret','dd','mdd']],a['stats']['count'],a['stats']['extra'],a['lateBuys'],round(100*a['scenario']['both']['ret'],4),flush=True)
  report['models'][id0]=dict(accounts=accounts,grid=scalar(hist),supp=scalar(ext),check=old.get(work/(id0+'-check.json')))
  save(dist/(id0+'-search.json'),dict(grid=hist,supp=ext))
 save(dist/'report.json',report)
if __name__=='__main__':main()
