"""Sparse signal book and first actionable signal. Neither forecasts nor filters consult a fill outcome."""
from scan import *
import itertools
windows=[(0,0),(0,4),(1,6),(2,11),(5,11),(0,11)]
rankers=['形态原分','相对强度预测','净收益与风险','混合分','混合分且净分为正','形态原分且混合分≥0.003']
gates=['不限','上涨≥45%','上涨≥55%且均涨<1.25%','沪深300昨在线上且上涨≥45%','涨停≥10且跌停<10','广度较昨改善≥5个百分点','昨日封板股均涨>0','开盘后广度回升≥4个百分点','上涨在40%至70%']
sales=['次日首根','次日09:40','次日14:30','破开盘和均价后退出','持强跟随']
sizes=np.array([.3,.5,.7,.85])
weeks=((ds-ds[0]).days.to_numpy()+ds[0].day_of_week)//7
entries=np.array(list(itertools.product(range(6),range(len(rankers)),range(len(windows)),range(len(gates)))),np.int32)
grid=np.array(list(itertools.product(range(len(entries)),range(len(sales)),range(len(sizes)))),np.int32)
def description(m,rule):
 a,r,w=map(int,rule)
 if a<0:return '暂停新增'
 p,s,period,e=entries[a];first,last=windows[period]
 when=stamp(clock[first]+1)+('—'+stamp(clock[last]+1) if last>first else '')
 form=titles[4*m+p] if p<4 else ['任一形态','相邻观察同形态'][p-4]
 return ' · '.join([when,form,rankers[s],gates[e],sales[r],f'预算{sizes[w]:.0%}'])
def env_gates(env):
 br,avg,gain,ma,down,up,prem,std,seal,repair=env.transpose(2,0,1)
 return np.stack([br>=0,br>=.45,(br>=.55)&(avg<.0125),(ma>0)&(br>=.45),(up>=10)&(down<10),gain>=.05,prem>0,repair>=.04,(br>=.40)&(br<=.70)],axis=2)
@njit(cache=True)
def rank(ids,marks,y,lo,n,slots,stocks):
 # Combined masks use the average of within-shape score percentiles when rankings have different units.
 ans=np.full((n,slots,3,6,6),-1,np.int32)
 prior=np.zeros(stocks,np.int32);last=np.full(stocks,-10,np.int32)
 outscore=np.zeros((len(ids),3),np.float32)
 count=np.zeros((len(ids),3),np.int32)
 b=0
 while b<len(ids):
  d,u=ids[b,0],ids[b,1]
  t=b+1
  while t<len(ids) and ids[t,0]==d and ids[t,1]==u:t+=1
  if d<lo:b=t;continue
  for p in range(12):
   vals=marks[b:t,p]
   good=np.where(np.isfinite(vals))[0]
   if len(good)==0:continue
   order=np.argsort(vals[good])
   for h in range(len(order)):
    i=b+good[order[h]]
    outscore[i,p//4]+=(h+1.)/len(good)
    count[i,p//4]+=1
  best=np.full((3,6,6),-np.inf)
  for i in range(b,t):
   j=ids[i,2];flags=ids[i,3]
   shared=prior[j]&flags if u>=1 and last[j]==d*slots+u-1 else 0
   prior[j]=flags;last[j]=d*slots+u
   rel,net,win=y[i]
   mix=.5*rel+.5*net+.016*(win-.35)
   for m in range(3):
    if count[i,m]==0:continue
    for p in range(6):
     if p<4 and not (flags & (1<<(4*m+p))):continue
     if p==5 and not ((shared>>(4*m))&15):continue
     raw=marks[i,4*m+p] if p<4 else outscore[i,m]/count[i,m]
     for s in range(6):
      if s==4 and net<=0:continue
      if s==5 and mix<.003:continue
      score=raw if s==0 or s==5 else rel if s==1 else net if s==2 else mix
      if score>best[m,p,s]:
       best[m,p,s]=score;ans[d,u,m,p,s]=i
  b=t
 return ans
@njit(cache=True,parallel=True)
def first_pass(index,table,interval,mask):
 n=len(index);res=np.full((len(table),n),-1,np.int32)
 for p in prange(len(table)):
  pat,s,w,e=table[p]
  for d in range(n):
   for u in range(interval[w,0],interval[w,1]+1):
    i=index[d,u,pat,s]
    if i>=0 and mask[d,u,e]:
     res[p,d]=i
     break
 return res
def main():
 ids,marks,_=read();y=np.load(out/'pred.npy');cut=ds.searchsorted('2023')
 assert np.isfinite(y[ids[:,0]>=cut]).all()
 z=rank(ids,marks,y,cut,T,S,N)
 np.save(out/'ranked',z)
 gates_=env_gates(np.load(out/'state.npz')['env'])
 for m,name in enumerate(names):
  v=first_pass(z[:,:,m],entries,np.array(windows),gates_)
  assert np.all(v[:,:cut]==-1)
  np.save(out/(name+'-first'),v)
  print(name,(v[:,start:]>=0).sum(),flush=True)
if __name__=='__main__':main()
