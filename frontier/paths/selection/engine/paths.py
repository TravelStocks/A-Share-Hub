"""Distinguish fixed ablations from quarterly decisions and retrospective diagnostics."""
from search import *
fixed=['prior','base','capital','peer','both','style','rank','mean','vote']
modes=dict(zip(fixed,routes))
modes.update(rankOnly='逐季只换排序',locked='2023 年末锁定',walk='逐季重选',guard='逐季限风险',reference='上轮事后首位')
def opening_paths(m):
 result={}
 for i,tag in enumerate(fixed+['reference']):
  top=tag=='reference'
  plan=np.tile(np.array([keyindex(0 if top else i),3 if top and m==2 else 4,3 if top and m==1 else 1],dtype='i'),(T,1))
  result[tag]=plan,[]
 for tag in ('rankOnly','locked','walk','guard'):result[tag]=np.full((T,3),-1,'i'),[]
 clock_idx,route,regime,screen=book[params[:,0]].T
 equal=(clock_idx==0)&(regime==2)&(screen==0)&(params[:,1]==4)&(params[:,2]==1)
 for h,end in zip(qs[4:-1],qs[5:]):
  lo=max(qs[0],h-360)
  z=np.load(build/f'{names[m]}-past{h}.npy')
  quality=score(z)
  passed=eligible(z)
  # Only the same 9 portfolios compete when the selector may change ranking alone.
  merit=z[:,:,1]+.065*z[:,:,2]+.02*z[:,:,4]-.03*z[:,:,8]-.003*z[:,:,10]/z[:,:,0]
  plain=.55*merit.mean(axis=0)+.45*merit.min(axis=0)
  guard=passed&(params[:,2]<=1)&(z[:,:,1].min(axis=0)>0)&(z[0,:,4]>=-.20)
  for tag,keep in [('rankOnly',equal&passed),('locked',passed),('walk',passed),('guard',guard)]:
   v,log=result[tag]
   if tag=='locked' and log:
    v[h:end]=log[0]['rule']
    log.append(dict(log[0],start=asday(h),end=asday(end-1)))
    continue
   obj=plain if tag=='rankOnly' else quality
   j=int(np.argmax(np.where(keep,obj,-np.inf))) if keep.any() else -1
   if j>=0:v[h:end]=params[j]
   log.append(dict(start=asday(h),end=asday(end-1),firstTrain=asday(lo),lastTrain=asday(h-1),rule=v[h].tolist(),description=label(m,v[h]),index=j,eligible=int(keep.sum()),training=None if j<0 else stats(z[0,j])))
 return result
def after_analysis(m):
 z=np.load(build/(names[m]+'-after.npy'))
 horizons=(z[:,:,6]>=72)&(z[:,:,2]>=-.04)
 def describe(i):
  return dict(index=int(i),description=label(m,params[i]),rule=params[i].tolist(),results=[stats(s[i]) for s in z])
 best=np.argmax(np.where(horizons[0],z[0,:,1],-np.inf))
 steady=np.argmax(np.where(horizons.all(axis=0),z[:,:,1].min(axis=0),-np.inf))
 comparisons=[]
 tile=z.reshape(5,len(sets),len(routes),len(climates),len(screens),6,4,20)
 for k,r in enumerate(routes):
  a=tile[:,:,1].reshape(5,-1,20);b=tile[:,:,k].reshape(5,-1,20)
  keep=(a[0,:,6]>=72)&(b[0,:,6]>=72)
  change=(b[:,keep,1]-a[:,keep,1])
  comparisons.append(dict(route=r,n=int(keep.sum()),better=int((change[0]>0).sum()),stronger=int((change>0).all(axis=0).sum()),median=np.median(change,axis=1).tolist(),absolute=np.median(b[:,keep,1],axis=1).tolist()))
 return dict(tested=len(params),eligible=horizons.sum(axis=1).tolist(),meets=((z[:,:,1]>=.018)&(z[:,:,2]>=-.04)).sum(axis=1).tolist(),top=describe(best),robust=describe(steady),comparisons=comparisons)
if __name__=='__main__':
 for m,key in enumerate(names):
  if not (build/(key+'-after.npy')).exists():continue
  a=pickdata(m)
  for tag,(config,trace) in opening_paths(m).items():
   raw=run(start,T,config,0,False,*a)[0]
   print(key,tag,np.round(raw[[1,2,4,5]]*100,3),int(raw[6]),flush=True)
