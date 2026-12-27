"""Control comparisons. A failed check can only remove or halve the original order.
The retrospective permutation is a diagnostic and is never used as an executable rule."""
from decision29 import *
import csv
# Apply the same frozen-at-first qualification probability to the first order, even if it arrives later.
tests29=['站稳至少五成','再涨至少三成','转弱至多四成','复现至少四成','转弱不高于同刻历史','强弱差不低于同刻历史','强弱差不低于负一成','首破就入池']
controls=['previous','fresh']
baseNames=['上轮原时刻','只买首次入池']
def passed(a):
 z,ix,tick,birth,pred,hist,*_=a
 x,y,u,v=pred.T
 return np.stack([x>=.50,y>=.30,u<=.40,v>=.40,u<=hist[:,2],y-u>=hist[:,1]-hist[:,2],y-u>=-.1,tick==birth],axis=1)
def compareorders(p,a,z,gate,half):
 cfg,protect,src,sel=assemble27(z,p)
 pos=np.flatnonzero(sel[0,start:]>=0)+start
 no=pos[~passed(a)[sel[0,pos],gate]]
 base=z.copy()
 if half:
  base[no,6]=np.maximum(1,base[no,6]//2)
  cfg[no,5]=base[no,6]
 else:sel[0,no]=-1
 return base,(cfg,protect,src,sel),pos,no
def fixedclock(m,h):
 return seq27(m) if h==0 else frozen(m,4)
@njit(cache=True,parallel=True)
def shuffle(z,cfg,pr,src,sel,s,ex,lo,hi):
 out=np.zeros((len(sel),4))
 for i in prange(len(sel)):
  a=run26(lo,hi,cfg,z[:,4:6].copy(),ex[0],ex[1],pr,0,False,src,sel[i:i+1],*s)
  out[i,0]=a[0][1];out[i,1]=a[0][2];out[i,2]=a[0][4];out[i,3]=a[0][6]
 return out
def distribution(m,p,a,ex):
 result=[]
 for h in range(2):
  z=fixedclock(m,h);raw=assemble27(z,p)
  cfg,pr,src,sel=raw
  orig=sim27(z,p,ex,orders=raw)
  rows=[]
  for g in range(len(tests29)):
   _,request,days,no=compareorders(p,a,z,g,False)
   case=sim27(z,p,ex,orders=request)
   seed=29001+100*m+10*h+g
   rng=np.random.default_rng(seed)
   allsel=np.tile(sel,(1002,1))
   allsel[1]=request[3][0]
   k=a[0][sel[0,days],1]
   bucket=np.searchsorted(qs,days,side='right')*2+(k>=6)
   for label in np.unique(bucket):
    pool=days[bucket==label]
    count=int(np.isin(pool,no).sum())
    if count:
     chosen=pool[np.argsort(rng.random((1000,len(pool))),axis=1)[:,:count]]
     allsel[np.arange(2,1002)[:,None],chosen]=-1
   assert np.all((allsel[1:,start:]>=0).sum(1)==len(days)-len(no))
   stats=shuffle(z,cfg,pr,src,allsel,p[0],ex,start,T)
   np.testing.assert_allclose(stats[:2],np.array([metrics26(orig),metrics26(case)])[:,[0,1,2,4]],atol=1e-12)
   block=rng.integers(0,153,size=(5000,39))[:,:,None]+np.arange(4)
   diff=case[1]-orig[1]
   rec=dict(seed=seed,n=len(days),denied=(no-start).tolist(),kept=len(days)-len(no),
     ret=stats[1,0],dd=stats[1,1],orig=stats[0,0],delta=float(diff.mean()),
     interval=np.quantile(diff[block].mean((1,2)),[.025,.975]).tolist(),
     random=np.quantile(stats[2:,0],[.025,.5,.975]).tolist(),percentile=float((stats[2:,0]<=stats[1,0]).mean()),runs=stats[2:].tolist())
   print(names[m],h,g,len(days),len(no),np.round([rec['orig']*100,rec['ret']*100,rec['dd']*100,rec['random'][1]*100,rec['percentile']],4),flush=True)
   rows.append(rec)
  result.append(rows)
 return result
def publish():
 obj=dict(tests=tests29,models={},base=baseNames)
 with (pub/'random.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['系统','基准','检查','随机轮次','周均净收益','周均回撤','全程最大回撤','平仓数'])
  for m,who in enumerate(names):
   rows=get(work/f'cancel{m}.json')
   for h,pool in enumerate(rows):
    for g,row in enumerate(pool):
     for n,q in enumerate(row.pop('runs'),1):w.writerow([people[m],baseNames[h],tests29[g],n,*q])
   obj['models'][who]=rows
 save(pub/'random.json',obj)
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle(m,engine);save(work/f'cancel{m}.json',distribution(m,p,a,ex));del p,a;gc.collect()
 publish()
