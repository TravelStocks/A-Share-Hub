"""Generate every nomination as of the signal bar. Raw outcomes never enter the scan."""
from base32 import *
from price29 import run29
from engine26 import njit,prange
from itertools import product
from collections import defaultdict
modes=['收复分时均价','收复开盘价','收复昨收价','低点反弹站上均价','深跌后回升','首根合格阳线','收复均价后又跌破']
gates=['不加限制','市场至少 45% 上涨','上涨占比改善 3 个百分点','昨封板整体修复','首板与连板未失速','炸板修复且半数强于开盘','策略环境通过','偏冷中修复','分歧区间','强势环境']
gateNotes=['仅执行股票池和价格限制。','收线上涨的股票占比不低于 45%。','上涨占比较前三根增加至少三个百分点，不足三根以首根为准。','昨日封板股相对昨收和开盘的平均涨幅均为正。','昨日首板股平均上涨，连板股平均跌幅不超过 1%。','昨日炸板股较开盘平均走强，全市场至少半数高于开盘。','按本策略的环境条件判断。','上涨占比在 25% 至 50% 之间，且较前三根增加。','上涨占比在 35% 至 65% 之间。','至少 55% 上涨，且昨日封板股平均上涨。']
own=['昨日封板整体修复且上涨占比不低于 40%。','首板与连板未失速且上涨占比不低于 35%。','炸板修复且至少半数高于开盘，市场上涨占比不低于 40%。']
ranks=['预估次日收益','预估扣除下行风险','高出成本门槛','尾盘持有到次日','当日延续','优先避免大跌','昨日成交额','同行超额涨幅','近期强度','回落最深','预估偏强且不追高','纯预估排序']
notes=['两种次日卖点的预估净收益等权，须为正。','两种次日预估均值减去下行概率超过 20% 的部分乘 4%，须为正。','两种次日预估均值高于 0.5%，再按均值排序。','按次日 14:30 的预估净收益排序，须为正。','按当日收盘预估收益排序，须为正。','预估均值须大于 −0.3%，再按下行概率从低到高。','按昨日成交金额从大到小。','其他同行均涨幅减市场均涨幅，从大到小。','按五日涨幅加一半十日涨幅排序。','按日内最低点相对昨收的跌幅从大到小。','当日涨幅低于 3%，两种预估均值扣除下行概率的 2% 后须为正。','两种次日预估均值排序，允许所有预估值。']
starts=[1,2,5,8,11,17,23,24,29,35,38,41,43,44]
axes32=np.array(list(product(range(7),range(len(starts)),range(len(gates)),range(len(ranks)))),'i')
sales32=['次日 09:30','次日 10:00','次日 14:30','第 2 个交易日 14:30']
anchor=int(np.searchsorted(weeks,weeks[start]+104))
def env32(m):
 v=market32();g=v[:,:,0];a=g[:,:,4];rise=a-a[:,np.maximum(0,np.arange(45)-3)]
 b=(v[:,:,1,1]>0)&(v[:,:,1,3]>0)
 h=(v[:,:,2,1]>0)&(v[:,:,3,1]>=-.01)
 f=(v[:,:,4,3]>0)&(g[:,:,5]>=.50)
 return np.stack([g[:,:,0]>0,a>=.45,rise>=.03,b,h,f,[b&(a>=.40),h&(a>=.35),f&(a>=.40)][m],(a>=.25)&(a<=.5)&(rise>0),(a>=.35)&(a<=.65),(a>=.55)&(v[:,:,1,1]>0)],axis=2)
def flags32(z,m):return (z[:,3]>>(9+6*m)&63)|((z[:,3]>>(27+m)&1)<<6)
def score32(x,y):
 u,v,p,c=y.T;a=(u+v)*.5
 s=np.stack((a,a-.04*np.maximum(0.,p-.2),a-.005,v,c,np.where(a>-.003,1.-p,-1.),x[:,28],x[:,47]+1,x[:,25]+.5*x[:,26]+3,2.-x[:,4]/x[:,1],np.where(x[:,6]<.03,a-.02*p,-1.),a+1),axis=1)
 return s
@njit(cache=True)
def leaders(z,fl,s,mint):
 cand=np.full((7,T,45,s.shape[1]),-1,'i')
 for i in range(len(z)):
  d,k,j,raw=z[i]
  if d<mint or fl[i]==0:continue
  for mode in range(7):
   if (fl[i]>>mode)&1:
    for r in range(s.shape[1]):
     old=cand[mode,d,k,r]
     if s[i,r]>0 and (old<0 or s[i,r]>s[old,r]):cand[mode,d,k,r]=i
 return cand
@njit(cache=True,parallel=True)
def window(cand,allow,axes,times0):
 sel=np.full((len(axes),T),-1,'i')
 for key in prange(len(axes)):
  mode,idx,g,r=axes[key]
  for d in range(start23,T):
   for k in range(times0[idx],45):
    if allow[d,k,g] and cand[mode,d,k,r]>=0:
     sel[key,d]=cand[mode,d,k,r];break
 return sel
def prepare32(m):
 z,x=records();pred=np.load(work/'pred.npy');fl=flags32(z,m);s=score32(x,pred)
 assert np.isfinite(s[z[:,0]>=start23]).all()
 cand=leaders(z,fl,s,start23)
 sel=window(cand,env32(m),axes32,np.array(starts,'i'))
 np.save(work/f'sel{m}.npy',sel)
 print('select',m,sel.shape,np.round((sel[:,start:]>=0).mean(),3),flush=True)
def engine32():
 z,_=records();s=list(execution());s[0]=np.ascontiguousarray(z)
 s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=z[:,1,None].astype('i1')
 return tuple(s),extra()
def configs():
 return np.array(list(product(range(len(axes32)),range(4),[0,1,3,6],[25,45,65,85])),'i')
def daily32(row):
 key,b,r,size=map(int,row)
 return list(map(int,axes32[key,:3]))+[b,r,5,size,2,300,int(axes32[key,3]),key]
def simulate(plans,chosen,s,ex,kind=0,detail=False,lo=start,hi=T):
 cfg=np.zeros((T,7),'i');cfg[:,1]=plans[:,7];cfg[:,2:4]=-1;cfg[:,6]=plans[:,8];cfg[:,5]=plans[:,6];cfg[plans[:,6]==0,0]=-1
 src=np.zeros((1,T,5),'i');src[0,:,3]=plans[:,3]
 review=np.ascontiguousarray(plans[:,4:6]);guard=np.zeros((1,8),'i');guard[0,5]=1
 return (run26 if kind<17 else run29)(lo,hi,cfg,review,*ex,guard,kind,detail,src,chosen[None,:].copy(),*s)
def fixed32(row,sel):
 return np.tile(np.array(daily32(row),'i'),(T,1)),sel[row[0]].copy()
@njit(cache=True,parallel=True)
def sweep(keys,sel,lo,hi,s,ex,kind):
 out=np.empty((len(keys),10))
 for i in prange(len(keys)):
  key,b,r,amt=keys[i]
  cfg=np.zeros((hi,7),'i');cfg[:,1]=2;cfg[:,2:4]=-1;cfg[:,6]=300;cfg[:,5]=amt
  src=np.zeros((1,hi,5),'i');src[0,:,3]=b
  review=np.empty((hi,2),'i');review[:,0]=r;review[:,1]=5
  protect=np.zeros((1,8),'i');protect[0,5]=1
  sim=run26(lo,hi,cfg,review,ex[0],ex[1],protect,kind,False,src,sel[key:key+1],*s)
  a,w=sim[0],sim[1];n=len(w)
  for j in range(7):out[i,j]=a[(1,2,4,6,8,3,5)[j]]
  left=(n+2)//3;right=n-n//3
  out[i,7]=min(w[:left].mean(),w[left:right].mean(),w[right:].mean())
  out[i,8]=(w.sum()-np.sort(w)[-3:].sum())/(n-3)
  out[i,9]=w[-min(52,n):].mean()
 return out
def scans(m,sel,s,ex,keys):
 tick=time.time()
 for part,lo,hi in [('front',start,anchor),('full',start,T)]:
  if (work/f'{part}{m}.npy').exists():continue
  t=sweep(keys,sel,lo,hi,s,ex,0);cut=48 if part=='front' else 72
  ok=(t[:,3]>=cut)&(t[:,1]>=-.03)
  print(m,part,len(t),ok.sum(),(ok&(t[:,0]>=.018)).sum(),np.round(100*t[ok,0].max(),4),round(time.time()-tick,2),flush=True)
  np.save(work/f'{part}{m}.npy',t)
if __name__=='__main__':
 set_num_threads(8)
 tic=time.time();print(start23,start,anchor,T,date(anchor),flush=True)
 for m in range(3):prepare32(m)
 s,ex=engine32();keys=configs();print(len(keys),'init',time.time()-tic,flush=True)
 for m in range(3):
  sel=np.load(work/f'sel{m}.npy')
  scans(m,sel,s,ex,keys)
