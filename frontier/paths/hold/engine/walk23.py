"""Independent system-level search. All trade decisions freeze before each test quarter."""
from policy23 import *
from numba import set_num_threads
modes={'walk':'逐季综合','base':'上轮逐季原样复跑','pureGap':'原方案加隔夜过滤','pureSell':'原方案加提前退出','overlay':'原方案同时调整两项',
 'rank':'原方案偏向隔夜较强','switch':'逐季只调两项','admit':'逐季只调入场','depart':'逐季只调卖点',
 'short':'逐季当日择机退出','fixed':'固定持至次日 14:30','stop':'不含预测的均价退出',
 'fixedRisk':'固定规则加两项','dynamic':'有盈利记录才采用','cautious':'逐季限制最大回撤'}
postTitles={'maxRet':'全期事后 · 基准较高','floor':'全期事后 · 五种最低较高','trimmed':'全期事后 · 兼顾弱分段'}
groups23={'季度滚动':['walk','short','dynamic','cautious','switch','admit','depart'],'原方案对照':['base','pureGap','pureSell','overlay','rank'],'固定条件':['fixed','fixedRisk','stop'],'隔夜条件':[],'次日卖点':[],'事后搜索':list(postTitles)}
for i in range(1,len(gaps)):
 modes['gap'+str(i)]=gaps[i];groups23['隔夜条件'].append('gap'+str(i))
for i in range(1,len(sells)):
 modes['sell'+str(i)]=sells[i];groups23['次日卖点'].append('sell'+str(i))
modes.update(postTitles)
space=[[0,3,11,12,13,16,17],[0,1,3,5,8,9],[(0,0),(0,1),(0,4),(0,7),(6,0),(7,0),(9,0),(10,0)],[(2,0),(2,1),(2,4),(2,6),(3,2),(4,0),(4,1)],[0,1,3],[0,2],[30,50]]
def grid23():
 return np.array([[tm,p,r,b,c,a,sz,250 if sz==30 else 300,2,g,s] for tm,p,(r,g),(b,s),c,a,sz in itertools.product(*space)],'i')
def smooth23(score):
 g=score.reshape(tuple(map(len,space)))
 return (.40*g+.13*np.median(g,axis=2,keepdims=True)+.13*np.median(g,axis=3,keepdims=True)
  +.11*np.median(g,axis=4,keepdims=True)+.13*np.median(g,axis=5,keepdims=True)+.10*np.median(g,axis=1,keepdims=True)).ravel()
def stats23(v):
 r,d,m,n,vol,_,_,w,trim,half,best=v.transpose(2,0,1)
 sc=.30*r.min(1)+.17*r.mean(1)+.26*trim.min(1)+.27*half.min(1)+.09*d.mean(1)+.018*m.min(1)-.031*vol.mean(1)
 return sc,r,d,m,n,trim,half
def maintrain(m,p,grid):
 out={};t0=time.time()
 for l,h in zip(qs[4:-1],qs[5:]):
  left=max(l-360,start23);threshold=max(16,round((l-left)*.08))
  z=np.stack([batch23(left,l,grid,*p,k) for k in primary],axis=1)
  raw,r,d,md,n,tr,half=stats23(z);score=smooth23(raw)
  ok=(n.min(1)>=threshold)&(d.min(1)>=-.03)
  variants=dict(walk=ok,short=ok&(grid[:,3]==2),dynamic=ok&(r.min(1)>0)&(tr.min(1)>0)&(half.min(1)>0),
    cautious=ok&(md.min(1)>=-.15)&(grid[:,6]<=30))
  for tag,mask in variants.items():
   j=int(np.argmax(np.where(mask,score,-np.inf)))
   b=dict(start=date(l),end=date(h-1),first=date(left),last=date(l-1),minTrades=threshold,eligible=int(mask.sum()),tested=len(grid),plan=grid[j].tolist(),fallback=not mask.any())
   if not mask.any():b['plan'][6]=0
   else:b.update(training=z[j].tolist(),value=float(score[j]))
   out.setdefault(tag,[]).append(b)
  print(names[m],date(l),len(grid),ok.sum(),round(time.time()-t0,1),flush=True)
 return out
def vec(curve):
 a,w=curve[:2];return [*a[[1,2,4,6,8,5,7,3]],(w.sum()-np.convolve(w,np.ones(4),'valid').max())/(len(w)-4),min(w[:len(w)//2].mean(),w[len(w)//2:].mean()),(w.sum()-w.max())/(len(w)-1)]
def overlays(m,p,out):
 # The original R22 walk starts 2024. First two quarters retain original conditions.
 old=get(release22/'report.json')['models'][names[m]]['accounts']['walk']
 base=baseplan(m)
 experiments=list(itertools.product(range(9),range(9)))
 v=np.array(experiments)
 merge=dict(switch=np.ones(len(v),bool),admit=v[:,1]==0,depart=v[:,0]==0)
 for idx,(l,h) in enumerate(zip(qs[4:-1],qs[5:])):
  pre=max(start,l-360)
  if idx>=2:
   def retro(pair):
    plan=base.copy();plan[:,9:]=pair
    return [vec(replay(plan,p,k,False,pre,l)) for k in primary]
   z=np.array([retro(a) for a in experiments])
   raw,r,d,md,n,tr,half=stats23(z)
   ok=(n.min(1)>=max(9,round((l-pre)*.06)))&(d.min(1)>=-.03)
  for tag,group in merge.items():
   row=base[l].copy()
   b=dict(start=date(l),end=date(h-1),eligible=0,tested=0,first='',last='',fallback=True)
   if idx>=2:
    select=ok&group
    b.update(first=date(pre),last=date(l-1),eligible=int(select.sum()),tested=int(group.sum()))
    if select.any():
     j=int(np.argmax(np.where(select,raw,-np.inf)));row[9:]=v[j]
     b.update(training=z[j].tolist(),value=float(raw[j]),fallback=False)
   b.update(plan=row.tolist())
   out.setdefault(tag,[]).append(b)
  for tag,g,a in [('base',0,0),('pureGap',4,0),('pureSell',0,1),('overlay',4,1),('rank',0,0)]:
   row=base[l].copy();row[9:]=[g,a]
   if tag=='rank':row[2]=6
   b=dict(start=date(l),end=date(h-1),first=old['quarters'][idx]['first'],last=old['quarters'][idx]['last'],plan=row.tolist())
   out.setdefault(tag,[]).append(b)
  for tag,g,a in [('fixed',0,0),('fixedRisk',4,1),('stop',0,6)]+[('gap'+str(i),i,0) for i in range(1,9)]+[('sell'+str(i),0,i) for i in range(1,9)]:
   row=fixed.copy();row[3]=2
   out.setdefault(tag,[]).append(dict(start=date(l),end=date(h-1),plan=row+[g,a]))
 save(work/f'walk{m}.json',out)
 for tag in ['walk','base','pureGap','pureSell','overlay','rank','switch','admit','depart','short','fixed','dynamic','cautious']:
  plan=calendar([q['plan'] for q in out[tag]])
  v=replay(plan,p,0,False)
  if tag=='base':np.testing.assert_allclose(np.column_stack(v[1:3]),old['weekly'],atol=1.e-10)
  print(names[m],tag,np.round(v[0][[1,2,4,5,6]]*[100,100,100,100,1],4),flush=True)
if __name__=='__main__':
 set_num_threads(4);grid=grid23();s=execution()
 for m in [0,1,2]:
  p=load23(m,s);out=maintrain(m,p,grid);overlays(m,p,out);del p
