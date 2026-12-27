"""Forecast the remainder of the day once. Only the first eligible observation can set its probabilities."""
from fit29 import *
from walk28 import grid
from collections import defaultdict
# Rank runs against open information only; all entry controls require a positive original score.
# First four are the exact R27 alternatives, used for regression checks.
gates29=['原合成','原分差扣半倍','原分差扣一倍','原分差扣一点五倍',
 '首次入池','第一次收过昨高','首次入池后十分钟内','首根后再出现','首次站稳分至少五成','首次站稳分至少六成',
 '首次再涨分至少三成','首次转弱分至多四成','首次复现分至少四成','首次再涨与转弱差不低于负一成','首次再涨高于转弱','首次站稳且再涨',
 '按首次站稳排序','按首次再涨排序','按首次转弱从低到高','按首次复现排序','按首次强弱差排序','首次合成与强弱差','首次扣分与强弱差','收过昨高且强弱差靠前',
 '早期强弱差','早期少转弱','早期站稳','早期合成与强弱差','持续使用站稳分','持续使用复现分','持续使用强弱差','持续使用强弱排序',
 '首次扣分且再涨','首次扣分且少转弱','首次扣分且复现','首次扣分且站稳','按出现时点调整再涨','按出现时点调整转弱','首次相对强弱','首次相对强弱加权',
 '按首次净收益预测','首次收益与强弱差','收过昨高且站稳','收过昨高且复现']
details29=['沿用原合成分。','原合成扣除两模型分差的一半。','原合成扣除两模型分差。','原合成扣除两模型分差的 1.5 倍。',
 '今天首次进入公共池。','本次正好是今日第一根收盘价超过昨高的五分钟线。','距首次入池不超过两根交易线。','已出现过一次，后续再次入池。',
 '首次入池，站稳分至少 50%。','首次入池，站稳分至少 60%。','首次入池，再涨分至少 30%。','首次入池，转弱分不超过 40%。','首次入池，复现分至少 40%。',
 '首次入池，再涨分减转弱分至少 −10 个百分点。','首次入池，再涨分高于转弱分。','首次入池，站稳分至少 50% 且再涨分至少 30%。',
 '首次入池，站稳分最高者优先。','首次入池，再涨分最高者优先。','首次入池，转弱分最低者优先。','首次入池，复现分最高者优先。','首次入池，再涨与转弱分差最高者优先。',
 '首次入池，原排序分加上再涨与转弱分差的 2%。','首次入池，扣半倍分差后再加上强弱差的 2%。','今日第一次收过昨高，再涨与转弱分差最高者优先。',
 '距首次入池最多两根，再涨与转弱分差至少 −10 个百分点。','距首次入池最多两根，转弱分至多 40%。','距首次入池最多两根，站稳分至少 50%。','距首次入池最多两根，原排序分加上强弱差的 2%。',
 '使用首次入池时的站稳分，至少 50%。','使用首次入池时的复现分，至少 40%。','使用首次入池时的强弱差，至少 −10 个百分点。','使用首次入池时的强弱差，差值最高者优先。',
 '首次入池，扣半倍模型分差，再涨分至少 30%。','首次入池，扣半倍模型分差，转弱分至多 40%。','首次入池，扣半倍模型分差，复现分至少 40%。','首次入池，扣半倍模型分差，站稳分至少 50%。',
 '首次入池，再涨分不低于本时段训练样本再涨率。','首次入池，转弱分不高于本时段训练样本转弱率。','首次入池，强弱差不低于本时段训练样本的再涨率减转弱率。','首次入池，在原排序分上加 2% 的相对强弱差。',
 '首次入池，使用仅训练首次记录的线性净分。','首次入池，首次记录线性分加上强弱差的 2%。','今日第一次收过昨高，站稳分至少 50%。','今日第一次收过昨高，复现分至少 40%。']
assert len(gates29)==len(details29)==44
bands29=[0,1,3,6,12,24,33,37,45]
def priors():
 # Use already fitted quarter priors. This file never opens the realised outcomes.
 return np.array(get(pub/'priors.json')['priors'],dtype='f')
def view29(m):
 ix=np.load(old25/'build'/f'policy{m}.npz')['ix']
 allz,x=data()
 z=allz[ix];d,k,j,age=z.T
 f=np.load(work/'input.npz');ids=f['ix'][ix];src=f['src'][ids];pred=f['pred'][ids]
 tick=allz[src,1]
 assert np.all(tick<=k) and np.array_equal(allz[src][:,[0,2]],z[:,[0,2]])
 birth=x[ix,fields.index('firstAbove')].astype('i')
 assert np.all(birth<=tick)
 p0=priors()
 qi=np.maximum(0,np.searchsorted(qs,d,side='right')-1)
 slot=np.searchsorted(bands29,tick,side='right')-1
 hist=p0[qi,slot]
 strong,run,weak,repeat=pred.T
 edge=run-weak
 rel=edge-(hist[:,1]-hist[:,2])
 fresh=tick==k;first=birth==k;soon=k-tick<=2
 assert not (first&~fresh).any()
 a=strong>=.50;b=run>=.30;c=weak<=.40;e=repeat>=.40;g=edge>=-.10
 yes=np.ones(len(k),bool)
 conditions0=[yes]*4+[fresh,first,soon,~fresh,fresh&a,fresh&(strong>=.60),fresh&b,fresh&c,fresh&e,fresh&g,fresh&(edge>0),fresh&a&b,
 fresh,fresh,fresh,fresh&np.isfinite(repeat),fresh,fresh,fresh,first,soon&g,soon&c,soon&a,soon, a,e,g,yes, fresh&b,fresh&c,fresh&e,fresh&a, fresh&(run>=hist[:,1]),fresh&(weak<=hist[:,2]),fresh&(rel>=0),fresh,fresh,fresh,first&a,first&e]
 valid=np.stack(conditions0,axis=1)
 assert valid.shape[1]==len(gates29)
 u=np.load(old25/'build'/'alpha.npz')
 prior=u['prior'][d*45+k];x1,x2,_=u['pred'][ix].transpose(1,0,2)
 raw=.36*x1+.64*x2
 original=raw[:,None,:]-np.asarray([multipliers[kk] for kk in legacy],'f')[None,:,None]*np.abs(x1-x2)[:,None,:]+prior[:,None,:]
 pre=np.load(r28/'build'/'clock.npy',mmap_mode='r')[ix,2]+prior
 pred0=np.concatenate([original,pre[:,None,:]],axis=1)
 adj=pred0/np.sqrt(np.array([1.,1.,1.,2.],'f'))
 chosen=adj.argmax(axis=2).astype('i1')
 rank=np.concatenate([pred0,adj.max(axis=2,keepdims=True)],axis=2)
 sc=np.concatenate([pred0,np.take_along_axis(pred0,chosen[:,:,None],axis=2)],axis=2)
 index=np.zeros(len(gates29),'i');index[:4]=np.arange(4);index[[22,32,33,34,35]]=1;index[[40,41]]=4
 return z,ix,tick,birth,pred,hist,valid,index,sc,rank,chosen
@njit(cache=True)
def winners(z,pred,hist,valid,index,rank,lo,n):
 w=np.full((n,45,1,len(index),5),-1,'i')
 best=np.full((n,45,len(index),5),-1.e9,np.float64)
 for i in range(len(z)):
  d,k=z[i,0],z[i,1]
  if d<lo:continue
  a,b,c,e=pred[i];diff=b-c
  for q in range(len(index)):
   if not valid[i,q]:continue
   for s in range(5):
    raw=rank[i,index[q],s]
    if raw<=0:continue
    v=float(raw)
    if q==16:v=a
    elif q==17:v=b
    elif q==18:v=-c
    elif q==19:v=e
    elif q in (20,23,31):v=diff
    elif q in (21,22,27,41):v=raw+.02*diff
    elif q==39:v=raw+.02*(diff-(hist[i,1]-hist[i,2]))
    if v>best[d,k,q,s]:best[d,k,q,s]=v;w[d,k,0,q,s]=i
 return w
def bundle(m,engine):
 a=view29(m);z,ix,tick,birth,pred,hist,valid,idx,sc,rank,chosen=a
 w=winners(z,pred,hist,valid,idx,rank,start23,T)
 s=list(engine);s[0]=z;s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=clock[z[:,1],None].astype('i1')
 gates,_=flags(m,bars(),market()[:,:,0])
 return (tuple(s),w,np.ascontiguousarray(sc[:,idx]),np.ascontiguousarray(chosen[:,idx]),gates,order),a
def frozen(m,r):
 z=seq27(m);z[:,1]=r
 return z
def smoke():
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle(m,engine);check(m,p,ex)
  print('original identical',names[m],flush=True)
  for r in range(len(gates29)):
   v=metrics26(sim27(frozen(m,r),p,ex))
   print(m,r,gates29[r],v[4],np.round(np.array(v)[[0,1,2,6,7]]*100,3),flush=True)
  del p,a;gc.collect()
if __name__=='__main__':smoke()
