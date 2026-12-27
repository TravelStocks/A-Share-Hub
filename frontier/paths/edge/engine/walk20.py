"""Nested training-only choices and independent fixed controls."""
from policy20 import *
baseplan=[3,1,0,4,1,2,45,300,2]
plans=dict(positive=baseplan,allDays=[3,1,0,4,1,0,45,300,2],pad=[3,1,0,4,1,3,45,300,2],strict=[3,1,0,4,1,4,45,300,2],market=[3,1,0,4,3,2,45,300,2],
             lower=[3,1,5,4,1,2,45,300,2],noMarket=[3,1,3,4,1,2,45,300,2],form=[3,1,8,4,1,2,45,300,2],consensus=[3,1,6,4,1,2,45,300,2])
for h in range(4):plans['exit'+str(h)]=[3,1,0,h,1,2,45,300,2]
for tm in range(3):plans['clock'+str(tm)]=[tm,1,0,4,1,2,45,300,2]
def grid20():
 return np.array([[tm,p,r,h,c,a,*s] for tm,p,r,h,c,a,s in itertools.product([0,1,2,3],[1,3,4],[0,1,2,3,4,5], [0,1,2,3,4],[0,1,3],[2,3,4],[[35,250,2],[50,300,2]])],'i')
def run20(m,pack):
 grid=grid20();t=time.time();result={};limit=initial=int(first)
 for lo,hi in zip(qs[4:-1],qs[5:]):
  pre=max(lo-360,initial)
  z=np.stack([batch20(pre,lo,grid,*pack,k) for k in primary],axis=1)
  ret,dd,mdd,n,vol,total,win,worst=z.transpose(2,0,1)
  mintrades=max(9,round(.08*(lo-pre)))
  ok=(n.min(1)>=mintrades)&(dd.min(1)>=-.03)
  score=.5*ret.min(1)+.5*ret.mean(1)+.08*dd.mean(1)+.02*mdd.min(1)-.025*vol.mean(1)
  g=score.reshape(4,3,6,5,3,3,2)
  smooth=.45*g+.15*np.median(g,axis=5,keepdims=True)+.15*np.median(g,axis=2,keepdims=True)+.15*np.median(g,axis=4,keepdims=True)+.1*np.median(g,axis=1,keepdims=True)
  for tag,mask in [('walk',ok),('selective',ok&(ret.min(1)>0)&(mdd.min(1)>=-.15)&(grid[:,6]<=35)),('carry',ok&np.isin(grid[:,3],[2,3])),('short',ok&np.isin(grid[:,3],[0,1]))]:
   q=dict(start=date(lo),end=date(hi-1),first=date(pre),last=date(lo-1),minimum=mintrades,eligible=int(mask.sum()),tested=len(grid),fallback=not mask.any())
   if mask.any():
    i=np.argmax(np.where(mask,smooth.ravel(),-np.inf))
    q.update(plan=grid[i].tolist(),training=z[i].tolist())
   else:
    # No eligible family. Set entry budget to zero and disable the market gate in prep20.
    q.update(plan=[3,1,0,4,1,2,0,300,2],training=[])
   result.setdefault(tag,[]).append(q)
  print(names[m],date(lo),len(grid),ok.sum(),round(time.time()-t,1),flush=True)
 save(work/f'walk{m}.json',result)
def screen(m,pack):
 z=batch20(start,T,np.array(list(plans.values()),'i'),*pack,0)
 for name,v in zip(plans,z):print(names[m],name,np.round(v[:4]*[100,100,100,1],3),flush=True)
if __name__=='__main__':
 s=execution()
 for m in range(3):screen(m,load20(m,s))
 for m in range(3):run20(m,load20(m,s))
