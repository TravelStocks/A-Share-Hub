"""Point-in-time breakout filters. All market and stock measures use closed bars."""
from base25 import *
common=['收阳突破','首次收过昨高','连续两根守住','回踩后收回','放量突破','再创盘中新高','窄幅越过','同行扩散','突破且未回踩','收在高位','单根 800 万']
pools=[common+[tag] for tag in ['缩量后放量','前板价修复','同行与强股同涨']]
methods=['线性与浅树合成','含突破轨迹的线性分','浅树分','不含轨迹的线性分','策略形态排序','模型分歧扣分']
definitions=[['昨日成交至少 2 亿元，事件日五日涨幅超过 8%，现涨幅小于 8.8%，累计量达到昨日 4%。','昨日量低于板日八成且累计量高于过去五日同刻均量。'],
 ['主板，昨收相对涨停价涨幅低于 6%，今日涨幅小于 9.6%，昨日十日涨幅低于 60%。','昨收低于板价，现价已收复。'],
 ['主板，同业至少还有一只通过盘前初筛，其他同行均涨超过市场且至少一只涨幅达到 2%，今日涨幅小于 4.5%。','同行涨幅至少 2% 的股票不少于两只，且五日强股过半上涨。']]
checks=['仅需满足基础突破条件','这是今天第一根收在昨高上方的五分钟线','连续至少两根收盘价超过昨高','首次收过昨高后，有收盘回到昨高或更低，随后又收复','本根量至少为近五日同刻均量的 1.5 倍，累计量不低于同刻均量','现价高于当天所有更早五分钟线的最高价，首根不参选','现价高于昨高不超过 1%，且高于均价不超过 1.5%','同行至少半数上涨且一半站上均价，至少两只上涨 2%','首次收过昨高后的后续各根最低价始终高于昨高，至少再收一根','收盘处于本根高低区间顶部 20% 且上影不超过收盘价 0.3%','单根成交至少 800 万元']
gates20=['不限市场','上涨占比至少 45%','上涨至少 55% 且均涨低于 1.25%','本系统环境确认','涨停多于跌停且三成以上不低于均价','市场至少六成站上均价，突破昨高占比至少 15%','五日强股相对开盘均涨为正且炸板率不超过一半']
rules20=['昨收涨停股平均上涨、五日强股相对开盘均涨为正且炸板率不超过一半','昨日触板股平均上涨、涨停多过跌停且至少四成上涨','市场至少半数站上均价，突破昨高占比至少 15%，五日强股过半上涨']
searches=[list(range(45)),prev.clock.tolist(),[0,38,44],list(range(0,6)),list(range(1,6)),list(range(6,12)),list(range(12,24)),list(range(24,33)),list(range(33,45)),list(range(1,24)),list(range(24,45)),list(range(0,45,3)),list(range(1,45,3)),list(range(2,45,3))]+[[i] for i in [0,1,2,3,5,8,11,17,22,29,38,44]]
timing=['全部 45 时点','原 12 时点','原三时点','09:35 至 10:00','09:40 至 10:00','10:05 至 10:30','10:35 至 11:30','13:05 至 13:45','13:50 至 14:45','上午避开首根','午后全部','每隔三根 · 首根起','每隔三根 · 第二根起','每隔三根 · 第三根起']+prev.times
order=np.array([[int(i in p) for i in clock] for p in searches],'i')
def environment():
 br,r,v,hit,premium,trend,broken,up,down,breaks,n,cash,leaders=market().transpose(2,0,1)
 strong=(trend>0)&(broken<=.5)
 return np.stack([np.stack([(n>0),br>=.45,(br>=.55)&(r<.0125),style,(up>down)&(v>=.3),(v>=.6)&(breaks>=.15),strong],axis=2) for style in [(premium>0)&strong,(hit>0)&(up>down)&(br>=.4),(v>=.5)&(breaks>=.15)&(leaders>.5)]])
def allowed(m,z,x):
 d,u,j,age=z.T;f=dict(zip(fields,x.T));a=f['ret'];v=f['vwap'];cash=f['bar'];since=f['since'];g=f['growth']==0
 extra=f['industry']-market()[d,u,1]
 if m==0:
  group=(f['yAmount']>=2)&(f['eventLift']>.08)&(a>-.06)&(a<.088)&(f['vol']>=.04)
  unique=(f['resetQty']<.8)&(f['sameTotal']>1.)
  style=.02*np.log1p(100*cash)+.3*f['lead']+.7*f['move']+.4*f['fade']-.5*np.abs(v)+extra
 elif m==1:
  group=g&(since<.06)&(a>-.055)&(a<.096)&(f['r10']<.60)
  unique=(since<0)&((1+since)*(1+a)>=1-1.e-6)
  style=a+f['move']-.4*np.abs(v)+.025*np.log1p(f['pulse'])+extra+f['speed']
 else:
  group=g&(f['sectorAge']>=1)&(extra>0)&(a>-.05)&(a<.045)&(f['strong']>=1)
  unique=(f['strong']>=2)&(market()[d,u,12]>.5)
  style=extra+.015*f['broad']+.25*f['lead']-.6*np.abs(v)+.25*f['bounce']+.5*f['lockedPremium']
 families=[f['barsSince']==0,f['streakAbove']>=2,f['reclaims']>=1,(f['sameBar']>=1.5)&(f['sameTotal']>=1),f['highBefore']>0,(f['distHigh']<=.01)&(v<=.015),(f['broad']>=.5)&(f['vwPeers']>=.5)&(f['strong']>=2),(f['barsSince']>=1)&(f['retrace']==0),(f['pos']>=.8)&(f['wick']<=.003),cash>=.08,unique]
 return np.column_stack([group]+[group&cond for cond in families]),style

@njit(cache=True)
def best(z,allow,bets,scores,style,ready,days):
 # Do not condition on the later appearance of a stock when evaluating its first appearance.
 n,r,h=scores.shape
 first=np.full((days,45,allow.shape[1],r,h),-1,'i');second=first.copy()
 count=np.zeros((days,45,allow.shape[1]),'i')
 for i in range(n):
  d,k=z[i,0],z[i,1]
  if d<ready:continue
  for p in range(allow.shape[1]):
   if not allow[i,p]:continue
   count[d,k,p]+=1
   for j in range(r):
    for e in range(h):
     a=first[d,k,p,j,e];b=second[d,k,p,j,e]
     if a<0 or bets[i,j,e]>bets[a,j,e]:
      second[d,k,p,j,e]=a;first[d,k,p,j,e]=i
     elif b<0 or bets[i,j,e]>bets[b,j,e]:second[d,k,p,j,e]=i
 return first,second,count
@njit(cache=True)
def assemble(l,h,plan,w,score,chosen,passed,mask):
 cfg=np.zeros((h,7),'i');protect=np.zeros((1,8),'i');protect[0,5]=1
 src=np.zeros((1,h,5),'i');selected=np.full((1,h),-1,'i')
 for d in range(l,h):
  tm,p,r,b,c,a,budget,pause,cap=plan[d if len(plan)>1 else 0]
  cfg[d,1]=cap;cfg[d,2]=-1;cfg[d,3]=-1;cfg[d,5]=budget;cfg[d,6]=pause
  if budget==0:
   cfg[d,0]=-1
   continue
  for k in range(45):
   if not mask[tm,k] or not passed[d,k,c]:continue
   i=w[d,k,p,r,b]
   if i<0 or (a and score[i,r,b]<=levels[a]):continue
   selected[0,d]=i
   src[0,d,3]=b if b<4 else chosen[i,r]
   break
 return cfg,protect,src,selected
def calc(plan,pack,kind=0,detail=False,l=start,h=T):
 cfg,protect,src,sel=assemble(l,h,plan,*pack[1:])
 return run(l,h,cfg,protect,kind,detail,src,sel,*pack[0])
@njit(cache=True,parallel=True)
def evaluate(lo,hi,grid,s,w,score,chosen,passed,mask,kind):
 z=np.empty((len(grid),11))
 for i in prange(len(grid)):
  cfg,protect,src,sel=assemble(lo,hi,grid[i:i+1],w,score,chosen,passed,mask)
  curve=run(lo,hi,cfg,protect,kind,False,src,sel,*s)
  a=curve[0];weekly=curve[1]
  for j in range(8):z[i,j]=a[(1,2,4,6,8,5,7,3)[j]]
  best=-1.e5
  for j in range(len(weekly)-3):
   best=max(best,weekly[j]+weekly[j+1]+weekly[j+2]+weekly[j+3])
  z[i,8]=(weekly.sum()-best)/(len(weekly)-4)
  n=len(weekly)
  if n==104 or n==156:
   z[i,9]=min(weekly[:52].mean(),weekly[52:104].mean())
   if n==156:z[i,9]=min(z[i,9],weekly[104:].mean())
  else:z[i,9]=min(weekly[:n//2].mean(),weekly[n//2:].mean())
  z[i,10]=(weekly.sum()-weekly.max())/(len(weekly)-1)
 return z
def compile25(m):
 z,x=data()
 cond,style=allowed(m,z,x)
 ix=np.flatnonzero(cond[:,0]);z=z[ix];cond=cond[ix]
 d,u,j,cat=z.T
 v=np.load(work/'alpha.npz')
 prior=v['prior'][d*45+u];linear,tree,plain=v['pred'][ix].transpose(1,0,2)
 mix=.36*linear+.64*tree
 pred=np.stack([mix,linear,tree,plain,mix,mix-.5*np.abs(linear-tree)],axis=1)+prior[:,None,:]
 adjust=pred/np.sqrt(np.array([1.,1.,1.,2.],'f'))
 exitChoice=adjust.argmax(axis=2).astype('i1')
 scores=np.concatenate([pred,np.take_along_axis(pred,exitChoice[:,:,None],axis=2)],axis=2)
 rank=np.concatenate([pred,adjust.max(axis=2,keepdims=True)],axis=2)
 rank[:,4,:]=style[ix,None]
 assert np.isfinite(scores[d>=start23]).all() and np.isfinite(rank[d>=start23]).all()
 w,alt,count=best(z,cond,rank,scores,style,start23,T)
 np.savez(work/f'policy{m}.npz',win=w,alt=alt,count=count,choice=exitChoice,scores=scores,ix=ix,style=style[ix])
 print(m,len(ix),count[start:].sum((0,1)),flush=True)
def load25(m,engine):
 v=np.load(work/f'policy{m}.npz')
 s=list(engine);s[0]=data()[0][v['ix']];s[9]=np.zeros(len(s[0]),'i1');s[10]=ends
 s[11]=np.arange(len(s[0]),dtype='i');s[12]=clock[s[0][:,1],None].astype('i1')
 return tuple(s),v['win'],v['scores'],v['choice'],environment()[m],order
if __name__=='__main__':
 s=execution()
 for m in [1,0,2]:
  compile25(m);p=load25(m,s)
  print('test',m,evaluate(start,T,np.array([[12,1,0,0,0,0,45,300,2]],'i'),*p,0),flush=True)
  del p
