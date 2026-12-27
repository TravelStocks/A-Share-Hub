"""Freeze before the next quarter. Controls change one gate at a time."""
from policy24 import *
fixed=[12,1,0,4,1,2,45,300,2]
idle=fixed.copy();idle[6]=0
plans={};titles={}
def add(tag,name,**kw):
 p=fixed.copy()
 for k,v in kw.items():p[['time','pool','rank','exit','env','gate','budget','pause','cap'].index(k)]=v
 plans[tag]=p;titles[tag]=name
add('fixed','全天扫描')
add('legacy','原三时点',time=13)
for i,label in enumerate(['基础范围','单根 800 万','单根 2,000 万','近端 2–4 日','中段 5–7 日','远端 8–10 日','事件分组','缩量回调','回落修复','突破或扩散']):
 if i!=1:add('p'+str(i),label,pool=i)
add('noSequence','基础特征线性分',rank=3)
add('linear','含调整过程的线性分',rank=1)
add('tree','浅树排序',rank=2)
add('shape','量价排序',rank=4)
add('conservative','按分歧扣分',rank=5)
add('market','专属环境确认',env=3)
add('unfiltered','不设净分门槛',gate=0)
for e in range(4):add('sale'+str(e),exits[e]+'卖',exit=e)
for i in range(12):add('time'+str(i),'只看 '+times[i],time=i)
walks=dict(walk='逐季综合选择',walk3='逐季 · 原三时点',walk12='逐季 · 全天扫描',walkNew='逐季 · 调整阶段',walkAgain='逐季 · 本日确认',walkShort='逐季 · 次日早盘',defense='逐季 · 先控回撤',consistent='逐季 · 两段均盈利')
posts=dict(maxRet='事后 · 基准最高',floor='事后 · 延迟后仍较高',trimmed='事后 · 兼顾最弱年份')
labels={**walks,**titles,**posts}
groups={'逐季检验':list(walks),'固定规则':[k for k in plans if not k.startswith('time')],'单时点对照':[k for k in plans if k.startswith('time')],'全期事后筛选':list(posts)}
spec=[[12,13,14,15,16,17],[0,1,3,4,5,6,7,8,9],[0,1,2,4],[0,1,2,3,4],[0,1,3],[0,4],[(30,250,2),(50,300,2)]]
def grid24():
 return np.array([[tm,p,r,b,c,a,*t] for tm,p,r,b,c,a,t in itertools.product(*spec)],'i')
def train24(m,pack):
 t=time.time();grid=grid24();result={}
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(lo-360,start23)
  z=np.stack([evaluate(pre,lo,grid,*pack,k) for k in primary],axis=1)
  ret,dd,mdd,n,vol,total,win,worst,trim,half,best=z.transpose(2,0,1)
  mintrades=max(12,round(.08*(lo-pre)))
  ok=(n.min(1)>=mintrades)&(dd.min(1)>=-.03)
  score=.25*ret.min(1)+.25*ret.mean(1)+.25*trim.min(1)+.25*half.min(1)+.055*dd.mean(1)+.012*mdd.min(1)-.025*vol.mean(1)
  g=score.reshape(tuple(map(len,spec)))
  smooth=.45*g+.15*np.median(g,axis=5,keepdims=True)+.15*np.median(g,axis=2,keepdims=True)+.15*np.median(g,axis=4,keepdims=True)+.1*np.median(g,axis=3,keepdims=True)
  maskSet=dict(walk=ok,walk3=ok&(grid[:,0]==13),walk12=ok&(grid[:,0]==12),walkNew=ok&((grid[:,1]>=3)&(grid[:,1]<=7)),
               walkAgain=ok&(grid[:,1]>=8),walkShort=ok&(grid[:,3]<=1),
               defense=ok&(mdd.min(1)>=-.15)&(grid[:,6]<=30)&(ret.min(1)>0),
               consistent=ok&(half.min(1)>0)&(trim.min(1)>0))
  for tag,mask in maskSet.items():
   q=dict(start=date(lo),end=date(hi-1),first=date(pre),last=date(lo-1),minimum=mintrades,eligible=int(mask.sum()),tested=len(grid),fallback=not mask.any())
   if mask.any():
    i=int(np.argmax(np.where(mask,smooth.ravel(),-np.inf)))
    q.update(plan=grid[i].tolist(),training=z[i].tolist(),value=float(smooth.ravel()[i]))
   else:q.update(plan=idle,training=[])
   result.setdefault(tag,[]).append(q)
  print(names[m],date(lo),len(grid),int(ok.sum()),round(time.time()-t,2),flush=True)
 save(work/f'walk{m}.json',result)
 for tag,lst in result.items():
  curve=calc(path([a['plan'] for a in lst]),pack)[0]
  print(names[m],tag,np.round(curve[[1,2,4,5,6]]*[100,100,100,100,1],4),flush=True)
def screen(m,pack):
 z=evaluate(start,T,np.array(list(plans.values()),'i'),*pack,0)
 for name,v in zip(plans,z):print(names[m],name,np.round(v[:4]*[100,100,100,1],3),flush=True)
if __name__=='__main__':
 s=execution()
 for m in ([int(u) for u in sys.argv[1:]] or [1,0,2]):
  p=load24(m,s);screen(m,p);train24(m,p);del p
