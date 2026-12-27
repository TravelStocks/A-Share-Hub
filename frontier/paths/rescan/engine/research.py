from pathlib import Path
import sys,itertools,json,time
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home.parent/'round12'))
import fill as engine
from fill import old,prev11,np,pd,ds,T,qs,start,asday,stamp,names,codes,save,metrics,stats,weights,simulate,batch,market_inputs,njit,prange
from inputs import returns,arrays,clock,read
work=home/'build';dist=home/'release'
if __name__=='__main__':
 ids=read()[0];print(ids.shape,qs,clock,weights,flush=True)
 y=returns(ids,*arrays(),clock)
 np.save(work/'targets',y)
 rows=old.select()[0];np.testing.assert_array_equal(y[rows],np.load(old.build8/'outcomes.npy'))
 print('identical',len(rows),np.isfinite(y).all((1,2)).sum())
