"""T+1 exit policies. Entry, capacity, cash, risk and marking match the prior research account."""
import sys,os,json,time,itertools
from pathlib import Path
root10=Path(__file__).resolve().parent
sys.path.insert(0,str(root10.parent/'round9'))
import liquidity as old
from sim8 import market_inputs,px,fee,stats,njit,prange,np,pd,asday,stamp,names,codes,ds,start,T,metrics
qs=old.qs
engine=root10/'build';dist=root10/'release'
for p in (engine,dist):p.mkdir(exist_ok=True)
labels=['沿用预测','固定时点','收盘封板','收盘盈利','收盘强势','收盘守住均价']
stop_names=['到时退出','跌破开盘及均价','跌破昨收及均价','高点回撤 3.5%','亏损 2%','盈利后保护']
sources=[0,1,3,6,12,42]
late_slots=[42,90,186,330]
def time_name(offset):
 if offset<0:return '按预测择期'
 n=offset//48+1
 return ('次日' if n==1 else '第'+str(n)+'日')+' '+stamp(offset%48)
def all_policies():
 # Each row is (test at entry-day close, weak exit, strong exit, early exit).
 policies=[(0,-1,-1,s) for s in range(len(stop_names))]
 for when in sources+[90,186,330]:
  for s in range(6 if when>=3 else 1):
   policies.append((1,when,when,s))
 for gate,due,late,s in itertools.product(range(2,6),sources,late_slots,range(6)):
  if late<=due:continue
  policies.append((gate,due,late,s))
 return np.array(policies,dtype='i')
POL=all_policies()
def policy_name(r):
 g,a,b,s=POL[r]
 if g==0:part='按预测择期'
 elif g==1:part=time_name(a)
 else:part=labels[g]+'则'+time_name(b)+'，否则'+time_name(a)
 return part+('，'+stop_names[s]+'提前退出' if s else '')
def policy(g,a,b,s=0):
 return int(np.flatnonzero((POL==[g,a,b,s]).all(axis=1))[0])
weights=np.array([.3,.4,.5,.6,.7,.75,.8,.85,.90,.95])
kinds=[0,2,3,1,6]
def at_weight(p):return list(weights).index(p)
@njit(cache=True)
def simulate(l,h,rules,kind,detail,picks,ids,tape,ratio,lot,cl,up,dn,week,times,sizes,schedule,policies,day_high,day_avg,style=-1,watch=None,levels=None,factors=None,imputed=None):
 slip=.002 if kind==2 else .001
 cap=.005 if kind==6 else .01
 delay=1 if kind==3 else 0
 bound=kind==1
 cash=nav=peak=wk=wp=100000.
 maxdd=qty=mark=0.
 j=entry=-1;exit_at=0;entry_px=highest=0.;basis=0.;owner=-1;clips=0
 gate=weak=strong=stop=0
 decided=planned=trigger=reason=0
 half_left=0.;half_when=-1;half_trigger=-1;reclaimed=branch=False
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
  template,r,sz=rules[d if len(rules)>1 else 0]
  ix=picks[template,d] if template>=0 else -1
  choice=ids[ix,2] if ix>=0 else -1
  at=1+delay if choice>=0 else -1
  opening=traded=volume=0.
  # status codes 0=no signal, 1=buy, 2=carry, 3=pause, 4=limit, 5=gap, 6=size, 7=cash
  state=2 if choice>=0 else 0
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
     b=tape[d,choice,k];sig=tape[d,choice,0]
     o=b[0]/100.;base=sig[3]/100.;fill=px(b,kind)
     if kind==9 and imputed is not None and imputed[d,choice,k]:fill=b[1]/100.
     reserve=up[d,choice] if kind==7 else base*1.01
     budget=min(nav*sizes[sz],cash-6.)
     wanted=int(min(budget/(reserve*(1.00031+slip)),sig[4]*.01)/100)*100
     take=min(wanted,int(b[4])//(20000 if kind==6 else 10000)*100)
     value=take*fill;cost=fee(value,0,slip)
     outside=abs(fill/base-1)>.01000001
     if b[4]<=0 or o<=dn[d,choice]+.001 or o>=up[d,choice]-.001:state=4
     elif abs(o/base-1)>.01000001 or (bound and outside):state=5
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
     # Separate hypothesis pair for each investor. The rule is locked at entry.
     half_left=0.;half_when=-1;half_trigger=-1;reclaimed=False
     branch=(ids[ix,3]&128)>0
     if (style==1 or style==3) and not branch:planned=(d+1)*48
     if style==2 or style==4:planned=(d+3)*48+42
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
    reduce_only=style==1 and half_left>0 and t>=half_when and t<exit_at
    if d>entry and (t>=exit_at or reduce_only) and o>dn[d,j]+.001 and b[4]>0:
     ordered=min(qty,half_left) if reduce_only else qty
     take=ordered if ordered<=b[4]*cap else min(int(ordered//100),int(b[4])//(20000 if kind==6 else 10000))*100.
     if take>0:
      maxSell=max(maxSell,take/b[4]);fill=px(b,kind)
      if kind==9 and imputed is not None and imputed[d,j,k]:fill=b[2]/100.
      value=take*fill;cost=fee(value,1,slip);fees+=cost
      cash+=value-cost;qty-=take;before-=cost;clips+=1
      if detail:
       fills[fid]=np.array([float(d),k,j,1,ordered,take,fill,cost,cash,int(qty==0)+1,owner,planned,half_trigger if reduce_only else trigger,7 if reduce_only else reason,decided,half_when if reduce_only else exit_at])
       fid+=1
      if reduce_only:half_left-=take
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
     elif style==0 and c>0 and decided==1 and t+1+delay<exit_at and c<up[d,j]-.001:
      # A previously sealed stock no longer closes at its current upper limit.
      trigger=t;reason=6;exit_at=t+1+delay
     elif style==1 and branch and c>0 and t+1+delay<exit_at:
      if k==0:opening=o
      volume+=b[4];traded+=b[5]*100.
      if d==entry+1 and k==0 and o<prior_mark and b[4]<tape[entry,j,0,4] and c<prior_mark and c*volume<traded:
       half_left=int(qty//200)*100.
       half_when=t+1+delay;half_trigger=t
      if clips>0 and half_trigger>=0:
       if reclaimed and c<opening and c*volume<traded:
        trigger=t;reason=8;exit_at=t+1+delay
       if c>=opening and c*volume>=traded:reclaimed=True
     elif stop and c>0 and t+1+delay<exit_at:
      if k==0:opening=o
      volume+=b[4];traded+=b[5]*100.
      highest=max(highest,c)
      # Only a completed bar can shorten the deadline. A decision may never cancel a prior sale.
      crossed=(stop==1 and c<opening and c*volume<traded) or (stop==2 and c<prior_mark and c*volume<traded) or (stop==3 and c<=highest*.965) or (stop==4 and c<=entry_px*.98) or (stop==5 and (c<=entry_px*.97 or (highest>=entry_px*1.03 and c<=highest*.98)))
      if crossed:trigger=t;reason=stop;exit_at=t+1+delay
     if style==2 and watch is not None and levels is not None and factors is not None:
      # External levels are frozen before entry. A T-day break is actionable on T+1 at earliest.
      next_bar=max((entry+1)*48,t+1)+delay
      if next_bar<exit_at:
       for ix_peer in range(2):
        refid=watch[entry,j,ix_peer]
        if refid<0:continue
        first_fac=factors[entry-1,refid]
        lo0=round(levels[entry,j,ix_peer]/first_fac*100.)/100.
        threshold=lo0*first_fac/factors[d,refid]
        obs=tape[d,refid,k,3]/100.
        if obs>0 and obs<threshold-1.e-7:
         trigger=t;reason=9+ix_peer;exit_at=next_bar;break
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
