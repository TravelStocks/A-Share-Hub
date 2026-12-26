"""Explore how the best retrospective market condition behaves across matched parameter neighborhoods."""
from policies import *
def conditional():
 result={}
 # The same window, shape, budget, ranking and sale rules, only change the market gate.
 for m,key in enumerate(names):
  z=np.load(build8/(key+'-after.npy'))
  a=grid[:,0];p=entries[a]
  ids=np.arange(len(grid)).reshape(3,5,6,len(filters),6,4)[:,:,:,0].ravel()
  assert np.array_equal(ids,np.flatnonzero(p[:,3]==0))
  area={}
  for label,mask in [('all',np.ones(len(ids),bool)),('core',(p[ids,0]==0)&(p[ids,1]==0)),('other',(p[ids,0]!=0)|(p[ids,1]!=0))]:
   group=ids[mask];values=[]
   for j,name in enumerate(filters):
    comp=group+j*24
    assert (p[comp,3]==j).all() and (grid[group,1:]==grid[comp,1:]).all()
    change=z[:,comp,1]-z[:,group,1]
    valid=(z[0,group,6]>=72)&(z[0,comp,6]>=72)
    dx=change[:,valid]
    if not valid.any():
     values.append(dict(name=name,n=0));continue
    r=z[:,comp,1][:,valid]
    values.append(dict(name=name,n=int(valid.sum()),better=int((dx[0]>0).sum()),diff=np.median(dx,axis=1).tolist(),
       allPositive=int((dx>0).all(axis=0).sum()),median=np.median(r,axis=1).tolist(),
       p10=float(np.quantile(dx[0],.1)),p90=float(np.quantile(dx[0],.9)),
       ddDiff=float(np.median((z[0,comp,2]-z[0,group,2])[valid]))))
   area[label]=values
   x=values[2];print(key,label,x['n'],x['better'],x['allPositive'],np.round(100*np.array(x['diff']),3),np.round(100*np.array(x['median']),3))
  result[key]=area
 write(public/'contexts.json',result)
if __name__=='__main__':conditional()
