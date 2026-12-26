"""Generate derived account and weekly reports, plus forward and same-rule timing controls."""
from quarters import *
from copy import deepcopy
def dump(item):return json.dumps(item,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def controls(m):
 key=names[m];trace=json.loads((out/(key+'-trace.json')).read_text(encoding='utf8'));book=dict(np.load(out/(key+'-plans.npz')))
 # Re-use all parameters of the frozen 09:35 rule, changing only the observation window.
 v=book['fixed'].copy();t=deepcopy(trace['fixed'])
 for row,l,h in zip(t,datesq[:-1],datesq[1:]):
  if row['index']<0:continue
  a,r,w=map(int,row['rule']);p,s,win,e=entries[a];assert win==0 and p<5
  a2=a+5*len(gates)
  assert list(entries[a2])==[p,s,5,e]
  rule=np.array([a2,r,w],np.int32)
  v[l:h]=rule
  row['source']=row['index'];row['index']=int(np.flatnonzero(np.all(grid==rule,axis=1))[0])
  row['description']=description(m,rule);row['rule']=rule.tolist()
  for field in ('quality','trainingRet','trainingDD'):row.pop(field)
  f=data(m)[0]
  use=f[a,l:h]>=0
  assert np.array_equal(f[a,l:h][use],f[a2,l:h][use])
 book['extend']=v;trace['extend']=t
 import stability
 extra,choices=stability.book(m)
 trace.update(extra);book.update(choices)
 return trace,book
def controls_post(m):
 key=names[m];a=[np.load(out/(key+'-post'+str(k)+'.npy')) for k in range(4)]
 good=[(x[:,6]>=72)&(x[:,2]>=-.04) for x in a]
 def summary(idx):return dict(index=int(idx),description=description(m,grid[idx]),outcomes=[stats(x[idx]) for x in a])
 i=int(np.argmax(np.where(good[0],a[0][:,1],-np.inf)))
 ok=np.all(good,axis=0)
 both=int(np.argmax(np.where(ok,np.min([x[:,1] for x in a],axis=0),-np.inf)))
 return dict(tested=len(grid),passed=[int(np.sum((x[:,1]>=.018)&(x[:,2]>=-.04))) for x in a],eligible=int(good[0].sum()),robustEligible=int(ok.sum()),best=summary(i),robust=summary(both))
def one(m,label,plan,log,a,env,ranked,z):
 key=names[m];bname=key+'-'+label
 raw,wr,dd,mark,fills=run(start,T,plan,0,True,*a)
 assert len(wr)==156 and len(mark)==723 and np.isclose(np.prod(1+wr)-1,raw[5])
 assert np.min(mark[:,1])>=0
 assert raw[16]<=.0100000001 and raw[17]<=.0100000001
 for row,l,h in zip(log,datesq[:-1],datesq[1:]):
  assert row['last']<row['first']==str(ds[l].date()) and (plan[l:h]==row.get('rule',[-1,-1,-1])).all()
  if row['index']>=0:assert grid[row['index']].tolist()==row['rule']
 checks={name:stats(run(start,T,plan,k,False,*a)[0]) for k,name in [(1,'band'),(2,'cost'),(3,'delay'),(6,'small'),(7,'reserve')]}
 rows=[];compact=[];bucket=np.zeros((156,4),int)
 seen=set();extra=0;after=0;signals=0
 for d in range(start,T):
  t=plan[d,0]
  if t<0:continue
  n=a[0][t,d]
  if n<0:continue
  signals+=1
  u=a[1][n,1]
  if u>0:extra+=1
  w=weeks[d]-weeks[start];bucket[w,0]+=1
  pat,s,period,e=entries[t]
  earlier,later=windows[period];assert earlier<=u<=later
  assert z[d,u,e] and ranked[d,u,m,pat,s]==n
  assert not np.any(z[d,earlier:u,e] & (ranked[d,earlier:u,m,pat,s]>=0))
 def date(d):return str(ds[d].date())
 for d,k,j,side,wanted,done,price,cost,cash,why,owner in fills:
  d,k,j,owner=map(int,(d,k,j,owner))
  n=a[0][plan[owner,0],owner];day,u,security,flags=map(int,a[1][n]);signal=int(clock[u]);at=stamp(k)
  assert day==owner and security==j and done/a[2][d,j,k,4]<=.010000001
  if m:assert not codes[j].startswith(('68','30'))
  code=str(codes[j]);wk=int(weeks[d]-weeks[start]);reason=['开仓','分批','清仓'][int(why)]
  desc=description(m,plan[owner])
  p,s,wnd,e=entries[plan[owner,0]]
  patterns=[i for i in range(4) if flags&(1<<(m*4+i))]
  assert patterns and (p>=4 or p in patterns)
  if p<4:patterns=[int(p)]
  if p==5:
   before=a[1][(a[1][:,0]==owner)&(a[1][:,1]==u-1)&(a[1][:,2]==j)]
   patterns=[i for i in patterns if len(before)==1 and before[0,3]&(1<<(m*4+i))]
   assert patterns
  gross=done*price
  if side:
   assert d>owner
   pnl+=gross-cost
   bucket[wk,3]+=int(why==2)
  else:
   assert day==d and signal+1==k and d not in seen
   seen.add(d);pnl=-gross-cost
   if u>0:after+=1
   bucket[wk,1]+=1;bucket[wk,2]+=int(u>0)
  compact.append(dict(week=wk,date=date(d),time=at,code=code,name=str(basic.stock_name.iloc[j]),action=reason,origin=date(owner),
    setup=patterns,qty=round(done,4),price=round(price,5),fee=round(cost,2),net=round(pnl,2) if why==2 else None,
    signal=round(a[2][owner,j,signal,3]/100.,2),breadth=round(float(env[owner,u,0]),5),share=round(done/a[2][d,j,k,4],7)))
  rows.append([date(d)+' '+at,code,'S' if side else 'B',wanted,done,price,cost,cash,reason,desc])
 pd.DataFrame(rows,columns='time code side requested qty price fee cash reason entryrule'.split()).to_csv(dest/(bname+'-fills.csv'),encoding='utf-8-sig',index=False)
 pd.DataFrame(dict(date=ds[start:],nav=mark[:,0],cash=mark[:,1],dd=mark[:,2],holding=[codes[int(j)] if j>=0 else '' for j in mark[:,3]],paused=mark[:,4].astype(int))).to_csv(dest/(bname+'-daily.csv'),index=False)
 pd.DataFrame(dict(monday=pd.date_range('2024-01-01',periods=156,freq='7D'),ret=wr,dd=dd,signals=bucket[:,0],entered=bucket[:,1],later=bucket[:,2],closed=bucket[:,3])).to_csv(dest/(bname+'-weeks.csv'),index=False)
 save(dest/(bname+'.json'),dict(id=bname,orders=compact,quarters=log,weeks=[[round(float(ret),9),round(float(deep),9),*v.tolist()] for ret,deep,v in zip(wr,dd,bucket)]))
 summary=stats(raw);annual=[];last=1.e5
 for yr in [2024,2025,2026]:
  cur=mark[int(ds.searchsorted(str(yr+1)))-start-1,0]
  annual.append(cur/last-1);last=cur
 print(bname,[round(q*100,3) for q in [summary['ret'],summary['dd'],summary['mdd'],checks['delay']['ret']]],len(seen),after,flush=True)
 return dict(summary=summary,stress=checks,signals=signals,lateSignals=extra,entries=len(seen),later=after,annual=annual,
             median=float(np.median(wr)),dropTwo=float((wr.sum()-np.sort(wr)[-2:].sum())/len(wr)),active=int((wr!=0).sum()))
def main():
 ranked=np.load(out/'ranked.npy');state=np.load(out/'state.npz');env=state['env'];z=env_gates(env)
 result=dict(models={},training=json.loads((out/'train.json').read_text(encoding='utf8')),dates=[str(x.date()) for x in ds[start:]])
 for m,key in enumerate(names):
  trace,book=controls(m);a=data(m)
  cases={k:one(m,k,v,trace[k],a,env,ranked,z) for k,v in book.items()}
  raw=state['count'][start:,:,4*m:4*m+4]
  result['models'][key]=dict(cases=cases,post=controls_post(m),patterns=books[m].TITLES,notes=books[m].NOTES,
    counts=raw.sum(axis=(0,1)).tolist(),dayCoverage=(raw>0).any(axis=1).sum(axis=0).tolist())
 save(dest/'report.json',result)
if __name__=='__main__':main()
