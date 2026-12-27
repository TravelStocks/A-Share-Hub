"""Export a baseline ledger, paired paths and the full sequence of confirmation and order attempts."""
from sizing import *
import csv
modes={'select':'逐季选买点和价带','confirm':'逐季只选买点','size':'逐季分档仓位','joint':'逐季联合调整','oldjoint':'联合对照 · 不等待','stable':'逐季加回撤限制','lock':'固定首季组合',
 'prior':'上轮原排序','specific':'三类个案确认','best':'上轮主网格最高','robust':'上轮五种条件择优','compact':'上轮低预算递补',
 'peak':'固定仓位最高','balance':'固定仓位兼顾延迟','high':'分档仓位最高','resilient':'分档仓位兼顾延迟','low':'分档预算 ≤ 70%','caution':'低预算并限制总回撤'}
states=['无信号','开仓','原仓未清','周内暂停','停牌或开价触限','开价超出价带','可成交不足一手或最低数量','现金不足','未等到买点']
specificName=['两根收在冻结锚价带内后回升','守住昨收与均价后放量突破首根高点','同一参照连续两根守稳且本股回升']
def stamp12(t):return '' if t<0 else ('样本期后' if t>=48*T else asday(t//48)+' '+stamp(t%48))
def corpus12(m):
 data,keys=corpus(m)
 more=np.load(work12/(names[m]+'-specific.npy'))
 assert more.dtype==np.int8 and len(more)==len(data[-2]) and not (more==0).any()
 return (*data[:-2],np.column_stack([data[-2],more]),bands),keys
def profiles(m,keys):
 key=names[m]
 grid=old.get(work12/(key+'-search.json'));risk=old.get(work12/(key+'-budgets.json'))
 traces=old.get(work12/(key+'-forward.json'))
 traces['size']=old.get(work12/(key+'-sizeplan.json'))
 def flat(row):
  return [dict(start=asday(h),end=asday(end-1),cutoff=None,**{k:row[k] for k in ('rule','feature','trueIndex','trueWeight','predicate') if k in row}) for h,end in zip(qs[4:-1],qs[5:])]
 for tag in ['prior','best','robust','compact']:
  p,r,w=oldrule(m,tag)
  traces[tag]=flat(dict(rule=[p,0,3,r,w]))
 traces['specific']=flat(dict(rule=[0,404,3,0,2]))
 for tag,entry in [('peak',grid['best']),('balance',grid['robust']),('high',risk['top']),('resilient',risk['strict']),('low',risk['low']),('caution',risk['cautious'])]:
  assert entry is not None,(key,tag)
  traces[tag]=flat(entry)
 def process(row):
  p,t,b,r,s=row['rule']
  if p<0:return dict(**row,description='本季度暂停开仓',weight=0.)
  a,alt=keys[p-2592] if p>=2592 else (p,-1)
  base=prev11.info(m,[a,r,s])
  if alt>=0:base['rank']+='，未过筛改查'+prev11.ranks[prev11.unpack(alt)[3]]
  source=' · '.join([base['pattern'],base['climate'],f"首根≥{base['liquidity']}万元",base['rank'],base['guard']])
  budget=f"预算{weights[s]:.0%}"
  if 'feature' in row:budget+=f"；{row['predicate']} 时改用{row['trueWeight']:.0%}"
  timing=label(m,t) if t!=404 else specificName[m]
  band='开价偏离≤'+('%g'%(100*bands[b]))+'%'
  return dict(**row,source=source,description=' · '.join([source,timing,band,base['exit'],budget]).replace('；','，'),budget=budget.replace('；','，'),weight=float(weights[s]),timing=timing,limit=band,exit=base['exit'])
 return {tag:[process(row) for row in trace] for tag,trace in traces.items()},grid,risk
def run(m,tag,trace,data,missing):
 key=names[m]+'-'+tag;cfg=sizeplan(trace,data)
 scenarios={};logs={};packet={};holdings={};series={}
 for label0,k in scenario.items():
  detailed=k in (0,10,11,3,12)
  x,w,d,daily,fills=simulate(start,T,cfg,k,detailed,*data)
  assert len(w)==156 and abs(np.prod(1+w)-1-x[5])<1.e-8
  summary=dict(stats=stats(x),weekly=np.column_stack([w,d]).tolist())
  if k==0:account=summary
  else:scenarios[label0]=summary
  if detailed:
   assert np.min(daily[:,1])>=0 and len(daily)==723
   series[label0]=daily
   logs[label0]=fills
   byday={}
   for row in fills:
    day,slot,j,side=row[:4].astype(int);when=day*48+slot
    if not side:
     assert day not in byday
     byday[day]=[stamp(slot),round(row[6],5),int(row[5]),'',None]
     opening=row[8]+row[5]*row[6]+row[7]
    elif int(row[9])==2:
     byday[int(row[10])][3:]=[stamp12(when),round(row[8]-opening,2)]
   packet[label0]=byday
 if tag in ('prior','best','robust','compact'):
  control=ref['models'][names[m]]['accounts'][tag]
  np.testing.assert_allclose(account['weekly'],control['weekly'],rtol=1.e-11,atol=1.e-12)
 daily=series['normal'];orders=logs['normal']
 def quarter(d):return trace[np.searchsorted(qs[4:],d,side='right')-1]
 def stock(j):
  if j<0:return ''
  sym=str(codes[j]);holdings[sym]=str(old.basic.stock_name.iloc[j])
  return sym
 trades=[];records=[];tape=data[2]
 for day,k,j,s,want,n,p,fee_,cash,why,entered,scheduled,trigger,reason,good,earliest in orders:
  day,k,j,s,why,entered,scheduled,trigger,reason,good,earliest=map(int,(day,k,j,s,why,entered,scheduled,trigger,reason,good,earliest))
  t=day*48+k;desc=quarter(entered)['description'];imputed=int(missing[day,j,k])
  sym=stock(j)
  if not s:
   ix=data[0][cfg[day,0],day]
   assert data[1][ix,2]==j and entered==day and k==data[-2][data[-3][ix],cfg[day,1]]+1
   assert not trades or trades[-1]['closed']
   mask=(int(data[1][ix,3])>>(4*m))&15
   b=tape[day,j,k-1]
   pattern=[old.titles[4*m+i] for i in range(4) if mask&(1<<i)]
   order=dict(code=sym,day=day-start,entry=stamp12(t),slot=k-1,confirm=stamp12(t),which=pattern,price=p,size=n,signal=b[3]/100.,amount=int(b[5])/100.,close=float(data[5][day,j]),weight=float(weights[cfg[day,4]]),limit=float(data[6][day,j]),
     plan=stamp12(scheduled),test=good,closed=False,cost=fee_,net=None,legs=[])
   trades.append(order);opening=cash+fee_+n*p
  else:
   assert day>entered and t>=earliest and trades[-1]['code']==sym and trigger<0 and reason==0
   assert scheduled>=48*(entered+1)
   order.update(plan=stamp12(scheduled),test=good,closed=why==2,cost=order['cost']+fee_,net=cash-opening if why==2 else None)
   order['legs'].append(dict(at=stamp12(t),due=stamp12(earliest),trigger='',why='按期退出',n=n,px=p,want=want,fee=fee_))
  records.append([stamp12(t),sym,'S' if s else 'B',want,n,p,fee_,cash,['开仓','分批','清仓'][why],desc,order['entry'],stamp12(scheduled),'','按期退出' if s else '开仓',stamp12(earliest) if scheduled>=0 else '',imputed])
 with (release12/(key+'-fills.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('time code side requested qty price fee cash reason entryrule entry planned trigger decision earliest imputed'.split());w.writerows(records)
 out=[];observations={};reasons={};extra={}
 for slot,row in enumerate(daily,start):
  pool,timing,band,r,sz=cfg[slot]
  ix=data[0][pool,slot] if pool>=0 else -1
  choice=int(data[1][ix,2]) if ix>=0 else -1
  status=states[int(row[5])] if pool>=0 else '本季暂停'
  assert (ix>=0)==bool(row[5])
  out.append([round(row[0],5),round(row[1],5),float(row[2]),stock(int(row[3])),bool(row[4]),stock(choice),status])
  if ix<0:continue
  k=int(data[-2][data[-3][ix],timing])
  first=tape[slot,choice,0]
  assert k<0 or (0<=k<=41 and first[3]>0)
  snap=dict(slot=k,weight=float(weights[sz]),initial=first[3]/100.,amount=first[5]/100.,high=first[1]/100.,low=first[2]/100.,opening=first[0]/100.)
  if 'feature' in quarter(slot):
   if pool not in extra:extra[pool]=raw_inputs(data,pool)
   col,cut=cutoffs[quarter(slot)['feature']];observed=extra[pool][slot,col]
   snap.update(feature=cuts[col][0],observed=observed,threshold=cut,passed=bool(observed>=cut))
  if k>=0:
   b=tape[slot,choice];prefix=b[:k+1]
   snap.update(at=stamp(k+1),px=b[k,3]/100.,signalAmt=b[k,5]/100.,vwap=max(prefix[:,2].min()/100.,min(prefix[:,1].max()/100.,prefix[:,5].sum()*100./max(1,prefix[:,4].sum()))),openingNext=b[k+1,0]/100.,later=stamp(k+2),refresh=b[k+1,3]/100.,openingLate=b[k+2,0]/100.,scenes={})
   for scene0,paths in series.items():
    state=int(paths[slot-start,5]);match=packet[scene0].get(slot)
    assert (state==1)==bool(match)
    snap['scenes'][scene0]=[state,match]
  observations[slot-start]=snap
  reasons[status]=reasons.get(status,0)+1
 save(release12/(key+'.json'),dict(names=holdings,daily=out,trades=trades,observations=observations))
 stats0=account['stats'];assert len(trades)==stats0['count']+stats0['open']
 weekly=np.array(account['weekly'])[:,0]
 return dict(**account,scenario=scenarios,quarters=trace,entries=len(trades),signals=len(observations),counts=reasons,
  imputed=sum(r[-1] for r in records),minusFive=float(np.mean(np.sort(weekly)[:-5])),confirmed=len(observations)-reasons.get('未等到买点',0))

def main():
 report=dict(modes=modes,days=ref['days'],env=ref['env'],states=states,timings={},models={})
 missing=np.load(prev11.prev.engine/'imputed.npy',mmap_mode='r')
 for m,name in enumerate(names):
  report['timings'][name]=[label(m,i) for i in range(len(spec))]+[specificName[m]]
  data,keys=corpus12(m)
  traces,grid,risk=profiles(m,keys);accounts={}
  for tag in modes:
   a=run(m,tag,traces[tag],data,missing)
   for k,record in [('peak',grid['best']),('balance',grid['robust']),('high',risk['top']),('low',risk['low']),('resilient',risk['strict']),('caution',risk['cautious'])]:
    if k!=tag:continue
    for test,j in zip(['normal','buy','sell','both','reset'],record['stats']):
     item=a['stats'] if test=='normal' else a['scenario'][test]['stats']
     np.testing.assert_allclose(list(item.values()),list(j.values()),rtol=1.e-10,atol=1.e-11)
   accounts[tag]=a
   print(name,tag,a['entries'],a['confirmed'],round(a['stats']['ret']*100,4),round(a['stats']['dd']*100,4),flush=True)
  save(release12/(name+'-screen.json'),dict(grid=grid,budgets=risk,controls=old.get(work12/(name+'-checks.json')),prefix=old.get(work12/(name+'-prefix.json'))))
  report['models'][name]=dict(accounts=accounts,grid={k:grid[k] for k in ['n','qualified','joint']},budget={k:risk[k] for k in ['n','qualified','joint']})
 save(release12/'report.json',report)
 print('published data count',len(modes)*3,flush=True)
if __name__=='__main__':main()
