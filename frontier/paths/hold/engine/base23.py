from pathlib import Path
import sys,os
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round22'))
from policy22 import *
from learn21 import lin,scale,sample,grouped,lgb
from common18 import basic
from walk22 import fixed,plans as plans22
root=Path(__file__).resolve().parent
work=root/'build';pub=root/'release';cache22=past/'round22/build';release22=past/'round22/release'
checkpoints=np.array([0,2,5,11,22,29,38],'i')
moments=[stamp(i+1) for i in checkpoints]
def quant(a):
 a=np.asarray(a)
 return np.nanpercentile(a,[5,25,50,75,95]).tolist()
def slotFeatures():
 v=np.load(past/'round21/build/flux.npz')['x']
 return np.concatenate([v,env],axis=2)
def secname(j):return basic.stock_name.iloc[j]
def missing(v):return None if not np.isfinite(v) else float(v)
if __name__=='__main__':
 print(ds[start],ds[-1],qs,clock,moments)
 print(names,data()[0].shape,slotFeatures().shape)
