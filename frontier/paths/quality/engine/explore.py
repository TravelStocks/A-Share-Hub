"""Separate ex-post screening from everything fitted before quarter start."""
from pool import *
def grid():
 return np.array(list(itertools.product(range(len(settings)*nr*ng),range(6),[0,1,2,3,4,6,8,9])),np.int32)
def select(m,z):
 v=grid()
 ok=(z[:,:,2]>=-.04)&(z[:,:,6]>=72)
 passed=(z[:,:,2]>=-.04)&(z[:,:,1]>=.018)
 def best(mask,s):
  if not mask.any():return None
  i=int(np.argmax(np.where(mask,s,-np.inf)))
  return dict(i=i,rule=v[i].tolist(),**info(m,v[i]),results=[stats(a[i]) for a in z])
 profit=z[0,:,1];floor=z[:,:,1].min(axis=0)
 def group(mask):
  return dict(tested=int(mask.sum()),qualified=(mask&ok).sum(axis=1).tolist(),
   hit=(mask&passed).sum(axis=1).tolist(),met=(mask&passed&ok).sum(axis=1).tolist(),
   joint=int((mask&np.all(passed&ok,axis=0)).sum()),
   best=best(mask&ok[0],profit),robust=best(mask&ok.all(axis=0),floor))
 out=group(v[:,0]>=0)
 out['budget']=[dict(weight=weights[s],**group(v[:,2]==s)) for s in np.unique(v[:,2])]
 out['low']=group(v[:,2]<=4)
 out['risk']=best((v[:,2]<=4)&ok.all(axis=0)&(z[:,:,4].min(axis=0)>=-.20),floor)
 out['smaller']=best(z[0,:,2]>=-.04,profit)
 out['rank']=[group((v[:,0]//ng)%nr==a) for a in range(nr)]
 out['guard']=[group(v[:,0]%ng==a) for a in range(ng)]
 a,b=anchors(m)
 rule=old.get(prev.engine/(names[m]+'-clock.json'))['raw']['rule']
 ref=(v[:,0]==b)&(v[:,1]==5)&(v[:,2]==rule[2])
 out['controlled']=group((v[:,0]//(ng*nr)==b//(ng*nr))&(v[:,1]==5)&(v[:,2]==rule[2]))
 out['fixed']=group((v[:,0]//(ng*nr)==0)&(v[:,1]==0)&(v[:,2]==2))
 for name,g,exit_,w in [('clock',b,5,rule[2]),('prior',a,0,2)]:
  idx=np.flatnonzero((v[:,0]==g)&(v[:,1]==exit_)&(v[:,2]==w))[0]
  anchor=old.get(prev.dist/'report.json')['models'][names[m]]['accounts'][name]
  for k,scene in enumerate(['stats','cost','delay','band','small']):
   record=anchor['stats'] if k==0 else anchor['stress'][scene]
   np.testing.assert_allclose(z[k,idx],[record[q] for q in metrics],rtol=1e-8,atol=1e-9)
  out[name]=best(np.arange(len(v))==idx,profit)
 return out
def search(m):
 tic=time.time()
 key=names[m];v=grid();data=corpus(m)
 z=[]
 for k in kinds:
  array=batch(start,T,v,k,data)
  z.append(array)
  np.save(work/(key+'-all-'+str(k)),array)
  print(key,k,len(v),round(time.time()-tic,2),flush=True)
 z=np.stack(z)
 res=select(m,z)
 print(key,res['hit'],res['met'],res['joint'],flush=True)
 for a,r in [('best',res['best']),('robust',res['robust']),('low',res['low']['best']),('risk',res['risk']),('fixed',res['fixed']['best']),('controlled',res['controlled']['best'])]:
  if r:print(key,a,r['rule'],r['description'],[round(s['ret']*100,3) for s in r['results']],r['results'][0]['dd'],r['results'][0]['count'],flush=True)
 save(work/(key+'-selection.json'),res)
if __name__=='__main__':
 for m in range(3):search(m)
