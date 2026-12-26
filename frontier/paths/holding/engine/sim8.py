"""Account simulation on sparse event signals. Each plan takes at most the first eligible event of a day."""
from choices8 import *
from functools import lru_cache
@lru_cache(None)
def market_inputs():
 ids,_,_=read()
 d=np.load(path/'daily.npz');f=np.load(path/'features.npz')
 fac=d['fac'];ratio=fac[offset:]/fac[offset-1:-1]
 lots=np.where(codes.str.startswith('68'),200,100).astype(np.int32)
 return ids,loadbars(),ratio,lots,d['cl'][offset:],f['up'][offset:],f['down'][offset:],weeks,clock,sizes,np.load(build8/'due.npy')
def data(m):
 return (np.load(build8/(names[m]+'-picks.npy')),*market_inputs())
@njit(cache=True)
def px(bar,kind):
 if kind==4:return (bar[0]+bar[1]+bar[2]+bar[3])/400.
 if kind==5:return bar[0]/100.
 return max(bar[2]/100.,min(bar[1]/100.,bar[5]*100./max(1,bar[4])))
@njit(cache=True)
def fee(v,side,slip):
 return max(5.,v*.0003)+v*(.00001+.0005*side+slip)
metrics='weeks ret dd worst mdd total count win vol exposure breaches open denied split gap maxWeight maxBuy maxSell fees hits'.split()
def stats(x):
 return {k:int(n) if k in 'weeks count breaches open denied split gap hits'.split() else float(n) for k,n in zip(metrics,x)}
@njit(cache=True)
def run(l,h,rules,kind,detail,picks,ids,tape,ratio,lot,cl,up,dn,week,times,sizes,schedule):
 # 0 committed VWAP, 1 conditional VWAP, 2 double costs of slippage, 3 one-bar delay,
 # 4 OHLC4 conditional, 5 quoted open, 6 lower capacity, 7 committed with legal upper-limit reserve
 slip=.002 if kind==2 else .001
 cap=.005 if kind==6 else .01
 delay=1 if kind==3 else 0
 bound=kind==1 or kind==4
 cash=nav=peak=wk=wp=100000.
 maxdd=qty=mark=0.
 j=entry=-1;exit_at=0;entry_px=highest=0.;policy=0;basis=0.;owner=-1;clips=0
 locked=False
 n=week[h-1]-week[l]+1
 wr=np.zeros(n);dd=np.zeros(n);daily=np.zeros((h-l if detail else 1,5))
 fills=np.zeros(((h-l)*48 if detail else 1,11))
 opened=closed=wins=denied=splits=offsets=fid=0
 exposure=maxBuy=maxSell=maxWeight=fees=0.
 for d in range(l,h):
  w=week[d]-week[l]
  if d==l or week[d]!=week[d-1]:
   wp=wk=nav;locked=False
  template,r,sz=rules[d if len(rules)>1 else 0]
  ix=picks[template,d] if template>=0 else -1
  choice=ids[ix,2] if ix>=0 else -1
  u=ids[ix,1] if ix>=0 else -1
  opening=traded=volume=0.
  at=times[u]+1+delay if choice>=0 else -1
  if j>=0:
   qty*=ratio[d,j];mark/=ratio[d,j];entry_px/=ratio[d,j];highest/=ratio[d,j]
  if j>=0 or at>=0:
   for k in range(48):
    if j<0:
     if locked or k>at:break
     if k<at:continue
     b=tape[d,choice,k];sig=tape[d,choice,times[u]]
     o=b[0]/100.;base=sig[3]/100.
     fill=px(b,kind)
     reserve=up[d,choice] if kind==7 else base*1.01
     budget=min(nav*sizes[sz],cash-6.)
     wanted=int(min(budget/(reserve*(1.00031+slip)),sig[4]*.01)/100)*100
     take=min(wanted,int(b[4])//(20000 if kind==6 else 10000)*100)
     value=take*fill;cost=fee(value,0,slip)
     outside=abs(fill/base-1)>.01000001
     if take<lot[choice] or b[4]<=0 or o<=dn[d,choice]+.001 or o>=up[d,choice]-.001 or abs(o/base-1)>.01000001 or (bound and outside) or value+cost>cash:
      denied+=1;continue
     opened+=1;offsets+=int(outside);fees+=cost
     maxBuy=max(maxBuy,take/b[4]);maxWeight=max(maxWeight,value/nav)
     basis=cash;cash-=value+cost
     j=choice;entry=d;policy=r;entry_px=highest=fill
     if r<6:
      target=r if r<4 else schedule[ix]
      exit_at=(d+1)*48+(0 if target==0 else 42 if target==1 else 90 if target==2 else 186)+delay
     else:
      exit_at=(d+1)*48+(0 if r==6 else 2 if r==7 else 42 if r<=9 else 90)+delay
     qty=float(take);mark=fill;owner=d;clips=0
     if detail:
      fills[fid]=np.array([float(d),k,j,0,wanted,take,fill,cost,cash,0,owner])
      fid+=1
    b=tape[d,j,k]
    o=b[0]/100.;high=b[1]/100.;low=b[2]/100.;c=b[3]/100.
    before=cash;risk=qty
    if d>entry and d*48+k>=exit_at and o>dn[d,j]+.001 and b[4]>0:
     take=qty if qty<=b[4]*cap else min(int(qty//100),int(b[4])//(20000 if kind==6 else 10000))*100.
     if take>0:
      maxSell=max(maxSell,take/b[4]);fill=px(b,kind)
      value=take*fill;cost=fee(value,1,slip);fees+=cost
      cash+=value-cost;qty-=take;before-=cost;clips+=1
      if detail:
       fills[fid]=np.array([float(d),k,j,1,risk,take,fill,cost,cash,int(qty==0)+1,owner])
       fid+=1
      if not qty:
       j=-1;closed+=1;wins+=int(cash>basis);splits+=int(clips>1)
    if c>0:
     top=before+risk*high;bottom=before+risk*low
     wp=max(wp,top);peak=max(peak,top)
     dd[w]=min(dd[w],bottom/wp-1);maxdd=min(maxdd,bottom/peak-1)
     mark=c
    if j>=0 and (policy==5 or policy>=9) and d>entry and c>0:
     if k==0:opening=o
     volume+=b[4];traded+=b[5]*100.
     highest=max(highest,c)
     if (policy==9 and c<opening and c*volume<traded) or (policy==5 and c<=highest*.965) or (policy==10 and (c<=highest*.965 or (k>=5 and c<entry_px) or (k==47 and c<1.04*entry_px))):
      exit_at=min(exit_at,d*48+k+1+delay)
    if k==47 and j>=0 and cl[d,j]>0:mark=cl[d,j]
    nav=cash+qty*mark
    wp=max(wp,nav);peak=max(peak,nav)
    dd[w]=min(dd[w],nav/wp-1);maxdd=min(maxdd,nav/peak-1)
    if dd[w]<=-.035:locked=True
  wr[w]=nav/wk-1;exposure+=1-cash/nav
  if detail:
   daily[d-l]=np.array([nav,cash,dd[w],float(j),int(locked)])
 result=np.array([float(n),wr.mean(),dd.mean(),dd.min(),maxdd,nav/100000.-1,closed,wins/max(1,closed),wr.std(),exposure/(h-l),(dd<-.04).sum(),opened-closed,denied,splits,offsets,maxWeight,maxBuy,maxSell,fees,(wr>=.018).sum()])
 return result,wr,dd,daily,fills[:fid]
@njit(cache=True,parallel=True)
def sweep(l,h,v,kind,inputs):
 result=np.empty((len(v),20))
 for i in prange(len(v)):
  result[i]=run(l,h,v[i:i+1],kind,False,*inputs)[0]
 return result
