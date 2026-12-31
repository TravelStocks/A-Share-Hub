"""Research tables and small, lazy account payloads."""
from export36 import *
import datetime as dt
import csv
def out(head,rows,name):
 with (pub/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(head);n=0
  for r in rows:
   assert len(r)==len(head),(name,len(r),len(head))
   w.writerow(r);n+=1
  print(name,n,flush=True)
months=[int(np.searchsorted(qs[5:],d,side='right')) for d in range(start,T)]
def at(t,close=False):
 d,k=divmod(int(t),48)
 mm=570+k*5+90*(k>=24)+5*close
 return (date(d) if d<T else '样本外')+f' {mm//60:02d}:{mm%60:02d}'
fridays=[str(dt.date(2024,1,5)+dt.timedelta(days=i*7)) for i in range(156)]
def explain(row):
 m,idx,g,b,r,h,sz,cap,stop,clock,key,rank=row
 return [modes[m],times[starts[idx]],gates[g],ranks[rank],sales36[b],styles[r],sz,cap,stop] if sz else ['暂停']+['']*8
names0=['入场条件','最早检查','市场环境','同刻排序','计划卖点','续持条件','单笔目标百分比','最大持仓数','停买基点']
metricTitles=['周均','周均回撤','最大回撤','复利收益','平仓数','最差周回撤','末52周周均','末52周回撤']
def compact(r):
 if not r:return None
 return dict(plan=r['plan'],base=r['base'],queue=r['queue'],floor=min(v[0] for v in r.get('stress',[]) or [[r['floor']]]),worst=r['worst'],omit=[v[0] for v in r['omit']])
def staticview(table):
 return {k:[{**r,'train':compact(r['train']),'hold':compact(r.get('hold'))} for r in rows] for k,rows in table.items()}
view=work/'view';view.mkdir(exist_ok=True)
def slim(o):
 if type(o) is float:return int(o) if o.is_integer() else round(o,6)
 if type(o) is list:return [slim(v) for v in o]
 if type(o) is dict:return {k:slim(v) for k,v in o.items()}
 return o
def publish():
 audit=get(pub/'audit.json');check=get(pub/'verify.json')
 assert audit['ok'] and check['ok'] and not audit['smoke'] and not check.get('smoke',False)
 joint=get(pub/'joint.json');repair=get(pub/'repair.json');whole=get(pub/'whole.json');queue=[]
 main=dict(models={},modes=labels36,names=names,people=people,conditions=conditions,styles=styles,states=states,entries=modes,explain=gateNotes,gates=gates,special=own,timing=[times[i] for i in starts],ranks=ranks,notes=notes,sales=sales36,scenes=scenes36,times=times,start=start,groups=groups36,kinds=kinds36,fridays=fridays,q=months,exits=entries,variants=variants,bandNotes=[dict(block=v['block'],above=v['above'],valid=v['valid']) for v in joint['bands']])
 scen=[];weekly=[];fills=[];logs=[];daily=[];sections=[];risk=[];schedule=[];triggers=[];models=[];compare=[];walk=[];books={}
 charts=[{} for _ in range(12)]
 decisions=['不续持','续持','未达条件','到期退出','无有效收线']
 for m,who in enumerate(names):
  pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model;person=people[m];days=pack['days']
  book=books[who]=dict(hits=joint['models'][who]['hits'],days=days,symbols=lookup,accounts={},static=staticview(pack['static']),walk=[])
  for key,table in pack['static'].items():
   for r in table:
    if not r['train']:continue
    z=r['train'];blank=[None]*4
    for j,v in enumerate(z['stress']):
     u=r['hold']['stress'][j][:4] if 'hold' in r else blank
     compare.append([person,104 if key=='front' else 156,'全部' if r['mode']==-1 else modes[r['mode']],r['all'],r['eligible'],r['hits'],*explain(z['plan']),scenes36[j],*v[:4],z['omit'][2][0],*u])
  for q in pack['walk']:
   book['walk'].append({**q,'results':{k:compact(v) for k,v in q['results'].items()}})
   for tag,v in q['results'].items():
    walk.append([person,labels36[tag],*[q[k] for k in ['first','last','start','end','tested','eligible','reviewed','safe']],*(explain(v['plan']) if v else ['暂停']+['']*8),*(v['base'][:4]+[v['floor'],v['worst'],v['omit'][2][0]] if v else ['']*7)])
  accounts=pack['accounts']
  webfacts={}
  results=['样本原股','样本同组','样本收益差','按日原股','按日同组','按日收益差','去重同组','去重收益差','原股下行概率','同组下行概率','同组成交概率']

  for idx,(tag,v) in enumerate(accounts.items()):
   base=[person,labels36[tag]];group=kinds36[tag]
   h=model[tag]={k:v[k] for k in ['stats','flags','scenario','weekly','pressure']}
   attr=audit['models'][who]['accounts'][tag]
   h['ledger']=attr['gapLedger'];h['parts']=attr['segments'];h['all']=attr['allWeeks']
   limit=h['limit']=attr['limit'];h['queue']=v['queue'];h['sizing']=attr['sizing']
   queue.append([*base,*[limit[k] for k in ['openAtLimit','notAttempted','openRejected','missing','sealedSignals','sealedThenBought']],*[limit[g][k] for g in ['sealed','broken','clean'] for k in ['entries','pnl','weekly']],*[q[k] for q in v['queue'] for k in [0,1,2,3]]])
   for field in ['roles','rhythm','roleSlice']:h[field]=attr[field]
   test=h['repair']=repair['models'][who][tag];np.testing.assert_allclose(test['before'],v['scenario'][0],atol=1e-9)
   h['whole']=whole['models'][who][tag]
   h['switches']=[{k:u for k,u in alt0.items() if k!='weekly'} for alt0 in v['switches']]
   h['profile']=joint['models'][who]['profiles'].get(tag)
   if h['profile']:
    ref=h['profile']
    ref['bounds']=[[b['bounds'][j] for j in ref['idx']] for b in joint['bands']]
   alt=f'g0m{tag[-1]}' if group<4 else 'g0m1'
   if tag==alt:alt=f'g1m{tag[-1]}'
   h['alt']=alt
   diff=np.array(v['weekly'])[:,0]-np.array(accounts[alt]['weekly'])[:,0]
   gen=np.random.default_rng(36401+m)
   indices=gen.integers(0,153,(5000,39,1))+np.arange(4)
   h['ci']=np.quantile(diff[indices].mean((1,2)),[.025,.975]).tolist()
   for n,t in enumerate([h['all']]+h['parts']):
    sections.append([*base,n,t['first'],t['last'],*[t[k] for k in ['ret','dd','worst','total','overnight','session','cost','entries','codes','activeWeeks','peakClose','hhi','topThreeShare']],'、'.join(c[0] for c in t['topCodes'])])
   stress=v['pressure']
   for i,q in enumerate([stress['base']]+stress['omit']):
    removed=stress['ids'][i-1] if i else []
    risk.append([*base,['原交易','跳过贡献第一笔','跳过前三笔','跳过前三只股票所有信号'][i],len(removed),'、'.join(days[t] for t in removed),*q[:4],q[5],q[6],q[7]])
   for i,row in enumerate(v['weekly']):weekly.append([*base,i+1,fridays[i],*row])
   for t,row in zip(scenes36,v['scenario'],strict=True):scen.append([*base,t,*row])
   for row in v['orders']:
    d,k,j,side,want,take,px,fee,cash,why,buy,t,z,x,nav=row[:15]
    fills.append([*base,at(d*48+k),*lookup[str(int(j))],'卖出' if side else '买入',want,take,px,fee,cash,date(int(buy)),at(t),nav])
   for row in v['reviews']:
    d,k,j,buy,r,orig,new,*rest=row
    logs.append([*base,*lookup[str(int(j))],date(int(buy)),at(d*48+k,True),at(orig),at(new),styles[int(r)],decisions[int(rest[-1])],*rest[:-1]])
   last=0;params=[];detailed=[]
   for i,(row,p,cand,signal) in enumerate(zip(v['daily'],v['plan'],v['members'],v['selected'])):
    k,j,sale=signal
    if not i or months[i]!=months[i-1]:
     params.append(dict(begin=i,plan=p))
     schedule.append([*base,days[i],*explain(p)])
    if row[5]==1:last=i
    if j>=0:
     key=str(int(row[6]))
     raw,y,fl,nxt,limitPrice,orig,vv,prev,no,np0=pack['facts'][key];ticker=lookup[str(j)]
     leader=str(int(raw[64]));ispeer=int(row[6])%2
     detail=[*ticker,times[k],vv[0] if ispeer else raw[0],vv[3] if ispeer else raw[2],raw[51],*lookup[str(orig)],*lookup[leader],ispeer,*y]
     triggers.append([*base,days[i],*ticker,times[k],*explain(p),cand[0],cand[1],*lookup[str(orig)],*lookup[leader],ispeer,*raw,*vv,*y,*prev,fl,*nxt])
     if key not in webfacts:
      webfacts[key]=[{t:raw[t] for t in [0,1,2,6,13,17,28,40,50,51,52,54,55,58,59,61,62,63,64,65,66,67,70,71,74,75,76,78,87,88,92,93]},y,fl,nxt,limitPrice,orig,{t:vv[t] for t in [0,3,4,7,11,13,14,24,26]},prev,no[0],np0[0]]
    else:detail=['']*22
    daily.append([*base,days[i],states[int(row[5])],*detail,*row[:5]])
   book['accounts'][tag]=dict(settings=params,last=last,chunk=idx//4)

   models.append([*base,'全期事后' if tag in post else '逐季选参' if tag in live else '固定规则',v['flags']['signals'],v['flags']['entries'],v['stats']['count'],*[v['stats'][k] for k in ['ret','dd','mdd','total','lastRet','lastDD']],labels36[alt],*h['ci'],min(q[0] for q in v['scenario']),*[q[0] for q in stress['omit']],h['all']['topThreeShare']])
  save(view/f'{who}-events.json',slim(webfacts))
  for g in range(16):
   chunk={k:{f:v[f] for f in ('daily','orders','reviews','selected','members')} for k,v in accounts.items() if book['accounts'][k]['chunk']==g}
   assert len(chunk)==4
   for item in chunk.values():
    # Preserve cents and integer IDs. Detailed raw precision is in the research package.
    for k in ['daily','orders','reviews','members']:item[k]=slim(item[k])
   save(view/f'{who}-{g}.json',chunk)
  print(who,len(models),len(daily),flush=True);del pack,accounts,v;gc.collect()

 main['checkpoints']=[]
 for who in names:
  best=books[who]['static']['front'][0]
  main['checkpoints'].append(dict(train=best['train']['base'][:3],hold=best['hold']['base'][:3],path=best['train']['plan'],hits=books[who]['static']['full'][0]['hits'],firstPass=best['hits'],clean=main['models'][who]['balanced']['repair']['after'][:3],before=main['models'][who]['balanced']['switches'][1]['stats'][0]))
 save(pub/'summary.json',main)
 for who in names:
  display=dict(main)
  display['models']={k:v if k==who else {tag:dict(stats={i:r['stats'][i] for i in ['ret','dd']}) for tag,r in v.items()} for k,v in main['models'].items()}
  save(view/f'{who}.json',dict(db=display,book=books[who]))
 stem=['系统','账户']
 out(stem+['口径','信号','开仓','清仓','周均','周均回撤','最大回撤','复利净收益','末52周周均','末52周周均回撤','对照账户','差值区间下限','差值区间上限','15情境最低周均','去首笔周均','去前三笔周均','去前三股周均','前三股正贡献占比'],models,'models')
 out(stem+['情境',*metricTitles],scen,'scenarios')
 out(stem+['周序号','周末日历日期','周净收益','周内回撤'],weekly,'weekly')
 out(stem+['成交时间','证券代码','名称','方向','委托股数','成交股数','均价','模拟费用','现金余额','原开仓日','计划执行时点','操作前权益'],fills,'fills')
 out(stem+['日期','结果','下单代码','下单名称','信号时刻','信号价','信号均价','上涨占比','原股代码','原股名称','同组代码','同组名称','改买',*results,'收盘权益','现金','周回撤','持仓数','停买'],daily,'daily')
 out(stem+['生效日期',*names0],schedule,'parameters')
 out(stem+['日期','下单代码','下单名称','时刻',*names0,'同刻候选','可排序数','原股代码','原股名称','同组代码','同组名称','改买',*fields35,*more,*results,'原模型日均10点','原模型日均14点半','个人模式位','次根开分','次根高分','次根低分','次根收分','次根股数','次根金额百元'],triggers,'signals')
 out(stem+['训练起','训练止','回放起','回放止','测试数','初选','复核','过压力门槛',*names0,'训练周均','训练周均回撤','训练最大回撤','训练平仓数','最低周均','最深周均回撤','去前三股周均'],walk,'walk')
 out(['系统','筛选周数','范围','总配置','合格数','达标数',*names0,'成交假设','训练周均','训练周均回撤','训练最大回撤','训练平仓','基准去前三股周均','后段周均','后段周均回撤','后段最大回撤','后段平仓'],compare,'frontier')


 out(stem+['股票代码','名称','开仓日','观察截止','原定卖出','更新后计划','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比截至最晚1445'],logs,'reviews')
 out(stem+['区段0为全期','开始','结束','周均净收益','周均回撤','最差周回撤','复利净收益','隔夜贡献','日内贡献','费用','开仓','代码数','活跃周','最高收盘仓位','持仓集中度','前三正贡献比例','前三代码'],sections,'segments')
 out(stem+['对照','取消信号数','跳过日期','周均','周均回撤','最大回撤','平仓笔数','最差周回撤','复利收益','最弱段周均'],risk,'stress')
 out(stem+['次根涨停开','先被账户约束拦截','开涨停拒买','次根缺量','收涨停信号','收涨停后买入']+[k+v for k in ['成交根收涨停','触及未封','未触涨停'] for v in ['开仓','净盈亏','周均贡献']]+[k+v for k in ['取消成交根收涨停','取消成交根触板'] for v in ['周均','周均回撤','最大回撤','平仓']],queue,'queue')
if __name__=='__main__':publish()
