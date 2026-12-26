from market import *
from numba import njit
from functools import lru_cache
CASH=100000.
@lru_cache(None)
def inputs():
 f=dict(np.load(path/'features.npz'));x=dict(np.load(path/'daily.npz'));s=dict(np.load(path/'signals.npz'))
 t=dates[offset:]
 weeks=np.array(((t-t[0]).days+1)//7,dtype='i')
 assert t[0].dayofweek==1
 ratio=x['fac'][offset:]/x['fac'][offset-1:-1]
 board=(np.array(codes.str.startswith('68'))*100+100).astype('i')
 return (s['sig'],s['n'],loadbars(),weeks,ratio,board,x['cl'][offset:],f['up'][offset:],f['down'][offset:],x['groups'][offset-1:-1],f['env'][offset-1:-1])
@njit(cache=True)
def fee(x,side,slip):
 return max(5.,x*.0003)+x*(.00001+side*.0005+slip)
@njit(cache=True)
def replay(who,p,start,end,slip,detail,sig,cnt,tape,weeks,ratio,lot,close,up,dn,groups,env):
 # mask, topN, market filter, stop, target, time, cap per stock, gross, trailing, last bar, confirm, weekly pause
 mask,top,market=int(p[0]),int(p[1]),int(p[2])
 stop,take,hold,weight,gross,trail,last,confirm,brake=p[3:]
 S=4
 ids=np.full(S,-1,np.int32);size=np.zeros(S);price=np.zeros(S);entry=np.zeros(S);peak=np.zeros(S)
 startday=np.zeros(S,np.int32);pending=np.zeros(S,np.int32);link=np.zeros(S,np.int32)
 cash=CASH;equity=CASH;allpeak=CASH;mdd=0.;win=0;count=0;trades=0
 logs=np.zeros((end-start if detail else 1,22))
 daily=np.zeros((end-start,7))
 w0=weeks[start];wn=weeks[end-1]-w0+1
 ws=np.zeros((wn,4))
 prev=CASH;weekpeak=CASH;weekdd=0.;locked=False;exposure=0.;denied=0;frozen=0
 for d in range(start,end):
  if d==start or weeks[d]!=weeks[d-1]:
   prev=equity;weekpeak=equity;weekdd=0.;locked=False
  w=weeks[d]-w0
  for a in range(S):
   j=ids[a]
   if j>=0:
    q=ratio[d,j];entry[a]/=q;peak[a]/=q;price[a]/=q;size[a]*=q
  taken=False;sp=0
  for k in range(48):
   available=cash;invested=equity-cash
   # Existing orders at first executable subsequent bar. Suspended and locked down positions persist.
   for a in range(S):
    j=ids[a]
    if j<0:continue
    o=tape[d,j,k,0]/100.
    if o<=0:continue
    price[a]=o
    if pending[a] and d>startday[a]:
     if o<=dn[d,j]+.001 or tape[d,j,k,4]<=0:
      frozen+=1;continue
     proceeds=size[a]*o;cost=fee(proceeds,1,slip);cash+=proceeds-cost
     paid=size[a]*entry[a];profit=proceeds-cost-paid-fee(paid,0,slip)
     if detail:
      l=logs[link[a]];l[11]=d;l[12]=k;l[13]=o;l[14]=pending[a];l[15]=profit;l[16]=profit/(paid+fee(paid,0,slip));l[17]=cost
     ids[a]=-1;win+=int(profit>0);count+=1;pending[a]=0
   # Only one attempted order per session, no replacement if it misses.
   if not taken and not locked and k>0:
    while sp<cnt[who,d] and sig[who,d,sp,1]<k:
     z=sig[who,d,sp];sp+=1
     if int(z[1])!=k-1 or z[1]>last or z[4]>=top or (mask & (1<<(int(z[3])-1)))==0:continue
     if z[5]<.28:continue
     if market==1 and z[5]<.46:continue
     if market==2 and (z[5]<.40 or z[6]<.04):continue
     if market==3 and (z[5]<.39 or z[9]<0):continue
     if market==4 and (z[5]<.57 or z[7]<2):continue
     if market==5 and (z[5]<.36 or z[6]<-.08 or env[d,3]<-.012):continue
     if market==6 and (z[5]<.40 or z[6]>.08 or z[9]<0):continue
     if market==7 and (z[5]<.55 or z[6]<.05 or z[7]<2):continue
     if market==8 and (z[5]<.38 or z[9]<0 or env[d,2]<0):continue
     if market==9 and (z[5]<.32 or z[6]<.08 or env[d,0]>.45):continue
     if confirm==1 and (z[7]<2 or z[11]<1.):continue
     if confirm==2 and (z[8]<.50 or z[7]<1):continue
     if confirm==3 and (z[10]>.032 or z[7]<1):continue
     if confirm==4 and (z[11]<1.35 or z[10]<.01):continue
     if confirm==5 and (z[11]<.8 or z[11]>2.5 or z[10]>.035):continue
     if confirm==6 and (z[7]<3 or z[8]<.5):continue
     if confirm==7 and (z[7]<2 or z[10]<0 or z[10]>.025):continue
     j=int(z[2]);room=-1;dupe=False
     for a in range(S):
      h=ids[a]
      if h<0:room=a
      else:
       if h==j or groups[d,h]==groups[d,j]:dupe=True
       # Allocate from most recent known equity. Never use proceeds of a simultaneous exit for sizing.

     if dupe or room<0:continue
     taken=True
     o=tape[d,j,k,0]/100.
     cap=z[13]*(1.005 if who==2 else 1.01)
     if not (o>dn[d,j]+.001 and o<up[d,j]-.001 and o<=cap+.00001 and o>=z[13]*.99) or tape[d,j,k,4]<=0:
      denied+=1;break
     budget=min(equity*weight,equity*gross-invested,available-6)
     qty=int(min(budget/(cap*(1.00031+slip)),tape[d,j,k-1,4]*.01)/100)*100
     if qty<lot[j]:denied+=1;break
     amount=o*qty;cost=fee(amount,0,slip)
     if amount+cost>cash:denied+=1;break
     a=room;cash-=amount+cost;ids[a]=j;size[a]=qty;entry[a]=price[a]=peak[a]=o;startday[a]=d;pending[a]=0;link[a]=trades
     if detail:
      l=logs[trades];l[0]=d;l[1]=k;l[2]=j;l[3]=z[3];l[4]=z[4];l[5]=z[5];l[6]=z[7];l[7]=o;l[8]=qty;l[9]=amount/equity;l[10]=cost;l[11]=-1;l[18]=z[12];l[19]=z[13];l[20]=z[11];l[21]=z[6]
     trades+=1
     break
   # Evaluate exits only on a completed bar and only when sellable. Settlement timer uses trading days.
   value=0.
   for a in range(S):
    j=ids[a]
    if j<0:continue
    c=tape[d,j,k,3]/100.
    if c>0:
     price[a]=c
     peak[a]=max(peak[a],c)
     if d>startday[a] and not pending[a]:
      if c<=entry[a]*(1-stop):pending[a]=1
      elif c>=entry[a]*(1+take):pending[a]=2
      elif trail>0 and peak[a]>=entry[a]*(1+trail) and c<=peak[a]*(1-trail):pending[a]=3
      elif d-startday[a]>=hold and k>=41:pending[a]=4
    if k==47 and close[d,j]>0:price[a]=close[d,j]
    value+=price[a]*size[a]
   equity=cash+value
   allpeak=max(allpeak,equity);mdd=min(mdd,equity/allpeak-1)
   weekpeak=max(weekpeak,equity);weekdd=min(weekdd,equity/weekpeak-1)
   if weekdd<=-brake:locked=True
  ws[w,0]=equity/prev-1;ws[w,1]=weekdd;ws[w,2]+=1;ws[w,3]+=int(value>0)
  exposure+=value/equity
  if detail:
   a=daily[d-start];a[0]=equity;a[1]=equity/allpeak-1;a[2]=weekdd;a[3]=cash;a[4]=value/equity;a[5]=int(locked);a[6]=mdd
 metrics=np.array([float(wn),ws[:,0].mean(),ws[:,1].mean(),ws[:,1].min(),mdd,equity/CASH-1,float(count),win/max(count,1),ws[:,0].min(),ws[:,0].std(),exposure/(end-start),float(denied),float(frozen),float(trades-count),ws[:,0].max()])
 return metrics,ws,daily,logs[:trades]
names='weeks ret dd worst mdd total count win loss sd exposure denied blockedBars open best'.split()
params='mask top market stop take hold weight gross trail last confirm brake'.split()
def run(m,p,lo,hi,slip=.001,detail=False):
 return replay(m,np.asarray(p,float),lo,hi,slip,detail,*inputs())
def ix(s):return dates[offset:].searchsorted(s).item()
train=(0,ix('2025-01-01'));valid=(train[1],ix('2026-01-01'));test=(valid[1],D-offset);full=(0,test[1])
