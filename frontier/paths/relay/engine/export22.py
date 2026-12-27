"""Trace each system from first eligible alert to cash settlement."""
from walk22 import *
from common18 import basic
import csv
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
 who=names[m];pack=load22(m,engine);s=pack[0]
 archive=get(work/f'walk{m}.json')
 post=get(work/f'search{m}-{T}.json')
 hold=get(work/f'search{m}-{anchor}.json')
 for tag,plan in plans.items():archive[tag]=quarter(plan)
 for tag in posts:archive[tag]=quarter(post[tag]['plan'])
 result=dict(accounts={},post=post,holdout=hold)
 v=np.load(work/f'policy{m}.npz');alpha=np.load(work/'alpha.npz')
 rows,w,score,chosen,passed=s[0],*pack[1:5]
 ix=v['ix'];runner=v['alt'];counts=v['count']
 zz,rawx=data();x=rawx[ix];style=v['style'];d,u,j,flag=rows.T
 linear,tree,plain=alpha['pred'][ix].transpose(1,0,2)
 market=alpha['prior'].reshape(T,12,4)
 cash=x[:,11]*10000;ret=x[:,0]
 barsig=s[1][d,j,clock[u]]
 tv=np.load(work/'touch.npz')
 trace={k:tv[k] for k in ('first','last','locked','opens','straight','good','breaks','firstSeal')}
 day0,feat=matrices()
 amt=t(day0['amt']);groups=t(day0['groups']);lmt=t(feat['lmt'])&(t(day0['st'])==0)
 up=t(feat['up']);cv=np.load(work/'channel.npz')
 sealed=cv['seal'];exact=cv['exact'];fst=cv['first'];lst=cv['last']
 def card(i,r,h):
  if i<0:return None
  e=int(h) if h<4 else int(chosen[i,r])
  d,u,j,k=rows[i]
  order=float(score[i,r,h])/(1 if h<4 else [1,1,1,2**.5][e])
  if r==4:order=float(style[i])
  return [sym(j),int(k),round(float(cash[i]),2),round(float(ret[i]),7),float(score[i,r,h]),e,
          round(order,9),*[round(float(a),8) for a in (market[d,u,e],linear[i,e],tree[i,e],plain[i,e],x[i,3],x[i,18],x[i,25])],int(x[i,24])]
 def history(i):
  if i<0:return None
  d,u,j,k=rows[i];p=d-1
  peer=k==4
  a=j
  if peer:
   g=np.flatnonzero(lmt[p]&(groups[p]==groups[p,j]))
   assert len(g)
   a=g[np.argmax(amt[p,g])]
  good=bool(trace['good'][p,a])
  cells=''
  if good:
   bars=s[1][p,a]
   threshold=round(up[p,a]*100)
   cells=''.join('2' if c>=threshold else '1' if h>=threshold else '0' for _,h,_,c,*xx in bars)
   assert len(cells)==48 and cells.count('2')==trace['locked'][p,a]
  path=[int(trace[key][p,a]) for key in ('first','firstSeal','last','locked','breaks','opens','straight')] if good else []
  sec=[int(fst[p,a]),int(lst[p,a])] if exact[p,a] else None
  value=round(float(sealed[p,a])/10000,2) if np.isfinite(sealed[p,a]) else None
  return dict(day=date(p),symbol=sym(a),peer=bool(peer),path=path,cells=cells,sec=sec,seal=value,yPeers=int(x[i,factors.index("yPeers")]))
 for tag,seq in archive.items():
  plan=path([q['plan'] for q in seq]);curve=calc(plan,pack,0,True)
  stat=describe(curve[0]);scenario={label:describe(calc(plan,pack,k)[0]) for label,k in scenes.items() if k}
  baseline=[stat]+[scenario[k] for k in ['buy','sell','both','reset']]
  if tag in posts:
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
   ticket=sym(rows[i,2]) if i>=0 else ''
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
     assert rows[j,0]==d and rows[j,1]==k and at==clock[k]+1
     alt=card(runner[d,k,p,r,h],r,h)
     nxt=s[1][d,rows[j,2],at]
     bar=[int(barsig[j,3]),int(nxt[0]),int(barsig[j,4]),int(nxt[4])]
     break
   assert i==got
   assert (status==11)==(sz==0)
   evidence.append([checks,alt,bar,history(got)])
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
 result=dict(models={},groups=groups,modes=labels,days=[date(j) for j in range(start,T)],states=states,scenarios=list(scenes),forms=['昨日首板','昨日连板','昨日触板未封','昨日未触板的同行'],pools=pools,filters=levels20,levels=levels.tolist(),methods=methods,climates=gates20,rules=rules20,sales=exits,timing=timing,times=times,searches=searches)
 f=np.load(past/'round21/build/flux.npz')
 b=f['x'][start:].astype(float)
 en=env[start:]
 obs=np.concatenate([en,b],axis=2)
 vals=obs.astype(object);vals[~np.isfinite(obs)]=None
 save(pub/'market.json',dict(terms=f['names'].tolist(),observations=vals.tolist(),allow=environment()[:,start:].tolist()))
 for m,who in enumerate(names):result['models'][who]=part(m,engine)
 save(pub/'report.json',result)
if __name__=='__main__':main()
