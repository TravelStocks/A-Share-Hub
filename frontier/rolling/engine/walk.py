from sim import *
import time,hashlib
from numba import set_num_threads,prange
set_num_threads(4)
out=ROOT/'output'
out.mkdir(exist_ok=True)
@njit(cache=True,parallel=True)
def cv(m,l,h,orders,grid,z,tape,ratio,lot,close,up,dn,groups,st,week,exits,sizes):
 result=np.zeros((len(grid),23))
 for i in prange(len(grid)):
  a,wr,wd,_,_=execute(m,l,h,.001,False,orders,grid[i:i+1],False,z,tape,ratio,lot,close,up,dn,groups,st,week,exits,sizes)
  result[i,:17]=a
  for s in range(3):
   segment=wr[s*len(wr)//3:(s+1)*len(wr)//3]
   result[i,17+s]=segment.mean()
  result[i,20]=(wr.sum()-wr.max())/(len(wr)-1)
  result[i,21]=(wr>0).sum()
  result[i,22]=(wr!=0).sum()
 return result
def choose(m,learn):
 key=KEYS[m]+'-'+('learn' if learn else 'rule')
 groups,orders=choices(m,learn)
 grid=np.array(list(itertools.product(range(len(groups)),range(len(EXITS)),range(len(SIZES)))),np.int32)
 print('search',key,len(grid),flush=True)
 rows=[];audit=[];picked=[];matrix=np.zeros((T,3),np.int32)
 for q in quarters[start:].unique():
  xx=np.flatnonzero(quarters==q);l=int(xx[0]);r=int(xx[-1]+1)
  j=max(first,l-360)
  # Historical score uses only completed five-minute closes strictly before quarter start.
  a=cv(m,j,l,orders,grid,*data())
  assert np.all(np.isfinite(a))
  enough=(a[:,6]>=24)&(a[:,22]>=16)&(a[:,2]>=-.04)&(a[:,4]>=-.24)&(a[:,3]>=-.12)&(a[:,13]<=2)
  # Favor positive breadth across three subperiods and remove best week from a portion of the score.
  raw=.4*a[:,1]+.4*a[:,20]+.2*np.min(a[:,17:20],axis=1)+.035*a[:,2]+.008*a[:,4]-.025*a[:,9]
  raw-=np.maximum(0.,-.07-a[:,3])*.02
  raw-=np.maximum(0.,-.16-a[:,4])*.04
  confidence=np.minimum(1.,np.sqrt(np.maximum(1.,a[:,6])/60))
  raw=raw*confidence-.002*(1-confidence)
  # Smooth each exit against its other horizon and protection variants. Penalize unstable small samples.
  neighbor=raw.reshape(len(groups),len(EXITS),len(SIZES))
  neigh=np.repeat(np.median(neighbor,axis=1)[:,None,:],len(EXITS),axis=1).ravel()
  score=.65*raw+.35*neigh
  ids=np.flatnonzero(enough)
  chosen=int(ids[np.argmax(score[ids])]) if len(ids)>0 else -1
  order=int(grid[chosen,0]);mask,gate,cut=groups[order]
  cash=bool(chosen<0 or a[chosen,1]<=0)
  matrix[l:r]=grid[chosen] if not cash else np.array([-1,0,0],dtype=np.int32)
  best=dict(q=str(q),begin=l,end=r,fromDay=str(ds[j].date()),asOf=str(ds[l-1].date()),available=len(ids),tested=len(a),chosen=chosen,score=float(score[chosen]),cash=cash,mask=int(mask),gate=int(gate),cut=cut,holding=int(grid[chosen,1]),sizing=int(grid[chosen,2]),stats=stat(a[chosen]),both=int(np.sum(enough&(a[:,1]>=.018))))
  picked.append(best)
  # Keep a full compressed record and a human-readable shortlist.
  np.savez_compressed(path/(key+'-'+str(q)+'.npz'),metrics=a,score=score,eligible=enough,grid=grid)
  for idx in ids[np.argsort(-score[ids],kind='stable')][:10]:
   mask,gate,cut=groups[grid[idx,0]]
   audit.append(dict(q=str(q),asOf=best['asOf'],candidate=int(idx),mask=mask,gate=gate,cut=cut,holding=int(grid[idx,1]),sizing=int(grid[idx,2]),score=score[idx],**stat(a[idx])))
 print('frozen',key,len(picked),'cash',sum(x['cash'] for x in picked),flush=True)
 pd.DataFrame(audit).to_csv(out/(key+'-shortlist.csv'),index=False,float_format='%.10g')
 (out/(key+'-choices.json')).write_text(json.dumps(picked,indent=2,allow_nan=False))
 np.save(path/(key+'-matrix.npy'),matrix)
def search():
 for m in range(3):
  for learn in [False,True]:
   t=time.time();choose(m,learn);print('elapsed',round(time.time()-t,1),flush=True)
 lock={str(p.name):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*sorted(out.glob('*-choices.json')),*sorted(path.glob('*-matrix.npy')),path/'pred.npy',path/'gathered.npy',ROOT/'sim.py',ROOT/'walk.py',ROOT/'learn.py']}
 (out/'locked.json').write_text(json.dumps(lock,indent=2))
if __name__=='__main__':search()
