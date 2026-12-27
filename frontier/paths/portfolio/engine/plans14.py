from slots14 import *
formulas=[(p,e,b) for p in [0,1] for e in [0,1,2,3] for b in [0,1,2,3,6,8]]
timeids=[0,1,3,v12.conditions.index((4,11,2)),v12.conditions.index((10,11,0)),v12.conditions.index((13,11,2))]
# Keep the stock and its entry and exit policy together for any held position.
combos=list(itertools.product(formulas,timeids,[1,3],[0,1,3,4]))
def fixed(q):return np.tile(np.asarray(q,dtype='i'),(T,1))
@lru_cache(None)
def context():
 with np.load(old.path/'daily.npz') as daily:
  sector=daily['groups'][old.offset-1:-1].astype('i')
 return sector,np.load(old.out/'state.npz')['env'][:,0,0].copy()
@lru_cache(None)
def model(m):
 data,keys=v12.corpus12(m)
 traces,_,_=v12.profiles(m,keys)
 plans=[v12.sizeplan(traces[tag],data) for tag in base_tags]
 more=np.array([[prev11.book(p,1200,e,b,0),t,g,r,2] for (p,e,b),t,g,r in combos],dtype='i')
 source=np.concatenate([np.array(plans,'i'),np.tile(more[:,None,:],(1,T,1))])
 assert data[12][:,0].max()<=3
 assert np.min(data[11][data[0][data[0]>=0]])>=0
 ctx=(source,*data[:9],budgets,data[11],data[12],*data[15:],*context())
 assert len(ctx)==18
 return ctx,traces
def control(tag,limit=1,w=-1,b=-1,g=0):return [base_tags.index(tag),limit,w,b,g]
def check(m):
 name=names[m];a,traces=model(m)
 reference=old.get(root.parent/'round12/release/report.json')['models'][name]['accounts']
 grid=np.array([control(tag) for tag in base_tags],'i')
 worst=0.
 for label,k in scenarios.items():
  q=batch(start,T,grid,k,a)
  for i,tag in enumerate(base_tags):
   item=reference[tag] if k==0 else reference[tag]['scenario'][dict(capacity='small',resetTen='tenReset').get(label,label)]
   z=np.array(list(item['stats'].values()))
   err=np.abs(z-q[i,:20]);worst=max(float(np.max(err)),worst)
   np.testing.assert_allclose(q[i,:20],z,rtol=1.e-10,atol=1.e-10,err_msg=f"{name} {tag} {label}")
   assert q[i,20]==q[i,22]==0 and q[i,21]<=1
   if k==0:
    x,w,d,daily,fills=run(start,T,grid[i:i+1],k,True,*a)
    np.testing.assert_allclose(np.column_stack([w,d]),item['weekly'],rtol=1.e-11,atol=1.e-11)
    src=old.get(root.parent/'round12/release'/(name+'-'+tag+'.json'))
    np.testing.assert_allclose(daily[:,:3],[v[:3] for v in src['daily']],atol=.00000501,rtol=1.e-12)
 print(name,'max error',worst,flush=True)
 save(work/(name+'-check.json'),dict(accounts=len(grid),scenarios=len(scenarios),weeks=156,days=723,maxError=worst))
 for tag in ['prior','size','high','resilient']:
  for cap,w,b,g in [(1,-1,-1,0),(2,-1,-1,0),(2,-1,2,1),(2,2,2,0),(3,1,0,0)]:
   z=run(start,T,np.array([control(tag,cap,w,b,g)],'i'),0,False,*a)[0]
   print(name,tag,cap,w,b,g,np.round(z[[1,2,4]]*100,3),z[[6,20,22]],flush=True)
if __name__=='__main__':
 for m in [2,0,1]:check(m)
