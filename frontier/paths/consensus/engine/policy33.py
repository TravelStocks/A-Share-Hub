"""Reconcile family support at the decision timestamp, then construct one precommitted signal a day."""
from base33 import *
conditions33=[
 '不增加条件','此前没有收复再失守','至少两轮同时提名','至少三轮同时提名','仅一轮提名','仅两轮提名','近四根至少两轮','近七根至少三轮',
 '至少两种风格同时提名','仅本风格提名','三种风格同时提名','近七根至少两种风格','共识且未失守','独有且未失守','当前至少五条规则','当前至少十条规则',
 '当前不足五条规则','市场回暖且未失守','昨封板修复且未失守','专属环境通过','专属环境未通过','相对均价不超过 2%','高于均价 2% 以上','当前涨幅不足 3%',
 '10 点前','10 点起','午后','短线分歧','避开过热','同刻多个风格且多轮','同刻跨轮但风格独有','高开后走强'
]
descriptions33=[
 '只使用该来源当时给出的信号。','信号之前未出现收线由不高于均价转为高于、随后再低于当时均价的完整过程。','同一根至少两个不同研究轮次提名。','同一根至少三个不同研究轮次提名。','同一根只有一个研究轮次提名。','同一根恰好两个研究轮次提名。','当根及此前三根合计至少两轮。','当根及此前六根合计至少三轮。',
 '同一根至少两种风格提名这只股票。','同一根仅当前风格提名。','同一根三个风格均提名。','当根及此前六根至少两个风格提名。','同一根至少两轮且此前没有收复均价再失守。','同一根仅一轮且此前没有收复均价再失守。','同一根至少五条规则提名，包含同轮变体。','同一根至少十条规则提名，包含同轮变体。',
 '同一根不满五条规则提名。','市场上涨占比较前三根改善且此前没有收复均价再失守。','昨天封板股相对昨收和今天开盘均上涨，且此前没有收复均价再失守。','检查该风格特有的短线环境。','特有环境未通过，作为反向对照。','当前收盘不高于累计均价的 102%。','当前收盘超过累计均价的 102%。','当前涨幅小于 3%。',
 '收线早于 10:00。','10:00 或之后收线。','第一根午后收线起。','市场上涨占比在 35% 到 65% 之间。','市场上涨占比不超过 65%，且此前没有收复均价再失守。','同一根至少两轮、至少两个风格。','同一根至少两轮但仅当前风格。','开盘高于昨收且当前收盘高于开盘。'
]
crossNames=['第 28 至 31 轮任一','含同刻择股','含首次突破','含隔夜预估','含规则投票','含回落与收复','含突破且近七根有回落信号','全部五轮任一']
scores33=['轮次数优先','等权支持率','同风格规则数','偏向少数提名','优先跨风格','近七根轮次数','本根成交额','相对市场涨幅']
clocks=[0,2,5,11,24,38]
useFilters=[0,1,2,3,4,6,8,9,12,14,17,19,27]
def gates33(m,e,f):
 c=(e[:,3:8]>0).sum(1);q=(e[:,8:13]>0).sum(1);a=(e[:,13:18]>0).sum(1)
 peers=e[:,18:21].sum(1);warm=e[:,21:24].sum(1);seen=e[:,3:8].sum(1)
 k=e[:,1];ok=f[:,7]==0;br=f[:,11];strong=(f[:,15]>0)&(f[:,16]>0)
 own=[strong&(br>=.4),(f[:,17]>0)&(f[:,18]>=-.01)&(br>=.35),(f[:,19]>0)&(f[:,13]>=.5)&(br>=.4)][m]
 masks=[c>0,ok,c>=2,c>=3,c==1,c==2,q>=2,a>=3,peers>=2,peers==1,peers==3,warm>=2,(c>=2)&ok,(c==1)&ok,seen>=5,seen>=10,seen<5,(f[:,12]>0)&ok,strong&ok,own,~own,f[:,3]<=.02000000001,f[:,3]>.02000000001,f[:,5]<.03-1e-10,k<5,k>=5,k>=24,(br>=.35)&(br<=.65),ok&(br<=.65),(c>=2)&(peers>=2),(c>=2)&(peers==1),(f[:,5]>f[:,4])&(f[:,4]>0)]
 assert len(masks)==len(conditions33)==len(descriptions33)
 return np.array(masks,dtype='?').T.copy()
def combine(e,f):
 count=e[:,3:8]
 per=(count/[62,60,58,65,52]).sum(1);hits=(count>0).sum(1);n=count.sum(1)
 match=np.column_stack([(count[:,:4]>0).any(1),count>0,((count[:,:4]>0).any(1)&(e[:,17]>0)),hits>0])
 pts=np.column_stack([hits+per/10,per,n,-n,e[:,18:21].sum(1)+per/10,(e[:,13:18]>0).sum(1)+per/10,f[:,20],f[:,28]])
 return match,pts
@njit(cache=True,parallel=True)
def pool33(z,fx,gate,exists,score,offset0,spec):
 best=np.full((len(spec),T),-1,'i')
 for tag in prange(len(spec)):
  family,g,rt,first=spec[tag]
  for d in range(start,T):
   pick=-1
   for i in range(offset0[d],offset0[d+1]):
    if z[i,1]<first:continue
    if pick>=0 and z[i,1]>z[pick,1]:break
    if not exists[i,family] or not gate[i,g]:continue
    if pick<0 or score[i,rt]>score[pick,rt]:pick=i
   best[tag,d]=pick
 return best
def specifications():
 # source id, filter, score index (-1 preselected by source), first slot
 solo=np.array([[i,g,-1,0] for i in range(297) for g in range(len(conditions33))],'i')
 mixed=np.array([[297+i,g,r,k] for i in range(8) for g in useFilters for r in range(8) for k in clocks],'i')
 return np.vstack([solo,mixed])
def create(m):
 e=np.load(work/f'events{m}.npy');f=np.load(work/f'features{m}.npy')
 a=np.load(work/f'source{m}.npy');gates=gates33(m,e,f)
 specs=specifications();lim=297*len(conditions33)
 selected=np.empty((len(specs),T),'i')
 for i,(src,g,r,k) in enumerate(specs[:lim]):
  group=a[src]
  selected[i]=np.where((group>=0)&gates[group,g],group,-1)
 mixed=specs[lim:].copy();mixed[:,0]-=297
 mask,rank=combine(e,f)
 off=np.searchsorted(e[:,0],np.arange(T+1))
 selected[lim:]=pool33(e,f,gates,mask,rank,off,mixed)
 np.save(work/f'policy{m}.npy',selected)
 np.save(work/f'gate{m}.npy',gates)
 print('policy',names[m],selected.shape,round((selected[:,start:]>=0).mean(),3),flush=True)
 return selected
def grid33():
 return np.array(list(product(range(len(specifications())),range(4),[0,1,3,6],[25,45,65,85,95])),'i')
def evaluate(m,sel,s,ex,keys):
 tic=time.time()
 for name,lo,hi,cut in [('front',start,anchor,48),('full',start,T,72)]:
  path=work/f'{name}{m}.npy'
  if path.exists():continue
  # Skip only impossible configurations based on the available days in the current window.
  usable=np.sum(sel[:,lo:hi]>=0,axis=1)>=cut
  idx=np.flatnonzero(usable[keys[:,0]])
  keep=np.zeros((len(keys),10))
  keep[idx]=sweep(keys[idx],sel,lo,hi,s,ex,0)
  feasible=(keep[:,1]>=-.03)&(keep[:,3]>=cut)
  np.save(path,keep)
  print(names[m],name,len(keys),len(idx),feasible.sum(),(feasible&(keep[:,0]>=.018)).sum(),round(keep[feasible,0].max()*100,4),round(time.time()-tic,2),flush=True)
if __name__=='__main__':
 set_num_threads(8)
 for m in range(3):create(m)
 orig=execution();ex=extra();keys=grid33()
 for m in range(3):evaluate(m,np.load(work/f'policy{m}.npy'),engine33(m,orig),ex,keys)
