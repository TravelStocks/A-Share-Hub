"""Fifth-minute volume-weighted fills. Single position, annual plan frozen at entry."""
from pathlib import Path
import os,sys,itertools,json,time
work=Path(__file__).resolve().parent
sys.path.insert(0,str(work.parent/'round3'))
from market import *
from numba import njit, prange, set_num_threads
import numba
set_num_threads(min(4,numba.config.NUMBA_NUM_THREADS))
out=work/'build';out.mkdir(exist_ok=True)
dest=work/'result';dest.mkdir(exist_ok=True)
prev=work.parent/'round4/build'
days=dates[offset:];T=len(days);start=int(days.searchsorted('2024'))
week=((days-days[0]).days.to_numpy()+days[0].day_of_week)//7
clock=np.array([0,2,5,14])
sizes=np.array([.30,.50,.70,.85])
names=['moon','bibabu','laiqu']
setups=['同业扩散','大额承接','高位换手','强股分歧','低位首板预备','昨日首板晋级','炸板回流','均线回踩','强行业共振','领涨股回踩','趋势突破','强行业补涨']
ranks=['早盘','尾盘','相对胜出','混合','早晚较弱项']
conditions=['不限','上涨≥45%','上涨<45%','上涨≥55% 且均涨<1.25%','上涨50%至70%','广度改善超5个百分点','沪深300昨收在月线上','涨停≥10且跌停<10','均涨0至1%','上涨≥40%且较昨改善','上涨≥60%','指数在线上且上涨≥45%']
def hh(k):
 t=570+int(k)*5+90*(k>=24)
 return f'{t//60:02d}:{t%60:02d}'
def describe(row):
 u,p,s,g,h,w=map(int,row)
 return ' · '.join([hh(clock[u]+1),setups[p],ranks[s%5]+('且混合分>0.007' if s>=5 else ''),conditions[g],f'预算 {sizes[w]:.0%}','次日 '+hh(h)])
def grid(m):
 return np.array(list(itertools.product(range(4),range(4*m,4*m+4),range(10),range(len(conditions)),[0,1,2,42],range(4))),np.int32)
def universe(mode):
 d=np.load(path/'daily.npz');f=np.load(path/'features.npz')
 fac=d['fac'];ratio=fac[offset:]/fac[offset-1:-1]
 pool=np.load(prev/'pool.npz')
 br,avg,gain,ma,down,up=pool['env'][:,:4].transpose(2,0,1)
 gate=np.stack([br>=0,br>=.45,br<.45,(br>=.55)&(avg<.0125),(br>=.5)&(br<=.7),gain>.05,ma>0,(up>=10)&(down<10),(avg>0)&(avg<.01),(br>=.4)&(gain>0),br>=.6,(ma>0)&(br>=.45)],axis=2)
 sub=prev if mode=='legacy' else work/'rank'/mode if mode in ('full','aligned') else work/'rank'
 leaders=np.load(sub/'learned.npy')[:,:,:,:,0].copy()
 assert leaders.shape==(T,4,12,10)
 lot=np.where(codes.str.startswith('68'),200,100).astype('i')
 return leaders,gate,loadbars(),ratio,lot,d['cl'][offset:],f['up'][offset:],f['down'][offset:],week,clock,sizes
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
def run(l,h,rules,kind,detail,picks,gates,tape,ratio,lot,cl,up,dn,week,times,sizes):
 # 0 committed VWAP, 1 conditional VWAP, 2 double costs of slippage, 3 one-bar delay,
 # 4 OHLC4 conditional, 5 quoted open, 6 lower capacity, 7 committed with legal upper-limit reserve
 slip=.002 if kind==2 else .001
 cap=.005 if kind==6 else .01
 delay=1 if kind==3 else 0
 bound=kind==1 or kind==4
 cash=nav=peak=wk=wp=100000.
 maxdd=qty=mark=0.
 j=entry=-1;exit_at=0;basis=0.;owner=-1;clips=0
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
  u,p,s,e,r,sz=rules[d if len(rules)>1 else 0]
  choice=picks[d,u,p,s] if u>=0 and gates[d,u,e] else -1
  at=times[u]+1+delay if choice>=0 else -1
  if j>=0:
   qty*=ratio[d,j];mark/=ratio[d,j]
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
     j=choice;entry=d;exit_at=r+delay;qty=float(take);mark=fill;owner=d;clips=0
     if detail:
      fills[fid]=np.array([float(d),k,j,0,wanted,take,fill,cost,cash,0,owner])
      fid+=1
    b=tape[d,j,k]
    o=b[0]/100.;high=b[1]/100.;low=b[2]/100.;c=b[3]/100.
    before=cash;risk=qty
    if d>entry and (d>entry+1 or k>=exit_at) and o>dn[d,j]+.001 and b[4]>0:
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
if __name__=='__main__':
 data=universe('legacy')
 q=np.array([[0,2,3,3,0,3]],np.int32)
 old=json.loads((work.parent/'round5/oldstress/summary.json').read_text(encoding='utf8'))
 for i,tag in [(0,'vwap_open'),(1,'vwap_band'),(4,'participation'),(5,'full_open_cap')]:
  trial=stats(run(start,T,q,i,True,*data)[0]);a=old['scenarios'][tag]
  print(tag,trial['count'],trial['ret'],trial['dd'],trial['mdd'],flush=True)
  for t in ['ret','dd','mdd','total','worst','fees','maxBuy','maxSell']:
   assert abs(trial[t]-a[t])<1e-6,(tag,t,trial[t],a[t])
 v=grid(0)
 for n in (500,len(v)):
  tm=time.time()
  b=sweep(start,T,v[:n],0,data)
  print(n,b[:,1].max(),round(time.time()-tm,2),flush=True)
