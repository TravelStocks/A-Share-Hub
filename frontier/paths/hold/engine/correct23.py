"""Calibrate using only first alerts from earlier quarters, then replay, with true outcomes withheld until diagnostics."""
from policy23 import *
def corrected(m,p):
 z=p[0][0];ix=np.load(cache22/f'policy{m}.npz')['ix'];d,u,j,cat=z.T
 key=d*N+j;first=np.unique(key,return_index=True)[1]
 outcome=np.load(work/'gap.npz')['g'][ix]
 valid=np.zeros(len(z),bool);valid[first]=True;valid&=np.isfinite(outcome)
 label=(outcome<=-.03).astype(float)
 orig=p[-1][:,2];corr=orig.copy();cuts=np.array([.01,.02,.03,.04,.05,.06,.07,.08,.09,.10,.125,.15,.18,.22,.27,.33,.4,.5,.65])
 cell=np.searchsorted(cuts,orig,'right')
 folds=[]
 for lo,hi in zip(qs[4:-1],qs[5:]):
  left=max(start23,lo-484)
  tr=np.flatnonzero(valid&(d>=left)&(d+1<lo)&np.isfinite(orig));te=np.flatnonzero((d>=lo)&(d<hi))
  assert d[tr].max()+1<lo
  n=np.bincount(cell[tr],minlength=20)
  actual=np.bincount(cell[tr],label[tr],minlength=20)
  forecast=np.bincount(cell[tr],orig[tr],minlength=20)
  offset=(actual-forecast)/(n+200.)
  corr[te]=np.clip(orig[te]+offset[cell[te]],0,1)
  folds.append(dict(first=date(left),last=date(d[tr].max()),start=date(lo),end=date(hi-1),rows=len(tr),counts=n.tolist(),shifts=offset.tolist()))
 val=valid&(d>=start);assert np.isfinite(corr[val]).all()
 def stats(q):
  active=q[val];return dict(mean=float(active.mean()),brier=float(np.mean((active-label[val])**2)),accepted=int((active<=.10).sum()),risk=float(label[val][active<=.1].mean()))
 x=dict(real=float(label[val].mean()),old=stats(orig),adjusted=stats(corr),folds=folds,rows=[])
 new=p[-1].copy();new[:,2]=corr
 for v in ['walk','sale2']:
  for limit in [4,5]:
   plan=baseplan(m,v);plan[:,9]=limit
   pair=[]
   for pack in [p,(*p[:-1],new)]:
    ret=[replay(plan,pack,k) for k in scenes.values()]
    low=np.array([q[0] for q in ret])
    pair.append(dict(stats=describe(ret[0][0]),minRet=float(low[:,1].min()),worstDD=float(low[:,2].min()),weekly=np.column_stack(ret[0][1:3]).tolist(),back52=float(ret[0][1][104:].mean())))
   x["rows"].append(dict(plan=v,gate=limit,pair=pair))
 print(names[m],x['real'],x['old'],x['adjusted'],[np.round(np.array([v['stats']['ret'] for v in r['pair']])*100,3).tolist() for r in x["rows"]],flush=True)
 return x
if __name__=='__main__':
 eng=execution()
 save(pub/'corrected.json',{v:corrected(m,load23(m,eng)) for m,v in enumerate(names)})
