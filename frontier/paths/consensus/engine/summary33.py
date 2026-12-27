"""Research tables and small, lazy account payloads."""
from export33 import *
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
cat=get(pub/'sources.json')['catalog']
def origin(j):
 return ('第%d轮 · %s'%(cat[j]['n'],cat[j]['label'])) if j<297 else crossNames[j-297]
def explain(row):
 src,g,t,b,r,hor,sz,cap,stop,k,key,*extras=row
 return [origin(src),conditions33[g],times[k] if t>=0 else '按来源',scores33[t] if t>=0 else '按来源',sales32[b],styles[r],sz,cap,stop,extraNames[extras[0] if extras else 0]] if sz else ['暂停']+['']*9
names0=['信号来源','过滤','最早检查','同刻排序','计划卖点','续持条件','目标仓位百分比','最大持仓数','停买基点','追加条件']
metricTitles=['周均','周均回撤','最大回撤','复利收益','平仓数','最差周回撤','末52周周均','末52周回撤']
def compact(r):
 if not r:return None
 return dict(plan=r['plan'],base=r['base'],floor=r['floor'],worst=r['worst'],omit=[v[0] for v in r['omit']])
view=work/'view';view.mkdir(exist_ok=True)
def publish():
 audit=get(pub/'audit.json');check=get(pub/'verify.json')
 assert audit['ok'] and check['ok'] and not audit['smoke']
 main=dict(models={},tilt=get(pub/'tilt.json'),modes=modes33,names=names,people=people,conditions=conditions,styles=styles,states=states,explain=descriptions33,gates=conditions33,special=own,ranks=scores33,sales=sales32,scenes=scenes32,times=times,start=start,groups=groups33,kinds=kinds33,fridays=fridays,q=months,sizes=sizes33,scope=labels,filters=extraNames,cat=cat,cross=crossNames,rounds=rounds,route=route)
 scen=[];weekly=[];fills=[];logs=[];daily=[];sections=[];risk=[];schedule=[];triggers=[];models=[];compare=[];walk=[];books={}
 sizing=[];events=[]
 decisions=['不续持','续持','未达条件','到期退出','无有效收线']
 for m,who in enumerate(names):
  pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model;person=people[m];days=pack['days']
  book=books[who]=dict(days=days,symbols=lookup,accounts={},static=pack['static'],walk=[],events=pack['events'],dynamic=pack['dynamic'],facts=pack['facts'])
  for ds0,rows in zip(days,pack['events']):
   for k,j,*rest in rows:events.append([person,ds0,times[k],*lookup[str(j)],*rest])
  for key,v in pack['dynamic'].items():
   for rule in ('profit','balance'):
    trial=v[rule];u,b,r,g,l,h=trial['key']
    sizing.append([person,key,labels[rule],v['start'],v['end'],v['tried'],v['eligible'],v['hits'],origin(int(spec[u,0])),sizes33[g],l,h,sales32[b],styles[r],*trial['base'][:4],trial['omit'][2][0],*trial.get('hold',[None]*4)[:4]])
  for key,table in pack['static'].items():
   for name0,r in table['table'].items():
    z=r['train'];blank=[None]*4
    for j,v in enumerate(z['stress']):
     u=r['hold']['stress'][j][:4] if 'hold' in r else blank
     compare.append([person,104 if key=='front' else 156,labels[name0],r['all'],r['eligible'],r['hits'],*explain(z['plan']),scenes32[j],*v[:4],z['omit'][2][0],*u])
  for q in pack['walk']:
   book['walk'].append({**q,'results':{k:compact(v) for k,v in q['results'].items()}})
   for tag,v in q['results'].items():
    walk.append([person,modes33['w_'+tag],*[q[k] for k in ['trainStart','trainEnd','start','end','tested','eligible','reviewed','safe']],*(explain(v['plan']) if v else ['暂停']+['']*9),*(v['base'][:4]+[v['floor'],v['worst'],v['omit'][2][0]] if v else ['']*7)])
  accounts=pack['accounts']
  for idx,(tag,v) in enumerate(accounts.items()):
   base=[person,modes33[tag]];group=kinds33[tag]
   h=model[tag]={k:v[k] for k in ['stats','flags','scenario','weekly','pressure']}
   attr=audit['models'][who]['accounts'][tag]
   h['ledger']=attr['gapLedger'];h['parts']=attr['segments'];h['all']=attr['allWeeks']
   h['sizing']=attr['sizing']
   alt='m0' if group==1 and tag!='m0' else 'r0' if tag!='r0' else 'r1'
   h['alt']=alt
   diff=np.array(v['weekly'])[:,0]-np.array(accounts[alt]['weekly'])[:,0]
   gen=np.random.default_rng(33401+m)
   indices=gen.integers(0,153,(5000,39,1))+np.arange(4)
   h['ci']=np.quantile(diff[indices].mean((1,2)),[.025,.975]).tolist()
   for n,t in enumerate([h['all']]+h['parts']):
    sections.append([*base,n,t['first'],t['last'],*[t[k] for k in ['ret','dd','worst','total','overnight','session','cost','entries','codes','activeWeeks','peakClose','hhi','topThreeShare']],'、'.join(c[0] for c in t['topCodes'])])
   stress=v['pressure']
   for i,q in enumerate([stress['base']]+stress['omit']):
    removed=stress['ids'][i-1] if i else []
    risk.append([*base,['原交易','跳过贡献第一笔','跳过前三笔','跳过前三只股票所有信号'][i],len(removed),'、'.join(days[t] for t in removed),*q[:4],q[5],q[6],q[7]])
   for i,row in enumerate(v['weekly']):weekly.append([*base,i+1,fridays[i],*row])
   for t,row in zip(scenes32,v['scenario'],strict=True):scen.append([*base,t,*row])
   for row in v['orders']:
    d,k,j,side,want,take,px,fee,cash,why,buy,t,z,x,nav=row[:15]
    fills.append([*base,at(d*48+k),*lookup[str(int(j))],'卖出' if side else '买入',want,take,px,fee,cash,date(int(buy)),at(t),nav])
   for row in v['reviews']:
    d,k,j,buy,r,orig,new,*rest=row
    logs.append([*base,*lookup[str(int(j))],date(int(buy)),at(d*48+k,True),at(orig),at(new),styles[int(r)],decisions[int(rest[-1])],*rest[:-1]])
   last=0;params=[]
   for i,(row,p,raw,signal) in enumerate(zip(v['daily'],v['plan'],v['members'],v['selected'])):
    k,j,sale=signal
    if not i or months[i]!=months[i-1]:
     params.append(dict(begin=i,plan=p))
    if row[5]==1:last=i
    if raw>=0:
     z,f,src0=pack['facts'][str(raw)];ticker=lookup[str(z[2])]
     reason=states[int(row[5])] if j>=0 else '追加条件排除'
     detail=[*ticker,times[z[1]],f[0],f[2],f[1],f[23],f[11],sum(n>0 for n in z[3:8]),sum(z[18:21])]
     triggers.append([*base,days[i],*ticker,times[z[1]],reason,*explain(p),*z[3:8],*z[18:21],f[7],f[0],f[2],f[11],f[15],f[16],'、'.join(str(c) for c in src0)])
    else:reason=states[int(row[5])];detail=['']*10
    if not i or p!=v['plan'][i-1]:schedule.append([*base,days[i],*explain(p)])
    daily.append([*base,days[i],reason,*detail,*row[:5]])
   book['accounts'][tag]=dict(settings=params,last=last,chunk=idx//4,changes=v['changes'],maxSize=max(p[6] for p in v['plan']))
   models.append([*base,groups33[group],v['flags']['signals'],v['flags']['entries'],v['stats']['count'],*[v['stats'][k] for k in ['ret','dd','mdd','total','lastRet','lastDD']],modes33[alt],*h['ci'],min(q[0] for q in v['scenario']),*[q[0] for q in stress['omit']],h['all']['topThreeShare']])
  for g in range(10):
   chunk={k:{f:v[f] for f in ('daily','plan','orders','reviews','selected','members')} for k,v in accounts.items() if book['accounts'][k]['chunk']==g}
   assert len(chunk)==4
   save(view/f'{who}-{g}.json',chunk)
  print(who,len(models),len(daily),flush=True);del pack,accounts,v;gc.collect()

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
 out(stem+['日期','结果','代码','名称','信号时刻','信号价','均价','开盘','昨收','上涨占比','同刻轮数','同刻风格数','收盘权益','现金','周回撤','持仓数','停买'],daily,'daily')
 out(stem+['生效日期',*names0],schedule,'parameters')
 counts=['第28轮','第29轮','第30轮','第31轮','第32轮','乌江望月','比巴卜作手','来去由心','此前收复后失守','五分收盘价','累计均价']
 out(stem+['日期','代码','名称','时刻','结果',*names0,*counts,'市场上涨占比','昨封板组均涨幅','昨封板组相对今开均涨幅','来源编号从0起'],triggers,'signals')
 out(['系统','日期','时间','代码','名称',*counts],events,'events')
 out(['系统','验证期','选择标准','训练自','训练至','实际测算','合格','达标','信号来源','触发条件','默认仓位%','触发仓位%','卖点','续持','训练周均','周均回撤','最大回撤','平仓数','去前三股周均','冻结后周均','冻结后周均回撤','冻结后最大回撤','冻结后平仓数'],sizing,'sizing')
 out(stem+['训练起','训练止','回放起','回放止','测试数','初选','复核','过压力门槛',*names0,'训练周均','训练周均回撤','训练最大回撤','训练平仓数','最低周均','最深周均回撤','去前三股周均'],walk,'walk')
 out(['系统','筛选周数','范围','总配置','合格数','达标数',*names0,'成交假设','训练周均','训练周均回撤','训练最大回撤','训练平仓','基准去前三股周均','后段周均','后段周均回撤','后段最大回撤','后段平仓'],compare,'frontier')


 out(stem+['股票代码','名称','开仓日','观察截止','原定卖出','更新后计划','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比截至最晚1445'],logs,'reviews')
 out(stem+['区段0为全期','开始','结束','周均净收益','周均回撤','最差周回撤','复利净收益','隔夜贡献','日内贡献','费用','开仓','代码数','活跃周','最高收盘仓位','持仓集中度','前三正贡献比例','前三代码'],sections,'segments')
 out(stem+['对照','取消信号数','跳过日期','周均','周均回撤','最大回撤','平仓笔数','最差周回撤','复利收益','最弱段周均'],risk,'stress')
if __name__=='__main__':publish()
