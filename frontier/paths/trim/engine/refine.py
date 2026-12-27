"""Last, retrospective pass, for fixed rescheduled portfolios only."""
from duration import *
def fine_grid():
 p=[nothing]
 for loss in [0,400,500,600,700,800,900,1000,1200,1500]:
  for confirm in ([1,2,3] if loss else [1]):
   for begin in [0,1,6,12,24,40,48,60,90]:
    if loss:p.append([loss,0,0,0,begin,confirm,0,0])
    for gain in [800,1000,1200,1500,1800,2000,2500,3000]:
     for trail in [200,300,400,500,600,700,800,1000]:
      p.append([loss,gain,3,trail,begin,confirm,0,0])
     for action in (1,2):p.append([loss,gain,action,0,begin,confirm,0,0])
 return np.array(p,'i')
def refine(m):
 ss,_,_,books=model(m)
 dest={};data=old.get(work/(names[m]+'-duration.json'))
 for tag,k in [('stableMix','stable'),('stableMix','peak'),('top','stable')]:
  tt=time.time()
  times=data[tag][k]['times']
  b=books[tag];s=setup(ss,b);cfg=replace(b,np.tile(np.array(times,'i'),(T,1)))
  g=fine_grid();x=batch(start,T,cfg,g,0,s)
  ix=np.flatnonzero((x[:,2]>=-.04)&(x[:,6]>=72));ix=ix[np.argsort(-x[ix,1],kind='stable')]
  assert len(ix)
  keep=[];rows=[];value=-1.
  for j in range(0,len(ix),1500):
   if x[ix[j],1]<min(.018,value):break
   seq=ix[j:j+1500]
   z=np.stack([x[seq],*[batch(start,T,cfg,g[seq],h,s) for h in stress[1:]]],axis=1)
   ok=(z[:,:,2].min(axis=1)>=-.04)&(z[:,:,6].min(axis=1)>=72)
   value=max(value,float(np.max(z[ok,:,1].min(axis=1),initial=-1.)))
   keep.append(seq);rows.append(z)
  z=np.vstack(rows);v=np.column_stack((np.tile(np.array(times,'i'),(len(z),1)),g[np.concatenate(keep)]))
  ok=(z[:,:,2].min(axis=1)>=-.04)&(z[:,:,6].min(axis=1)>=72)
  floor=z[:,:,1].min(axis=1)
  it=dict(n=len(g),qualified=len(ix),joint=int(sum(x[ix,1]>=.018)),allJoint=int(sum(ok&(floor>=.018))),stress=len(z),
   peak=pick(v,z,np.ones(len(z),bool),z[:,0,1],tag),stable=pick(v,z,ok,floor,tag))
  dest[tag+k]=it
  p=it['stable']
  print(names[m],tag,k,times,'best',round(it['peak']['stats'][0]['ret']*100,3),'min5',round(p['minimum']*100,4),round(p['stats'][0]['ret']*100,4),p['point'],it['allJoint'],round(time.time()-tt,1),flush=True)
 save(work/(names[m]+'-refine.json'),dest)
if __name__=='__main__':refine(int(sys.argv[1]))
