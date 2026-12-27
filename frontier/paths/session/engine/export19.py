"""Generate all auditable paths and an aligned per-clock comparison."""
from search19 import *
import csv
groups={'逐季检验':['walk','early','pm','tail','flex','defense'],'固定规则':[],'全期事后筛选':['maxRet','floor']}
modes=dict(walk='逐季选择时点和规则',early='仅 09:35 逐季选参',pm='仅 14:15 逐季选参',tail='仅 14:45 逐季选参',flex='三次依序检查',defense='限制仓位及回撤')
fixed={}
for family,r,u,title in [('shape',0,0,'原形态 · 次日开盘卖'),('plain',3,0,'基础模型 · 次日开盘卖'),('net',9,0,'综合分 · 次日开盘卖'),('later',9,2,'综合分 · 次日下午卖')]:
 for a in range(3):
  tag=family+str(a);fixed[tag]=[a,1,r,0,1,u,45,300,1]
  modes[tag]=times[a]+' · '+title;groups['固定规则'].append(tag)
modes.update(maxRet='事后 · 基准最高',floor='事后 · 兼顾成交延迟')
def quarter(plan):
 return [dict(start=date(l),end=date(h-1),plan=plan) for l,h in zip(qs[4:-1],qs[5:])]
def stamp(k):
 n=570+k*5+(90 if k>=24 else 0)
 return f'{n//60:02d}:{n%60:02d}'
def when(i):
 if i<0:return ''
 d,k=divmod(i,48)
 return date(d+start)+' '+stamp(k) if d+start<T else '样本期后'
def sym(j):return str(codes[int(j)]) if j>=0 else ''
def part(m,s):
 who=names[m];pack=data(m,s)
 archive=get(out/f'walk{m}.json')
 trial=get(out/f'search{m}-{T}.json')
 hold=get(out/f'search{m}-{cut}.json')
 for tag,plan in fixed.items():archive[tag]=quarter(plan)
 for tag in ['maxRet','floor']:archive[tag]=quarter(trial[tag]['plan'])
 result=dict(accounts={},post=trial,holdout=hold)
 v=np.load(out/f'pick{m}.npz');stk=np.load(out/'stock.npz')
 ids=s[0];w=pack[1];qty=v['qty'];second=v['second'];ix=v['ix'];scores=v['scores']
 cash=stk['cash'];ret=stk['ret'];barsig=stk['bar']
 def card(i,r):
  if i<0:return None
  row=np.searchsorted(ix,i)
  assert ix[row]==i and ((ids[i,3]>>(4*m))&15)>0
  return [sym(ids[i,2]),int((ids[i,3]>>(4*m))&15),round(float(cash[i]),2),round(float(ret[i]),6),*[round(float(scores[row,j]),6) for j in [r,1,2,4,5,8,9]]]
 for tag,seq in archive.items():
  plan=path([q['plan'] for q in seq]);curve=simulate(plan,pack,0,True)
  stat=describe(curve[0]);scenario={label:describe(simulate(plan,pack,k)[0]) for label,k in scenarios.items() if k}
  baseline=[stat]+[scenario[k] for k in ['buy','sell','both','reset']]
  if tag in ['maxRet','floor']:
   for a,b in zip(baseline,trial[tag]['stats']):
    np.testing.assert_allclose([a[k] for k in b],list(b.values()),rtol=1.e-9,atol=1.e-10)
  acc=dict(stats=stat,weekly=np.column_stack(curve[1:3]).tolist(),scenario=scenario,quarters=seq,minimum=min(j['ret'] for j in baseline),worstMean=min(j['dd'] for j in baseline))
  daily=[];adjustments={};orders=[];evidence=[]
  for d,row in enumerate(curve[3],start):
   nav,balance,dd,live,locked,status,i,at,pre,weight,avail=row[:11]
   live,locked,status,i,at,pre=map(int,[live,locked,status,i,at,pre])
   pos=[[z,sym(row[11+3*z]),round(row[12+3*z],7),round(row[13+3*z],5)] for z in range(3) if row[11+3*z]>=0]
   assert len(pos)==live and abs(balance+sum(p[3] for p in pos)-nav)<.00002
   if daily:
    changes={c:float(s[2][d,codes.get_loc(c)]) for _,c,n,_ in daily[-1][11] if s[2][d,codes.get_loc(c)]!=1}
    if changes:adjustments[str(d-start)]=changes
   ticket=sym(ids[i,2]) if i>=0 else ''
   daily.append([round(nav,5),round(balance,5),float(dd),live,locked,status,ticket,stamp(at) if at>=0 else '',pre,round(float(weight),6),0,pos,round(float(avail),5)])
   tm,p,r,f,c,u,sz,b,z=plan[d]
   got=-1;checks=[];top=alt=bar=None
   for a in searches[tm]:
    allow=bool(pack[2][d,a,c])
    checks.append([a,int(allow),int(qty[d,a,p,0]),int(qty[d,a,p,f])])
    if not allow:continue
    j=w[d,a,p,r,f]
    if j<0:continue
    got=j
    assert ids[j,0]==d and ids[j,1]==slots[a] and at==bars[a]+1
    top=card(j,r);alt=card(second[d,a,p,r,f],r)
    nxt=s[1][d,ids[j,2],at]
    bar=[int(barsig[j,3]),int(nxt[0]),int(barsig[j,4]),int(nxt[4])]
    break
   assert i==got
   evidence.append([checks,top,alt,bar])
  for d,k,j,side,want,amount,price,cost,money,why,owner,at,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in curve[4]:
   d,k,j,side,why,owner,slot,cause,trigger,deadline,trim=map(int,(d,k,j,side,why,owner,slot,cause,trigger,deadline,trim))
   orders.append([d-start,k,sym(j),side,float(want),float(amount),float(price),float(cost),float(money),why,owner-start,slot,0 if side else amount*price/nav,cause,trigger-start*48 if trigger>=0 else -1,deadline-start*48 if deadline>=0 else -1,trim])
  acc['signals']=sum(bool(d[6]) for d in daily);acc['entries']=sum(d[5]==1 for d in daily)
  acc['slots']=[sum(d[7]==t and d[5]==1 for d in daily) for t in times]
  assert sum(acc['slots'])==acc['entries']==stat['count']+stat['open']
  key=who+'-'+tag
  save(dest/(key+'.json'),dict(daily=daily,adjustments=adjustments,orders=orders,evidence=evidence))
  with (dest/(key+'.csv')).open('w',newline='',encoding='utf-8-sig') as file:
   csvw=csv.writer(file);csvw.writerow('交易日 时段 代码 证券名称 方向 委托股数 成交股数 均价 费用及滑点 剩余现金 开仓日 持仓位 成交占开仓前权益 退出信号时段起点 原定退出'.split())
   for d,k,code,side,want,n,px,fee,left,why,own,slot,weight,cause,trigger,deadline,trim in orders:
    csvw.writerow([date(d+start),stamp(k),code,basic.stock_name.iloc[codes.get_loc(code)],['买入','分批卖','清仓'][why],want,n,px,fee,left,date(start+own),slot+1,weight if not side else '',when(trigger),when(deadline)])
  result['accounts'][tag]=acc
  print(key,*(round(100*stat[k],4) for k in ['ret','dd','mdd']),acc['entries'],flush=True)
 return result
def main():
 s=execution()
 result=dict(models={},groups=groups,modes=modes,days=[date(j) for j in range(start,T)],states=states,scenarios=list(scenarios),forms=styles,pools=pools,filters=filters,methods=methods,climates=climates,sales=sales,timing=timing,times=times,searches=searches)
 save(dest/'market.json',env19()[0][start:].tolist())
 for m,who in enumerate(names):result['models'][who]=part(m,s)
 save(dest/'report.json',result)
if __name__=='__main__':main()
