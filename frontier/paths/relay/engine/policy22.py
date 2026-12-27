from learn22 import *
from policy21 import execution,run,weeks,primary,describe,states,path,scenes,rules20,gates20,levels,levels20,searches,timing,order,environment,best,assemble,calc,evaluate
pools=[
 ['高位换手','单根 800 万','单根 2,000 万','昨首板','昨连板','昨炸板','昨早封少开','昨有分歧','回踩站回均价','承接后突破'],
 ['主板接力','单根 800 万','单根 2,000 万','昨首板','昨连板','昨炸板','昨非一字首板','昨有分歧','低开或下探后翻红','放量越短压'],
 ['同业观察','单根 800 万','单根 2,000 万','同行有昨日涨停','昨日同行多板','昨日未碰板的同行','昨封股溢价为正','昨封股均跌','回踩站回均价','同业扩散']]
methods=['线性与浅树合成','含封板过程的线性分','浅树分','去掉封板过程的线性分','量价排序','模型分歧扣分']
exits=['次日 09:30','次日 10:00','次日 14:30','第 2 个交易日 14:30','净分按持有期调整后择优']
ends=np.array([[1,z,0,0] for z in [0,6,42,90]],'i')
factors=intraday+hist
def allow(m,z,base,ext):
 d,u,j,cat=z.T;f=dict(zip(factors,base.T))
 first,last,locked,breaks,straight,opens,fs=ext.T
 a=f['ret'];high=f['fade'];bounce=f['bounce'];cash=f['bar'];v=f['vwap'];g=f['growth']==0
 extra=f['industry']-env[d,u,1]
 tight=(cat<=2)&(first<=5)&(opens<=1)&(locked>=32)
 loose=(cat<=2)&((opens>=1)|(first>=24))
 green=(f['change']>0)&(v>=0)
 dips=(high<=-.01)&(bounce>=.005)&green
 surge=(f['break3']>0)&green
 turn=(f['low']>0)&(a>0)&green
 above=(f['limits']>0)&(f['lockedPremium']>0)
 if m==0:
  group=(cat<=3)&(f['yAmount']>=2)&(f['lead']>0)&(a>-.06)&(a<.088)&(f['vol']>=.04)
  families=[cat==1,cat==2,cat==3,tight,loose,dips,surge]
  style=.02*np.log1p(100*cash)+.30*f['lead']+.7*f['move']+.4*high-.5*np.abs(v)+extra
 elif m==1:
  group=(cat<=3)&g&(a>-.055)&(a<.096)&(f['r10']<.60)
  families=[cat==1,cat==2,cat==3,(cat==1)&(straight==0)&(f['r10']<.30),loose,turn,surge&(f['pulse']>1.05)]
  style=a+f['move']-.4*np.abs(v)+.025*np.log1p(f['pulse'])+extra+f['speed']
 else:
  group=g&(f['yPeers']>=1)&(extra>0)&(a>-.05)&(a<.045)&(f['strong']>=1)
  families=[f['limits']>=1,f['yPeers']>=2,cat==4,above,(f['limits']>0)&(f['lockedPremium']<0),dips,(f['vwPeers']>=.5)&(f['broad']>=.5)&(f['strong']>=2)]
  style=extra+.015*f['broad']+.25*f['lead']-.6*np.abs(v)+.25*bounce+.5*f['lockedPremium']
 cond=np.column_stack([group,group&(cash>=.08),group&(cash>=.20)]+[group&u for u in families])
 return cond,style
def compile22(m):
 z,x=data();ext=enriched(z,x)
 cond,style=allow(m,z,x,ext)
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
def load22(m,engine):
 v=np.load(work/f'policy{m}.npz')
 s=list(engine);s[0]=data()[0][v['ix']];s[9]=np.zeros(len(s[0]),'i1');s[10]=ends
 s[11]=np.arange(len(s[0]),dtype='i');s[12]=clock[s[0][:,1],None].astype('i1')
 return tuple(s),v['win'],v['scores'],v['choice'],environment()[m],order
if __name__=='__main__':
 s=execution()
 for m in [1,0,2]:
  compile22(m);p=load22(m,s)
  print('test',m,evaluate(start,T,np.array([[12,1,0,0,0,0,45,300,2]],'i'),*p,0),flush=True)
  del p
