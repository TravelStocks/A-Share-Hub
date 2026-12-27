"""Intraday feedback filters use only the market at the current or previous completed timestamps."""
from market27 import *
from research26 import trial,prepare_grid,tests
import itertools,functools
from collections import Counter
# Entry [clock, penalty, feedback, sale, extension, max age, size, slots, pause].
# Current-rule cancellation and time-dependent reduction never substitute another name.
baseline27=[0,9,0,4,1,5,-1,2,300]
labels=['上轮原条件','高于昨收即计入','不设广度门槛','只检查早盘第二至六根','整日使用专属条件','首根之后都检查','跳过早盘第二至六根','昨日封板有溢价','昨日首板继续强','昨日连板继续强','昨日炸板修复','亏钱效应有限','首板和炸板一起走强','昨日封板盘中走强','市场与强股共振','相对首根好转','板股分歧减轻','当日封板率高','同刻成交扩大','同刻封板溢价高','首板相对市场走强','短线情绪改善','至少两组正反馈','首板和连板强弱分化','首板弱转强','避开冲高回落','分歧中选强','低广度下的修复','涨停多于跌停','整体修复','首板高开后承接','昨日封板强于开盘','专属条件未通过']
criteria=['仅首根之后的 09:40 至 10:00 检查，其余沿用原条件。','所有时点检查。','保留 09:35，此后全部检查。']
special27=['昨封板至少 5 只，收线均涨幅为正，且相对开盘平均上涨。','昨日首板至少 5 只且平均上涨，昨日连板至少 2 只，跌幅达到 5% 的连板股占比不超过两成。','昨日炸板至少 5 只，其相对开盘平均涨幅为正，全市场高于开盘的比例至少一半。']
explain=[
 '涨幅超过 1 个基点的股票占比至少 45%。','将涨幅大于零的股票均计入上涨，要求至少 45%。','只要求有有效市场记录。',*criteria,
 '原条件下，09:40 至 10:00 不买，允许之后重新选择。',
 '昨日封板至少 5 只，平均上涨。','昨日首板至少 5 只，平均上涨且相对开盘走强。','昨日连板至少 2 只，平均上涨且相对开盘走强。','昨日炸板至少 5 只，平均上涨且相对开盘走强。',
 '昨封至少 5 只，昨封跌幅达到 5% 的比例不超过一成。','昨日首板和炸板各至少 5 只，两组均相对开盘走强。','昨封至少 5 只，平均相对开盘走强。',
 '昨封至少 5 只且平均上涨，市场半数以上高于开盘。','全市场上涨占比及昨封平均涨幅同时高于首根。','至少 5 只昨封，涨幅达到 5% 的比例高于跌幅达到 5% 的比例。','市场至少 10 只触板，其中六成以上仍封住。','累计成交额不低于此前 20 个交易日同刻的中位数。','昨封至少 5 只，平均涨幅高于过去 20 日同刻有效中位数。',
 '昨日首板至少 5 只，平均涨幅高于全市场且相对开盘走强。','昨封至少 5 只，平均涨幅较三根前提高，市场上涨占比不减。','首板、连板、炸板中至少两组平均上涨且相对开盘走强，首板、炸板至少 5 只，连板至少 2 只。',
 '首板至少 5 只、连板至少 2 只，首板相对开盘走强而连板走弱。','昨日首板至少 5 只，整体低开且平均涨幅转正。','昨日封板至少 5 只，排除其平均高开后相对开盘走弱的时段。',
 '昨日封板至少 5 只且平均涨幅高于市场，市场上涨占比低于 65%。','上涨占比在 25% 到 45% 之间，昨封至少 5 只且相对开盘走强。','全市场涨停多于跌停。','首板和炸板各至少 5 只且平均上涨，市场至少半数高于开盘。','首板至少 5 只且平均高开、相对开盘走强。','昨封至少 5 只且一半以上高于开盘。','原条件通过、专属条件没有通过的时段。']
assert len(explain)==len(labels)
def bars():return np.load(work/'state.npy',mmap_mode='r')
def rolling(a,need=20):
 import warnings
 w=np.lib.stride_tricks.sliding_window_view(a,20,axis=0)[:-1]
 out=np.full(a.shape,np.nan)
 with warnings.catch_warnings():
  warnings.simplefilter('ignore',RuntimeWarning)
  out[20:]=np.where(np.isfinite(w).sum(-1)>=need,np.nanmedian(w,axis=-1),np.nan)
 return out
def flags(m,state,original):
 market0,old,first,streak,fail=state.transpose(2,3,0,1)
 n=market0[0];tick=market0[4];broad=original>=.45;recent=np.arange(45)
 band=(recent>=1)&(recent<6)
 a,b,c,f=old[0]>=5,first[0]>=5,streak[0]>=2,fail[0]>=5
 u=a&(old[1]>0)&(old[3]>0)
 v=b&(first[1]>0)&c&(streak[6]<=.2)
 z=f&(fail[3]>0)&(market0[5]>=.5)
 style=[u,v,z][m]
 past=np.maximum(0,recent-3)
 x=b&(first[1]>0)&(first[3]>0);y=c&(streak[1]>0)&(streak[3]>0);zz=f&(fail[3]>0)&(fail[1]>0)
 amount=rolling(market0[11]);q=rolling(np.where(a,old[1],np.nan),15)
 gates=[broad,tick>=.45,n>0,broad&(~band|style),broad&style,broad&((recent==0)|style),broad&~band,
  a&(old[1]>0),x,y,zz,a&(old[6]<=.10),b&f&(first[3]>0)&(fail[3]>0),a&(old[3]>0),
  a&(old[1]>0)&(market0[5]>.5),a&(tick>tick[:,0,None])&(old[1]>old[1,:,0,None]),
  a&(old[7]>old[6]),(np.rint(market0[8]*n)>=10)&(5*np.rint(market0[9]*n)>=3*np.rint(market0[8]*n)),(market0[11]>=amount)&(amount>0),a&(old[1]>q),
  b&(first[1]>market0[1])&(first[3]>0),a&(recent>=3)&(old[1]>old[1][:,past])&(tick>=tick[:,past]),(x.astype(int)+y+zz)>=2,
  b&c&(first[3]>0)&(streak[3]<0),b&(first[2]<0)&(first[1]>0),a&~((old[2]>0)&(old[3]<0)),
  a&(old[1]>market0[1])&(tick<.65),(tick>=.25)&(tick<.45)&a&(old[3]>0),market0[9]>market0[10],b&f&(first[1]>0)&(fail[1]>0)&(market0[5]>=.5),
  b&(first[2]>0)&(first[3]>0),a&(old[5]>.5),~style]
 for j in range(7,len(gates)):
  if j!=27:gates[j]=gates[j]&broad
 return np.stack(gates,axis=2),np.stack([style,amount,q],axis=2)
def get27(m,s):
 p=getpack(m,s);f,levels=flags(m,bars(),market()[:,:,0])
 assert (f[:,:,0]==p[4][:,:,1]).all()
 return (*p[:4],f,p[5]),levels
def plan27(m,plan):
 z=np.array(plan,'i')
 if z.ndim==1:z=np.tile(z,(T,1))
 z=z.copy();sel=z[:,6]<0
 if sel.any():
  assert np.all(z[sel,1]==9)
  z[sel,6]=baseline(m)[0][sel]
 return z
def assemble27(z,p):
 plan=np.column_stack([z[:,0],np.zeros(T,'i'),z[:,1],z[:,3],z[:,2],np.full(T,2,'i'),z[:,6],z[:,8],z[:,7]]).astype('i')
 return assemble(start23,T,plan,*p[1:])
def sim27(z,p,ex,k=0,detail=False,lo=start,hi=T,orders=None):
 cfg,protect,src,sel=orders if orders is not None else assemble27(z,p)
 return run26(lo,hi,cfg,np.ascontiguousarray(z[:,4:6]),*ex,protect,k,detail,src,sel,*p[0])
def change(z,p,gate,how):
 # Condition only the first original selection; never peek at whether an order would fill.
 z=z.copy()
 if how=='scan':
  z[:,2]=gate
  return z,assemble27(z,p)
 cfg,protect,src,sel=assemble27(z,p)
 d=np.flatnonzero(sel[0]>=0);k=p[0][0][sel[0,d],1]
 d=d[~p[4][d,k,gate]]
 if how=='drop':sel[0,d]=-1
 elif how=='reduce':
  z[d,6]=np.maximum(5,z[d,6]//10*5);cfg[d,5]=z[d,6]
 else:raise ValueError(how)
 return z,(cfg,protect,src,sel)
def smoke():
 engine=execution();ex=extra()
 for m,who in enumerate(names):
  t=time.time();p,lev=get27(m,engine)
  base=plan27(m,baseline27)
  old=get(r26/'release'/f'{who}.json')['accounts']['r1']
  for i,k in enumerate(scenes.values()):
   v=sim27(base,p,ex,k,i==0)
   if i==0:
    for j,key in enumerate(['daily','orders','reviews']):np.testing.assert_array_equal(v[3+j],old[key])
   np.testing.assert_allclose(metrics26(v),old['scenario'][i],atol=1.e-10)
  print(who,'identical',round(time.time()-t,2),flush=True)
  for g in range(len(labels)):
   row=[]
   for how in ['scan','drop','reduce']:
    z,order=change(base,p,g,how)
    sm=sim27(z,p,ex,orders=order)
    row.extend(np.round(np.asarray(metrics26(sm))[[0,1,6,7]]*100,3).tolist())
   print(who,g,labels[g],row,flush=True)
  del p;gc.collect()
if __name__=='__main__':smoke()
