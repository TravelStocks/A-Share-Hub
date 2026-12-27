"""Construct a policy for deciding from the current prefix. All row indexes are system-local."""
from base21 import *
from sim19 import execution,run,weeks,primary,describe,states,path
from policy20 import ends,scenes,rules20,gates20,exits20,levels,levels20
pools=['全部 · 300 万','全部 · 800 万','全部 · 2,000 万','首次出现','此前已出现','相邻时点连续出现','间隔后再出现','再现且较首次回落','再现且不低于首次','主形态']
poolRules=['以单根成交额至少 300 万元作为出现标准，按系统、股票、交易日独立计数。','首次与再现均要求本次至少 800 万元。连续要求上一观察时点也出现，间隔要求上一观察时点未出现。回落只比较当前与首次收线涨幅。']
methods=['线性与浅树合成','线性分','浅树分','原特征线性分','原形态排序','分歧扣分']
searches=[[i] for i in range(12)]+[list(range(12)),[0,10,11],[1,2,3,4],list(range(5,9)),[9,10,11],[0,4,6,8,9,10,11]]
timing=times+['全天十二次','原三时点','09:40 至 10:00','10:15 至 11:25','午后三次','分段七次']
order=np.array([[int(i in p) for i in range(12)] for p in searches],'i')
def environment():
 v=np.load(work/'flux.npz');x=dict(zip(v['names'],v['x'].transpose(2,0,1)))
 br=env[:,:,0];green=x['upRate']>x['downRate']
 gates=[(x['limitPremium']>0)&(x['trendMove']>0)&(x['breakRate']<=.5),
  (x['firstPremium']>0)&(x['limitLoss5']<=.1)&green,
  (x['ySectorEdge']>0)&(x['ySectorSpread']>=.5)&(x['vwapBreadth']>=.5)]
 return np.stack([np.stack([br>=0,br>=.45,(br>=.55)&(env[:,:,1]<.0125),style,green&(x['vwapBreadth']>=.30),
  (x['activeSpread']>0)&(x['cashRatio20']>=1),(x['trendMove']>0)&(x['breakRate']<=.5)],axis=2) for style in gates])
@njit(cache=True)
def best(z,allow,bets,scores,style,ready,days):
 # Do not condition on the later appearance of a stock when evaluating its first appearance.
 n,r,h=scores.shape
 first=np.full((days,12,allow.shape[1],r,h),-1,'i');second=first.copy()
 count=np.zeros((days,12,allow.shape[1]),'i')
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
def compile21(m):
 v=np.load(work/f'seq{m}.npz');s=np.load(work/f'scores{m}.npz')
 ix=v['ix'];np.testing.assert_array_equal(ix,s['ix']);z=ids[ix];d,u,j,flag=z.T
 market=(.68*s['market'][d,u]+.32*s['prior'][d,u]).astype('f')
 linear,tree,plain=s['alpha'].transpose(1,0,2)
 mix=.42*linear+.58*tree
 pred=np.stack([mix,linear,tree,plain,mix,mix-.5*np.abs(linear-tree)],axis=1)+market[:,None,:]
 adjust=pred/np.sqrt(np.array([1.,1.,2.,4.],'f'))
 exitChoice=adjust.argmax(axis=2).astype('i1')
 scores=np.concatenate([pred,np.take_along_axis(pred,exitChoice[:,:,None],axis=2)],axis=2)
 rank=np.concatenate([pred,adjust.max(axis=2,keepdims=True)],axis=2)
 rank[:,4,:]=v['style'][:,None]
 assert np.isfinite(scores[d>=start23]).all()
 cash=np.load(work/'cash.npy')[ix]
 kind=v['kind'];state=v['state'];style=v['style']
 ret=x[ix,col('ret')];delta=ret-ret[state[:,0]]
 ok=cash>=800
 cond=np.column_stack([cash>=300,ok,cash>=2000,ok&(kind==0),ok&(kind!=0),ok&(kind==1),ok&(kind==2),ok&(kind!=0)&(delta<0),ok&(kind!=0)&(delta>=0),ok&((flag>>(4*m)&1)!=0)])
 w,alt,count=best(z,cond,rank,scores,style,start23,T)
 np.savez(work/f'policy{m}.npz',win=w,alt=alt,count=count,choice=exitChoice,scores=scores,ix=ix)
 print(m,len(ix),count[start:].sum((0,1)),flush=True)
def load21(m,engine):
 v=np.load(work/f'policy{m}.npz')
 s=list(engine);s[0]=ids[v['ix']];s[9]=np.zeros(len(s[0]),'i1');s[10]=ends
 s[11]=np.arange(len(s[0]),dtype='i');s[12]=clock[s[0][:,1],None].astype('i1')
 return tuple(s),v['win'],v['scores'],v['choice'],environment()[m],order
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
  for k in range(12):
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
if __name__=='__main__':
 for m in ([int(u) for u in sys.argv[1:]] or [1,0,2]):compile21(m)
