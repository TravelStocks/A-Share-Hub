"""Continuous funding. Reconsider the due sale only after the preceding bar closes.
A deferred sale moves to a fresh checkpoint; a submitted sale is never withdrawn.
New positions retain their purchase-day rule until liquidation.
"""
from catalog import *
@njit(cache=True)
def run26(l,h,cfg,review,refHigh,climate,protect,kind,detail,source,picks,ids,tape,ratio,lot,cl,up,dn,week,sizes,due,policies,event_row,triggers,bands,sector,br):
 # Source is a time-aligned plan for the opening signal, with a precommitted exit per trade.
 slip=.002 if kind==2 or kind==15 else .001
 cap=.005 if kind==6 else .01
 buy_lag=2 if kind in (14,16) else 1 if kind in (3,10,12,13,15) else 0
 delay=2 if kind in (14,16) else 1 if kind in (3,11,12,15) else 0
 refresh=kind in (12,13,16)
 n=week[h-1]-week[l]+1
 wr=np.zeros(n);dd=np.zeros(n);daily=np.zeros(((h-l) if detail else 1,20))
 fills=np.zeros(((h-l)*145 if detail else 1,21))
 cash=nav=peak=wp=wk=100000.;maxdd=0.
 sym=np.full(3,-1,'i');entry=np.full(3,-1,'i');qty=np.zeros(3);mark=np.zeros(3)
 basis=np.zeros(3);entry_px=np.zeros(3);exit_at=np.full(3,-1,'i');clips=np.zeros(3,'i');net=np.zeros(3)
 extra=np.zeros(3,'i');policy=np.zeros(3,'i')
 opened=closed=wins=denied=splits=offsets=fid=0
 exposure=maxBuy=maxSell=maxWeight=fees=maxClose=0.
 overlap=peakNames=nextra=duplicate=filtered=busy=live=extraClosed=extraWins=0
 # Trigger time is the absolute index of the bar that just finished.
 limit_at=np.full(3,-1,'i');half_at=np.full(3,-1,'i');left=np.zeros(3)
 half_trigger=np.full(3,-1,'i');full_trigger=np.full(3,-1,'i');cause=np.zeros(3,'i')
 gain_peak=np.zeros(3);loss_run=np.zeros(3,'i')
 halfPositions=earlyPositions=profitCloses=lossCloses=drawCloses=0
 halfDone=np.zeros(3,'i');earlyDone=np.zeros(3,'i')
 locked=False
 # day, preceding bar, stock, entry day, rule, scheduled, next, mark, basis,
 # high before entry day, vwap, high since entry close, limit price, breadth, reason
 audit=np.zeros(((h-l)*12 if detail else 1,15))
 na=0
 hurdle=np.zeros(3);high_seen=np.zeros(3);volume=np.zeros(3);amount=np.zeros(3)
 for d in range(l,h):
  w=week[d]-week[l]
  if d==l or week[d]!=week[d-1]:wp=wk=nav;locked=False
  rule=cfg[d if len(cfg)>1 else 0]
  src,limit,first,rest,guard=rule[:5]
  scale=rule[5]/100. if len(rule)>5 else 1.
  pause=rule[6]/10000. if len(rule)>5 else .035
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
    if ratio[d,j]!=1.:left[z]=0.
    hurdle[z]/=ratio[d,j];high_seen[z]/=ratio[d,j]
    volume[z]=0.;amount[z]=0.
    qty[z]*=ratio[d,j];mark[z]/=ratio[d,j];entry_px[z]/=ratio[d,j]
  if live or at>=0:
   for k in range(48):
    t=d*48+k
    if not live and k>at:break
    if k==at:
     before_count=live;opening_cash=cash
     proposed=sizes[sz] if (first if live==0 else rest)<0 else sizes[first if live==0 else rest]
     proposed=min(.95,proposed*scale)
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
        hurdle[z]=refHigh[d-1,choice];high_seen[z]=0.
        volume[z]=0.;amount[z]=0.
        for prior_k in range(k):
         volume[z]+=tape[d,choice,prior_k,4];amount[z]+=tape[d,choice,prior_k,5]
        extra[z]=int(live>0);nextra+=extra[z];live+=1;peakNames=max(peakNames,live)
        basis[z]=value+cost;net[z]=-basis[z];cash-=basis[z];policy[z]=r
        gate,weak,strong,_=policies[r];planned=-1
        if gate==0:
         target=due[ix]
         planned=(d+1)*48+(max(weak,0) if target==0 else (strong if strong>=0 else 42)+(0 if target==1 else 48 if target==2 else 144))
        if gate==1:planned=(d+1)*48+weak
        exit_at[z]=planned+delay;limit_at[z]=planned+delay
        half_trigger[z]=-1;full_trigger[z]=-1;half_at[z]=-1;left[z]=0.;cause[z]=0
        gain_peak[z]=0.;loss_run[z]=0;halfDone[z]=0;earlyDone[z]=0
        if detail:
         fills[fid]=np.array([float(d),k,choice,0,wanted,take,fill,cost,cash,0,d,planned,z,extra[z],nav,proposed,0.,-1.,planned,0.,0.])
         fid+=1
    if live==0:continue
    before=cash;top=bottom=assets=0.
    for z in range(3):
     j=sym[z]
     if j<0:continue
     b=tape[d,j,k];c=b[3]/100.;risk=qty[z]
     top+=risk*(b[1]/100. if c>0 else mark[z]);bottom+=risk*(b[2]/100. if c>0 else mark[z])
     main=t>=exit_at[z]
     trim=(not main) and left[z]>0. and t>=half_at[z]
     if d>entry[z] and (main or trim) and b[0]/100.>dn[d,j]+.001 and b[4]>0:
      ordered=qty[z] if main else left[z]
      sold=ordered if ordered<=b[4]*cap else min(int(ordered//100),int(b[4])//(20000 if kind==6 else 10000))*100.
      if sold>0:
       if trim:
        left[z]-=sold
        if not halfDone[z]:halfPositions+=1;halfDone[z]=1
       elif cause[z] and t<limit_at[z] and not earlyDone[z]:
        earlyPositions+=1;earlyDone[z]=1
        if cause[z]==1:lossCloses+=1
        if cause[z]==2:profitCloses+=1
        if cause[z]==3:drawCloses+=1
       maxSell=max(maxSell,sold/b[4]);fill=px(b,kind)
       value=sold*fill;cost=fee(value,1,slip);fees+=cost
       cash+=value-cost;net[z]+=value-cost;qty[z]-=sold;before-=cost;clips[z]+=1
       if detail:
        fills[fid]=np.array([float(d),k,j,1,ordered,sold,fill,cost,cash,int(qty[z]==0)+1,entry[z],(half_at[z] if trim else exit_at[z])-delay,z,extra[z],nav,0.,4 if trim else cause[z],half_trigger[z] if trim else full_trigger[z],limit_at[z]-delay,gain_peak[z],int(trim)])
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
        limit_at[z]=exit_at[z]
     volume[z]+=b[4];amount[z]+=b[5]
     if d>entry[z] or k==47:high_seen[z]=max(high_seen[z],mark[z])
     # This block never reads the bar in which the sale is to be attempted.
     if t+1==exit_at[z]-delay and cause[z]==0:
      style26,days26=review[entry[z]]
      orig=t+1;hard=(entry[z]+days26)*48+42
      avg=amount[z]*100/max(1.,volume[z])
      broad=climate[d,min(k,44)]
      price=mark[z];gain=price/entry_px[z]-1.
      where=price/max(.000001,high_seen[z])-1.
      sealed=price>=up[d,j]-.001
      above=price>=avg and avg>0.
      support=price>=hurdle[z]-.0001
      valid=b[3]>0 and b[4]>0 and b[5]>0 and avg>0.
      good=False
      if style26==1:good=sealed
      elif style26==2:good=gain>0.
      elif style26==3:good=above and gain>0.
      elif style26==4:good=gain>=.03 and where>=-.015
      elif style26==5:good=support and above
      elif style26==6:good=where>=-.025 and gain>0.
      elif style26==7:good=broad>=.5 and support
      elif style26==8:good=support
      elif style26==9:good=sealed or (gain>=.05 and above)
      elif style26==10:good=above and broad>=.45
      elif style26==11:good=gain>-.03
      elif style26==12:good=True
      elif style26==13:good=above and where>=-.015 and gain>-.01
      elif style26==14:good=gain<0. and support
      elif style26==15:good=gain<0. and gain>=-.04
      elif style26==16:good=not sealed and gain<=.03 and gain>=-.02
      if style26==0:why26=0
      elif orig>=hard:why26=3
      elif not valid:why26=4
      elif good:why26=1
      else:why26=2
      dest=orig
      if why26==1:
       dest=min(hard,orig+(6 if orig%48==0 or orig%48==42 else 36))
       exit_at[z]=dest+delay;limit_at[z]=dest+delay
      if detail:
       audit[na]=np.array([float(d),k,j,entry[z],style26,orig,dest,price,entry_px[z],hurdle[z],avg,high_seen[z],up[d,j],broad,why26])
       na+=1
     # Exit never becomes eligible in the bar whose close generated the order.
     # On the entry day, only the closing mark may be used. The inserted lunch
     # and overnight breaks are carried by indexing the next trading interval.
     if (c>0 or (k==47 and cl[d,j]>0)) and (d>entry[z] or k==47) and t+1+delay<exit_at[z]:
      point=protect[entry[z] if len(protect)>1 else 0]
      loss,target,action,trail,begin,confirm,cut,scope=point
      if (loss or target or cut) and (scope==0 or (scope==1 and extra[z]==0) or (scope==2 and extra[z]>0)):
       gain=mark[z]/entry_px[z]-1.
       gain_peak[z]=max(gain_peak[z],gain)
       age=t-(entry[z]+1)*48+1
       # begin=0 permits the entry-day close, begin=1 first tradable five-minute close.
       if age>=begin:
        loss_run[z]=loss_run[z]+1 if loss and gain<=-loss/10000. else 0
        why=0
        if loss_run[z]>=confirm:why=1
        elif target and gain>=target/10000. and action==1:why=2
        elif trail and gain_peak[z]>=target/10000. and gain<=gain_peak[z]-trail/10000.:why=3
        elif cut and age>=cut and gain<=0.:why=5
        if why:
         exit_at[z]=t+1+delay;cause[z]=why;full_trigger[z]=t
        elif target and gain>=target/10000. and (action==2 or action==4) and half_trigger[z]<0:
         request=int(qty[z]//200)*100
         if request>=lot[j]:
          left[z]=request;half_trigger[z]=t;half_at[z]=t+1+delay
     assets+=qty[z]*mark[z]
    top+=before;bottom+=before
    wp=max(wp,top);peak=max(peak,top)
    dd[w]=min(dd[w],bottom/wp-1);maxdd=min(maxdd,bottom/peak-1)
    nav=cash+assets;wp=max(wp,nav);peak=max(peak,nav)
    dd[w]=min(dd[w],nav/wp-1);maxdd=min(maxdd,nav/peak-1)
    if dd[w]<=-pause:locked=True
  wr[w]=nav/wk-1;exposure+=1-cash/nav;maxClose=max(maxClose,1-cash/nav);overlap+=int(live>=2)
  if detail:
   daily[d-l,:11]=np.array([nav,cash,dd[w],float(live),int(locked),state,ix,at,before_count,proposed,opening_cash])
   for z in range(3):
    daily[d-l,11+3*z]=sym[z];daily[d-l,12+3*z]=qty[z];daily[d-l,13+3*z]=qty[z]*mark[z]
 result=np.array([float(n),wr.mean(),dd.mean(),dd.min(),maxdd,nav/100000.-1,closed,wins/max(1,closed),wr.std(),exposure/(h-l),(dd<-.03).sum(),opened-closed,denied,splits,offsets,maxWeight,maxBuy,maxSell,fees,(wr>=.018).sum(),overlap,peakNames,nextra,duplicate,filtered,busy,maxClose,extraClosed,extraWins,halfPositions,earlyPositions,lossCloses,profitCloses,drawCloses])
 return result,wr,dd,daily,fills[:fid],audit[:na]
