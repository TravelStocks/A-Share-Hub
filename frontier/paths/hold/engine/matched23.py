"""Freeze every baseline purchase. Compare alternative exits without recycling proceeds."""
from policy23 import *
from collections import defaultdict
def analysis(m,engine):
 src=get(release22/(names[m]+'-walk.json'))
 p=load23(m,engine)
 s=p[0];tape=s[1];ratios=s[2];low=s[6]
 plan=baseplan(m)
 _,_,_,sel=assemble23(start,T,plan,*p[1:])
 trades=[];buys={};cash=defaultdict(float);final={}
 for day,k,code,side,wanted,quantity,price,cost,balance,why,owner,slot,fraction,cause,trig,deadline,trim in src['orders']:
  if not side:buys[day]=(code,quantity,quantity*price+cost,deadline,fraction/(quantity*price))
  else:cash[owner]+=quantity*price-cost;final[owner]=day*48+k
 for i,(code,n,basis,when,inv) in buys.items():
  d=i+start;j=codes.get_loc(code);ix=sel[0,d];assert ix>=0 and s[0][ix,2]==j
  scores=s[-1][s[-2][ix]]
  rows=[]
  for act in range(9):
   moment=-1;streak=0;target=when
   for bar,x in zip(checkpoints,scores):
    t=(i+1)*48+int(bar)
    if t+1>=when:break
    streak=streak+1 if x[0]<0 else 0
    if why23(act,*x,streak):
     target=t+1;moment=t;break
   revenue=0.;q=n;fills=0
   for t in range((i+1)*48,(T-start)*48):
    b,k=divmod(t,48);b+=start
    if not k:q*=ratios[b,j]
    if t<target:continue
    tick=tape[b,j,k]
    if tick[0]/100.<=low[b,j]+.001 or tick[4]<=0:continue
    take=q if q<=tick[4]*.01 else min(int(q//100),int(tick[4])//10000)*100.
    if not take:continue
    gross=take*px(tick,0)
    revenue+=gross-fee(gross,1,.001)
    fills+=1;q-=take
    if q<=0:break
   assert q==0
   if act==0:assert abs(revenue-cash[i])<1.e-6 and t==final[i]
   rows.append([moment,t,fills,round(revenue-basis,5),round((revenue-cash[i])*inv*10000,6)])
  trades.append(dict(day=i,code=code,ownerWeight=round(inv*basis,7),target=when,rows=rows))
 totals=[]
 for a in range(9):
  signal=[x for x in trades if x['rows'][a][0]>=0];changed=[x for x in trades if abs(x['rows'][a][4])>1.e-5]
  bp=np.array([x['rows'][a][4] for x in trades]);diff=np.array([x['rows'][a][3]-x['rows'][0][3] for x in trades])
  net=round(float(diff.sum()),3);assert abs(sum(x['rows'][0][3] for x in trades)-get(pub/'baseline.json')['models'][names[m]]['yuan']['net'])<.01
  totals.append(dict(triggered=len(signal),changed=len(changed),won=int((bp>1.e-5).sum()),lost=int((bp< -1.e-5).sum()),meanBP=float(bp.mean()),netDelta=net))
 print(names[m],len(trades),[(a['triggered'],a['meanBP']) for a in totals],flush=True)
 return dict(entries=len(trades),totals=totals,trades=trades)
if __name__=='__main__':
 s=execution()
 save(pub/'matched.json',{who:analysis(m,s) for m,who in enumerate(names)})
