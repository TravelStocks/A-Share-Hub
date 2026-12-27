"""Compare size cuts with the same number of random changes within quarter, time and budget."""
from budget30 import *
import csv
@njit(cache=True,parallel=True)
def paired(z,cfg,pr,src,sel,s,ex,lo,hi,mask,half):
 out=np.empty((len(mask),4))
 for i in prange(len(mask)):
  sizes=cfg.copy();pick=sel.copy()
  for d in range(lo,hi):
   if mask[i,d]:
    if half:sizes[d,5]=max(1,cfg[d,5]//2)
    else:pick[0,d]=-1
  q=run26(lo,hi,sizes,z[:,4:6].copy(),ex[0],ex[1],pr,0,False,src,pick,*s)
  for j in range(4):out[i,j]=q[0][(1,2,4,6)[j]]
 return out
def match(m,p,a,ex):
 z,req,con=base=condition(m,p,a)
 orig=sim27(z,p,ex,orders=req);sel=req[3][0]
 pos=start+np.flatnonzero(sel[start:]>=0);k=a[0][sel[pos],1]
 bucket=(np.searchsorted(qs,pos,side='right')*2+(k>=6))*100+z[pos,6]
 result={}
 for g in controls:
  seed=30001+100*m+g;rng=np.random.default_rng(seed);mask=np.zeros((1002,T),bool)
  mask[1,pos]=~con[g,pos]
  for band in np.unique(bucket):
   pool=pos[bucket==band];n=int(mask[1,pool].sum())
   if n:mask[np.arange(2,len(mask))[:,None],pool[np.argsort(rng.random((1000,len(pool))),axis=1)[:,:n]]]=True
  assert (mask.sum(1)[1:]==mask[1].sum()).all()
  block=rng.integers(0,153,size=(5000,39))[:,:,None]+np.arange(4)
  for op,cold in [('cut',0),('trim',-1)]:
   rule,new=adjust(base,[(start,T,[g,cold,0,0,0])])
   case=sim27(rule,p,ex,orders=new);v=paired(z,*req,p[0],ex,start,T,mask,cold<0)
   np.testing.assert_allclose(v[:2],np.array([metrics26(orig),metrics26(case)])[:,[0,1,2,4]],atol=1e-12)
   diff=case[1]-orig[1]
   result[op+str(g)]=dict(seed=seed,n=len(pos),affected=(np.flatnonzero(mask[1])-start).tolist(),ret=v[1,0],dd=v[1,1],orig=v[0,0],delta=float(diff.mean()),
    interval=np.quantile(diff[block].mean((1,2)),[.025,.975]).tolist(),random=np.quantile(v[2:,0],[.025,.5,.975]).tolist(),percentile=float((v[2:,0]<=v[1,0]).mean()),runs=v[2:].tolist())
  print(names[m],g,int(mask[1].sum()),round(result['cut'+str(g)]['ret']*100,3),round(result['trim'+str(g)]['ret']*100,3),flush=True)
 return result
if __name__=='__main__':
 engine=execution();ex=extra()
 obj={}
 with (pub/'random.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['系统','条件','未通过时','轮次','周均净收益','周均回撤','全程最大回撤','平仓数'])
  for m,who in enumerate(names):
   p,a=bundle30(m,engine);result=match(m,p,a,ex)
   for tag,row in result.items():
    for i,stats in enumerate(row.pop('runs')):w.writerow([people[m],checks[int(tag.lstrip('cutrim'))],'取消' if tag.startswith('cut') else '减半取整',i+1,*stats])
   obj[who]=result;del p,a;gc.collect()
 save(pub/'random.json',obj)
