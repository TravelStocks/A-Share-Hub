"""Use the same observed candidates as the T+1 study, including runners-up."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round15'))
import export15 as prev
import signals as trigger
from engine15 import np,pd,old,T,start,qs,ds,stamp,asday,names,codes,stats,metrics,save,prev11,njit,prange,fee,px,weights,v12,run,describe,scenarios,states,budgets,time,itertools,lru_cache
from study import prior,stress,nothing,none
work=root/'build';dist=root/'release'
original=old.get(prev.dist/'report.json')
def prepare():
 tic=time.time()
 rows,ids,x,y,pred=old.source()
 base=prev11.market_inputs()
 assert (ids[:,1]==0).all() and np.array_equal(base[0][rows],ids)
 assert (base[-1][rows[ids[:,0]>=qs[0]]]>=0).all()
 print('source',len(rows),rows.shape,x.shape,y.shape,pred.shape,ids.dtype,ds[0],ds[-1],qs,flush=True)
 for m in [2,1,0]:
  name=names[m];samples=np.flatnonzero(((ids[:,3]>>(4*m))&15)>0)
  ix=samples[ids[samples,0]>=qs[0]]
  current=np.load(prev11.here11.parent/'round12/build'/(name+'-times.npz'))
  pos=rows[ix]
  assert np.isin(current['rows'],pos).all()
  extra=np.setdiff1d(pos,current['rows'])
  mat=np.full((len(extra),len(trigger.spec)),-1,np.int8)
  checked=0
  for i,row in enumerate(extra):
   d,u,j,_=base[0][row];assert u==0
   b=base[1][d,j,:42];up=base[5][d,j]
   mat[i]=trigger.route(m,b,len(trigger.gates),up,trigger.spec)
   if i%120==0:
    for t in [1,2,6,12,23,31,41]:
     cut=trigger.route(m,b[:t],len(trigger.gates),up,trigger.spec)
     np.testing.assert_array_equal(cut,np.where(mat[i]<t,mat[i],-1))
     checked+=len(cut)
  assert (mat[:,0]==0).all()
  np.savez(work/(name+'-extra.npz'),rows=extra,x=mat)
  save(work/(name+'-prefix.json'),dict(candidates=len(pos),original=len(current['rows']),extra=len(extra),checks=checked))
  print(name,len(ix),len(extra),checked,time.time()-tic,flush=True)
if __name__=='__main__':prepare()
