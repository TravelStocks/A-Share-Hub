"""Execute the parameter panel. Global results are quarantined for retrospective reporting."""
from sim8 import *
def search():
 begin=time.time()
 previous=json.loads((dest/'report.json').read_text(encoding='utf8'))['models']
 for m,key in enumerate(names):
  a=data(m)
  ctrl=old_control(m)[0]
  v=run(start,T,ctrl,0,False,*a)[0]
  base=previous[key]['cases']['fixed']['summary']
  assert np.allclose(v,[base[k] for k in metrics],atol=1e-9,rtol=1e-8)
  print(key,'baseline matched',v[:8],flush=True)
  for h in qs[4:-1]:
   l=max(qs[0],h-360)
   p=build8/f'{key}-q{h}.npy'
   z=np.array([sweep(l,h,grid,k,a) for k in [0,2,3]])
   assert np.isfinite(z).all()
   np.save(p,z)
   print(key,asday(h),len(grid),round(time.time()-begin,1),flush=True)
  z=np.array([sweep(start,T,grid,k,a) for k in [0,2,3,1,6]])
  np.save(build8/(key+'-after.npy'),z)
  valid=(z[:, :,6]>=72)&(z[:,:,2]>=-.04)
  print(key,'post',np.max(np.where(valid,z[:,:,1],-np.inf),axis=1),((z[:,:,1]>=.018)&(z[:,:,2]>=-.04)).sum(axis=1),round(time.time()-begin,1),flush=True)
if __name__=='__main__':search()
