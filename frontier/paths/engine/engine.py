"""Trade one sleeve, long only. Exit conditions fixed at signal, T+1, intrabar risk checks."""
from choices import *
from numba import prange
CASH=100000.
fields='weeks ret dd closeDD worst mdd cumulative trades win worstWeek sd exposure attempts denied delays open breaches hits half refs fees med'.split()
def metrics(a):return {key:int(n) if key in 'weeks trades attempts denied delays open breaches hits half refs'.split() else float(n) for key,n in zip(fields,a)}
budgets=np.array([.2,.5,.72,.85])
exits=['次日首个开价','次日09:40','次日14:30','分批止盈','双参照退出','固定行业参照退出','分时转弱减仓']
stress=['基准','双倍滑点','延后五分钟','五分钟四价平均','缩量约束']
@lru_cache(None)
def data():
 a=np.load(path/'daily.npz');f=np.load(path/'features.npz')
 fac=a['fac'];ratio=fac[offset:]/fac[offset-1:-1]
 picks=np.load(out/'selected.npy')
 signals=np.load(out/'signals.npy')
 ref1=np.load(base/'refs'/'refs.npz')['first_failure']
 ref2=np.load(base/'refs'/'fixed.npz')['first_failure']
 assert len(ref2)==len(ref1)==len(signals)
 refs=np.stack([ref1,ref2])
 return (signals,picks,raw_gates(),loadbars(),weeks,ratio,a['cl'][offset:],f['down'][offset:],f['up'][offset:],np.where(codes.str.startswith('68'),200,100).astype('i'),refs,times,budgets)
@njit(cache=True)
def fee(value,side,slip):
 return max(5.,value*.0003)+value*(.00001+slip+.0005*side)
@njit(cache=True)
def run(l,h,plans,scenario,details,rec,picks,gates,tape,week,ratio,cl,dn,up,lot,refs,clock,sizes):
 assert len(plans)==1 or len(plans)>=h
 lag=1 if scenario==2 else 0
 slip=.002 if scenario==1 else .001
 caprate=.005 if scenario==4 else .01
 eq=CASH;cash=CASH;peak=CASH;draw=0.;wp=CASH;wc=CASH;wk=CASH;locked=False
 first=week[l];nw=week[h-1]-first+1
 wr=np.zeros(nw);dd=np.zeros(nw);cd=np.zeros(nw)
 j=-1;startday=-1;buy=0.;buygross=0.;qty=0.;mark=0.;buyfee=0.;record=-1;hld=0;pending=0;wait=0;reduced=False;stop=0.;profit=0.;proc=0.;soldfee=0.
 logs=np.zeros((h-l if details else 1,24))
 daily=np.zeros((h-l if details else 1,7))
 entries=0;exposure=0.;fees=0.;trades=0;wins=0;denied=0;delays=0;attempts=0;halves=0;failed=0
 for d in range(l,h):
  w=week[d]-first
  if d==l or week[d]!=week[d-1]:
   wk=eq;wp=eq;wc=eq;locked=False
  a=plans[d if len(plans)>1 else 0]
  u,m,b,p,q,s,e,r,size=a
  row=picks[d,u,m,b,p,q,s] if u>=0 and gates[d,u,e] else -1
  at=clock[u]+1+lag if row>=0 else -1
  if j>=0:
   factor=ratio[d,j];buy/=factor;qty*=factor;mark/=factor;stop/=factor
  if row>=0 or j>=0:
   cv=0.;ca=0.;op=0.
   for k in range(48):
    if j<0:
     if k>at or locked:break
     if k<at:continue
     n=rec[row,2];sig=tape[d,n,clock[u]];bar=tape[d,n,k];raw=bar[0]*.01
     px=raw if scenario!=3 else (bar[0]+bar[1]+bar[2]+bar[3])/400.
     upper=sig[3]*.0101;lim=eq*sizes[size]
     shares=int(min((lim-5.)/(upper*(1.00031+slip)),sig[4]*caprate)/100)*100
     value=shares*px;cost=fee(value,0,slip);attempts+=1
     if shares<lot[n] or bar[4]<=0 or not(dn[d,n]+.001<raw<up[d,n]-.001) or not(sig[3]*.0099-1e-7<=raw<=upper+1e-7) or not(sig[3]*.0099-1e-7<=px<=upper+1e-7) or cash<value+cost:
      denied+=1;continue
     if lag and r in (4,5) and 0<=refs[r-4,row]<d*48+k:
      denied+=1;continue
     j=n;startday=d;record=row;buy=px;buygross=value;buyfee=cost;qty=shares;mark=px;fees+=cost
     hld=r;pending=0;wait=0;reduced=False;stop=px*.97;proc=0.;soldfee=0.
     cash-=value+cost
     if details:
      x=logs[entries];x[0]=row;x[1]=d;x[2]=k;x[3]=j;x[4]=sig[3]*.01;x[5]=px;x[6]=shares;x[7]=cost;x[8]=value/eq
      x[9]=-1;x[14]=-1;x[20]=r;x[21]=eq;x[23]=shares/bar[4]
     entries+=1
    b0=tape[d,j,k];o=b0[0]*.01;hi=b0[1]*.01;lo=b0[2]*.01;c=b0[3]*.01
    age=d-startday
    if k==0:op=o
    # A scheduled exit takes priority even when a scale-out is pending.
    due=(age>=1 and ((hld==0 and k>=lag) or (hld==1 and k>=2+lag) or (hld==2 and k>=42+lag))) or (hld>=3 and age>=3 and k>=42+lag)
    if due and pending in (0,2):pending=1;wait=0
    if age>0 and pending>0:
     if wait>0:wait-=1
     else:
      lotsell=qty
      if pending==2:lotsell=max(100.,int(qty/200)*100.)
      prevVol=tape[d,j,k-1,4] if k>0 else tape[d-1,j,47,4]
      if b0[4]<=0 or o<=dn[d,j]+.001 or (scenario==4 and lotsell>prevVol*.01):
       delays+=1
      else:
       px=o if scenario!=3 else (b0[0]+b0[1]+b0[2]+b0[3])/400.
       value=lotsell*px;cost=fee(value,1,slip)
       cash+=value-cost;qty-=lotsell;fees+=cost;soldfee+=cost;proc+=value
       if pending==2:
        halves+=1;reduced=True;pending=0
        if details:
         x=logs[entries-1];x[9]=d;x[10]=k;x[11]=px;x[12]=lotsell;x[13]=cost
       else:
        profit=proc-soldfee-buygross-buyfee;wins+=int(profit>0);trades+=1
        if pending==4:failed+=1
        if details:
         x=logs[entries-1];x[14]=d;x[15]=k;x[16]=px;x[17]=lotsell;x[18]=cost;x[19]=profit;x[22]=pending
        j=-1;pending=0
    if j>=0:
     if c>0:
      mark=c;cv+=b0[4];ca+=b0[5]*100.
     if k==47 and cl[d,j]>0:mark=cl[d,j]
     if c>0 and not (scenario==3 and d==startday and k==at):
      top=cash+qty*hi;bottom=cash+qty*lo
      wp=max(wp,top);peak=max(peak,top);dd[w]=min(dd[w],bottom/wp-1);draw=min(draw,bottom/peak-1)
     if hld in (4,5) and refs[hld-4,record]==d*48+k and pending in (0,2):
      pending=4;wait=lag
     if hld>=2 and c>0 and (age>=1 or k==47) and pending in (0,2):
      if c<=stop:pending=3;wait=lag
      elif hld>=3 and c>=buy*1.09:pending=5;wait=lag
      elif hld==6 and age>=1 and k>=2 and c<op and c*cv<ca and reduced:pending=6;wait=lag
      elif hld>=3 and not reduced and qty>=200 and pending==0 and (c>=buy*1.045 or (hld==6 and age>=1 and c<op and c*cv<ca and k>=2)):
       pending=2;wait=lag
      if hld>=3 and k==47 and c>=buy*1.03:stop=max(stop,buy*1.003)
    eq=cash+(qty*mark if j>=0 else 0.)
    wp=max(wp,eq);wc=max(wc,eq);peak=max(peak,eq);draw=min(draw,eq/peak-1)
    dd[w]=min(dd[w],eq/wp-1);cd[w]=min(cd[w],eq/wc-1)
    if dd[w]<=-.035:locked=True
  wr[w]=eq/wk-1;exposure+=1-cash/eq
  if details:
   x=daily[d-l];x[0]=eq;x[1]=cash;x[2]=dd[w];x[3]=cd[w];x[4]=draw;x[5]=locked;x[6]=j
 result=np.array([float(nw),wr.mean(),dd.mean(),cd.mean(),dd.min(),draw,eq/CASH-1,float(trades),wins/max(1,trades),wr.min(),wr.std(),exposure/(h-l),float(attempts),float(denied),float(delays),float(entries-trades),float((dd<-.04).sum()),float((wr>=.018).sum()),float(halves),float(failed),fees,np.median(wr)])
 return result,wr,dd,cd,daily,logs[:entries]
@njit(cache=True,parallel=True)
def sweep(l,h,grid,mode,inp):
 result=np.empty((len(grid),22))
 for z in prange(len(grid)):
  result[z]=run(l,h,grid[z:z+1],mode,False,*inp)[0]
 return result
def grid(m,extended=False):
 # Enter only when a completed five-minute observation is available.
 return np.array(list(itertools.product(range(4),[m],[int(extended)],range(6),range(4),[0,1,3,4,5],range(10),[[0,1,2,3],[0,1,2,6],[0,2,3,4,5]][m],range(len(budgets)))),np.int32)
def describe(v):
 u,m,b,p,q,s,e,r,sz=map(int,v)
 return ' · '.join([hh(times[u]+1),forms[m][p],universes[q],flavors[s],conditions[e],exits[r],f'预算 {budgets[sz]:.0%}'])

