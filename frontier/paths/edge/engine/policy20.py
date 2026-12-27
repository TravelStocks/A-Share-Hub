"""Decide before each order. No outcomes file is used by these decisions."""
from core20 import *
filters20=['单根至少 300 万','单根至少 800 万','单根至少 2000 万','主形态且单根至少 800 万','至少两次排首位且单根至少 500 万']
models20=['综合净收益','线性模型','浅树模型','只按历史时段调整','只按当前环境调整','分歧扣分','共识优先','同行强度优先','原形态优先','短线综合优先']
gates20=['不限市场','上涨占比至少 45%','上涨至少 55% 且均涨低于 1.25%','本系统环境确认','涨停多于跌停且三成以上站上均价','活跃股强于低活跃股且量能不弱于近二十日','强势股日内上行且炸板率不超过一半']
rules20=['昨日封板平均溢价为正，近五日强股日内涨幅为正，炸板率不超过一半','昨日首板平均溢价为正，昨日封板股中跌超 5% 的不多于一成，涨停多于跌停','昨日强行业跑赢市场，行业内昨日未涨股至少过半上涨，市场至少过半站上均价']
levels=np.array([-1.,-.002,0.,.0015,.004,.008])
levels20=['不要求净收益','高于 −0.20%','高于 0%','高于 0.15%','高于 0.40%','高于 0.80%']
exits20=['次日开盘','次日 14:30','第 2 个交易日 14:30','第 4 个交易日 14:30','按风险调整分选卖点']
scenes=dict(scenarios);scenes['strict']=1
protect20=np.array([[0,0,0,0,0,1,0,0]],'i')
ends=np.array([[1,z,0,0] for z in [0,42,90,186]],'i')
def inputs20(m):
 z=np.load(work/'breadth.npz');x=dict(zip(z['names'],z['x'].transpose(2,0,1)))
 b=env19()[0];br=b[:,:,0]
 style=[(x['limitPremium']>0)&(x['trendMove']>0)&(x['breakRate']<=.5),
   (x['firstPremium']>0)&(x['limitLoss5']<=.1)&(x['upRate']>x['downRate']),
   (x['ySectorEdge']>0)&(x['ySectorSpread']>=.5)&(x['vwapBreadth']>=.5)][m]
 allow=np.stack([br>=0,br>=.45,(br>=.55)&(b[:,:,1]<.0125),style,(x['upRate']>x['downRate'])&(x['vwapBreadth']>=.30),
   (x['activeSpread']>0)&(x['cashRatio20']>=1),(x['trendMove']>0)&(x['breakRate']<=.5)],axis=2)
 return allow
@njit(cache=True)
def top2(d,k,allow,order,ready):
 z=np.full((T,3,allow.shape[1],order.shape[1],order.shape[2]),-1,np.int32)
 alt=z.copy();count=np.zeros(z.shape[:3],np.int32)
 for i in range(len(d)):
  if d[i]<ready:continue
  for p in range(allow.shape[1]):
   if not allow[i,p]:continue
   count[d[i],k[i],p]+=1
   for b in range(order.shape[1]):
    for h in range(order.shape[2]):
     l=z[d[i],k[i],p,b,h];j=alt[d[i],k[i],p,b,h]
     if l<0 or order[i,b,h]>order[l,b,h]:
      alt[d[i],k[i],p,b,h]=l
      z[d[i],k[i],p,b,h]=i
     elif j<0 or order[i,b,h]>order[j,b,h]:
      alt[d[i],k[i],p,b,h]=i
 return z,alt,count
def compile20(m):
 short=np.load(work/f'short{m}.npz')
 z=np.load(work/f'alpha{m}.npz')
 iz=z['ix'];np.testing.assert_array_equal(iz,short['ix'])
 stock=np.load(out/'stock.npz')
 ids=stock['ids'][iz];cash=stock['cash'][iz]
 d=ids[:,0];k=np.searchsorted(slots,ids[:,1])
 climate=np.load(work/f'climate{m}.npz')['x'][d,k]
 base,now=climate[:,0],climate[:,1]
 market=.5*base+.5*now
 linear,tree=z['x'][:,0],z['x'][:,1]
 # Center each forecast within the actually available system, clock and day.
 seq=3*d+k;u,cnt=np.unique(seq,return_counts=True)
 def center(x):
  means=np.add.reduceat(x.astype(float),np.r_[0,cnt.cumsum()[:-1]],axis=0)/cnt[:,None]
  return x-np.repeat(means,cnt,axis=0)
 linear=center(linear);tree=center(tree)
 alpha=.45*linear+.55*tree
 net=market+alpha;penalty=np.abs(linear-tree)*.40+np.abs(now-base)*.20
 broad=np.stack([net,linear+market,tree+market,alpha+base,alpha+now,net-penalty]+[net]*4,axis=1)
 # Adaptive horizons compare scores discounted by sqrt of 1/1/2/4 trading days.
 utility=broad/np.sqrt([1.,1.,2.,4.])
 chosen=np.argmax(utility,axis=2)
 active=np.take_along_axis(broad,chosen[:,:,None],axis=2)
 scores=np.concatenate([broad,active],axis=2)
 order=np.concatenate([broad,utility.max(2,keepdims=True)],axis=2)
 votes=short['top']+.25*short['alt'];sc=short['scores']
 for col,signal in enumerate([votes,sc[:,2],sc[:,0],sc[:,9]],6):
  order[:,col,:]=signal[:,None]
 flags=short['flags']
 allow=np.column_stack([cash>=300,cash>=800,cash>=2000,((flags&1)>0)&(cash>=800),(short['top']>=2)&(cash>=500)])
 assert np.isfinite(scores[d>=first]).all()
 picks,alt,counts=top2(d,k,allow,order,first)
 np.savez(work/f'policy{m}.npz',ix=iz,ids=ids,flag=flags,top=short['top'],alt=short['alt'],cash=cash,bar=stock['bar'][iz],ret=stock['ret'][iz],
   ok=allow,passed=inputs20(m),forecasts=scores,winner=picks,runner=alt,counts=counts,chosen=chosen.astype('i'),market=market,linear=linear,tree=tree,now=now,base=base,order=order)
 print(m,len(iz),inputs20(m)[start:,:,3].sum(0),np.round((scores[picks[start:,:,1,0,4],0,4]>0).sum(0)),flush=True)
def load20(m,engine):
 v=np.load(work/f'policy{m}.npz')
 s=list(engine);s[0]=v['ids'];s[9]=np.zeros(len(s[0]),'i1');s[10]=ends
 s[11]=np.arange(len(s[0]),dtype='i');s[12]=clock[s[0][:,1],None].astype('i1')
 return tuple(s),v['winner'],v['forecasts'],v['chosen'],v['passed'],route
@njit(cache=True)
def prep20(lo,hi,plan,w,score,chosen,passed,mask):
 cfg=np.zeros((hi,7),'i');protect=np.zeros((1,8),'i');protect[0,5]=1
 src=np.zeros((1,hi,5),'i');selected=np.full((1,hi),-1,'i')
 for d in range(lo,hi):
  tm,p,r,h,c,a,budget,pause,cap=plan[d if len(plan)>1 else 0]
  cfg[d,1]=cap;cfg[d,2]=-1;cfg[d,3]=-1;cfg[d,5]=budget;cfg[d,6]=pause
  if budget==0:
   cfg[d,0]=-1
   continue
  for k in range(3):
   if not mask[tm,k] or not passed[d,k,c]:continue
   i=w[d,k,p,r,h]
   if i<0 or (a and score[i,r,h]<=levels[a]):continue
   selected[0,d]=i
   src[0,d,3]=h if h<4 else chosen[i,r]
   break
 return cfg,protect,src,selected
@njit(cache=True,parallel=True)
def batch20(lo,hi,grid,s,w,score,chosen,passed,mask,kind):
 out=np.empty((len(grid),8))
 for i in prange(len(grid)):
  cfg,protect,src,sel=prep20(lo,hi,grid[i:i+1],w,score,chosen,passed,mask)
  a=run(lo,hi,cfg,protect,kind,False,src,sel,*s)[0]
  out[i,0]=a[1];out[i,1]=a[2];out[i,2]=a[4];out[i,3]=a[6]
  out[i,4]=a[8];out[i,5]=a[5];out[i,6]=a[7];out[i,7]=a[3]
 return out
def calc(plan,pack,kind=0,detail=False,l=start,h=T):
 cfg,protect,src,sel=prep20(l,h,plan,*pack[1:])
 return run(l,h,cfg,protect,kind,detail,src,sel,*pack[0])
if __name__=='__main__':
 for m in range(3):compile20(m)
