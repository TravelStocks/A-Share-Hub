"""Account evidence. No scenario can change the rules selected by a forward account."""
from backup import *
from engine import stop_names
status=['无信号','开仓','原仓未清','周内暂停','停牌或开价触限','开价超出价带','可成交不足一手或最低数量','现金不足']
reasons=['按期退出',*stop_names[1:]]
def when(t):
 t=int(t)
 return '' if t<0 else (asday(t//48)+' '+stamp(t%48) if t//48<T else '样本期后')
import csv
modes={'fixed':'只调选股 · 50%','prior':'原排序 · 50%','retry':'允许递补 · 50%','skip':'相同首选 · 放弃递补','walk':'联合调整 · 40% 至 60%','base':'联合调整 · 旧排序','guard':'联合调整 · 加回撤限制','freeze':'锁定首季规则','clock':'上轮历史最高','best':'本轮主网格最高','low':'预算不超过 70%','robust':'五种条件取最弱值择优','risk':'各情境总回撤 ≤ 20%','replace':'递补 · 沿用上轮预算','compact':'递补 · 预算不超过 70%','omit':'相同低预算 · 放弃递补'}
head=len(settings)*ng*nr
@lru_cache(None)
def probe(m,p,f):return dict(np.load(work/(names[m]+f'-trace-{p}-{f}.npz')))
def explain(m,rule,keys):
 i,r,s=rule
 if i<head:return info(m,rule)
 a,b=keys[i-head]
 result=info(m,[a,r,s])
 alt=ranks[unpack(b)[3]]
 result['description']+=' · 未过筛时改查'+alt
 return dict(result,alternate=alt,books=[a,b])
def series(m,keys):
 key=names[m]
 back=old.get(work/(key+'-back.json'))
 raw=old.get(work/(key+'-selection.json'))
 traces=old.get(work/(key+'-forward.json'))
 traces['retry']=[dict(row,**explain(m,row['rule'],keys)) for row in back['trace']]
 for tag,record in [('prior',raw['prior']),('clock',raw['clock']),('best',raw['best']),('low',raw['low']['best']),
                     ('robust',raw['robust']),('risk',raw['risk']),('replace',back['history']['hi']),('compact',back['history']['low'])]:
  rule=record['rule']
  traces[tag]=[dict(start=asday(h),end=asday(end-1),cutoff=None,rule=rule,**explain(m,rule,keys)) for h,end in zip(qs[4:-1],qs[5:])]
 for label,src in [('skip','retry'),('omit','compact')]:
  traces[label]=[]
  for q in traces[src]:
   i,r,s=q['rule'];idx=keys[i-head][0] if i>=head else i;rule=[idx,r,s]
   copy={k:q[k] for k in ('start','end','first','cutoff','tested','eligible','train') if k in q}
   traces[label].append(dict(copy,rule=rule,pairedWith=src,**info(m,rule)))
 return traces,raw,back['history']
def export(m,tag,case,missing,keys):
 cfg,trace,data,style,expected=case
 key=names[m]+'-'+tag
 peers=levels=adj=None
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
 with (dest/(key+'-fills.csv')).open('w',encoding='utf-8-sig',newline='') as f:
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
 audit=decisions(m,keys,trace,data,stock,dailyout,missing)
 save(dest/(key+'.json'),dict(names=symbols,daily=dailyout,trades=trades,why=audit))
 returns=[];startnav=1e5
 for year in (2024,2025,2026):
  end=daily[ds.searchsorted(str(year+1))-start-1,0];returns.append(float(end/startnav-1));startnav=end
 total=sum(t['closed'] for t in trades)
 return dict(stats=stats(x),weekly=np.column_stack((wr,dd)).tolist(),annual=returns,stress=stress,quarters=trace,entries=len(trades),signals=signals,
  positive=int((wr>0).sum()),inactive=int((wr==0).sum()),minusTwo=float((wr.sum()-np.sort(wr)[-2:].sum())/156),
  imputed=sum(r[-1] for r in records),triggered=sum(any(a['trigger'] for a in t['legs']) for t in trades),
  delayed=sum(any(a['due']<a['at'] for a in t['legs']) for t in trades),winCount=int(sum(t['closed'] and t['net']>0 for t in trades)))


def decisions(m,keys,trace,data,stock,daily,missing):
 env=snapshot();out=[]
 def symbol(row):
  assert row>=0
  j=int(data[1][row,2])
  return stock(j)
 def brief(row,d,v,fin):
  j=int(data[1][row,2])
  return [symbol(row),bool(v['ok'][d,fin,g]),[round(x,5) for x in v['q'][d,fin]],
     [round(float(x),6) for x in v['raw'][d,fin]],round(v['pos'][d,fin,0],5),
     int(data[2][d,j,0,5])/100.,bool(missing[d,j,0]),[round(x,6) for x in v['pos'][d,fin,2:]]]
 for h,end,q in zip(qs[4:-1],qs[5:],trace,strict=True):
  i,r,s=q['rule']
  if i<0:out.extend([[-1]]*(end-h));continue
  a,b=keys[i-head] if i>=head else (i,-1)
  p,f,e,k,g=unpack(a)
  v=probe(m,p,f);alt=unpack(b)[3] if b>=0 else -1
  for d in range(h,end):
   n=int(v['count'][d]);allowed=bool(env[e,d])
   if not n or not allowed:
    out.append([n,allowed]);assert not daily[d-start][5];continue
   fi=brief(v['win'][d,k],d,v,k)
   second=brief(v['win'][d,alt],d,v,alt) if alt>=0 and not fi[1] else None
   target=fi[0] if fi[1] else second[0] if second and second[1] else ''
   assert daily[d-start][5]==target
   out.append([n,allowed,symbol(v['win'][d,0]),fi,second])
 assert len(out)==723
 return out
def scenarios(m,trace,data,missing):
 # Remove the intended stock on any date where its first bar is estimated. Do not re-rank or replace it.
 booked=np.full((1,T),-1,np.int32);days=[]
 cfg=plan(trace)
 for d in range(start,T):
  idx=cfg[d,0];row=data[0][idx,d] if idx>=0 else -1
  if row<0:continue
  if missing[d,data[1][row,2],0]:days.append(asday(d))
  else:booked[0,d]=row
 cfg[:,0]=0
 return dict(excluded=days,stats=stats(simulate(start,T,cfg,0,False,booked,*data[1:])[0]))
def build():
 ref=old.get(prev.dist/'report.json')
 report=dict(days=ref['days'],env=ref['env'],modes=modes,models={},guards=guards,ranks=ranks)
 missing=np.load(prev.engine/'imputed.npy',mmap_mode='r')
 for m,key in enumerate(names):
  data,keys=expand(m);traces,raw,back=series(m,keys)
  accounts={}
  for tag in modes:
   trace=traces[tag]
   expected=ref['models'][key]['accounts'][tag]['stats'] if tag in ['prior','clock'] else None
   a=export(m,tag,(plan(trace),trace,data,-1,expected),missing,keys)
   a['firstBar']=scenarios(m,trace,data,missing)
   diary=old.get(dest/(key+'-'+tag+'.json'))['why']
   a['flow']=dict(market=sum(len(t)>=2 and t[1] for t in diary),ranked=sum(len(t)>2 for t in diary),rejected=sum(len(t)>2 and not t[3][1] for t in diary),
     switched=sum(len(t)>2 and t[4]!=None and t[4][1] for t in diary),changed=sum(len(t)>2 and t[2]!=t[3][0] for t in diary))
   assert a['signals']==a['flow']['ranked']-a['flow']['rejected']+a['flow']['switched']
   accounts[tag]=a
   print(key,tag,a['entries'],round(a['stats']['ret']*100,4),len(a['firstBar']['excluded']),a['flow']['switched'],flush=True)
  raw['unique']=len(np.unique(data[0][:head,start:],axis=0))
  report['models'][key]=dict(accounts=accounts,backup=back,analysis=raw)
 save(dest/'report.json',report)
if __name__=='__main__':build()
