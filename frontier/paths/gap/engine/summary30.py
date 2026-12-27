from export30 import *
import datetime as dt
def main30():
 main=dict(models={},modes=modes30,names=names,people=people,conditions=conditions,styles=styles,states=states,climates=labels,special=special27,explain=explain,timing=timing,ranks=titles,notes=notes30,sales=exits,scenes=cases29,times=times,start=start,reference=controlNames,walk=mth,alloc=riskNames,extra=checks,riskNotes=notesRisk,post=posts,fit=get(pub/'fit.json'),diagnostics=get(pub/'diagnostics.json'),comparison=get(pub/'random.json'),gaps=get(pub/'gapcheck.json')['test'],controls=controls,stress=get(pub/'stress.json'))
 verified=get(pub/'audit.json')
 attrib=[['系统','账户','隔夜周均贡献','日内周均贡献','费用周均贡献','周均净收益','持仓股票夜','次日无开盘报价','复权处理','近52周隔夜','近52周日内','近52周费用']]
 fridays=[str(dt.date(2024,1,5)+dt.timedelta(days=i*7)) for i in range(156)]
 main['fridays']=fridays
 scen=[['系统','账户','情境',*metricTitles]];weekly=[['系统','账户','周序号','周末日历日期','周净收益','周内回撤']]
 fills=[['系统','方案','成交时间','证券代码','名称','方向','委托股数','成交股数','均价','模拟费用','现金余额','原开仓日','本次计划执行时点','操作前权益']]
 logs=[['系统','方案','股票代码','名称','开仓日','本次观察截止时间','原定卖出','更新后计划时间','续持条件','决策','收线价','成本价','突破位','当日均价','收线高点','涨停价','市场上涨占比截至最晚1445']]
 daily=[['系统','方案','日期','权益','可用现金','当周已发生最大回撤','持仓只数','停买','状态','择时时段','基础排序','市场条件','初选卖点','续持规则','最长期限','单笔上限百分比','持仓上限','停买基点','入选代码','证券简称','观察时点','基础净分','实际计划卖点','首次入池','预判隔夜','低开概率','高开概率','预判信号至收盘','额外筛选']]
 decisions=['执行原方案','续持','未达条件','到期退出','无有效收线']
 chosen=[['系统','方案','开始','结束','训练起点','训练终点','最低笔数','规模','合格数','择时','排序','环境','初选卖点','续持','最长期限','单笔百分比','持仓上限','周停买基点','额外筛选']]
 frozen0=[['系统','组号','独立路径标识','情境','择时','排序','市场条件','初始卖点','续持','单笔上限百分比','持仓上限','停买基点','前104周周均','前104周周均回撤',*metricTitles]]
 inputs=get(pub/'events.json')['rows']
 for m,who in enumerate(names):
  person=people[m];pack=get(pub/f'{who}.json')
  lookup=pack['symbols'];model={};main['models'][who]=model
  for tag,v in pack['accounts'].items():
   base=[person,modes30[tag]]
   model[tag]={k:v[k] for k in ['stats','flags','scenario','weekly']}
   gap=verified['models'][who]['accounts'][tag]['gapLedger']
   model[tag]['ledger']=gap
   attrib.append([*base,gap['overnight'],gap['session'],gap['cost'],v['stats']['ret'],gap['nights'],gap['unpriced'],gap['adjusted'],*gap['recent52']])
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
    if j>=0:
     point=inputs[str(facts[0])]
     sig=[*lookup[str(j)],times[k],facts[3],exits[sale],times[point[2]],*point[5:9]]
    else:sig=['']*10
    test=gateFor(tag,pack['risk'],i+start)
    gate=checks[test[0]] if test else ''
    daily.append([*base,pack['days'][i],*day[:4],int(day[4]),'未通过检查，跳过' if test and j<0 and pack['passes'][i] else states[int(day[5])],timing[tm],titles[r],labels[c],exits[b],styles[rule],n,sz,limit,stop,*sig,gate])
  for tag in [*mth,*riskNames]:
   seq=pack['quarters'][tag] if tag in mth else pack['risk']['periods']
   for q in seq:
    i=pack['days'].index(q['start']);tm,r,c,b,rule,n,sz,limit,stop=pack['accounts'][tag]['plan'][i]
    if tag in riskNames:sz='按日调整'
    s=q if tag in mth else q['methods'][tag]
    chosen.append([person,modes30[tag],*[q[k] for k in ['start','end','first','last','minN']],s.get('number',s.get('choices')),s['passed'],timing[tm],titles[r],labels[c],exits[b],styles[rule],n,sz,limit,stop,str(checks[s['plan'][0]]+' 未过 '+str(s['plan'][1])+'% / 通过 '+str(s['plan'][2])+'%') if tag in riskNames and s['plan'] else ''])
  for i,row in enumerate(get(work/f'hit{m}-{anchor}.json')):
   t,r,c,b,u,h,sz,lim,pause=row['plan']
   for scene,tr,te in zip(scLabels,row['train']['scenario'],row['hold']['scenario'],strict=True):
    frozen0.append([person,i+1,row['train']['digest'],scene,timing[t],titles[r],labels[c],exits[b],styles[u],sz,lim,pause,*tr[:2],*te])
  del pack
 save(pub/'summary.json',main)
 for key,rows in [('attribution',attrib),('scenarios',scen),('weekly',weekly),('fills',fills),('reviews',logs),('daily',daily),('quarters',chosen),('frozen',frozen0)]:
  table(pub/f'{key}.csv',rows);print(key,len(rows)-1,flush=True)

if __name__=='__main__':main30()
