"""Order the current pool only. A failed fill never gives a retrospective substitution."""
from fit28 import *
from export26 import code,at,stamp,table
from compare27 import metricTitles
from research26 import inbound
from search27 import rungrid
import datetime as dt
legacy=[0,4,7,9]
ranks=['原模型合成','原模型扣 0.5 倍分差','原模型扣 1 倍分差','原模型扣 1.5 倍分差','按股票日加权 · 线性','按出现次数加权 · 线性','去掉未卖完样本 · 线性','按股票日加权 · 浅树','按股票日加权 · 合成','合成扣 0.5 倍分差','合成扣 1 倍分差','合成扣 1.5 倍分差','下行损失扣分','两代模型合成','两代模型相互确认','首选优势至少 25 基点','只选两代模型共同首选','有第二只也达标','只看唯一正分','有备选就选第二位']
notes=['沿用上轮线性 36% 加浅树 64% 的合成分。']+['沿用上轮合成分，扣除两模型分差绝对值的 '+s+' 倍。' for s in ['0.5','1','1.5']]+['同只股票同日出现多次，合计训练权重配额为一，另按离季初的时间衰减。','每次出现各占一份权重，保留时间衰减。','按股票日加权，排除第七日仍有未完成标签的行。','按股票日加权，使用 55 轮浅树。','按股票日加权，线性 36% 加浅树 64%。']+['新合成分扣除两模型分差绝对值的 '+s+' 倍。' for s in ['0.5','1','1.5']]+['新合成分扣除线性模型预估负收益幅度的四分之一，负估计按零。','两代合成分的均值。','两代合成分的均值减去差距绝对值，最大值须为正。','新合成分排名第一，若有第二只，调整后领先至少 25 基点。','两代合成分各自的正分第一名相同。','新合成分前两名均为正，选第一。','新合成分第一名为正，其余均不为正。','新合成分前两名均为正则直接选第二，否则保留正分第一名。']
ranks+=['顺序 · 线性','顺序 · 浅树','顺序 · 合成','顺序 · 扣半倍分差','顺序 · 扣一倍分差','顺序 · 扣一点五倍分差','只用每日首次训练','顺序与原合成各半','顺序 · 首选优势至少 25 基点','顺序 · 两模型共同首选','顺序 · 只选唯一正分','顺序 · 有备选就选第二位']
notes+=['同股第 n 次出现时训练权重为 1/n，叠加时间衰减。使用线性模型。','顺序加权的浅树分。','顺序加权的线性 36% 加浅树 64%。']+['顺序合成分扣除两模型分差绝对值的 '+t+' 倍。' for t in ['0.5','1','1.5']]+['只用每天每只股票第一次符合条件的样本训练线性分，盘中可多次评估。','顺序合成分和上轮合成分各一半。','同刻有其他候选时，顺序合成分调整后须领先至少 25 基点。','顺序线性和浅树评分各自排名第一且都为正。','只在顺序合成分第一名为正，其余均非正时考虑。','若顺序合成分前两名均为正，直接选第二，否则保留正分第一名。']
assert len(notes)==len(ranks)
@njit(cache=True)
def pair(z,val):
 n,r,h=val.shape
 first=np.full((T,45,r,h),-1,'i');second=first.copy()
 count=np.zeros((T,45),'i')
 for i in range(n):
  d,k=z[i,0],z[i,1]
  if d<start23:continue
  count[d,k]+=1
  for v in range(r):
   for e in range(h):
    a=first[d,k,v,e];b=second[d,k,v,e]
    if a<0 or val[i,v,e]>val[a,v,e]:
     second[d,k,v,e]=a;first[d,k,v,e]=i
    elif b<0 or val[i,v,e]>val[b,v,e]:second[d,k,v,e]=i
 return first,second,count
def load28(m,engine,complete=True):
 ix=np.load(old25/'build'/f'policy{m}.npz')['ix']
 s=list(engine);z=data()[0][ix];d,u,j,_=z.T
 s[0]=z;s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=clock[u,None].astype('i1')
 a=np.load(old25/'build'/'alpha.npz')
 prior=a['prior'][d*45+u];x,y,plain=a['pred'][ix].transpose(1,0,2)
 base=.36*x+.64*y
 old=base[:,None,:]-np.asarray([multipliers[k] for k in legacy],'f')[None,:,None]*np.abs(x-y)[:,None,:]+prior[:,None,:]
 one,tree,repeat,clear,down=np.load(work/'rated.npy',mmap_mode='r')[ix].transpose(1,0,2)
 mix=.36*one+.64*tree;pen=np.abs(one-tree)
 raw=[one,repeat,clear,tree,mix,mix-.5*pen,mix-pen,mix-1.5*pen,mix-.25*np.maximum(0.,down),.5*(mix+base),.5*(mix+base)-np.abs(mix-base)]
 raw+=[mix]*5
 if complete:
  lin1,tree1,first1=np.load(work/'clock.npy',mmap_mode='r')[ix].transpose(1,0,2)
  m1=.36*lin1+.64*tree1;p1=np.abs(lin1-tree1)
  raw+=[lin1,tree1,m1,m1-.5*p1,m1-p1,m1-1.5*p1,first1,.5*(m1+base)]+[m1]*4
 pred=np.concatenate([old,np.stack(raw,axis=1)+prior[:,None,:]],axis=1)
 adjust=pred/np.sqrt(np.array([1.,1.,1.,2.],'f'))
 chosen=adjust.argmax(axis=2).astype('i1')
 score=np.concatenate([pred,np.take_along_axis(pred,chosen[:,:,None],axis=2)],axis=2)
 rank=np.concatenate([pred,adjust.max(axis=2,keepdims=True)],axis=2)
 assert np.isfinite(score[d>=start23]).all()
 first,second,n=pair(z,rank)
 # Apply quality thresholds before the next bar. All variants use same stock pool.
 k=np.arange(5)
 f=first[:,:,8];g=second[:,:,8];a=first[:,:,0]
 bpos=(g>=0)&(rank[g,8,k]>0)
 take=first.copy()
 take[:,:,15]=np.where((g<0)|(rank[f,8,k]-rank[g,8,k]>=.0025),f,-1)
 take[:,:,16]=np.where((f==a)&(rank[a,0,k]>0),f,-1)
 take[:,:,17]=np.where(bpos,f,-1)
 take[:,:,18]=np.where(bpos,-1,f)
 take[:,:,19]=np.where(bpos,g,f)
 if complete:
  f=first[:,:,22];g=second[:,:,22];a=first[:,:,20];b=first[:,:,21]
  bpos=(g>=0)&(rank[g,22,k]>0)
  take[:,:,28]=np.where((g<0)|(rank[f,22,k]-rank[g,22,k]>=.0025),f,-1)
  take[:,:,29]=np.where((a==b)&(rank[a,20,k]>0)&(rank[b,21,k]>0),a,-1)
  take[:,:,30]=np.where(bpos,-1,f)
  take[:,:,31]=np.where(bpos,g,f)
 gates,_=flags(m,bars(),market()[:,:,0])
 aux=(first,second,n,rank,ix)
 return (tuple(s),take[:,:,None],score,chosen,gates,order),aux
def seq27(m,tag='joint'):
 a=get(r27/'build'/f'walk{m}.json')[tag]
 z=path([x['plan'] for x in a])
 for d in range(start,T):
  if z[d,6]>0:z[d,1]=legacy.index(int(z[d,1]))
  else:z[d,1]=0
 return z
def check(m,p,ex):
 base=get(r27/'release'/f'{names[m]}.json')['accounts']['joint']
 z=seq27(m)
 for ik,kind in enumerate(scenes.values()):
  v=sim27(z,p,ex,kind,ik==0)
  if ik==0:
   for j,name in enumerate(['daily','orders','reviews']):np.testing.assert_array_equal(v[3+j],base[name])
  np.testing.assert_allclose(metrics26(v),base['scenario'][ik],atol=1e-11)
def fixed(m,p,ex):
 check(m,p,ex)
 for r in range(len(ranks)):
  z=seq27(m);z[:,1]=r
  sim=sim27(z,p,ex)
  print(m,r,ranks[r],np.round(np.asarray(metrics26(sim))[[0,1,2,6,7]]*100.,3),int(sim[0][6]),flush=True)
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,aux=load28(m,engine);fixed(m,p,ex);del p,aux;gc.collect()
