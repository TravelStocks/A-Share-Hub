"""Cash account with one signal per day and up to three overlapping positions. Buy decisions precede same-bar sells."""
from pathlib import Path
import sys,time,itertools,json
from functools import lru_cache
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round12'))
import evidence as v12
from fill import np,pd,old,T,start,qs,ds,stamp,asday,names,codes,stats,metrics,save,prev11,njit,prange,fee,px,weights
work=root/'build';dist=root/'release'
budgets=np.r_[weights,[.20,.25,.15,.35,.45,.12,.10]]
columns=metrics+['overlap','peakNames','extra','duplicate','filtered','busy','maxClose','carryEntries','carryWins']
gate_names=['不限行业','不同行业','旧仓均浮盈','不同行业且旧仓均浮盈','旧仓均未跌超1%','市场上涨占比≥65%','周内回撤不到2%','不同业且周内回撤不到2%']
states=['无信号','开仓','持仓已满','本周暂停','停牌或触限','开价超出范围','数量不足','现金不足','未等到买点','已有同股','未过加仓条件','本季暂停']
scenarios=dict(normal=0,buy=10,sell=11,both=3,reset=12,cost=2,capacity=6,reserve=7,ten=14,resetTen=16,lateCost=15)
retrospective=['high','resilient','low','caution','peak','balance','best','robust','compact']
base_tags=['prior','size','select','confirm','joint','stable','lock','specific','oldjoint']+retrospective
def describe(x):
 return dict(stats(x[:20]),**{k:float(n) if k=='maxClose' else int(n) for k,n in zip(columns[20:],x[20:])})
@njit(cache=True)
def run(l,h,cfg,kind,detail,source,picks,ids,tape,ratio,lot,cl,up,dn,week,sizes,due,policies,event_row,triggers,bands,sector,br):
 # Source is a time-aligned plan for the opening signal, with a precommitted exit per trade.
 slip=.002 if kind==2 or kind==15 else .001
 cap=.005 if kind==6 else .01
 buy_lag=2 if kind in (14,16) else 1 if kind in (3,10,12,13,15) else 0
 delay=2 if kind in (14,16) else 1 if kind in (3,11,12,15) else 0
 refresh=kind in (12,13,16)
 n=week[h-1]-week[l]+1
 wr=np.zeros(n);dd=np.zeros(n);daily=np.zeros(((h-l) if detail else 1,20))
 fills=np.zeros(((h-l)*145 if detail else 1,16))
 cash=nav=peak=wp=wk=100000.;maxdd=0.
 sym=np.full(3,-1,'i');entry=np.full(3,-1,'i');qty=np.zeros(3);mark=np.zeros(3)
 basis=np.zeros(3);entry_px=np.zeros(3);exit_at=np.full(3,-1,'i');clips=np.zeros(3,'i');net=np.zeros(3)
 extra=np.zeros(3,'i');policy=np.zeros(3,'i')
 opened=closed=wins=denied=splits=offsets=fid=0
 exposure=maxBuy=maxSell=maxWeight=fees=maxClose=0.
 overlap=peakNames=nextra=duplicate=filtered=busy=live=extraClosed=extraWins=0
 locked=False
 for d in range(l,h):
  w=week[d]-week[l]
  if d==l or week[d]!=week[d-1]:wp=wk=nav;locked=False
  src,limit,first,rest,guard=cfg[d if len(cfg)>1 else 0]
  style=guard-8;guard=guard if guard<8 else 1 if guard!=9 else 0
  template,signal,band,r,sz=source[max(0,src),d]
  ix=picks[template,d] if src>=0 and template>=0 else -1
  choice=ids[ix,2] if ix>=0 else -1
  moment=triggers[event_row[ix],signal] if choice>=0 else -1
  at=moment+1+buy_lag if moment>=0 else -1
  ref=at-1 if refresh else moment
  spread=bands[band]
  state=11 if src<0 or template<0 else 2 if moment>=0 else 8 if choice>=0 else 0
  before_count=-1;proposed=-1.;opening_cash=0.;free=-1
  for z in range(3):
   j=sym[z]
   if j>=0:
    qty[z]*=ratio[d,j];mark[z]/=ratio[d,j];entry_px[z]/=ratio[d,j]
  if live or at>=0:
   for k in range(48):
    t=d*48+k
    if not live and k>at:break
    if k==at:
     before_count=live;opening_cash=cash
     proposed=sizes[sz] if (first if live==0 else rest)<0 else sizes[first if live==0 else rest]
     if style>=0:
      ceiling=.30 if style==0 else .20 if style==1 else .35
      proposed=max(0.,min(proposed,ceiling-(1.-cash/nav)))
     free=3;duplicate_symbol=False;industry=True;profit=True;loss_ok=True
     for z in range(3):
      j=sym[z]
      if j<0:
       free=min(free,z);continue
      duplicate_symbol|=j==choice
      if sector[d,j]==sector[d,choice] or sector[d,j]<=0 or sector[d,choice]<=0:industry=False
      if mark[z]<=entry_px[z]:profit=False
      if mark[z]<entry_px[z]*.99:loss_ok=False
     passes=(guard==0 or (guard==1 and industry) or (guard==2 and profit) or (guard==3 and industry and profit) or (guard==4 and loss_ok) or (guard==5 and br[d]>=.65) or (guard==6 and dd[w]>-.02) or (guard==7 and industry and dd[w]>-.02))
     if live>=limit:state=2;busy+=1
     elif locked:state=3
     elif duplicate_symbol:state=9;duplicate+=1
     elif live and not passes:state=10;filtered+=1
     else:
      b=tape[d,choice,k];sig=tape[d,choice,ref]
      if sig[3]<=0 or sig[4]<=0:state=4;denied+=1
      else:
       o=b[0]/100.;base=sig[3]/100.;fill=px(b,kind)
       reserve=up[d,choice] if kind==7 else base*(1.+spread)
       budget=max(0.,min(nav*proposed,cash-6.))
       wanted=int(min(budget/(reserve*(1.00031+slip)),sig[4]*.01)/100)*100
       take=min(wanted,int(b[4])//(20000 if kind==6 else 10000)*100)
       value=take*fill;cost=fee(value,0,slip)
       outside=abs(fill/base-1)>spread+1.e-8
       if b[4]<=0 or o<=dn[d,choice]+.001 or o>=up[d,choice]-.001:state=4
       elif abs(o/base-1)>spread+1.e-8 or (kind==1 and outside):state=5
       elif take<lot[choice]:state=6
       elif value+cost>cash:state=7
       else:state=1
       if state!=1:denied+=1
       else:
        opened+=1;offsets+=int(outside);fees+=cost
        maxBuy=max(maxBuy,take/b[4]);maxWeight=max(maxWeight,value/nav)
        z=free;sym[z]=choice;entry[z]=d;qty[z]=take;mark[z]=fill;entry_px[z]=fill;clips[z]=0
        extra[z]=int(live>0);nextra+=extra[z];live+=1;peakNames=max(peakNames,live)
        basis[z]=value+cost;net[z]=-basis[z];cash-=basis[z];policy[z]=r
        gate,weak,strong,_=policies[r];planned=-1
        if gate==0:
         target=due[ix]
         planned=(d+1)*48+(max(weak,0) if target==0 else (strong if strong>=0 else 42)+(0 if target==1 else 48 if target==2 else 144))
        if gate==1:planned=(d+1)*48+weak
        exit_at[z]=planned+delay
        if detail:
         fills[fid]=np.array([float(d),k,choice,0,wanted,take,fill,cost,cash,0,d,planned,z,extra[z],nav,proposed])
         fid+=1
    if live==0:continue
    before=cash;top=bottom=assets=0.
    for z in range(3):
     j=sym[z]
     if j<0:continue
     b=tape[d,j,k];c=b[3]/100.;risk=qty[z]
     top+=risk*(b[1]/100. if c>0 else mark[z]);bottom+=risk*(b[2]/100. if c>0 else mark[z])
     if d>entry[z] and t>=exit_at[z] and b[0]/100.>dn[d,j]+.001 and b[4]>0:
      ordered=qty[z]
      sold=ordered if ordered<=b[4]*cap else min(int(ordered//100),int(b[4])//(20000 if kind==6 else 10000))*100.
      if sold>0:
       maxSell=max(maxSell,sold/b[4]);fill=px(b,kind)
       value=sold*fill;cost=fee(value,1,slip);fees+=cost
       cash+=value-cost;net[z]+=value-cost;qty[z]-=sold;before-=cost;clips[z]+=1
       if detail:
        fills[fid]=np.array([float(d),k,j,1,ordered,sold,fill,cost,cash,int(qty[z]==0)+1,entry[z],exit_at[z]-delay,z,extra[z],nav,0.])
        fid+=1
       if qty[z]==0:
        sym[z]=-1;live-=1;closed+=1;wins+=int(net[z]>0);splits+=int(clips[z]>1)
        extraClosed+=extra[z];extraWins+=extra[z]*int(net[z]>0)
        continue
     if c>0:mark[z]=c
     if k==47:
      if cl[d,j]>0:mark[z]=cl[d,j]
      if d==entry[z]:
       gate,weak,strong,_=policies[policy[z]]
       if gate>=2:
        good=(gate==2 and mark[z]>=up[d,j]-.001) or (gate==3 and mark[z]>entry_px[z])
        exit_at[z]=(d+1)*48+(strong if good else weak)+delay
     assets+=qty[z]*mark[z]
    top+=before;bottom+=before
    wp=max(wp,top);peak=max(peak,top)
    dd[w]=min(dd[w],bottom/wp-1);maxdd=min(maxdd,bottom/peak-1)
    nav=cash+assets;wp=max(wp,nav);peak=max(peak,nav)
    dd[w]=min(dd[w],nav/wp-1);maxdd=min(maxdd,nav/peak-1)
    if dd[w]<=-.035:locked=True
  wr[w]=nav/wk-1;exposure+=1-cash/nav;maxClose=max(maxClose,1-cash/nav);overlap+=int(live>=2)
  if detail:
   daily[d-l,:11]=np.array([nav,cash,dd[w],float(live),int(locked),state,ix,at,before_count,proposed,opening_cash])
   for z in range(3):
    daily[d-l,11+3*z]=sym[z];daily[d-l,12+3*z]=qty[z];daily[d-l,13+3*z]=qty[z]*mark[z]
 result=np.array([float(n),wr.mean(),dd.mean(),dd.min(),maxdd,nav/100000.-1,closed,wins/max(1,closed),wr.std(),exposure/(h-l),(dd<-.04).sum(),opened-closed,denied,splits,offsets,maxWeight,maxBuy,maxSell,fees,(wr>=.018).sum(),overlap,peakNames,nextra,duplicate,filtered,busy,maxClose,extraClosed,extraWins])
 return result,wr,dd,daily,fills[:fid]
@njit(cache=True,parallel=True)
def batch(l,h,grid,k,data):
 result=np.empty((len(grid),29))
 for i in prange(len(grid)):result[i]=run(l,h,grid[i:i+1],k,False,*data)[0]
 return result
