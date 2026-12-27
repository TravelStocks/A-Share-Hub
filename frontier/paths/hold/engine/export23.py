"""Trace each system from first eligible alert to cash settlement."""
from walk23 import *
import shutil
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
 who=names[m];pack=load23(m,engine);s=pack[0]
 archive=get(work/f'walk{m}.json')
 post=get(work/f'search{m}-{T}.json')
 hold=get(work/f'search{m}-{anchor}.json')
 for tag in postTitles:archive[tag]=quarter(post[tag]['plan'])
 assert set(archive)==set(modes)
 result=dict(accounts={},post=post,holdout=hold)
 v=np.load(cache22/f'policy{m}.npz')
 rows,w,score,chosen,passed=s[0],*pack[1:5]
 ix=v['ix'];counts=v['count']
 zz,rawx=data();x=rawx[ix];d,u,j,flag=rows.T
 cash=x[:,11]*10000;ret=x[:,0]
 barsig=s[1][d,j,clock[u]];risk=pack[-1]
 rawOutcome=np.load(work/'gap.npz')['g'][ix]
 scratch=work/'release';scratch.mkdir(exist_ok=True)
 books={}
 def card(i,r,h,a,g):
  if i<0:return None
  v=0 if r>=6 else r
  e=int(h) if h<4 else int(chosen[i,v])
  d,u,j,k=rows[i];net=score[i,v,h]
  return [sym(j),int(k),round(float(cash[i]),2),round(float(ret[i]),7),float(net),e,*map(float,risk[i]),int(not a or net>levels[a]),int(gate23(risk[i],g))]
 def observe(i,status,action,e):
  if status!=1:return []
  d,u,j,k=rows[i];deadline=ends[e,1];signals=[];counter=0
  if d>=T-1:return signals
  for slot,kk in enumerate(checkpoints):
   if kk+1>=deadline:break
   f=s[-1][s[-2][i],slot]
   counter=counter+1 if f[0]<0 else 0
   reason=int(why23(action,*f,counter))
   signals.append([int(slot),*[missing(a) for a in f],reason])
   if reason:break
  return signals
 for tag,seq in archive.items():
  plan=calendar([q['plan'] for q in seq]);curve=replay(plan,pack,0,True)
  stat=describe(curve[0]);scenario={label:describe(replay(plan,pack,k)[0]) for label,k in scenes.items() if k}
  baseline=[stat]+[scenario[k] for k in ['buy','sell','both','reset']]
  if tag in postTitles:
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

   tm,p,r,h,c,a,sz,b,z,g,sale=plan[d]
   got=-1;checks=[];alt=bar=None
   if sz:
    for k in searches[tm]:
     yes=bool(passed[d,k,c]);j=w[d,k,p,r,h] if yes else -1
     candidate=card(j,r,h,a,g);accepted=bool(candidate and candidate[10] and candidate[11])
     checks.append([k,int(yes),int(counts[d,k,p]),candidate,int(accepted)])
     if not accepted:continue
     got=j
     assert rows[j,0]==d and rows[j,1]==k and at==clock[k]+1
     alt=missing(rawOutcome[j])
     nxt=s[1][d,rows[j,2],at]
     bar=[int(barsig[j,3]),int(nxt[0]),int(barsig[j,4]),int(nxt[4])]
     break
   assert i==got
   assert (status==11)==(sz==0)
   evidence.append([checks,alt,bar,observe(got,status,sale,checks[-1][3][5] if got>=0 else 0)])
  acc['spread']=spread
  acc['excluded']=sum(any(q[3] is not None and not q[4] for q in day[0]) for day in evidence)
  acc['replaced']=sum(any(q[3] is not None and not q[4] for q in day[0]) and any(q[4] for q in day[0]) for day in evidence)
  for d,k,j,side,want,amount,price,cost,money,why,owner,at,slot,extra,nav,ratio,cause,trigger,deadline,peak,trim in curve[4]:
   d,k,j,side,why,owner,slot,cause,trigger,deadline,trim=map(int,(d,k,j,side,why,owner,slot,cause,trigger,deadline,trim))
   orders.append([d-start,k,sym(j),side,float(want),float(amount),float(price),float(cost),float(money),why,owner-start,slot,0 if side else amount*price/nav,cause,trigger-start*48 if trigger>=0 else -1,deadline-start*48 if deadline>=0 else -1,trim])
  acc['signals']=sum(bool(d[6]) for d in daily);acc['entries']=sum(d[5]==1 for d in daily)
  acc['slots']=[sum(d[7]==t and d[5]==1 for d in daily) for t in times]
  assert sum(acc['slots'])==acc['entries']==stat['count']+stat['open']
  acc['early']=sum(bool(ev[3] and ev[3][-1][-1]) for ev in evidence)
  acc['blocked']=sum(any(c[3] and c[3][10] and not c[3][11] for c in ev[0]) for ev in evidence)
  for v in orders:
   if not v[3]:continue
   watch=evidence[v[10]][3]
   if watch and watch[-1][-1]:
    slot=watch[-1][0];assert v[13]==watch[-1][-1] and v[14]==(v[10]+1)*48+checkpoints[slot]
    assert v[0]*48+v[1]>v[14]
   else:assert v[13]==0 and v[14]==-1 and v[0]*48+v[1]>=v[15]
  key=who+'-'+tag
  books[tag]=dict(daily=daily,adjustments=adjustments,orders=orders,evidence=evidence)
  save(scratch/(key+'.json'),books[tag])
  with (scratch/(key+'.csv')).open('w',newline='',encoding='utf-8-sig') as file:
   csvw=csv.writer(file);csvw.writerow('交易日 时段 代码 证券名称 方向 委托股数 成交股数 均价 费用及滑点 剩余现金 开仓日 持仓位 成交占开仓前权益 退出信号时段起点 原定退出'.split())
   for d,k,code,side,want,n,px,fee,left,why,own,slot,weight,cause,trigger,deadline,trim in orders:
    csvw.writerow([date(d+start),stamp(k),code,basic.stock_name.iloc[codes.get_loc(code)],['买入','分批卖','清仓'][why],want,n,px,fee,left,date(start+own),slot+1,weight if not side else '',when(trigger),when(deadline)])
  if tag in ['walk','base','overlay','maxRet']:shutil.copyfile(scratch/(key+'.csv'),pub/(key+'.csv'))
  result['accounts'][tag]=acc
  print(key,*(round(100*stat[k],4) for k in ['ret','dd','mdd']),acc['entries'],flush=True)
 save(pub/f'book-{who}.json',books)
 return result

def main():
 engine=execution()
 result=dict(models={},groups=groups23,modes=modes,gaps=gaps,sells=sells,checkpoints=checkpoints.tolist(),moments=moments,days=[date(j) for j in range(start,T)],states=states,scenarios=list(scenes),forms=['昨日首板','昨日连板','昨日触板未封','昨日未触板的同行'],pools=pools,filters=levels20,levels=levels.tolist(),methods=rankers,climates=gates20,rules=rules20,sales=exits,timing=timing,times=times,searches=searches)
 for m,who in enumerate(names):result['models'][who]=part(m,engine)
 save(pub/'report.json',result)
if __name__=='__main__':main()
