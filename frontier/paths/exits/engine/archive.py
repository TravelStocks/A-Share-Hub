"""Account export. Keep seasonal, explicit style and full-period experiments separate."""
from timing import *
from rolling import plan
from audit.paired import paired
import csv
modes={'joint':'逐季联合调整','safe':'逐季限制风险','roll':'只调整卖点','freeze':'锁定首季参数','prior':'沿用预测卖点','branchBase':'个案对照','branch':'个案退出规则','ceiling':'第九轮最高组','main':'常规网格最高','coarse':'扩展网格最高','clock':'细分时点最高','near':'邻域中位数最高','robust':'五种成交条件择优'}
status=['无信号','开仓','原仓未清','周内暂停','停牌或开价触限','开价超出价带','可成交不足一手或最低数量','现金不足']
reasons=['按期退出',*stop_names[1:],'封板后未再收在涨停','弱转强失败减半','反抽后再度失守','涨幅参照破前低','成交额参照破前低']
branch_rules=[
 ('次日 09:30','收盘封板则续持，次日起五分钟收线未封即下一根卖，最迟第4日 14:30'),
 ('弱开转强次日 14:30，其余次日 09:30','弱开转强次日缩量低开且修复失败减半，反抽后再弱卖余量，最迟次日 14:30；其余次日 09:30'),
 ('第3日 14:30','固定同行跌破前低即退出，最迟第3日 14:30')]
def when(t):
 t=int(t)
 return '' if t<0 else (asday(t//48)+' '+stamp(t%48) if t//48<T else '样本期后')
def table(path):
 return old.get(engine/path)
def fixed(rule,brief):
 q=[dict(start=asday(h),end=asday(end-1),cutoff=None,rule=list(map(int,rule)),description=brief,weight=float(weights[rule[2]])) for h,end in zip(qs[4:-1],qs[5:])]
 return np.array([rule],np.int32),q
def period(m):
 key=names[m];ref=table(key+'-analysis.json');times=table(key+'-clock.json')
 meta,data=corpus(m);_,more=expand(m);_,timed,_,_=timing(m)
 out={}
 for tag,q in table(key+'-forward.json').items():
  for w in q:
   w.update(description=line(m,w['rule']),weight=float(weights[w['rule'][2]]) if w['rule'][0]>=0 else 0.)
  out[tag]=(plan(q),q,data,-1,None)
 for tag,idx in [('prior',0),('ceiling',1)]:
  desc=meta[idx];rule=[idx,desc['reference'],desc['weight']]
  out[tag]=(*fixed(rule,line(m,rule)),data,-1,prior['models'][key]['accounts'][tag]['stats'])
 # Match the style exercises to a broad pool; no full-period opening winner is used here.
 # Moon and Laiqu use the primary formation. Bibabu uses the union so the weak-to-strong branch can qualify.
 pool={c['tag']:i for i,c in enumerate(meta)}['pool'+str(old.keyindex(0,2,1,0))] if m==1 else 0
 for j,tag in enumerate(['branchBase','branch']):
  r=[(policy(1,0,0),policy(2,0,186)),(policy(1,42,42),policy(1,42,42)),(policy(1,186,186),policy(1,186,186))][m][j]
  rule=[pool,r,2];brief=meta[pool]['description']+' · '+branch_rules[m][j]+' · 预算50%'
  style=m if j else [-1,3,4][m]
  out[tag]=(*fixed(rule,brief),data,style,None)
 for tag,a,context in [('main',ref['main']['raw'],data),('coarse',ref['extra']['raw'],more),
                       ('robust',ref['extra']['steady'],more),('clock',times['raw'],timed),('near',times['neighborhood'],timed)]:
  rule=a['rule']
  if tag in ('clock','near'):
   desc=' · '.join(old.detail(m,rule[0]*len(old.amounts))['description'].split(' · ')[:4])+f" · {describe(m,rule)} · 预算{weights[rule[2]]:.0%}"
  else:desc=line(m,rule,tag!='main')
  out[tag]=(*fixed(rule,desc),context,-1,a['results'][0])
 return out
@lru_cache(None)
def monitors():
 with np.load(engine/'peers.npz') as z:watch,levels=z['peers'],z['levels']
 with np.load(old.path/'daily.npz') as z:factor=z['fac'][old.offset:]
 return watch,levels,factor
def export(m,tag,case,missing):
 cfg,trace,data,style,expected=case
 key=names[m]+'-'+tag
 peers,levels,adj=monitors()
 args=(*data,style,peers,levels,adj,missing)
 x,wr,dd,daily,orders=simulate(start,T,cfg,0,True,*args)
 if expected is not None:np.testing.assert_allclose(x,[expected[k] for k in metrics],rtol=1.e-8,atol=1.e-9)
 assert len(wr)==156 and len(daily)==723 and x[16]<=.0100000001 and x[17]<=.0100000001 and np.min(daily[:,1])>=0
 assert abs(np.prod(1+wr)-(x[5]+1))<1e-8
 stress={label:stats(simulate(start,T,cfg,k,False,*args)[0]) for label,k in [('cost',2),('delay',3),('band',1),('small',6),('reserve',7),('missing',9),('intraday',8)]}
 def quarter(d):return trace[np.searchsorted(qs[4:],d,side='right')-1]
 def config(d):return cfg[d if len(cfg)>1 else 0]
 tape=data[2];symbols={};trades=[];records=[];changed=0
 def stock(j):
  if j<0:return ''
  sym=str(codes[j])
  symbols[sym]=str(old.basic.stock_name.iloc[j])
  return sym
 for day,k,j,s,want,n,p,fee_,cash,why,entered,scheduled,trigger,reason,good,earliest in orders:
  day,k,j,s,why,entered,scheduled,trigger,reason,good,earliest=map(int,(day,k,j,s,why,entered,scheduled,trigger,reason,good,earliest))
  t=day*48+k;desc=quarter(entered)['description'];imputed=int(missing[day,j,k])
  sym=stock(j)
  if not s:
   ix=data[0][config(entered)[0],entered]
   assert data[1][ix,2]==j and entered==day and k==1
   assert not trades or trades[-1]['closed']
   mask=(int(data[1][ix,3])>>(4*m))&15
   b=tape[day,j,0]
   pattern=[old.titles[4*m+i] for i in range(4) if mask&(1<<i)]
   refs=[dict(code=stock(int(z)),level=round(float(levels[entered,j,i]/adj[entered-1,z]),2)) for i,z in enumerate(peers[entered,j]) if z>=0] if m==2 and style==2 else []
   order=dict(code=sym,day=day-start,entry=when(t),which=pattern,price=p,size=n,ref=refs,signal=b[3]/100.,amount=int(b[5])/100.,close=float(data[5][day,j]),closeAvg=float(data[-1][day,j]),high=float(data[-2][day,j]),limit=float(data[6][day,j]),
     plan=when(scheduled),test=good,closed=False,cost=fee_,net=0.,legs=[])
   trades.append(order);opening=cash+fee_+n*p
  else:
   assert day>entered and t>=earliest and trades[-1]['code']==sym
   assert trigger<0 or trigger<earliest
   assert scheduled>=48*(entered+1)
   order.update(plan=when(scheduled),test=good,closed=why==2,cost=order['cost']+fee_,net=cash-opening if why==2 else None)
   detail=None
   if reason>=9:
    refid=peers[entered,j,reason-9]
    assert refid>=0 and trigger>=0
    obs=trigger//48;fa=adj[entered-1,refid]
    line0=round(levels[entered,j,reason-9]/fa,2)*fa/adj[obs,refid]
    detail=dict(code=stock(refid),level=float(line0),price=tape[obs,refid,trigger%48,3]/100.)
    assert detail['price']<detail['level']-1.e-7
   order['legs'].append(dict(at=when(t),due=when(earliest),trigger=when(trigger),why=reasons[reason],n=n,px=p,want=want,ref=detail,fee=fee_))
  records.append([when(t),sym,'S' if s else 'B',want,n,p,fee_,cash,['开仓','分批','清仓'][why],desc,order['entry'],when(scheduled),when(trigger),reasons[reason] if s else '开仓',when(earliest) if scheduled>=0 else '',imputed])
 with (dist/(key+'-fills.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('time code side requested qty price fee cash reason entryrule entry planned trigger decision earliest imputed'.split());w.writerows(records)
 assert len(trades)==int(x[6]+x[11])
 dailyout=[];signals=0
 for d,row in enumerate(daily,start):
  token,policy_id,w=config(d)
  ix=data[0][token,d] if token>=0 else -1
  candidate=stock(int(data[1][ix,2])) if ix>=0 else ''
  if candidate:signals+=1
  assert bool(row[5])==bool(candidate)
  dailyout.append([round(row[0],5),round(row[1],5),float(row[2]),stock(int(row[3])),bool(row[4]),candidate,status[int(row[5])] if token>=0 else '本季暂停'])
 old.write(dist/(key+'.json'),dict(names=symbols,daily=dailyout,trades=trades))
 returns=[];startnav=1e5
 for year in (2024,2025,2026):
  end=daily[ds.searchsorted(str(year+1))-start-1,0];returns.append(float(end/startnav-1));startnav=end
 total=sum(t['closed'] for t in trades)
 return dict(stats=stats(x),weekly=np.column_stack((wr,dd)).tolist(),annual=returns,stress=stress,quarters=trace,entries=len(trades),signals=signals,
  positive=int((wr>0).sum()),inactive=int((wr==0).sum()),minusTwo=float((wr.sum()-np.sort(wr)[-2:].sum())/156),
  imputed=sum(r[-1] for r in records),triggered=sum(any(a['trigger'] for a in t['legs']) for t in trades),
  delayed=sum(any(a['due']<a['at'] for a in t['legs']) for t in trades),winCount=int(sum(t['closed'] and t['net']>0 for t in trades)))

def checks(m,accounts):
 r={}
 for right,left in [('branch','branchBase'),('roll','prior'),('clock','coarse'),('joint','prior'),('near','coarse')]:
  z=np.array([accounts[k]['weekly'] for k in (left,right)])[:,:,0]
  r[right]=dict(left=left,**paired(z)['rows'][1])
 return r
def curve(m):
 key=names[m]
 v,data,ref,master=timing(m)
 top=table(key+'-clock.json')['raw']
 p,r,w=top['rule'];a,b=divmod(r,47)
 heading=['预测次开时点','收盘未盈利，次日退出','退出交易日'][m]
 row=[stamp(i) for i in range(47)] if m!=2 else ['第'+str(j)+'日' for j in range(1,8)]
 col=[stamp(i) for i in range(47)]
 values=np.load(engine/(key+'-timing.npy')).reshape(5,len(row),47,10,20)[:,:,:,w]
 np.testing.assert_allclose(values[0,a,b,1],top['results'][0]['ret'],atol=1.e-10)
 gridview=dict(row=row,col=col,header=heading,top=[a,b],weight=weights[w],
  column=['预测其余期限的卖出时点','收盘盈利，第4日退出','当日卖出时点'][m],
  ret=values[0,:,:,1].tolist(),risk=values[0,:,:,2].tolist(),worst=values[0,:,:,3].tolist(),mdd=values[0,:,:,4].tolist(),
  count=values[0,:,:,6].tolist(),delay=values[2,:,:,1].tolist(),cost=values[1,:,:,1].tolist())
 # Test every percentage point within the original range, holding stock/rank and clocks fixed.
 budgets=np.arange(30,96)/100.
 variants=np.array([[p,r,i] for i in range(len(budgets))],np.int32)
 filled=(*data[:10],budgets,*data[11:])
 z=np.stack([batch(start,T,variants,k,filled) for k in kinds])
 np.testing.assert_allclose(z[:,round(weights[w]*100)-30],values[:,a,b,:],rtol=1.e-8,atol=1.e-9)
 gridview['budgets']=[dict(weight=w_,ret=x[1],dd=x[2],worst=x[3],mdd=x[4],n=int(x[6]),cost=z[1,i,1],delay=z[2,i,1],small=z[4,i,1],band=z[3,i,1]) for i,(w_,x) in enumerate(zip(budgets,z[0]))]
 old.write(dist/(key+'-grid.json'),gridview)
 tested=leaders(variants,z)
 print(key,'budget',tested['raw']['results'][0]['ret'],tested['raw']['rule'][2]+30,tested['hit'],flush=True)
 return tested
def generate():
 report=dict(days=prior['days'],env=prior['environment'],modes=modes,models={},policies=[policy_name(r) for r in range(len(POL))])
 missing=np.load(engine/'imputed.npy',mmap_mode='r')
 assert missing.sum()==861260
 for m,key in enumerate(names):
  accounts={}
  for tag,case in period(m).items():
   a=export(m,tag,case,missing)
   accounts[tag]=a
   print(key,tag,a['entries'],round(a['stats']['ret']*100,4),a['triggered'],a['imputed'],flush=True)
  info=table(key+'-analysis.json')
  report['models'][key]=dict(accounts=accounts,comparisons=checks(m,accounts),analysis=info,timing=table(key+'-clock.json'),capital=curve(m))
 (dist/'report.json').write_text(json.dumps(report,ensure_ascii=False,separators=(',',':'),allow_nan=False,default=lambda s:s.item()),encoding='utf8')
if __name__=='__main__':generate()
