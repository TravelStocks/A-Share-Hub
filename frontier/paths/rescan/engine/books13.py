"""Picks at a given time can only use the matching or earlier snapshot."""
from research import *
from functools import lru_cache
from baseline import bands
V=[stamp(k+1) for k in clock]
windows=[[i] for i in range(12)]+[list(range(1,5)),list(range(2,9)),list(range(5,11)),[9,10,11],[5,6,7,8],[0,2,4,6,8,10]]
times=[V[a[0]] if len(a)==1 else '、'.join(V[i] for i in a)+'中首次满足' for a in windows]
liquidity=['累计≥1200万','累计≥1200万且首根≥1200万','当根≥1200万']
climate=['上涨≥55%且均涨<1.25%','上涨≥55%且均涨<2%','沪深300昨收高于20日线且上涨≥45%','上涨≥45%且比首根多≥5个百分点','上涨≥50%且昨日封板组平均涨幅>0','上涨≥60%且均涨<1.25%']
rank=['四期限折算最高分','次早分','第4日下午分','两种买入时点较弱值的加权预测','四期限均分','形态内规则评分']
exits=['四期限预测择期','次日09:30','次日14:30','第4日14:30','当日收盘价高于买价则第4日14:30，否则次日14:30','第3日14:30','当日封板则第4日14:30，否则次日09:30','第2日14:30']
policies=np.vstack([prev11.clock(0)[:5],np.array([[1,138,138,0],[2,0,186,0],[1,90,90,0]],dtype='i')])
def describe(m,rule):
 p,s,b,r,w=rule
 if p<0:return dict(description='无规则达到历史门槛，本季不开仓',weight=0.,scan='暂停')
 pattern,f,c,a,u=grid[p] if p<len(grid) else (4,0,0,0,0 if p==len(grid) else 6)
 pat=old.titles[4*m+pattern] if pattern<4 else '四种形态合并'
 when=times[u]
 if s:when+='锁股，'+V[s]+'等原票'
 if p>=len(grid):when+='，限两时点均有候选日'
 fields=[pat,liquidity[f],climate[c],rank[a],when,'开价偏离≤'+('%g'%(100*bands[b]))+'%',exits[r],f'预算{weights[w]:.0%}']
 return dict(pattern=pat,amount=liquidity[f],climate=climate[c],rank=rank[a],scan=when,limit=fields[5],exit=exits[r],description=' · '.join(fields),weight=float(weights[w]))
grid=list(itertools.product(range(5),range(3),range(len(climate)),range(len(rank)),range(len(windows))))
def pool(u):return grid.index((4,0,0,0,u))
@njit(cache=True)
def rankfast(edges,ids,rule_scores,signals,first_ok,now_ok,m,initial):
 n=len(edges)-1
 picks=np.full((5,3,6,n),-1,'i')
 for z in range(initial*12,n):
  best=np.full((5,3,6),-np.inf)
  for ix in range(edges[z],edges[z+1]):
   mask=(ids[ix,3]>>(m*4))&15
   if not mask:continue
   allscore=-np.inf
   for a in range(4):
    if mask&(1<<a):allscore=max(allscore,rule_scores[ix,m*4+a])
   for a in range(5):
    if a<4 and not mask&(1<<a):continue
    for f in range(3):
     if f==1 and not first_ok[ix] or f==2 and not now_ok[ix]:continue
     for b in range(6):
      val=signals[ix,b] if b<5 else allscore if a==4 else rule_scores[ix,m*4+a]
      if val>best[a,f,b]:
       best[a,f,b]=val;picks[a,f,b,z]=ix
 return picks
def generate():
 ids,rule_scores,x=read();d,u,j,_=ids.T
 env=np.load(old.out/'state.npz')['env'];br,avg,ch,index,down,up,premium,dispersion,seal,repair=env.transpose(2,0,1)
 allow=np.stack([(br>=.55)&(avg<.0125),(br>=.55)&(avg<.02),(index>0)&(br>=.45),(br>=.45)&(repair>=.05),(br>=.50)&(premium>0),(br>=.60)&(avg<.0125)])
 y=np.load(work/'scores13.npy');rel=y[:,:4]/[1,1.35,2,3.5]
 signals=np.column_stack([rel.max(axis=1),y[:,0],y[:,3],y[:,4],y[:,:4].mean(axis=1)])
 due=np.where(d>=qs[0],rel.argmax(axis=1),-1).astype('i1');np.save(work/'due13',due)
 edges=np.searchsorted(d*12+u,np.arange(T*12+1))
 tape=old.loadbars();first_ok=tape[d,j,0,5]>=120000;now_ok=tape[d,j,clock[u],5]>=120000
 print('context',first_ok.sum(),now_ok.sum(),flush=True)
 for m,key in enumerate(names):
  best=rankfast(edges,ids,rule_scores,signals,first_ok,now_ok,m,qs[0]).reshape(5,3,6,T,12)
  picks=np.full((len(grid)+2,T),-1,'i')
  by=np.arange(T)
  for i,(a,f,c,r,s) in enumerate(grid):
   # Earliest passing slot is locked even if that order will fail.
   for k in windows[s]:
    live=(picks[i]<0)&allow[c,:,k]
    picks[i,live]=best[a,f,r,live,k]
  first,later=picks[pool(0)],picks[pool(6)]
  both=(first>=0)&(later>=0)
  picks[-2,both]=first[both];picks[-1,both]=later[both]
  for i in range(len(picks)):
   ok=picks[i]>=0;rows=picks[i,ok]
   assert (ids[rows,0]==by[ok]).all() and (due[rows]>=0).all()
   if i<len(grid):
    a,f,c,r,s=grid[i];assert np.isin(ids[rows,1],windows[s]).all() and allow[c,d[rows],u[rows]].all()
  np.save(work/(key+'-picks13'),picks)
  print(key,picks.shape,both[start:].sum(),flush=True)
@lru_cache(None)
def inputs13(m):
 picks=np.load(work/(names[m]+'-picks13.npy'),mmap_mode='r')
 ctx=market_inputs();due=np.load(work/'due13.npy')
 signal=np.tile(clock,(12,1)).astype('i1');signal[:,0]=clock
 # Only the 09:35 control can defer to a later time.
 signal[1:,1:]=-1
 return (picks,*ctx[:-2],weights,due,policies,*prev11.prev.closing(),ctx[0][:,1].copy(),signal,bands)
if __name__=='__main__':generate()
