"""Point-in-time anecdote check. Switch the order only, holding the trigger fixed."""
from export35 import *
import csv
import audit35 as audit
stories=[
 ('moon','2026-08-27',['002886','301591','600183'],'公开帖 · 午休发布'),
 ('bibabu','2025-10-13',['301357','002097'],'盘前并列观察'),
 ('laiqu','2024-01-22',['603083','000070'],'事后回顾 · 账号待核'),
 ('moon','2025-12-29',['300337','600343'],'赛事战报 · 航天'),
 ('moon','2025-12-30',['600343','300136','300102'],'赛事战报 · 航天'),
 ('moon','2025-12-31',['300136','600498'],'赛事战报 · 航天'),
 ('moon','2026-01-05',['300459','300003'],'赛事战报 · 脑机')]
def example():
 from itertools import combinations
 args=inputs();peers=np.load(work/'peers.npy');ans=[]
 def sym(j):return [code(j),str(basic.stock_name.iloc[j])]
 for who,day,tickers,title in stories:
  d=int(ds.searchsorted(day));assert date(d)==day
  w=block[d];a=begins[w];ix,x,g,_,n=vectors(a,args);ids={j:i for i,j in enumerate(ix)}
  for ca,cb in combinations(tickers,2):
   i,j=[int(np.flatnonzero(np.asarray(codes)==v)[0]) for v in (ca,cb)]
   vals=dict(who=who,date=day,name=title,first=date(a-60),last=date(a-1),a=sym(i),b=sym(j),usable=[i in ids,j in ids],size=len(ix),score=None,ranks=[None,None],top=[False,False])
   if i in ids and j in ids:
    score=float(x[ids[i]]@x[ids[j]]);vals['score']=score
    for k,(v,b) in enumerate([(i,j),(j,i)]):
     s=x@x[ids[v]];s[ids[v]]=-np.inf
     rank=int(np.sum(s>s[ids[b]]))+1
     vals['ranks'][k]=rank;vals['top'][k]=bool(b in peers[w,0,v])
     assert vals['top'][k]==(rank<=8)
   ans.append(vals);print(day,ca,cb,vals['ranks'],flush=True)
 return ans
tests=['买原候选','改买带动股','带动股封住则买原候选','只在带动股封住时买原候选','只在带动股未封时买原候选','全部放弃']
def comparison(m,s,ex,rep,details):
 z,x=records();sel=np.load(work/f'sel{m}.npy');rep.model=m
 result={}
 symbols={str(j):[code(j),str(basic.stock_name.iloc[j])] for j in range(len(codes))}
 for method,r in [(0,6),(2,1)]:
  for mode in [1,2]:
   tag=f'g{method}m{mode}'
   row=row35(mode,0,0,r);p,a=fixed35([row[10],1,0,45],sel)
   original=simulate(p,a,s,ex,detail=True);a[:start]=-1
   idx=np.flatnonzero(a>=0);keys=a[idx]
   rows=z[keys];leaders0=x[keys,64 if mode==1 else 74].astype(int)
   assert (leaders0>=0).all() and (leaders0!=rows[:,2]).all()
   alternate=rows.copy();alternate[:,2]=leaders0
   cap=s[5][idx,leaders0];last=s[1][idx,leaders0,rows[:,1],3]*.01
   assert (last>0).all()
   sealed=last>=cap-.001
   vals=result[tag]=dict(n=len(idx),sealed=int(sealed.sum()),choices=[])
   for n,test in enumerate(tests):
    pool=rows.copy()
    change=[np.zeros(len(idx),bool),np.ones(len(idx),bool),~sealed][n] if n<3 else np.zeros(len(idx),bool)
    pool[change]=alternate[change]
    use=[sealed,~sealed,np.zeros(len(idx),bool)][n-3] if n>=3 else np.ones(len(idx),bool)
    take=np.full(T,-1,'i');take[idx[use]]=np.flatnonzero(use)
    engine=list(s);rep.pool=engine[0]=pool
    engine[9]=np.zeros(len(pool),'i1');engine[11]=np.arange(len(pool),dtype='i');engine[12]=pool[:,1,None].astype('i1')
    engine=tuple(engine)
    sim=simulate(p,take,engine,ex,detail=True)
    if not n:np.testing.assert_array_equal(sim[1],original[1])
    picks=[[int(pool[t,1]),int(pool[t,2]),1] if t>=0 else [-1,-1,-1] for t in take[start:]]
    metrics=[metrics26(sim)]+[metrics26(simulate(p,take,engine,ex,k)) for k in list(scenes.values())[1:]+[17,18,19]]
    acc=dict(selected=picks,stats=stat(sim),scenario=metrics,plan=p[start:].tolist(),orders=sim[4].tolist(),daily=sim[3].tolist(),weekly=np.column_stack(sim[1:3]).tolist(),reviews=sim[5].tolist())
    check=audit.verify(acc,rep,codes,symbols);audit.cross_foot(acc,rep,check)
    details[tag+str(n)]=acc
    v=sim[1]-original[1];samples=np.random.default_rng(3519).integers(0,153,(5000,39,1))+np.arange(4)
    vals['choices'].append(dict(signals=int(use.sum()),entries=check['entries'],stats=metrics[0],floor=min(t[0] for t in metrics),ci=np.quantile(v[samples].mean((1,2)),[.025,.975]).tolist(),change=int(change.sum()),first=float(sim[1][:104].mean()),last=float(sim[1][104:].mean())))
   print(names[m],tag,len(idx),vals['sealed'],np.round([v['stats'][0]*100 for v in vals['choices']],3),flush=True)
 return result
if __name__=='__main__':
 main=dict(cases=example(),models={},tests=tests);save(work/'examples.json',main)
 rep=audit.ledger.raw();rep.smoke=False;rep.bars=audit.lru_cache(maxsize=2048)(lambda d,j:rep.tape[d,j].tolist())
 s,ex=engine35();rep.market=np.ascontiguousarray(ex[1][:,:,None]);details={}
 with (pub/'pairs.csv').open('w',encoding='utf-8-sig',newline='') as f:
  out=csv.writer(f);out.writerow(['系统','触发方案','改买方案','触发','带动股封住','改选','信号','开仓','周均','周均回撤','最大回撤','复利收益','清仓','最差周回撤','末52周周均','末52周周均回撤','最低情境周均','差异下界','差异上界'])
  for m,who in enumerate(names):
   data=details[who]={}
   results=main['models'][who]=comparison(m,s,ex,rep,data)
   for tag,row in results.items():
    for test,v in zip(tests,row['choices']):
     out.writerow([people[m],labels35[tag],test,row['n'],row['sealed'],v['change'],v['signals'],v['entries'],*v['stats'],v['floor'],*v['ci']])
 save(pub/'pairs.json',main);save(pub/'pairAccounts.json',details)
