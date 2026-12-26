"""A common event clock, three different style rules and paired reference universes."""
from universe import *
import itertools,hashlib
from functools import lru_cache
flavors=['早盘预测','尾盘预测','回撤惩罚','综合排序','低波动优先','量价排序']
universes=['同行','联动股','同时确认','任意确认']
forms=[['大额换手','强股分歧','加速再起','合并候选','容量确认','强势回流'],['低位首冲','接力换手','反包修复','合并候选','三步转强','早封助攻'],['趋势过顶','强势回踩','板块补涨','合并候选','参照有效','首破确认']]
conditions=['全时段','上涨占比 ≥ 50%','上涨占比 ≥ 55% 且均涨 < 1.25%','站上月线且上涨占比 ≥ 45%','昨板有溢价且封板率 ≥ 50%','昨板转弱但广度回升','涨停至少 10 家且跌停不足 10 家','市场均涨 0 至 1%','涨停多于跌停且波动适中','上涨占比 ≥ 40% 且回升超 6 个百分点、均涨 < 1.5%']
@njit(cache=True)
def sequence(rec,tape,ref,high5,times):
 answer=np.zeros((len(rec),2),np.bool_)
 for n in range(len(rec)):
  d,u,j,mask,mode=rec[n];t=times[u]
  if (mask&(8|16|32|64))==0 or t<2:continue
  price=ref[d,j];z=tape[d,j];phase=0;ceiling=0.;value=0.;shares=0.;beyond=False
  for k in range(t+1):
   o=z[k,0]/100.;h=z[k,1]/100.;l=z[k,2]/100.;c=z[k,3]/100.
   shares+=z[k,4];value+=z[k,5]*100
   if shares<=0 or c<=0:continue
   avg=max(l if k==0 else 0.,value/shares)
   # A price crosses the prior close, holds for one other complete bar, then breaks its first wave.
   if phase==0:
    if c>price and (o<=price or (k>0 and z[k-1,3]/100.<=price)):phase=1
   elif phase==1:
    if min(c,l)>=price*.998 and c>=avg:phase=2
    elif c<price:phase=0
   elif phase==2:
    if c<price or c<avg:phase=0
    elif c>ceiling and c>=avg and c>o:
     if k==t:answer[n,0]=True
     phase=3
   ceiling=max(ceiling,h)
   if k<t and c>high5[d,j]+.001:beyond=True
  if not beyond and t>=5 and z[t,3]/100.>high5[d,j]+.001 and z[t,4]>=1.3*np.mean(z[t-5:t,4]) and z[t,3]*.01*shares>=value:answer[n,1]=True
 return answer
def raw_gates():
 a=np.load(out/'state.npy')
 br,avg,repair,ups,downs,prem,idx,seal,std,slope,adv,median=a.transpose(2,0,1)
 x=np.stack([br>=0,br>=.50,(br>=.55)&(avg<.0125),(idx>0)&(br>=.45),(prem>0)&(seal>=.50),(prem<0)&(repair>.06),(ups>=10)&(downs<10),(avg>0)&(avg<.01),(br>=.42)&(ups>downs)&(std<.026),(br>=.4)&(repair>.06)&(avg<.015)],axis=2)
 return x
@njit(cache=True)
def winners(rec,live,styles,forecasts,cut,n):
 result=np.full((n,4,3,2,6,4,6),-1,np.int32)
 # First listing uses the site's board restriction. The second allows growth constituents.
 for i in range(len(rec)):
  d,u,j,flags,mode=rec[i]
  if d<cut:continue
  for m in range(3):
   if not styles[i,m,3]:continue
   for b in range(2):
    if b==0 and m>0 and not live[i]:continue
    for p in range(6):
     if not styles[i,m,p]:continue
     for q in range(4):
      if (q==0 and mode&1==0) or (q==1 and mode&2==0) or (q==2 and mode!=3):continue
      for s in range(6):
       h=result[d,u,m,b,p,q,s]
       if np.isfinite(forecasts[i,s]) and (h<0 or forecasts[i,s]>forecasts[h,s]):
        result[d,u,m,b,p,q,s]=i
 return result
def buildsteps():
 rec=np.load(out/'signals.npy')
 f=np.load(path/'features.npz')
 a=sequence(rec,loadbars(),f['ref'][offset:],f['high5'][offset-1:-1],times)
 np.save(out/'sequence',a)
 print('sequence',a.sum(axis=0),flush=True)
def build():
 rec=np.load(out/'signals.npy');steps=np.load(out/'sequence.npy')
 x=np.load(out/'X.npy',mmap_mode='r');features={key:x[:,i] for i,key in enumerate(json.loads((out/'names.json').read_text()))}
 pred=np.load(out/'est.npy')
 cut=ds.searchsorted('2023')
 assert np.all(np.isfinite(pred[rec[:,0]>=cut]))
 m1,m2,risk,win=pred.T
 mix=.25*m1+.25*m2+.25*risk+.015*(win-.5)
 conservative= .4*(m1+m2)+.018*(win-.5)-.15*features['vol20']
 simple=features['peerR']*.4+features['sectorR']*.4+features['speed']*.12+features['ret']*.24+.003*features['activity']+.0025*features['cash']+.002*features['peerS']-.15*abs(features['gap'])
 signals=np.column_stack([m1,m2,risk,mix,conservative,simple]).astype('f')
 main=features['growth']==0
 styles=np.zeros((len(rec),3,6),bool)
 for m in range(3):
  for s in range(3):styles[:,m,s]=(rec[:,3]&(1<<(3*m+s)))>0
  styles[:,m,3]=styles[:,m,:3].any(axis=1)
 styles[:,0,4]=styles[:,0,3]&(features['cash']>=0)&(features['ret']>.025)&(features['sectorStrong']>=2)&(features['away']>=0)
 styles[:,0,5]=styles[:,0,3]&(features['peerN']>=6)&(features['peerS']>=2)&(features['peerMove']>0)&(features['turnover']>=.02)
 styles[:,1,4]=steps[:,0]&styles[:,1,3]
 styles[:,1,5]=styles[:,1,3]&(((features['first_min']<=60)&(features['lastBoardAge']<=4))|((features['sectorUp']>=1)&(features['peerUp']>=1)))
 refs=np.load(base/'refs/refs.npz')
 assert str(refs["signals_sha256"])==hashlib.sha256((out/"signals.npy").read_bytes()).hexdigest()
 assert len(refs['ref_a'])==len(rec)
 styles[:,2,4]=styles[:,2,3]&(refs['ref_a']>=0)&(refs['ref_b']>=0)&refs['before_complete'].astype(bool)&~refs['failed_before'].astype(bool)
 styles[:,2,5]=styles[:,2,0]&steps[:,1]&(features['priorLead']>0)
 picks=winners(rec,main,styles,signals,cut,T)
 print('choices',picks.shape,'counts',styles[rec[:,0]>=start].sum(axis=0),flush=True)
 np.save(out/'selected',picks)
 np.save(out/'ranking',signals)
 np.save(out/'eligibility',styles)
if __name__=='__main__':
 if '--build' not in sys.argv:buildsteps()
 if '--steps' not in sys.argv:build()
