"""Generate every nomination as of the signal bar. Raw outcomes never enter the scan."""
from fit36 import *
from price29 import run29
from engine26 import njit,prange
from itertools import product
from collections import defaultdict
modes=['自己领涨','强股带动','缩小差距','重回均价','集体走强','同行对照','随机对照','跨行业带动','大成交跟随','前强回落']
entries=['涨幅至少 3.5%，不低于最强同组股，同组至少两只上涨 2%，组均强于市场。','组内至少半数上涨，组均高于市场，最强涨幅至少 4%。候选涨幅至少 0.5%，且落后最强股至少 1 个百分点。','上根最强股涨幅至少 4% 且领先至少 2 个百分点，本根仍涨至少 3.5%。候选涨幅非负，提升至少 0.6 个百分点，差距缩小至少 0.4 个百分点，组均强于市场。','上根在当时均价或以下，本根回到均价。组内半数上涨、组均强于市场、最强涨至少 4% 且领先至少 1 个百分点。','至少三只上涨 2%，组均超市场至少 1 个百分点，组均涨幅比前三根提升超过 0.3 个百分点，候选涨至少 0.5%。','在同行业内按历史联动选组，使用强股带动条件。','换用同板块涨跌幅档、近五日均额和二十日涨幅同档的随机组，使用强股带动条件。','满足强股带动，且最强股和候选分属不同行业。','满足强股带动，候选昨日成交至少 3 亿元且不低于同组均值。','上根最强股涨至少 4% 且领先至少 2 个百分点，现回落逾 1 个百分点但仍涨至少 1%。候选涨幅达到非负，本根提升至少 0.6 个百分点。']
gates=['不另择时','市场至少45%上涨','上涨面改善','昨封板修复','连板未失速','炸板修复','按风格判断','当日封住过半','触板后留存改善']
gateNotes=['不附加市场门槛。','上涨占比至少 45%。','较前三根上涨占比增加至少三个百分点，不足三根时与首根比较。','昨日封板组相对昨收和开盘平均涨幅均为正。','首板组平均上涨，连板平均涨幅不低于 −1%。','昨日炸板组相对开盘平均走强，至少一半市场股票高于开盘。','按该风格的环境条件判断。','市场中至少 15 只已触板，目前收在涨停的比例至少一半。','市场中至少 15 只已触板，当前封住比例较前三根改善，不足三根时与首根比较。']
own=['昨日封板组修复，市场至少 40% 上涨。','昨日首板、连板未失速，市场至少 35% 上涨。','昨日炸板组修复，至少半数个股站上今开，市场至少 40% 上涨。']
ranks=['留原股','强且未封就换','只买同组股','原股重估','同组股重估','各自估值','按日择强','成对比较','双重确认','多留30基点','同风格换股','避开追高','弱者也要强','扣下行风险','谨慎开仓','优先可成交','跨股确认','只在分歧时换','去重复影响','差值加权']
notes=['沿用上轮日均权重预测，均值为正才买原股。','沿用原股日均权重预测，若同组股更强且未封就换，否则买原股。','沿用原股日均权重预测，只尝试更强且未封的同组股。','用新增的两股信息重估原股，正值时选择原股。','只考虑未封且更强的同组股，按其综合估计筛选。','比较样本加权的两股估计，选择较高且为正者。','比较按日加权的两股估计，选择较高且为正者。','用直接预测的收益差校正两股估计，选较高且为正者。','独立估计和直接差值都赞成换股才改买。','成对估计领先原股超过 30 基点才换，保留正值。','同组股还需通过原风格的前一日基础筛选，按成对估计二选一。','换股要求同组股涨幅低于 8%、当时在均价或以上且近一根未回落。','要求独立估计与成对估计中两股都为正，再选择成对估计较高者。','两股成对估计各扣除超过 20% 的下行概率乘 4%，取正且较高者。','成对估计均值与按日估计分别取低者，高于 0.3% 才进入比较。','换股还需估计成交概率至少 90%，按成对估计比较。','换股还要求直接差值的三种估计全部为正，且同组股近五分钟涨幅增加。','仅在原股估计非正且对方成对估计为正时换股，否则选择成对估计为正的原股。','保留按日单股估计，同组股和差值只用重复降权估计。','只在可改买且直接差值超过 0.3% 时考虑同组股，按差值排序并要求同组股成对估计为正。']
starts=[0,1,2,5,8,11,17,24,35]

axes36=np.array(list(product(range(len(modes)),range(len(starts)),range(len(gates)),range(len(ranks)))),'i')
sales36=['次日 09:30','次日 10:00','次日 14:30','第 2 个交易日 14:30']
anchor=int(np.searchsorted(weeks,weeks[start]+104))
def env36(m):
 v=market34();g=v[:,:,0];a=g[:,:,4];past=np.maximum(0,np.arange(45)-3);rise=a-a[:,past]
 b=(v[:,:,1,1]>0)&(v[:,:,1,3]>0)
 h=(v[:,:,2,1]>0)&(v[:,:,3,1]>=-.01)
 f=(v[:,:,4,3]>0)&(g[:,:,5]>=.50)
 n=g[:,:,0]*g[:,:,8];stick=g[:,:,9]/np.maximum(1.e-9,g[:,:,8])
 return np.stack([g[:,:,0]>0,a>=.45,rise>=.03,b,h,f,[b&(a>=.40),h&(a>=.35),f&(a>=.40)][m],(n>=14.999)&(stick>=.5),(n>=14.999)&(stick>stick[:,past]+1.e-9)],axis=2)
def flags36(z,m):return (z[:,3]>>(10*m))&1023
def score36(m,x,v,y,base):
 # A and B are the independent estimates. D predicts B minus A directly.
 a,b,d,c,e,f,u,h,ra,rb,fill=y.T
 A=(a+c)*.5;B=(b+e+u)/3.;D=(d+f+h)/3.
 shift=(D-(B-A))*.25
 L=A-shift;R=B+shift
 allow=(v[:,14]==0)&(x[:,65]>x[:,6]+1e-7)
 zone=((v[:,24].astype('i')>>m)&1)>0
 old=(base[:,8]+base[:,9])*.5
 def choose(o,p,can=True,gap=0.):
  take=allow&can&(p>o+gap)
  return np.where(take,p,o),take
 def only(s,peer=False,cond=True):
  return (np.where(allow&cond,s,-1.),np.ones(len(s),'?')) if peer else (s,np.zeros(len(s),'?'))
 val=(only(old),(old,allow),only(old,True),only(A),only(B,True),choose(a,b),choose(c,e),choose(L,R),
      choose(A,B,D>0),choose(L,R,True,.003),choose(L,R,zone),
      choose(L,R,(x[:,65]<.08)&(v[:,4]>=0)&(v[:,7]>=0)),
      choose(np.where((A>0)&(B>0)&(L>0)&(R>0),L,-1.),np.where((A>0)&(B>0)&(L>0)&(R>0),R,-1.)),
      choose(L-.04*np.maximum(0,ra-.2),R-.04*np.maximum(0,rb-.2)),
      choose(np.minimum(L,c)-.003,np.minimum(R,e)-.003),choose(L,R,fill>=.9),
      choose(L,R,(d>0)&(f>0)&(h>0)&(v[:,7]>0)),
      (np.where(allow&(A<=0)&(R>0),R,L),allow&(A<=0)&(R>0)),
      choose(c-(h-u+c)*.25,u+(h-u+c)*.25),only(D,True,(D>.003)&(R>0)))
 return np.stack([o for o,t in val],1),np.stack([t for o,t in val],1)
def inputs36():
 return np.load(work/'v.npy',mmap_mode='r'),np.load(work/'pred.npy'),np.load(prior/'build/pred.npy')

@njit(cache=True)
def leaders(z,fl,s,which,mint):
 cand=np.full((10,T,45,s.shape[1]),-1,'i')
 for i in range(len(z)):
  d,k,j,raw=z[i]
  if d<mint or fl[i]==0:continue
  for mode in range(10):
   if (fl[i]>>mode)&1:
    for r in range(s.shape[1]):
     old=cand[mode,d,k,r]
     if s[i,r]>0 and (old<0 or s[i,r]>s[old//2,r]):cand[mode,d,k,r]=2*i+int(which[i,r])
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
def prepare36(m):
 z,x=records();fl=flags36(z,m);s,which=score36(m,x,*inputs36())
 assert np.isfinite(s[z[:,0]>=start23]).all()
 cand=leaders(z,fl,s,which,start23)
 sel=window(cand,env36(m),axes36,np.array(starts,'i'))
 np.save(work/f'sel{m}.npy',sel)
 old=np.load(prior/'build'/f'sel{m}.npy',mmap_mode='r')
 for k in np.flatnonzero(axes36[:,3]==0):
  mode,tm,g,r=axes36[k]
  j=np.ravel_multi_index((mode,[0,1,2,3,4,5,6,8,10][tm],g,1),(10,12,9,14))
  assert np.array_equal(sel[k]//2,old[j]) and np.array_equal(sel[k+1]//2,old[j])
 print('select',m,sel.shape,np.round((sel[:,start:]>=0).mean(),3),flush=True)
def engine36():
 z=np.load(work/'rows.npy');s=list(execution());s[0]=np.ascontiguousarray(z)
 s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=z[:,1,None].astype('i1')
 return tuple(s),(extra()[0],np.ascontiguousarray(market34()[:,:,0,4]))
def configs():
 return np.array(list(product(range(len(axes36)),range(4),[0,1,3,6],[25,45,65,85,95])),'i')
def daily36(row):
 key,b,r,size=map(int,row)
 return list(map(int,axes36[key,:3]))+[b,r,5,size,2,300,int(starts[axes36[key,1]]),key,int(axes36[key,3])]
def simulate(plans,chosen,s,ex,kind=0,detail=False,lo=start,hi=T):
 cfg=np.zeros((T,7),'i');cfg[:,1]=plans[:,7];cfg[:,2:4]=-1;cfg[:,6]=plans[:,8];cfg[:,5]=plans[:,6];cfg[plans[:,6]==0,0]=-1
 src=np.zeros((1,T,5),'i');src[0,:,3]=plans[:,3]
 review=np.ascontiguousarray(plans[:,4:6]);guard=np.zeros((1,8),'i');guard[0,5]=1
 return (run26 if kind<17 else run29)(lo,hi,cfg,review,*ex,guard,kind,detail,src,chosen[None,:].copy(),*s)
def fixed36(row,sel):
 return np.tile(np.array(daily36(row),'i'),(T,1)),sel[row[0]].copy()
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
  cut=48 if part=='front' else 72
  allow=((sel[:,lo:hi]>=0).sum(1)>=cut)[keys[:,0]]
  # A sealed signal rarely has a valid next open. Count only upper bounds on possible fills.
  viable=sel[:,lo:hi].copy();idx=viable>=0
  rows=s[0][viable[idx]];d,k,j=rows[:,0],rows[:,1],rows[:,2]
  price=s[1][d,j,k+1,0]/100.
  count=np.zeros_like(viable,'?');count[idx]=(price<s[5][d,j]-.001)&(price>s[6][d,j]+.001)
  allow&=(count.sum(1)>=cut)[keys[:,0]]
  # exact duplicates discovered with this sample only, mapped back to all grid rows
  _,unique,reverse=np.unique(viable,axis=0,return_index=True,return_inverse=True)
  n=len(keys)//len(sel);active=unique[allow[::n][unique]]
  t0=np.zeros((len(sel),n,10))
  activekeys=keys.reshape(len(sel),n,4)[active].reshape(-1,4)
  t0[active]=sweep(activekeys,sel,lo,hi,s,ex,0).reshape(-1,n,10)
  t=t0[unique[reverse]].reshape(-1,10)
  print('paths',m,part,len(unique),len(activekeys),int(allow.sum()),flush=True)
  ok=(t[:,3]>=cut)&(t[:,1]>=-.03)
  print(m,part,len(t),ok.sum(),(ok&(t[:,0]>=.018)).sum(),np.round(100*t[ok,0].max(),4),round(time.time()-tick,2),flush=True)
  np.save(work/f'{part}{m}.npy',t)
if __name__=='__main__':
 set_num_threads(8)
 tic=time.time();print(start23,start,anchor,T,date(anchor),flush=True)
 for m in range(3):prepare36(m)
 s,ex=engine36();keys=configs();print(len(keys),'init',time.time()-tic,flush=True)
 for m in range(3):
  sel=np.load(work/f'sel{m}.npy')
  scans(m,sel,s,ex,keys)
