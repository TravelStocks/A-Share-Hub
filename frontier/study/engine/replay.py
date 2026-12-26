from pool import *
from functools import lru_cache
import itertools,hashlib
from numba import njit,prange,set_num_threads
set_num_threads(min(6, __import__('numba').config.NUMBA_NUM_THREADS))
ds=dates[offset:];start=ds.searchsorted('2024-01-01');T=len(ds)
weeks=((ds-ds[0]).days.to_numpy()+ds[0].day_of_week)//7
# target, name count, weekly stop. Exits 42 and above allow winners to run.
sizes=np.array([[.4,1,.025],[.8,1,.035],[.8,2,.035],[.9,3,.04]])
holds=[0,1,6,21,42,49]
gates=['全时','上涨占比 ≥ 45%','上涨占比 < 45%','较昨改善 5 个百分点','指数站上月线','跌停少且有涨停']
NAMES='weeks ret dd worst mdd total count win loss sd exposure denied delayed open best reaches breaches'.split()
def stat(m):
 return {k:int(v) if k in 'weeks count denied delayed open reaches breaches'.split() else float(v) for k,v in zip(NAMES,m)}
def hh(k):
 m=570+int(k)*5+(90 if k>=24 else 0)
 return f'{m//60:02d}:{m%60:02d}'
def title(r):
 u,p,f,e,h,s=map(int,r)
 return ' · '.join([hh(times[u]+1),patterns[p//4][p%4],ranks[f],gates[e],hh(holds[h]) if h<=4 else '最长三日',f'预算{sizes[s,0]:.0%}，每日尝试{int(sizes[s,1])}只'])
@lru_cache(None)
def inputs():
 x=dict(np.load(path/'daily.npz'));f=dict(np.load(path/'features.npz'))
 ratio=x['fac'][offset:]/x['fac'][offset-1:-1]
 board=np.where(np.array(codes.str.startswith('68')),200,100).astype('i')
 z=np.load(out/'pool.npz');p=z['picks'];e=z['env']
 gate=np.stack([e[:,:,0]>=0,e[:,:,0]>=.45,e[:,:,0]<.45,e[:,:,2]>=.05,e[:,:,3]>=0,(e[:,:,4]<20)&(e[:,:,5]>=10)],axis=2)
 return p,gate,loadbars(),ratio,board,x['cl'][offset:],f['up'][offset:],f['down'][offset:],x['groups'][offset-1:-1],weeks,np.array(times),np.array(holds),sizes
@njit(cache=True)
def fee(a,sell,slip):
 return max(5.,a*.0003)+a*(.00001+slip+sell*.0005)
@njit(cache=True)
def run(lo,hi,variant,slip,delay,strict,detail,picks,gate,tape,ratio,lot,cl,up,dn,group,week,times,holds,sizes):
 assert len(variant)==1 or len(variant)>=hi
 CASH=100000.;cash=CASH;eq=CASH;wp=CASH;ws=CASH;peak=CASH;draw=0.;locked=False
 n=hi-lo;w0=week[lo];nw=week[hi-1]-w0+1
 wr=np.zeros(nw);wd=np.zeros(nw)
 track=np.zeros((n if detail else 1,6));logs=np.zeros((n*3 if detail else 1,16))
 slots=8;pos=np.full(slots,-1,np.int32);entry=np.zeros(slots);qty=np.zeros(slots);begin=np.zeros(slots,np.int32);price=np.zeros(slots);high=np.zeros(slots)
 todo=np.zeros(slots,np.int32);rule=np.zeros(slots,np.int32);link=np.zeros(slots,np.int32)
 total=0;wins=0;done=0;exposure=0.;denied=0;blocked=0
 for d in range(lo,hi):
  r=variant[d if len(variant)>1 else 0];u=r[0];p=r[1];f=r[2];s=r[5]
  limit=int(sizes[s,1]);entrybar=times[u]+1+delay if u>=0 and gate[d,u,r[3]] and picks[d,u,p,f,0]>=0 else -1
  w=week[d]-w0
  if d==lo or week[d]!=week[d-1]:wp=eq;ws=eq;locked=False
  val=eq-cash
  if done<total or entrybar>=0:
   if done<total:
    for a in range(slots):
     j=pos[a]
     if j>=0:
      q=ratio[d,j];entry[a]/=q;qty[a]*=q;price[a]/=q;high[a]/=q
   for k in range(48):
    if done==total:
     if entrybar<k or locked:break
     if k<entrybar:continue
    if k==entrybar and not locked:
     room=min(eq*sizes[s,0]-val,cash-6)
     for i in range(limit):
      j=picks[d,u,p,f,i]
      if j<0:break
      a=-1;duplicate=False
      for b in range(slots):
       t=pos[b]
       if t<0:a=b
       elif t==j or group[d,t]==group[d,j]:duplicate=True
      sig=tape[d,j,times[u]];cap=sig[3]*.0101
      budget=min(eq*sizes[s,0]/limit,room,cash-6)
      shares=int(min(budget/(cap*(1.00031+slip)),sig[4]*(.005 if strict else .01))/100)*100
      bar=tape[d,j,k];o=bar[0]/100.;paid=shares*o;cost=fee(paid,0,slip)
      if not duplicate and a>=0 and shares>=lot[j] and dn[d,j]+.001<o<up[d,j]-.001 and sig[3]*.0099<=o+1e-7 and o<=cap+1e-7 and bar[4]>0 and paid+cost<=cash:
       pos[a]=j;qty[a]=shares;entry[a]=price[a]=high[a]=o;begin[a]=d;todo[a]=0;rule[a]=holds[r[4]];link[a]=total;cash-=paid+cost;room-=paid+cost
       if detail:
        l=logs[total];l[0]=d;l[1]=k;l[2]=j;l[3]=sig[3]/100.;l[4]=o;l[5]=shares;l[6]=paid/eq;l[7]=cost;l[8]=-1;l[15]=eq
       total+=1
      else:denied+=1
    val=0.
    for a in range(slots):
     j=pos[a]
     if j<0:continue
     b=tape[d,j,k];o=b[0]/100.;c=b[3]/100.;age=d-begin[a];h=rule[a]
     if age>0 and todo[a]==0 and ((h<48 and (age>1 or k>=h+delay)) or (h==49 and age>=3 and k>=42+delay)):todo[a]=1
     if todo[a]>1:todo[a]-=1
     elif todo[a]==1:
      if o>dn[d,j]+.001 and b[4]>0 and (not strict or qty[a]<=(tape[d,j,k-1,4] if k else tape[d-1,j,47,4])*.01):
       value=qty[a]*o;sellfee=fee(value,1,slip);cash+=value-sellfee
       paid=qty[a]*entry[a];profit=value-sellfee-paid-fee(paid,0,slip)
       if detail:
        l=logs[link[a]];l[8]=d;l[9]=k;l[10]=o;l[11]=sellfee;l[12]=profit;l[13]=profit/(paid+fee(paid,0,slip));l[14]=qty[a]
       wins+=int(profit>0);done+=1;pos[a]=-1;todo[a]=0;continue
      blocked+=1
     if c>0:price[a]=c;high[a]=max(high[a],c)
     if k==47 and cl[d,j]>0:price[a]=cl[d,j]
     if h>=6 and c>0 and (age>0 or k==47) and not todo[a] and (c<=entry[a]*.965 or (high[a]>=entry[a]*1.04 and c<=high[a]*.975) or (h==49 and age>=1 and k>=5 and c<entry[a])):todo[a]=1+delay
     val+=price[a]*qty[a]
    eq=cash+val;wp=max(wp,eq);peak=max(peak,eq);draw=min(draw,eq/peak-1)
    wd[w]=min(wd[w],eq/wp-1)
    if wd[w]<=-sizes[s,2]:locked=True
  wr[w]=eq/ws-1;exposure+=val/eq
  if detail:
   a=track[d-lo];a[0]=eq;a[1]=eq/peak-1;a[2]=wd[w];a[3]=cash;a[4]=val/eq;a[5]=locked
 metrics=np.array([float(nw),wr.mean(),wd.mean(),wd.min(),draw,eq/CASH-1,float(done),wins/max(1,done),wr.min(),wr.std(),exposure/n,float(denied),float(blocked),float(total-done),wr.max(),float((wr>=.018).sum()),float((wd<-.04).sum())])
 return metrics,wr,wd,track,logs[:total]
@njit(cache=True,parallel=True)
def sweep(lo,hi,variants,slip,delay,strict,data):
 ans=np.empty((len(variants),17))
 for i in prange(len(variants)):
  ans[i]=run(lo,hi,variants[i:i+1],slip,delay,strict,False,*data)[0]
 return ans
def variants(m):
 return np.array(list(itertools.product(range(len(times)),range(m*4,m*4+4),range(len(ranks)),range(len(gates)),range(len(holds)),range(len(sizes)))),np.int32)
def score(a):
 return a[:,1]+.06*a[:,2]+.014*a[:,4]-.022*a[:,9]+.008*a[:,8]
def fit(m):
 v=variants(m);t=time.time()
 # Two non-overlapping warm-up years. Each starts in cash.
 a,b=[sweep(l,h,v,.001,0,False,inputs()) for l,h in [(0,ds.searchsorted('2023-01-01')),(ds.searchsorted('2023-01-01'),start)]]
 ok=(a[:,6]>=30)&(b[:,6]>=30)&(a[:,2]>=-.04)&(b[:,2]>=-.04)
 grade=.5*np.minimum(score(a),score(b))+.25*(score(a)+score(b))
 grade[~ok]=-np.inf
 assert ok.any()
 best=np.argsort(-grade,kind='stable')
 np.savez(out/(masters[m]+'-fit'),a=a,b=b,grade=grade,v=v,order=best)
 sel=v[best[0]];ix=int(best[0])
 print(m,'pre',len(v),sum(ok),title(sel),np.round(a[ix,:5],5),np.round(b[ix,:5],5),round(time.time()-t,1),flush=True)
 return {'index':ix,'rule':sel.tolist(),'description':title(sel),'year22':stat(a[ix]),'year23':stat(b[ix]),'sha256':hashlib.sha256((out/(masters[m]+'-fit.npz')).read_bytes()).hexdigest()}
def evaluate(m):
 fit=np.load(out/(masters[m]+'-fit.npz'))
 v=fit['v'];t=time.time()
 a=sweep(start,T,v,.001,0,False,inputs())
 np.save(out/(masters[m]+'-eval'),a)
 sel=fit['order'][0]
 strong=np.argmax(np.where((a[:,2]>=-.04)&(a[:,6]>=90),a[:,1],-100))
 print(m,'eval',title(v[sel]),np.round(a[sel,:7],5),'best historical',title(v[strong]),np.round(a[strong,:7],5),'passes',sum((a[:,1]>=.018)&(a[:,2]>=-.04)),round(time.time()-t,1),flush=True)
if __name__=='__main__':
 frozen={key:fit(m) for m,key in enumerate(masters)}
 (out/'frozen.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=2),encoding='utf-8')
 for m in range(3):evaluate(m)
