"""Only lagged panels contribute to the decisions. The full-period grid is read separately for diagnostics."""
from sim8 import *
variants={'prior':'上轮原方案','open':'次日早盘','late':'次日下午','two':'第 2 日下午','four':'第 4 日下午','clock':'按预测择期','trail':'择期并跟踪回撤',
          'fast':'重选 · 次日卖出','swing':'重选 · 持有多日','smart':'重选 · 按预测择期','free':'重选 · 全部卖点','guard':'重选 · 控制仓位'}
frozen=list(variants)[:7]
variants['rolling']='逐季选卖点'
def choose_exit(m,ctrl,log):
 # Each quarter fixes the old entry/size and competes the seven sale choices on the old training window only.
 plan=ctrl.copy();notes=[]
 a=data(m)
 for q,h,end in zip(log,qs[4:-1],qs[5:]):
  l=max(qs[0],h-240)
  assert q['begin']==asday(l) and q['last']==asday(h-1)
  t,exit_id,sz=map(int,ctrl[h])
  record=dict(begin=q['begin'],last=q['last'],first=q['first'],end=q['end'],source=q['index'],description=q['description'],rule=ctrl[h].tolist(),chosen='prior')
  if t>=0:
   # t points to the whole candidate history generated using this quarter's entry parameters.
   assert t>=len(entries)
   p=np.array([[t,r,sz] for r in [exit_id,0,1,2,3,4,5]],dtype=np.int32)
   z=np.array([[run(l,h,p[i:i+1],k,False,*a)[0] for i in range(7)] for k in [0,2,3,6]])
   # Penalties use total and weekly loss, not just weekly mean. Require a margin to change the old rule.
   f=z[:,:,1]+.06*z[:,:,2]+.02*z[:,:,4]-.025*z[:,:,8]
   grade=.6*f.mean(axis=0)+.4*f.min(axis=0)
   ok=(z[0,:,6]>=18)&(z[0,:,2]>=-.04)&(z[2,:,6]>=12)
   choice=int(np.argmax(np.where(ok,grade,-np.inf)))
   if not ok.any() or grade[choice]<=grade[0]+.0005:choice=0
   plan[h:end]=p[choice]
   if choice:
    terms=q['description'].split(' · ');terms[-2]=sales[choice-1];record['description']=' · '.join(terms)
   record.update(rule=p[choice].tolist(),chosen=frozen[choice],scores=grade.tolist(),eligible=ok.tolist(),training=[stats(x) for x in z[0]])
  notes.append(record)
 return plan,notes

def merit(z):
 # Includes final marked holdings and all weeks including inactive ones.
 base=z[:,:,1]+.055*z[:,:,2]+.016*z[:,:,4]+.008*z[:,:,3]-.026*z[:,:,8]-.002*z[:,:,10]/z[:,:,0]
 paired=.55*base.mean(axis=0)+.45*base.min(axis=0)
 # Each identical entry and sale rule contributes four budgets. A second family groups all sellers.
 capital=np.repeat(np.median(paired.reshape(-1,4),axis=1),4)
 family=np.repeat(np.median(paired.reshape(-1,24),axis=1),24)
 return .50*paired+.25*capital+.25*family
def ruleset(m):
 key=names[m];ctrl,_,log=old_control(m)
 accounts={}
 for i,name in enumerate(frozen):
  v=ctrl.copy();trace=[]
  if i>0:v[v[:,0]>=0,1]=i-1
  for h,end,q in zip(qs[4:-1],qs[5:],log):
   desc=q['description']
   if q['index']>=0 and i>0:
    terms=desc.split(' · ');terms[-2]=sales[i-1];desc=' · '.join(terms)
   trace.append(dict(first=asday(h),end=asday(end-1),begin=q['begin'],last=q['last'],description=desc,rule=v[h].tolist(),source=q['index']))
  accounts[name]=(v,trace)
 for name in list(variants)[7:12]:accounts[name]=(np.full((T,3),-1,np.int32),[])
 for h,end in zip(qs[4:-1],qs[5:]):
  l=max(qs[0],h-360);z=np.load(build8/f'{key}-q{h}.npy')
  scores=merit(z)
  duration=grid[:,1]
  ok=(z[0,:,6]>=24)&(z[0,:,2]>=-.04)&(z[2,:,6]>=15)
  options=dict(fast=duration<2,swing=(duration>=2)&(duration<4),smart=duration>=4,free=duration>=0,
      guard=(grid[:,2]<=1)&(z[:,:,1].min(axis=0)>0)&(z[0,:,4]>=-.20))
  for name,subset in options.items():
   eligible=ok&subset
   v,trace=accounts[name]
   ix=int(np.argmax(np.where(eligible,scores,-np.inf))) if eligible.any() else -1
   if ix>=0:v[h:end]=grid[ix]
   trace.append(dict(first=asday(h),end=asday(end-1),begin=asday(l),last=asday(h-1),rule=v[h].tolist(),description=description(m,v[h]),
        source=ix,pool=int(eligible.sum()),historical=None if ix<0 else float(z[0,ix,1])))
 accounts["rolling"]=choose_exit(m,ctrl,log)
 return accounts
def retrospective(m):
 z=np.load(build8/(names[m]+'-after.npy'))
 valid=(z[:,:,6]>=72)&(z[:,:,2]>=-.04)
 def show(i):return dict(description=description(m,grid[i]),index=int(i),results=[stats(r[i]) for r in z])
 winners=(z[:,:,1]>=.018)&(z[:,:,2]>=-.04)
 return dict(tested=len(grid),counts=winners.sum(axis=1).tolist(),eligible=valid.sum(axis=1).tolist(),
             base=show(np.argmax(np.where(valid[0],z[0,:,1],-np.inf))),
             robust=show(np.argmax(np.where(valid.all(axis=0),z[:,:,1].min(axis=0),-np.inf))))
if __name__=='__main__':
 for m,key in enumerate(names):
  if not (build8/(key+'-after.npy')).exists():continue
  a=data(m)
  for label,(rules,trace) in ruleset(m).items():
   x=run(start,T,rules,0,False,*a)[0]
   print(key,label,*np.round(x[[1,2,4,5]]*100,3),int(x[6]),flush=True)
