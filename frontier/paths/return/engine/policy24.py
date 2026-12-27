"""Three prior-leader rules with a common investable universe."""
from base24 import *
pools=[
 ['强股换手','单根 800 万','单根 2,000 万','近端 2–4 日','中段 5–7 日','远端 8–10 日','曾连续涨停','回撤后缩量','均价上方修复','越过昨日高点'],
 ['前板主板股','单根 800 万','单根 2,000 万','近端 2–4 日','中段 5–7 日','远端 8–10 日','首板后调整','回撤后缩量','水下转强','重新站回板价'],
 ['行业领先的主板股','单根 800 万','单根 2,000 万','近端 2–4 日','中段 5–7 日','远端 8–10 日','同行昨日涨停','回撤后缩量','均价上方修复','同行多数站稳']]
methods=['线性与浅树合成','含调整过程的线性分','浅树分','基础量价线性分','策略形态排序','模型分歧扣分']
definitions=[
 ['昨日成交至少 2 亿元，涨停前五日含当日累计涨幅超过 8%，今涨跌幅在 −6% 与 +8.8% 之间，累计成交量达到昨日 4%。','事件日连板数至少为二。','涨幅为正，站上或等于分时均价，最近五分钟收涨，且从日低反弹至少 0.5%。','站上或等于分时均价，最近五分钟收涨，现价超过昨日高点。'],
 ['主板，昨日相对板价低于 +6%，今涨跌幅在 −5.5% 与 +9.6% 之间，昨日十日涨幅低于 60%。','事件日为首板，昨收低于涨停收盘。','日内触及昨收或更低，当前已翻红且不低于均价，最近五分钟收涨。','昨日低于板价，当前重返板价，站上或等于均价，最近五分钟收涨。'],
 ['主板，至少一只同行在同一观察范围内，同行均涨超过全市场，至少一只同行上涨 2%，今涨跌幅在 −5% 与 +4.5% 之间。','同行昨日收盘涨停家数至少为一。','涨幅为正，站上或等于分时均价，最近五分钟收涨，且从日低反弹至少 0.5%。','同行至少半数上涨且至少半数不低于各自均价，至少两只上涨 2%。']]
def allowed(m,z,x):
 d,u,j,age=z.T;f=dict(zip(fields,x.T));a=f['ret'];v=f['vwap'];cash=f['bar'];since=f['since'];g=f['growth']==0
 extra=f['industry']-env[d,u,1];good=(v>=0)&(f['change']>0);bounce=good&(a>0)&(f['bounce']>=.005)
 shrink=(since<0)&(f['resetQty']<.8)
 if m==0:
  group=(f['yAmount']>=2)&(f['eventLift']>.08)&(a>-.06)&(a<.088)&(f['vol']>=.04)
  unique=f['eventBoards']>=2;last=good&(f['distHigh']>0)
  style=.02*np.log1p(100*cash)+.3*f['lead']+.7*f['move']+.4*f['fade']-.5*np.abs(v)+extra
 elif m==1:
  group=g&(since<.06)&(a>-.055)&(a<.096)&(f['r10']<.60)
  unique=(f['eventBoards']==1)&(since<0);bounce=(f['low']>0)&(a>0)&good;last=good&(since<0)&((1+since)*(1+a)>=1-1.e-6)
  style=a+f['move']-.4*np.abs(v)+.025*np.log1p(f['pulse'])+extra+f['speed']
 else:
  group=g&(f['sectorAge']>=1)&(extra>0)&(a>-.05)&(a<.045)&(f['strong']>=1)
  unique=f['yPeers']>=1;last=(f['vwPeers']>=.5)&(f['broad']>=.5)&(f['strong']>=2)
  style=extra+.015*f['broad']+.25*f['lead']-.6*np.abs(v)+.25*f['bounce']+.5*f['lockedPremium']
 families=[age<=4,(age>=5)&(age<=7),age>=8,unique,shrink,bounce,last]
 cond=np.column_stack([group,group&(cash>=.08),group&(cash>=.20)]+[group&u for u in families])
 return cond,style

def compile24(m):
 z,x=data()
 cond,style=allowed(m,z,x)
 ix=np.flatnonzero(cond[:,0]);z=z[ix];cond=cond[ix]
 d,u,j,cat=z.T
 v=np.load(work/'alpha.npz')
 prior=v['prior'][d*12+u];linear,tree,plain=v['pred'][ix].transpose(1,0,2)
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
def load24(m,engine):
 v=np.load(work/f'policy{m}.npz')
 s=list(engine);s[0]=data()[0][v['ix']];s[9]=np.zeros(len(s[0]),'i1');s[10]=ends
 s[11]=np.arange(len(s[0]),dtype='i');s[12]=clock[s[0][:,1],None].astype('i1')
 return tuple(s),v['win'],v['scores'],v['choice'],environment()[m],order
if __name__=='__main__':
 s=execution()
 for m in [1,0,2]:
  compile24(m);p=load24(m,s)
  print('test',m,evaluate(start,T,np.array([[12,1,0,0,0,0,45,300,2]],'i'),*p,0),flush=True)
  del p
