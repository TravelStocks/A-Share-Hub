"""One-year rolling training accounts. All rules and campaign scores stop before the first trade of each quarter."""
from engine import *
datesq=[int(ds.searchsorted(str(v.date()))) for v in pd.date_range('2024-01-01','2027-01-01',freq='QS')]
def fit(m):
 a=data(m);begin=time.time();key=names[m]
 for h in datesq[:-1]:
  l=max(int(ds.searchsorted('2023')),h-240)
  z=np.array([sweep(l,h,grid,k,a) for k in [0,1,2,3]])
  assert (z[:,:,0]>45).all()
  np.save(out/f'{key}-{h}.npy',z)
  print(key,str(ds[h].date()),round(time.time()-begin,1),flush=True)
def select(z):
 # score includes charges, tail risk, weekly stability and the small-order alternative
 f=z[:,:,1]+.055*z[:,:,2]+.013*z[:,:,4]+.009*z[:,:,3]-.025*z[:,:,8]-.002*z[:,:,10]/z[:,:,0]
 robustness=.6*f.mean(axis=0)+.4*f.min(axis=0)
 family=np.repeat(np.median(robustness.reshape(-1,20),axis=1),20)
 score=.65*robustness+.35*family
 valid=(z[0,:,6]>=24)&(z[0,:,2]>=-.04)&(z[1,:,6]>=15)&(z[3,:,6]>=15)
 score[~valid]=-np.inf
 return score,valid
def policies(m):
 # Fixed opening, unconstrained first signal, concurrent confirmation and adaptive leader.
 key=names[m]
 cases=['fixed','flex','confirm','adaptive','delay']
 trace={k:[] for k in cases};book={k:np.full((T,3),-1,np.int32) for k in cases}
 pat,rank,window,condition=entries[grid[:,0]].T
 for h,end in zip(datesq[:-1],datesq[1:]):
  l=max(int(ds.searchsorted('2023')),h-240)
  z=np.load(out/f'{key}-{h}.npy')
  score,ok=select(z)
  pool=dict(fixed=window==0,flex=(window>0)&(pat<5),confirm=(window>0)&(pat==5),adaptive=window>=0,
    delay=(z[0,:,1]>0)&(z[3,:,1]>0)&(z[2,:,1]>0)&(z[1,:,1]>0)&(z[0,:,4]>=-.20))
  for k,allowed in pool.items():
   eligible=ok&allowed
   row=dict(begin=str(ds[l].date()),last=str(ds[h-1].date()),first=str(ds[h].date()),end=str(ds[end-1].date()),eligible=int(eligible.sum()))
   if eligible.any():
    ix=int(np.argmax(np.where(eligible,score,-np.inf)))
    assert np.isfinite(score[ix])
    plan=grid[ix]
    book[k][h:end]=plan
    row.update(index=ix,rule=plan.tolist(),description=description(m,plan),quality=float(score[ix]),trainingRet=float(z[0,ix,1]),trainingDD=float(z[0,ix,2]))
   else:row.update(index=-1,description='没有达到训练要求的规则，本季度暂停开仓')
   trace[k].append(row)
 np.savez(out/(key+'-plans.npz'),**book);save(out/(key+'-trace.json'),trace)
if __name__=='__main__':
 for m in range(3):
  if '--plans' not in sys.argv:fit(m)
  policies(m)
