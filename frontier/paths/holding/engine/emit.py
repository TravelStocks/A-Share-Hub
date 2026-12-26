"""Release all accounts, plus matched-week uncertainty and controlled comparisons."""
from policies import *
import shutil
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def package():
 training=load(build8/'training.json')
 rng=np.random.default_rng(8864)
 idx=((rng.integers(0,156,(20000,39,1))+np.arange(4))%156).reshape(-1,156)
 def interval(v):return np.quantile(v[idx].mean(axis=1),[.025,.975]).tolist()
 report=dict(training=training,days=[asday(d) for d in range(start,T)],variants=variants,models={})
 for m,key in enumerate(names):
  a=data(m);picks,ids=a[:2];due=a[-1]
  account={}
  report['models'][key]=dict(post=retrospective(m),accounts=account)
  for label,(config,trace) in ruleset(m).items():
   labelid=key+'-'+label
   def file(s):return public/(labelid+'-'+s+'.csv')
   raw,wr,dd,daily,fills=run(start,T,config,0,True,*a)
   if label=='prior':paired=wr.copy()
   assert len(wr)==156 and len(daily)==723 and abs(np.prod(1+wr)-1-raw[5])<1.e-9
   assert raw[16]<=.0100000001 and raw[17]<=.0100000001
   assert daily[:,1].min()>=-1.e-9
   for h,end,q in zip(qs[4:-1],qs[5:],trace):
    assert q['last']<q['first']==asday(h) and (config[h:end]==q['rule']).all()
   stress={name:stats(run(start,T,config,k,False,*a)[0]) for k,name in [(1,'band'),(2,'cost'),(3,'delay'),(6,'small'),(7,'reserve')]}
   annual=[];before=100000
   for yr in (2024,2025,2026):
    now=daily[ds.searchsorted(str(yr+1))-1-start,0]
    annual.append(now/before-1);before=now
   counts=np.zeros(4,int)
   rows=[]
   for d,k,j,s,want,qty,price,fee,cash,reason,owner in fills:
    d,k,j,owner=map(int,(d,k,j,owner))
    t,r,w=config[owner];ix=picks[t,owner];event=ids[ix]
    assert event[0]==owner and event[2]==j
    if r<6:
     n=r if r<4 else due[ix]
     maturity=sales[n]
     if not s:counts[n]+=1
    else:maturity=sales[r]
    q=trace[np.searchsorted(qs[4:],owner,side='right')-1]
    if not s:assert owner==d and k==clock[event[1]]+1
    else:assert d>owner
    rows.append([asday(d)+' '+stamp(k),str(codes[j]),'S' if s else 'B',want,qty,price,fee,cash,['开仓','分批','清仓'][int(reason)],q['description'],maturity])
   pd.DataFrame(rows,columns='time code side requested qty price fee cash reason entryrule due'.split()).to_csv(file('fills'),encoding='utf-8-sig',index=False)
   symbols=[]
   for d in range(start,T):
    t=config[d,0]
    ix=picks[t,d] if t>=0 else -1
    symbols.append(str(codes[ids[ix,2]]) if ix>=0 else '')
   if label=='prior':original=symbols.copy()
   if label in frozen or label=='rolling':assert symbols==original
   pd.DataFrame(dict(date=report['days'],nav=daily[:,0],cash=daily[:,1],dd=daily[:,2],holding=[str(codes[int(j)]) if j>=0 else '' for j in daily[:,3]],paused=daily[:,4].astype(int),selected=symbols)).to_csv(file('daily'),index=False)
   pd.DataFrame(dict(monday=pd.date_range('2024-01-01',periods=156,freq='7D'),ret=wr,dd=dd)).to_csv(file('weeks'),index=False)
   account[label]=dict(stats=stats(raw),stress=stress,annual=annual,quarters=trace,drop2=float((wr.sum()-np.sort(wr)[-2:].sum())/156),interval=interval(wr),difference=interval(wr-paired),planned=counts.tolist(),candidates=sum(bool(s) for s in symbols))
   print(key,label,*np.round(raw[[1,2,4,5]]*100,3),int(raw[6]),int(raw[11]),flush=True)
 write(public/'pack.json',report)
if __name__=='__main__':package()
