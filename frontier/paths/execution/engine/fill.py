"""Matched account engine derived from round 10. No order references a later price to choose its signal."""
from pathlib import Path
import sys,json,time,itertools
from functools import lru_cache
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'round11'))
import backup as prev11
from quality import old,np,pd,weights,market_inputs,qs,ds,start,T,asday,stamp,names,codes,stats,metrics,save
from engine import njit,prange,px,fee
work12=here/'build'
release12=here/'release'
for folder in [work12,release12]:folder.mkdir(exist_ok=True)
@njit(cache=True)
def simulate(l,h,rules,kind,detail,picks,ids,tape,ratio,lot,cl,up,dn,week,times,sizes,schedule,policies,day_high,day_avg,event_row,triggers,bands,imputed=None):
 slip=.002 if kind==2 or kind==15 else .001
 cap=.005 if kind==6 else .01
 # Buy and sale delays are independent. 12, 13, 16 refresh the reference only after the intervening bar.
 buy_lag=2 if kind in (14,16) else 1 if kind in (3,10,12,13,15) else 0
 delay=2 if kind in (14,16) else 1 if kind in (3,11,12,15) else 0
 refresh=kind in (12,13,16)
 bound=kind==1
 cash=nav=peak=wk=wp=100000.
 maxdd=qty=mark=0.
 j=entry=-1;exit_at=0;entry_px=highest=0.;basis=0.;owner=-1;clips=0
 gate=weak=strong=stop=0
 decided=planned=trigger=reason=0
 cost_volume=cost_money=0.;session_peak=0.;prior_mark=0.
 locked=False
 n=week[h-1]-week[l]+1
 wr=np.zeros(n);dd=np.zeros(n);daily=np.zeros(((h-l) if detail else 1,6))
 fills=np.zeros(((h-l)*48 if detail else 1,16))
 opened=closed=wins=denied=splits=offsets=fid=0
 exposure=maxBuy=maxSell=maxWeight=fees=0.
 for d in range(l,h):
  w=week[d]-week[l]
  if d==l or week[d]!=week[d-1]:
   wp=wk=nav;locked=False
  template,signal,band,r,sz=rules[d if len(rules)>1 else 0]
  ix=picks[template,d] if template>=0 else -1
  choice=ids[ix,2] if ix>=0 else -1
  moment=triggers[event_row[ix],signal] if choice>=0 else -1
  at=moment+1+buy_lag if moment>=0 else -1
  ref=at-1 if refresh else moment
  spread=bands[band]
  # 8=timing condition not met; other status codes 0=no signal, 1=buy, 2=carry, 3=pause, 4=limit, 5=gap, 6=size, 7=cash
  state=2 if moment>=0 else (8 if choice>=0 else 0)
  if j>=0:
   qty*=ratio[d,j];mark/=ratio[d,j];entry_px/=ratio[d,j];highest/=ratio[d,j]
   prior_mark=mark
  if j>=0 or at>=0:
   for k in range(48):
    t=d*48+k
    if j<0:
     if locked and k<=at:state=3
     if locked or k>at:break
     if k<at:continue
     b=tape[d,choice,k];sig=tape[d,choice,ref]
     if sig[3]<=0 or sig[4]<=0:state=4;denied+=1;continue
     o=b[0]/100.;base=sig[3]/100.;fill=px(b,kind)
     if kind==9 and imputed is not None and imputed[d,choice,k]:fill=b[1]/100.
     reserve=up[d,choice] if kind==7 else base*(1.+spread)
     budget=min(nav*sizes[sz],cash-6.)
     wanted=int(min(budget/(reserve*(1.00031+slip)),sig[4]*.01)/100)*100
     take=min(wanted,int(b[4])//(20000 if kind==6 else 10000)*100)
     value=take*fill;cost=fee(value,0,slip)
     outside=abs(fill/base-1)>spread+1.e-8
     if b[4]<=0 or o<=dn[d,choice]+.001 or o>=up[d,choice]-.001:state=4
     elif abs(o/base-1)>spread+1.e-8 or (bound and outside):state=5
     elif take<lot[choice]:state=6
     elif value+cost>cash:state=7
     else:state=1
     if state!=1:
      denied+=1;continue
     opened+=1;offsets+=int(outside);fees+=cost
     maxBuy=max(maxBuy,take/b[4]);maxWeight=max(maxWeight,value/nav)
     basis=cash;cash-=value+cost
     j=choice;entry=d;entry_px=highest=fill;owner=d;clips=0
     gate,weak,strong,stop=policies[r]
     # A conditional order is undecided until the 15:00 close. No opening data is read ahead.
     decided=-1;trigger=-1;reason=0;planned=-1
     if gate==0:
      target=schedule[ix]
      planned=(d+1)*48+(max(weak,0) if target==0 else (strong if strong>=0 else 42)+(0 if target==1 else 48 if target==2 else 144))
     if gate==1:planned=(d+1)*48+weak
     exit_at=planned+delay
     cost_volume=cost_money=session_peak=0.
     for z in range(k):
      bt=tape[d,j,z]
      cost_volume+=bt[4];cost_money+=bt[5]*100.
      session_peak=max(session_peak,bt[1]/100.)
     qty=float(take);mark=fill
     if detail:
      fills[fid]=np.array([float(d),k,j,0,wanted,take,fill,cost,cash,0,owner,planned,trigger,reason,decided,exit_at])
      fid+=1
    b=tape[d,j,k]
    o=b[0]/100.;high=b[1]/100.;low=b[2]/100.;c=b[3]/100.
    before=cash;risk=qty
    if d>entry and (t>=exit_at) and o>dn[d,j]+.001 and b[4]>0:
     ordered=qty
     take=ordered if ordered<=b[4]*cap else min(int(ordered//100),int(b[4])//(20000 if kind==6 else 10000))*100.
     if take>0:
      maxSell=max(maxSell,take/b[4]);fill=px(b,kind)
      if kind==9 and imputed is not None and imputed[d,j,k]:fill=b[2]/100.
      value=take*fill;cost=fee(value,1,slip);fees+=cost
      cash+=value-cost;qty-=take;before-=cost;clips+=1
      if detail:
       fills[fid]=np.array([float(d),k,j,1,ordered,take,fill,cost,cash,int(qty==0)+1,owner,planned,trigger,reason,decided,exit_at])
       fid+=1
      if not qty:
       j=-1;closed+=1;wins+=int(cash>basis);splits+=int(clips>1)
    if c>0:
     top=before+risk*high;bottom=before+risk*low
     wp=max(wp,top);peak=max(peak,top)
     dd[w]=min(dd[w],bottom/wp-1);maxdd=min(maxdd,bottom/peak-1)
     mark=c
    if j>=0:
     if k==47 and cl[d,j]>0:mark=cl[d,j]
     if d==entry:
      cost_volume+=b[4];cost_money+=b[5]*100.;session_peak=max(session_peak,high)
      if k==47 and gate>=2:
       over=mark*cost_volume>=cost_money and cost_volume>0
       if kind!=8:
        # The full-session range and turnover are only consulted after 15:00.
        if day_high[d,j]>0:session_peak=day_high[d,j]
        if day_avg[d,j]>0:over=mark>=day_avg[d,j]
       good=(gate==2 and mark>=up[d,j]-.001) or (gate==3 and mark>entry_px) or (gate==4 and over and mark>=entry_px and mark>=session_peak*.985) or (gate==5 and over)
       decided=int(good)
       planned=(d+1)*48+(strong if good else weak);exit_at=planned+delay
    nav=cash+qty*mark
    wp=max(wp,nav);peak=max(peak,nav)
    dd[w]=min(dd[w],nav/wp-1);maxdd=min(maxdd,nav/peak-1)
    if dd[w]<=-.035:locked=True
  wr[w]=nav/wk-1;exposure+=1-cash/nav
  if detail:
   daily[d-l]=np.array([nav,cash,dd[w],float(j),int(locked),state])
 result=np.array([float(n),wr.mean(),dd.mean(),dd.min(),maxdd,nav/100000.-1,closed,wins/max(1,closed),wr.std(),exposure/(h-l),(dd<-.04).sum(),opened-closed,denied,splits,offsets,maxWeight,maxBuy,maxSell,fees,(wr>=.018).sum()])
 return result,wr,dd,daily,fills[:fid]
@njit(cache=True,parallel=True)
def batch(l,h,v,kind,inputs):
 result=np.empty((len(v),20))
 for i in prange(len(v)):
  result[i]=simulate(l,h,v[i:i+1],kind,False,*inputs)[0]
 return result
