"""Alternative opening selection after seeing the first timing comparison. No test-period return enters a quarterly fit."""
from quarters import *
def fit_halves(m):
 a=data(m);key=names[m]
 fix=np.flatnonzero(entries[grid[:,0],2]==0)
 use=grid[fix].copy()
 for h in datesq[:-1]:
  l=max(int(ds.searchsorted('2023')),h-240);mid=(h+l)//2
  trial=np.stack([np.stack([sweep(begin,end,use,k,a) for k in (0,3)]) for begin,end in ((l,mid),(mid,h))])
  np.save(out/f'{key}-{h}-halves',trial)
def book(m):
 key=names[m]
 fixed=np.flatnonzero(entries[grid[:,0],2]==0);ref=grid[fixed]
 results={k:np.full((T,3),-1,np.int32) for k in ['steady','guard']}
 history={k:[] for k in results}
 for h,end in zip(datesq[:-1],datesq[1:]):
  l=max(int(ds.searchsorted('2023')),h-240)
  v=np.load(out/f'{key}-{h}-halves.npy')
  z=np.load(out/f'{key}-{h}.npy')[:,fixed]
  base,eligible=select(z)
  # Weakest half and delayed fills enter before the final rank.
  full=z[:,:,1]+.072*z[:,:,2]+.015*z[:,:,4]-.012*z[:,:,8]
  halves=v[:,:,:,1]+.072*v[:,:,:,2]+.015*v[:,:,:,4]-.012*v[:,:,:,8]
  scored=.32*full.mean(axis=0)+.18*full.min(axis=0)+.3*halves.min(axis=(0,1))+.2*halves[1].mean(axis=0)
  neighborhood=np.repeat(np.median(scored.reshape(-1,20),axis=1),20)
  rank=.65*scored+.35*neighborhood
  ok=eligible&(v[:,0,:,6].min(axis=0)>=10)&(v[:,1,:,6].min(axis=0)>=8)
  strict=ok&(ref[:,2]<=1)&(z[0,:,4]>=-.15)&(z[0,:,1]>0)&(z[3,:,1]>0)&(v[:,0,:,1].min(axis=0)>0)
  for name,mask in [('steady',ok),('guard',strict)]:
   row=dict(begin=str(ds[l].date()),last=str(ds[h-1].date()),first=str(ds[h].date()),end=str(ds[end-1].date()),eligible=int(mask.sum()))
   if mask.any():
    i=int(np.argmax(np.where(mask,rank,-np.inf)))
    plan=ref[i];results[name][h:end]=plan
    row.update(index=int(fixed[i]),rule=plan.tolist(),description=description(m,plan),quality=float(rank[i]),trainingRet=float(z[0,i,1]),trainingDD=float(z[0,i,2]),halves=v[:,0,i,1].tolist())
   else:row.update(index=-1,description='没有达到训练要求的规则，本季度暂停开仓')
   history[name].append(row)
 return history,results
if __name__=='__main__':
 for m in range(3):
  fit_halves(m)
  trace,choices=book(m)
  for label,v in choices.items():
   r=run(start,T,v,0,False,*data(m))[0]
   print(names[m],label,r[:7],flush=True)
