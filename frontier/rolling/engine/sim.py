from market import *
from events import KEYS
import json,itertools
from functools import lru_cache
from numba import njit
from collections import Counter
ds=dates[offset:];quarters=ds.to_period('Q')
start=int(ds.searchsorted('2024-01-01'));T=len(ds);first=int(ds.searchsorted('2022-07-01'))
weeks=((ds-ds[0]).days.to_numpy()+ds[0].dayofweek)//7
CASH=100000.
# stop, take profit, max trading-day age, last signal index, trailing protection, lost VWAP protection
EXITS=np.array([[.03,.08,0,47,0,0],[.03,.07,1,5,0,0],[.035,.07,1,41,.025,0],[.035,.075,2,41,.03,0],
 [.045,.12,4,41,.04,0],[.055,.15,6,41,.045,0],[.04,.10,3,41,.03,1],[.026,.06,2,41,.022,1]],float)
SIZES=np.array([[.15,.35,.022],[.30,.6,.03],[.45,.80,.035],[.6,.9,.04]],float)
MASKS=[1,2,4,8,16,32,7,56,63,3,24,48]
# breadth floor, breadth change floor, peers, trend, max rank, time
FILTERS=np.array([[.28,-1,0,0,12,45],[.42,-1,1,0,6,23],[.42,-1,2,1,12,45],[.36,.04,1,0,12,45],[.55,-1,2,0,6,45],[.38,-1,0,1,5,45],[.30,-1,1,0,4,45]],float)
MLCUTS=[-.003,0.,.0025]
@lru_cache(None)
def data():
 z=np.load(path/'gathered.npy');pred=np.load(path/'pred.npy')
 x=dict(np.load(path/'daily.npz'));f=dict(np.load(path/'features.npz'))
 ratio=x['fac'][offset:]/x['fac'][offset-1:-1]
 board=np.where(np.array(codes.str.startswith('68')),200,100).astype('i')
 return (np.column_stack([z,pred[:,2]]),loadbars(),ratio,board,x['cl'][offset:],f['up'][offset:],f['down'][offset:],x['groups'][offset-1:-1],x['st'][offset:],weeks,EXITS,SIZES)
def choices(m,learn):
 # At most one attempted order each day. Same-bar ties use known priorities only.
 z=data()[0];ix=np.flatnonzero(z[:,14]==m)
 x=z[ix]
 order=np.lexsort((x[:,2],x[:,4],-x[:,15] if learn else -x[:,3]*0,x[:,1],x[:,0]))
 ix=ix[order];x=z[ix]
 groups=[];orders=[]
 for mask,gate,threshold in itertools.product(MASKS,range(len(FILTERS)),MLCUTS if learn else [None]):
  br,rev,peer,trend,top,last=FILTERS[gate]
  ok=(((1<<(x[:,3].astype(int)-1))&mask)!=0)&(x[:,4]<top)&(x[:,5]>=br)&(x[:,6]>=rev)&(x[:,7]>=peer)&(x[:,1]<=last)
  if trend:ok&=x[:,9]>=0
  if learn:ok&=x[:,15]>=threshold
  ids=ix[ok];days=x[ok,0].astype('i')
  # Lexicographic order is increasing by signal time. Never look ahead to a better event later in the day.
  firstrows=np.full(T,-1,np.int32)
  if len(days):
   take=np.r_[True,days[1:]!=days[:-1]]
   firstrows[days[take]]=ids[take]
  groups.append((mask,gate,threshold));orders.append(firstrows)
 return groups,np.array(orders)
@njit(cache=True)
def charges(amount,side,slip):
 return max(5.,amount*.0003)+amount*(.00001+slip+side*.0005)
@njit(cache=True)
def execute(m,lo,hi,slip,detail,orders,variant,dynamic,z,tape,ratio,lot,close,up,dn,groups,st,week,exits,sizes):
 # At allocation, variant is [signal rule, exit family, size family]. Negative rule means cash.
 cash=CASH;eq=CASH;wp=CASH;weekstart=CASH;peak=CASH;draw=0.;locked=False
 n=hi-lo;w0=week[lo];nw=week[hi-1]-w0+1
 wr=np.zeros(nw);wd=np.zeros(nw)
 track=np.zeros((n if detail else 1,10));logs=np.zeros((n if detail else 1,20))
 slots=4;pos=np.full(slots,-1,np.int32);entry=np.zeros(slots);qty=np.zeros(slots);begin=np.zeros(slots,np.int32);price=np.zeros(slots);high=np.zeros(slots)
 todo=np.zeros(slots,np.int32);rule=np.zeros(slots,np.int32);link=np.zeros(slots,np.int32)
 total=0;wins=0;done=0;exposure=0.;denied=0;delay=0
 for d in range(lo,hi):
  r=variant[d if dynamic else 0];key=r[0];event=orders[key,d] if key>=0 else -1
  newbar=int(z[event,1])+1 if event>=0 else -1
  w=week[d]-w0
  if d==lo or week[d]!=week[d-1]:
   wp=eq;weekstart=eq;locked=False
  val=eq-cash
  if done<total or newbar>=0:
   vc=np.zeros(slots);vq=np.zeros(slots)
   for a in range(slots):
    j=pos[a]
    if j<0:continue
    q=ratio[d,j];entry[a]/=q;qty[a]*=q;price[a]/=q;high[a]/=q
   for k in range(48):
    if done==total and (newbar<k or locked):break
    if done==total and k<newbar:continue
    # Prior close only for sizing and duplicate checks. No financing from concurrent sales.
    if k==newbar and not locked:
     j=int(z[event,2]);room=-1;duplicate=False
     for a in range(slots):
      h=pos[a]
      if h<0:room=a
      elif h==j or groups[d,h]==groups[d,j]:duplicate=True
     cap=z[event,13]*(1.005 if m==2 else 1.01)
     budget=min(eq*sizes[r[2],0],eq*sizes[r[2],1]-val,cash-6)
     shares=int(min(budget/(cap*(1.00031+slip)),tape[d,j,k-1,4]*.01)/100)*100
     o=tape[d,j,k,0]/100.;paid=shares*o;cost=charges(paid,0,slip)
     if not duplicate and room>=0 and shares>=lot[j] and st[d,j]==0 and o>dn[d,j]+.001 and o<up[d,j]-.001 and z[event,13]*.99<=o<=cap+.000001 and tape[d,j,k,4]>0 and paid+cost<=cash:
      a=room;pos[a]=j;qty[a]=shares;entry[a]=price[a]=high[a]=o;begin[a]=d;todo[a]=0;rule[a]=r[1];link[a]=total;cash-=paid+cost
      if detail:
       l=logs[total];l[0]=d;l[1]=k;l[2]=j;l[3]=event;l[4]=o;l[5]=shares;l[6]=paid/eq;l[7]=cost;l[8]=-1;l[15]=eq;l[16]=key;l[17]=r[1];l[18]=r[2]
      total+=1
     else:denied+=1
    val=0.
    for a in range(slots):
     j=pos[a]
     if j<0:continue
     b=tape[d,j,k];o=b[0]/100.;c=b[3]/100.;age=d-begin[a]
     if todo[a]>0 and age>0:
      if o>dn[d,j]+.001 and b[4]>0:
       value=qty[a]*o;fee=charges(value,1,slip);cash+=value-fee
       paid=qty[a]*entry[a];allcost=paid+charges(paid,0,slip);profit=value-fee-allcost
       if detail:
        l=logs[link[a]];l[8]=d;l[9]=k;l[10]=o;l[11]=fee;l[12]=profit;l[13]=profit/allcost;l[14]=todo[a];l[19]=qty[a]
       wins+=int(profit>0);done+=1;pos[a]=-1;todo[a]=0;continue
      delay+=1
     if c>0:
      vc[a]+=b[5]*100.;vq[a]+=b[4];price[a]=c;high[a]=max(high[a],c)
     if k==47 and close[d,j]>0:price[a]=close[d,j]
     if c>0 and not todo[a]:
      ex=exits[rule[a]]
      # A buy-day exit may be scheduled at the closing bar only. No sale prior to next session.
      if age>=1 or k==47:
       if c<=entry[a]*(1-ex[0]):todo[a]=1
       elif c>=entry[a]*(1+ex[1]):todo[a]=2
       elif ex[4]>0 and high[a]>=entry[a]*(1+ex[4]) and c<=high[a]*(1-ex[4]):todo[a]=3
       elif age>=1 and ex[5]>0 and k>=5 and c<entry[a] and c*vq[a]<vc[a]*.997:todo[a]=5
       elif age>ex[2] or (age==ex[2] and k>=ex[3]):todo[a]=4
     val+=price[a]*qty[a]
    eq=cash+val;wp=max(wp,eq);peak=max(peak,eq);draw=min(draw,eq/peak-1)
    wd[w]=min(wd[w],eq/wp-1)
    if wd[w]<=-sizes[r[2],2]:locked=True
  wr[w]=eq/weekstart-1;exposure+=val/eq
  if detail:
   a=track[d-lo];a[0]=eq;a[1]=eq/peak-1;a[2]=wd[w];a[3]=cash;a[4]=val/eq;a[5]=locked;a[6]=draw;a[7]=done;a[8]=total;a[9]=wins
 metrics=np.array([float(nw),wr.mean(),wd.mean(),wd.min(),draw,eq/CASH-1,float(done),wins/max(1,done),wr.min(),wr.std(),exposure/n,float(denied),float(delay),float(total-done),wr.max(),float((wr>=.018).sum()),float((wd<-.04).sum())])
 return metrics,wr,wd,track,logs[:total]
NAMES='weeks ret dd worst mdd total count win loss sd exposure denied delayed open best reaches breaches'.split()
def stat(arr):
 return {k:int(v) if k in ['weeks','count','denied','delayed','open','reaches','breaches'] else float(v) for k,v in zip(NAMES,arr)}
