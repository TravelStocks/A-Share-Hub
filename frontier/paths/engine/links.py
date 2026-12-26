"""Only prior completed daily returns enter a new week's empirical peer lists."""
import os
os.environ['OPENBLAS_NUM_THREADS']='4'
os.environ['OMP_NUM_THREADS']='4'
from market import *
from numba import njit,prange,set_num_threads
import time,json
set_num_threads(min(4,__import__('numba').config.NUMBA_NUM_THREADS))
base=Path(__file__).resolve().parent
out=base/'build';out.mkdir(exist_ok=True)
ds=dates[offset:];start=int(ds.searchsorted('2024-01-01'));T=len(ds)
weeks=((ds-ds[0]).days.to_numpy()+ds[0].day_of_week)//7
turns=np.r_[0,np.flatnonzero(np.diff(weeks))+1]
mapweek=np.searchsorted(turns,np.arange(T),side='right')-1
@njit(cache=True,parallel=True)
def lookup_top(a,index):
 for j in prange(len(a)):
  scores=np.zeros(12,np.float32)
  row=index[j]
  for k,val in enumerate(a[j]):
   if val<=scores[11] or k==j:continue
   t=11
   while t>0 and scores[t-1]<val:
    scores[t]=scores[t-1];row[t]=row[t-1];t-=1
   scores[t]=val;row[t]=k
def build():
 st=np.load(path/'daily.npz')['st'];returns=np.load(path/'features.npz')['change'].astype(np.float32)
 good=(st==0)&np.isfinite(returns)&(np.abs(returns)<=.21)
 returns[~good]=np.nan
 center=np.nanmedian(returns,axis=1)
 r=np.clip(returns-center[:,None],-.07,.07)
 index=np.full((len(turns),N,12),-1,np.int32)
 corr=np.zeros(index.shape,np.float32);begin=time.time()
 for k,d in enumerate(turns):
  i=offset+d
  prior=r[i-60:i].copy()
  ok=np.isfinite(prior).sum(axis=0)>=45
  prior[:,~ok]=0.
  prior-=np.nanmean(prior,axis=0)
  prior=np.nan_to_num(prior).T.copy()
  prior/=np.maximum(np.linalg.norm(prior,axis=1,keepdims=True),1e-6)
  c=prior@prior.T
  lookup_top(c,index[k])
  corr[k]=np.where(index[k]>=0,c[np.arange(N)[:,None],index[k]],0.)
  assert not (index[k]==np.arange(N)[:,None]).any()
  if k%35==0:print(k,len(turns),str(ds[d].date()),float(np.mean(corr[k])),round(time.time()-begin,2),flush=True)
 np.savez(out/'links',index=index,corr=corr,week=mapweek,turns=turns)
 pd.DataFrame({'weekStart':ds[turns],'first':dates[turns+offset-60],'last':dates[turns+offset-1],'stocks':(index[:,:,0]>=0).sum(axis=1),'meanSimilarity':corr.mean(axis=(1,2))}).to_csv(out/'links.csv',index=False)
if __name__=='__main__':build()
