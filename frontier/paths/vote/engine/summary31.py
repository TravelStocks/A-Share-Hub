"""Downloadable ledgers, contribution attribution and robustness checks."""
from stream31 import *
import datetime as dt
import csv
def out(head,rows,name):
 with (pub/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(head);n=0
  for r in rows:
   assert len(r)==len(head),(name,len(r),len(head))
   w.writerow(r);n+=1
  print(name,n,flush=True)
def testsheet():
 def cases():
  for m,who in enumerate(names):
   for alt in ('','rolling'):
    for k in ('front','full'):
     records=get(work/f'{alt}hits{m}-{k}.json')
     for i,row in enumerate(records):
      a=row['train'];scope='固定名单' if not alt else '逐季更新名单'
      for j,v in enumerate(a['stress']):
       h=row['hold']['stress'][j] if 'hold' in row else [None]*9
       yield [people[m],scope,104 if k=='front' else 156,i+1,a['path'],cases29[j],labels31[a['plan'][0]],*a['plan'][1:],*v[:4],a['omit'][0][0],a['omit'][1][0],a['omit'][2][0],*h[:4]]
 out(['系统','规则更新','筛选周数','入围序号','成交路径','情境','选择方法','规则数','最低票数','允许相隔五分钟线数','环境分下限','环境分上限','弱时百分比','强时百分比','持仓只数上限','周内停买基点','训练周均','训练周均回撤','训练最大回撤','训练平仓笔数','基准去首笔周均','基准去前三笔周均','基准去前三股周均','后段周均','后段周均回撤','后段最大回撤','后段平仓笔数'],cases(),'finalists')
def publish():
 audit=get(pub/'audit.json');check=get(pub/'verify.json')
 a0=get(pub/'cohort.json')['models']
 fridays=[str(dt.date(2024,1,5)+dt.timedelta(days=i*7)) for i in range(156)]
 main=dict(models={},modes=modes31,names=names,people=people,conditions=conditions,styles=styles,states=states,climates=labels,special=special27,explain=explain,timing=timing,ranks=titles,notes=notes30,sales=exits,scenes=cases29,times=times,start=start,base=baseNames,leaders=leaders,outer=outer,post=posts,rolling=rollpost,kinds=kinds,groups=labels31,fridays=fridays,cohort={n:{k:q for k,q in v.items() if k!='events'} for n,v in a0.items()},saleTest=get(pub/'exit.json')['modes'],prior=get(pub/'concentration.json')['totals'])
 assert audit['ok'] and check['ok']
 scen=[];weekly=[];fills=[];logs=[];daily=[];sections=[];risk=[];schedule=[];triggers=[];pools=[];models=[]
 decisions=['执行原方案','续持','未达条件','到期退出','无有效收线']
 for m,who in enumerate(names):
  pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model;person=people[m]
  for key,s in pack['banks'].items():
   for label,ix in s['lists'].items():
    for pos,i in enumerate(ix):
     r=s['members'][str(i)];p=r['plan']
     pools.append([person,key,s['trainStart'],s['trainEnd'],s['testStart'],s['testEnd'],labels31[kinds.index(label)],pos+1,i,r['path'],timing[p[0]],titles[p[1]],labels[p[2]],exits[p[3]],styles[p[4]],*r['base'][:4],r['floor'],r['omit'][0][0],r['omit'][1][0],r['stable']])
  for key,packet in pack['packets'].items():
   for label,days in packet.items():
    for day,signals in days.items():
     for k,member,j,exit0,i in signals:
      triggers.append([person,key,pack['days'][int(day)],labels31[kinds.index(label)],member+1,times[k],*lookup[str(j)],exits[exit0],i])
  for tag,v in pack['accounts'].items():
   base=[person,modes31[tag]]
   h=model[tag]={k:v[k] for k in ['stats','flags','scenario','weekly','pressure']}
   attr=audit['models'][who]['accounts'][tag]
   h['ledger']=attr['gapLedger'];h['parts']=attr['segments'];h['all']=attr['allWeeks']
   diff=np.array(v['weekly'])[:,0]-np.array(pack['accounts']['reference']['weekly'])[:,0]
   gen=np.random.default_rng(31401+m)
   draw=gen.integers(0,153,(5000,39,1))+np.arange(4)
   h['ci']=np.quantile(diff[draw].mean((1,2)),[.025,.975]).tolist()
   for n,t in enumerate([h['all']]+h['parts']):
    sections.append([*base,n,t['first'],t['last'],*[t[k] for k in ['ret','dd','worst','total','overnight','session','cost','entries','codes','activeWeeks','peakClose','hhi','topThreeShare']],'、'.join(c[0] for c in t['topCodes'])])
   stress=v['pressure']
   for i,q in enumerate([stress['base']]+stress['omit']):
    removed=stress['ids'][i-1] if i else []
    risk.append([*base,['原交易','跳过贡献第一笔','跳过前三笔','跳过前三只股票所有信号'][i],len(removed),'、'.join(pack['days'][t] for t in removed),*q[:4],q[5],q[6],q[7]])
   for i,row in enumerate(v['weekly']):weekly.append([*base,i+1,fridays[i],*row])
   for t,row in zip(cases29,v['scenario'],strict=True):scen.append([*base,t,*row])
   for row in v['orders']:
    d,k,j,side,want,take,px,fee,cash,why,buy,t,z,x,nav=row[:15]
    fills.append([*base,at(d*48+k),*lookup[str(int(j))],'卖出' if side else '买入',want,take,px,fee,cash,date(int(buy)),at(t),nav])
   for row in v['reviews']:
    d,k,j,buy,r,orig,new,*rest=row
    logs.append([*base,*lookup[str(int(j))],date(int(buy)),date(int(d))+' '+('15:00' if k==47 else stamp(k+1)),at(orig),at(new),styles[int(r)],decisions[int(rest[-1])],*rest[:-1]])
   for i,(day,facts,cfg) in enumerate(zip(v['daily'],v['facts'],v['plan'])):
    tm,r,c,b,rule,n,sz,limit,stop=cfg;k,j,sale=v['selected'][i]
    cand=v['signals'][i]
    detail=[*lookup[str(j)],times[k],facts[3],exits[sale],*facts[18:23]] if j>=0 else ['']*10
    detail+=[cand[0]+1,*cand[1:4]] if cand[0]>=0 else ['']*4
    active=j>=0 or tag in ('reference','gapTop')
    names0=[timing[tm],titles[r],labels[c],exits[b],styles[rule],n,sz,limit,stop] if active else ['']*9
    daily.append([*base,pack['days'][i],*day[:4],int(day[4]),states[int(day[5])],*names0,*detail])
   for q in v['settings']:
    bank=pack['banks'][q['key']];p=q['plan'];begin=q['begin'];end=q['end']
    if not p:label='原信号' if q.get('fallback') else '本季不开仓'
    else:label=labels31[p[0]]
    schedule.append([*base,pack['days'][begin],pack['days'][end-1],q['key'],bank['trainStart'],bank['trainEnd'],label,*(p[1:] if p else ['']*9)])
   models.append([*base,'事后' if tag in posts or tag in rollpost else '滚动',v['flags']['signals'],v['flags']['entries'],v['stats']['count'],*[v['stats'][k] for k in ['ret','dd','mdd','total','lastRet','lastDD']],*h['ci'],min(q[0] for q in v['scenario']),*[q[0] for q in stress['omit']],h['all']['topThreeShare']])
  del pack;gc.collect()
 save(pub/'summary.json',main)
 stem=['系统','账户']
 out(stem+['口径','信号','开仓','清仓','周均','周均回撤','最大回撤','复利净收益','末52周周均','末52周周均回撤','差值区间下限','差值区间上限','15情境最低周均','去首笔周均','去前三笔周均','去前三股周均','前三股正贡献占比'],models,'models')
 out(stem+['情境',*metricTitles],scen,'scenarios')
 out(stem+['周序号','周末日历日期','周净收益','周内回撤'],weekly,'weekly')
 out(stem+['成交时间','证券代码','名称','方向','委托股数','成交股数','均价','模拟费用','现金余额','原开仓日','计划执行时点','操作前权益'],fills,'fills')
 out(stem+['股票代码','名称','开仓日','观察截止','原定卖出','更新后计划','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比截至最晚1445'],logs,'reviews')
 out(stem+['日期','权益','可用现金','当周已发生最大回撤','持仓只数','停买','状态','择时时段','基础排序','市场条件','初选卖点','续持规则','最长期限','单笔上限百分比','持仓上限','停买基点','代码','简称','观察时点','基础净分','实际计划卖点','环境分','市场过半','昨板承接','盘中修复','个人条件','触发规则序号','有效票数','同刻票数','已发信号数'],daily,'daily')
 out(stem+['执行起点','执行终点','窗口','成员训练起点','成员训练终点','选择标准','规则数','最低票数','相隔线数','环境分下限','环境分上限','弱时百分比','强时百分比','持仓只数','周停买基点'],schedule,'policy')
 out(['系统','窗口','训练开始','训练结束','执行开始','执行结束','规则组','顺序','规则编号','路径','时段','排序','市场条件','卖点','续持','周均','周均回撤','最大回撤','平仓笔数','八情境最差周均','去首笔','去前三笔','综合分'],pools,'members')
 out(['系统','窗口','日期','规则组','顺序','首次信号时间','代码','名称','计划卖点','股票行号'],triggers,'signals')
 out(stem+['区段0为全期','开始','结束','周均净收益','周均回撤','最差周回撤','复利净收益','隔夜贡献','日内贡献','费用','开仓','代码数','活跃周','最高收盘仓位','持仓集中度','前三正贡献比例','前三代码'],sections,'segments')
 out(stem+['对照','取消信号数','跳过日期','周均','周均回撤','最大回撤','平仓笔数','最差周回撤','复利收益','最弱段周均'],risk,'stress')
if __name__=='__main__':publish();testsheet()
