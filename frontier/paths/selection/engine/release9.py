"""Build 17 accounts per strategy from fixed rules, past-only selectors and labeled hindsight examples."""
from liquidity import *
import csv,shutil
labels9=dict(modes,sizing='逐季调门槛与预算',ceiling='扩展网格最高',floor='五种执行保守首位')
liquid=['sizing','ceiling','floor']
def fulltrace(m,plan,desc=None):
 return [dict(start=asday(h),end=asday(end-1),description=desc if desc else label(m,plan[h]),rule=plan[h].tolist()) for h,end in zip(qs[4:-1],qs[5:])]
def data9(m):
 key=names[m];a=pickdata(m)
 values=opening_paths(m)
 plans={t:(v,trace or fulltrace(m,v),a) for t,(v,trace) in values.items()}
 review,v,history,b=analyze(m)
 plans['sizing']=(v,history,b)
 for t,k in [('ceiling','best'),('floor','robust')]:
  i,w=divmod(review[k]['index'],len(amounts))
  v=np.tile(np.array([i,anchor(m)[2],w],np.int32),(T,1))
  plans[t]=v,fulltrace(m,v,review[k]['description']),b
 assert set(plans)==set(labels9)
 return plans,review
def summarize():
 envFull=np.load(out/'state.npz')['env'][:,0,:4]
 marketMask=gate()
 rng=np.random.default_rng(9307)
 indices=((rng.integers(0,156,(20000,39,1))+np.arange(4))%156).reshape(-1,156)
 def interval(v):return np.quantile(v[indices].mean(axis=1),[.025,.975]).tolist()
 training={k:get(build/(k+'-train.json')) for k in modules}
 report=dict(days=[asday(d) for d in range(start,T)],modes=labels9,fixed=fixed,models={},training=training,screenNames=screens,
     environment=np.round(np.load(out/'state.npz')['env'][start:,0,:4],7).tolist())
 random=get(release/'random.json')
 cap=np.load(build/'capital.npz');peer=np.load(build/'peer.npz')
 def col(z,k):return z['x'][:,z['names'].tolist().index(k)]
 def finite(x,d=5):return None if not np.isfinite(x) else round(float(x),d)
 capPct=col(cap,'capPct');size=col(cap,'floatLog');sect=col(peer,'industry_ret_pct');link=col(peer,'linked_ret_gap')
 for m,key in enumerate(names):
  plans,rev=data9(m)
  baseline=random['models'][key]['common']
  people={}
  report['models'][key]=dict(accounts=people,liquidity=rev,post=after_analysis(m),patterns=titles[m*4:m*4+4])
  rows,ids,v,_,cash=scores(m)
  fields=read()[2][rows];edges=np.searchsorted(ids[:,0],np.arange(T+1))
  counts=np.load(build/(key+'-count.npy'))
  allcandidates={};facts=[{} for d in range(start,T)]
  funding=np.zeros((len(yuan),T),int)
  for d in range(start,T):
   l,h=edges[d:d+2];flag=(ids[l:h,3]>>(4*m))&15
   ix=np.flatnonzero(flag if anchor(m)[0] else flag&1)+l
   for j,th in enumerate(yuan):funding[j,d]=int((cash[ix]>=th/1e4).sum())
  first=np.full((len(labels9),T-start),-1,int)
  for n,(tag,(cfg,trace,a)) in enumerate(plans.items()):
   tagid=key+'-'+tag
   def file(s):return release/(tagid+'-'+s+'.csv')
   x,wr,dd,daily,fills=run(start,T,cfg,0,True,*a)
   assert len(daily)==723 and len(wr)==156 and abs(x[5]-np.prod(1+wr)+1)<1.e-8
   assert np.min(daily[:,1])>=0 and max(x[16:18])<=.0100000001
   if tag=='prior':prior=wr.copy()
   stress={name:stats(run(start,T,cfg,k,False,*a)[0]) for k,name in [(1,'band'),(2,'cost'),(3,'delay'),(6,'small'),(7,'reserve')]}
   if tag in ['reference','prior']:
    r=random['models'][key]['post' if tag=='reference' else 'common']['original']
    assert np.allclose(x,[r[k] for k in metrics],atol=1.e-9,rtol=1.e-8)
   if tag in ['ceiling','floor']:
    r=rev['best' if tag=='ceiling' else 'robust']['results'][0]
    assert np.allclose(x,[r[k] for k in metrics],atol=1.e-9,rtol=1.e-8)
   picks,aids=a[:2]
   for h,end,q in zip(qs[4:-1],qs[5:],trace):
    assert q['start']==asday(h) and q['end']==asday(end-1) and q.get('lastTrain','')<q['start'] and (cfg[h:end]==q['rule']).all()
    if tag in liquid:
     q['budget']=float(amounts[q['rule'][2]]) if q['rule'][0]>=0 else 0
    else:q['budget']=float(sizes[q['rule'][2]]) if q['rule'][0]>=0 else 0
   events=[];buys=set();sells={}
   for d,k,j,side,want,taken,px,fee,left,why,owned in fills:
    d,k,j,owned=map(int,(d,k,j,owned));token,exitcode,budget=cfg[owned]
    candidate=picks[token,owned]
    assert aids[candidate,1]==0 and aids[candidate,0]==owned and aids[candidate,2]==j
    if not side:
     assert d==owned and k==1 and d not in buys
     buys.add(d)
    else:
     assert d>owned
     sells[d]=k
    q=trace[np.searchsorted(qs[4:],owned,side='right')-1]
    due=sales[exitcode if exitcode<4 else int(a[-1][candidate])]
    events.append([asday(d)+' '+stamp(k),str(codes[j]),'S' if side else 'B',want,taken,px,fee,left,['开仓','分批','清仓'][int(why)],q['description'],due])
   df=pd.DataFrame(events,columns='time code side requested qty price fee cash reason entryrule due'.split())
   df.to_csv(file('fills'),encoding='utf-8-sig',index=False)
   symbols=[];reason=[];pool=[]
   for d in range(start,T):
    token=cfg[d,0];row=d-start;date=asday(d)
    if token<0:
     symbols.append('');reason.append('本季暂停');pool.append(0);continue
    ix=picks[token,d]
    if tag in liquid:
     trend,lo,hi,amt=filters9[token];br,avg,_,ma=envFull[d]
     ok=(not trend or ma>0) and br>=lo/100 and (hi is None or avg<hi/100)
     eligibleCount=int(funding[yuan.index(amt),d])
    else:
     p,f,e,g=book[token];eligibleCount=int(counts[p,g,d]);ok=marketMask[d,e]
    if ix<0:
     symbols.append('');reason.append('无合格候选' if ok else '环境未过');pool.append(eligibleCount);continue
    index=np.searchsorted(rows,ix);day,u,j,flags=ids[index]
    assert rows[index]==ix and day==d and u==0 and eligibleCount>=1
    first[n,row]=int(j)
    code=str(codes[j]);pool.append(eligibleCount)
    symbols.append(code)
    allcandidates[code]=str(basic.stock_name.iloc[j])
    if code not in facts[row]:
     facts[row][code]=[int((flags>>(4*m))&15),finite(cash[index],4),finite(fields[index,2]),finite(np.exp(size[index]),2),finite(capPct[index]),finite(sect[index]),finite(link[index])]
    if d in buys:state='开仓'
    elif row and daily[row-1,3]>=0 and sells.get(d,48)>=1:state='原仓未清'
    elif (row and weeks[d]==weeks[d-1] and daily[row-1,4]) or daily[row,4]:state='周内暂停'
    else:state='未满足成交约束'
    reason.append(state)
   assert len(buys)==reason.count('开仓')
   pd.DataFrame(dict(date=report['days'],nav=daily[:,0],cash=daily[:,1],dd=daily[:,2],holding=[str(codes[int(j)]) if j>=0 else '' for j in daily[:,3]],paused=daily[:,4].astype(int),selected=symbols,status=reason,eligible=pool)).to_csv(file('daily'),index=False,encoding='utf-8-sig')
   annual=[];previous=100000
   for yr in (2024,2025,2026):
    end=daily[ds.searchsorted(str(yr+1))-start-1,0]
    annual.append(end/previous-1);previous=end
   percentile=None
   if tag in fixed+['reference','rankOnly']:
    r=random['models'][key]['post' if tag=='reference' else 'common']
    randoms=np.array(r['returns'])
    percentile=float(((randoms<x[1]).sum()+.5*(randoms==x[1]).sum())/len(randoms))
   people[tag]=dict(stats=stats(x),stress=stress,weekly=np.column_stack((wr,dd)).tolist(),quarters=trace,annual=annual,entries=len(buys),candidates=sum(bool(v) for v in symbols),percentile=percentile,interval=interval(wr),delta=interval(wr-prior),drop2=float((wr.sum()-np.sort(wr)[-2:].sum())/156))
   print(tagid,np.round(x[[1,2,4,5]]*100,3),len(buys),flush=True)
  assert np.all((first[:len(fixed)]>=0)==(first[0]>=0))
  consensus=[[str(codes[j]) if j>=0 else '' for j in v] for v in first[:len(fixed)].T]
  write(release/(key+'-facts.json'),dict(names=allcandidates,quotes=facts,first=consensus))
 write(release/'report.json',report)
if __name__=='__main__':summarize()
