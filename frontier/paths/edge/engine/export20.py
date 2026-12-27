"""Auditable account paths and the sequence of rejected and accepted signals."""
from budget20 import *
import csv
labels=dict(walk='逐季选参',selective='训练期五种均盈利',short='只持到次日',carry='持有两至四日',target='按 2.5% 训练回撤调仓',capped='按 1.5% 训练回撤调仓',confirm='两段盈利再开仓')
fixedLabels=dict(positive='净分为正才买',allDays='关闭净分门槛',pad='净分高于 0.15%',strict='净分高于 0.40%',market='本系统环境确认',lower='模型分歧扣分',noMarket='仅用同刻历史',form='原形态排序再过滤',consensus='共识排序再过滤',
 exit0='次日开盘卖',exit1='次日 14:30 卖',exit2='第 2 日 14:30 卖',exit3='第 4 日 14:30 卖',clock0='只在 09:35 看',clock1='只在 14:15 看',clock2='只在 14:45 看')
postLabels=dict(maxRet='事后 · 基准最高',floor='事后 · 兼顾延迟',trimmed='事后 · 降低大涨周影响')
modes={**labels,**fixedLabels,**postLabels}
groups={'逐季检验':list(labels),'固定规则':list(fixedLabels),'全期事后筛选':list(postLabels)}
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

def part(m,engine):
 who=names[m];pack=load20(m,engine);s=pack[0]
 archive=get(work/f'walk{m}.json')
 risk=get(work/f'risk{m}.json')
 for tag in ('target','capped','confirm'):archive[tag]=risk.pop(tag)
 post=get(work/f'search{m}-{T}.json')
 hold=get(work/f'search{m}-{anchor}.json')
 for tag,plan in plans.items():archive[tag]=quarter(plan)
 for tag in postLabels:archive[tag]=quarter(post[tag]['plan'])
 result=dict(accounts={},post=post,holdout=hold,budget=risk,split=get(work/f'split{m}.json'))
 v=np.load(work/f'policy{m}.npz')
 ids,w,score,chosen,passed=s[0],*pack[1:5]
 cash,ret,barsig,flag,top,second,base,now,linear,tree,order,counts,runner=[v[k] for k in ['cash','ret','bar','flag','top','alt','base','now','linear','tree','order','counts','runner']]
 def card(i,r,h):
  if i<0:return None
  e=int(h) if h<4 else int(chosen[i,r])
  return [sym(ids[i,2]),int(flag[i]),round(float(cash[i]),2),round(float(ret[i]),7),float(score[i,r,h]),e,
   *[round(float(x),9) for x in [order[i,r,h],base[i,e],now[i,e],linear[i,e],tree[i,e]]],int(top[i]),int(second[i])]
 for tag,seq in archive.items():
  plan=path([q['plan'] for q in seq]);curve=calc(plan,pack,0,True)
  stat=describe(curve[0]);scenario={label:describe(calc(plan,pack,k)[0]) for label,k in scenes.items() if k}
  baseline=[stat]+[scenario[k] for k in ['buy','sell','both','reset']]
  if tag in postLabels:
   for a,b in zip(baseline,post[tag]['train']):
    np.testing.assert_allclose([a[k] for k in b if k in a],[b[k] for k in b if k in a],rtol=1.e-9,atol=1.e-10)
  weekly=curve[1]
  spread=dict(withoutBest=(weekly.sum()-weekly.max())/155,without4=(weekly.sum()-np.convolve(weekly,np.ones(4),'valid').max())/152,annual=weekly.reshape(3,52).mean(1).tolist())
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

   tm,p,r,h,c,a,sz,b,z=plan[d]
   got=-1;checks=[];alt=bar=None
   if sz:
    for k in searches[tm]:
     yes=bool(passed[d,k,c]);j=w[d,k,p,r,h] if yes else -1
     accepted=bool(j>=0 and (not a or score[j,r,h]>levels[a]))
     checks.append([k,int(yes),int(counts[d,k,p]),card(j,r,h),int(accepted)])
     if not accepted:continue
     got=j
     assert ids[j,0]==d and ids[j,1]==slots[k] and at==bars[k]+1
     alt=card(runner[d,k,p,r,h],r,h)
     nxt=s[1][d,ids[j,2],at]
     bar=[int(barsig[j,3]),int(nxt[0]),int(barsig[j,4]),int(nxt[4])]
     break
   assert i==got
   assert (status==11)==(sz==0)
   evidence.append([checks,alt,bar])
  acc['spread']=spread
  acc['excluded']=sum(any(q[3] is not None and not q[4] for q in day[0]) for day in evidence)
  acc['replaced']=sum(any(q[3] is not None and not q[4] for q in day[0]) and any(q[4] for q in day[0]) for day in evidence)
  for d,k,j,side,want,amount,price,cost,money,why,owner,at,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in curve[4]:
   d,k,j,side,why,owner,slot,cause,trigger,deadline,trim=map(int,(d,k,j,side,why,owner,slot,cause,trigger,deadline,trim))
   orders.append([d-start,k,sym(j),side,float(want),float(amount),float(price),float(cost),float(money),why,owner-start,slot,0 if side else amount*price/nav,cause,trigger-start*48 if trigger>=0 else -1,deadline-start*48 if deadline>=0 else -1,trim])
  acc['signals']=sum(bool(d[6]) for d in daily);acc['entries']=sum(d[5]==1 for d in daily)
  acc['slots']=[sum(d[7]==t and d[5]==1 for d in daily) for t in times]
  assert sum(acc['slots'])==acc['entries']==stat['count']+stat['open']
  key=who+'-'+tag
  save(pub/(key+'.json'),dict(daily=daily,adjustments=adjustments,orders=orders,evidence=evidence))
  with (pub/(key+'.csv')).open('w',newline='',encoding='utf-8-sig') as file:
   csvw=csv.writer(file);csvw.writerow('交易日 时段 代码 证券名称 方向 委托股数 成交股数 均价 费用及滑点 剩余现金 开仓日 持仓位 成交占开仓前权益 退出信号时段起点 原定退出'.split())
   for d,k,code,side,want,n,px,fee,left,why,own,slot,weight,cause,trigger,deadline,trim in orders:
    csvw.writerow([date(d+start),stamp(k),code,basic.stock_name.iloc[codes.get_loc(code)],['买入','分批卖','清仓'][why],want,n,px,fee,left,date(start+own),slot+1,weight if not side else '',when(trigger),when(deadline)])
  result['accounts'][tag]=acc
  print(key,*(round(100*stat[k],4) for k in ['ret','dd','mdd']),acc['entries'],flush=True)
 return result

def main():
 engine=execution()
 result=dict(models={},groups=groups,modes=modes,days=[date(j) for j in range(start,T)],states=states,scenarios=list(scenes),forms=styles,pools=filters20,filters=levels20,levels=levels.tolist(),methods=models20,climates=gates20,rules=rules20,sales=exits20,timing=timing,times=times,searches=searches)
 f=np.load(work/'breadth.npz')
 b=f['x'][start:].astype(float)
 env=env19()[0][start:]
 obs=np.concatenate([env,b],axis=2)
 vals=obs.astype(object);vals[~np.isfinite(obs)]=None
 save(pub/'market.json',dict(terms=f['names'].tolist(),observations=vals.tolist(),allow=[inputs20(i)[start:].tolist() for i in range(3)]))
 for m,who in enumerate(names):result['models'][who]=part(m,engine)
 save(pub/'report.json',result)
if __name__=='__main__':main()
