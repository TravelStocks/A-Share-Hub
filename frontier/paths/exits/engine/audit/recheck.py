"""Re-evaluate the released search surfaces with the final single account engine."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from timing import *
def verify_tables():
 for m,key in enumerate(names):
  meta,data=corpus(m);v=grid(range(len(meta)))
  mask=POL[v[:,1],0]>=4
  baseline=(*data[:-2],np.zeros_like(data[-2]),np.zeros_like(data[-1]))
  for k in kinds:
   a=batch(start,T,v,k,data)
   np.testing.assert_allclose(a,np.load(engine/(key+'-closing'+str(k)+'.npy')),rtol=1e-10,atol=1e-12)
   a[mask]=batch(start,T,v[mask],k,baseline)
   np.testing.assert_allclose(a,np.load(engine/(key+'-grid'+str(k)+'.npy')),rtol=1e-10,atol=1e-12)
   print(key,k,'both price definitions verified',flush=True)
  expanded,other=expand(m)
  source=np.load(engine/(key+'-extra.npy'))
  for i,k in enumerate(kinds):
   z=batch(start,T,expanded,k,other)
   np.testing.assert_allclose(z,source[i],rtol=1e-10,atol=1e-12)
  print(key,'extension verified',flush=True)
if __name__=='__main__':verify_tables()
