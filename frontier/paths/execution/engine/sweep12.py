"""Matched retrospective searches. All winners are ex post, no calibration decisions read this output."""
from signals import *
scene=[0,10,11,3,12]
def oldrule(m,tag):
 q=ref['models'][names[m]]['accounts'][tag]['quarters']
 assert all(r['rule']==q[0]['rule'] for r in q)
 return q[0]['rule']
def grid(m):
 groups={}
 for tag in ['prior','best','compact','robust','clock']:
  p,r,w=oldrule(m,tag)
  groups.setdefault((p,r),[]).append(tag)
 plans=np.array([(p,t,b,r,w) for p,r in groups for t,b,w in itertools.product(range(len(spec)),range(len(bands)),range(len(weights)))],'i')
 return groups,plans
def catalog(m,v,z,data,keys):
 good=(z[:,:,2]>=-.04)&(z[:,:,6]>=72)
 meet=(z[:,:,2]>=-.04)&(z[:,:,1]>=.018)
 stable=(z[:,:,2]>=-.04).all(axis=0)&(z[:,:,6]>=45).all(axis=0)&good[0]
 normal=z[0,:,1];floor=z[:,:,1].min(axis=0)
 def leader(mask,score):
  if not mask.any():return None
  i=int(np.argmax(np.where(mask,score,-np.inf)))
  return dict(index=i,rule=v[i].tolist(),stats=[stats(t[i]) for t in z])
 def report(mask):
  return dict(n=int(mask.sum()),eligible=(mask&good).sum(axis=1).tolist(),met=(mask&meet).sum(axis=1).tolist(),
    qualified=(mask&meet&good).sum(axis=1).tolist(),joint=int((mask&meet.all(axis=0)&stable).sum()),
    best=leader(mask&good[0],normal),lower=leader(mask&good[0]&(v[:,4]<=4),normal),
    robust=leader(mask&stable,floor),safer=leader(mask&stable&(v[:,4]<=4)&(z[:,:,4].min(axis=0)>=-.20),floor),
    noMinimum=leader(mask&(z[0,:,2]>=-.04),normal))
 out=report(v[:,0]>=0)
 out['wait']=report((v[:,1]>0)&(v[:,2]==3))
 out['same']=report((v[:,1]==0))
 out['entries']=report((v[:,1]>0)&(v[:,2]==3)&(spec[v[:,1],2]==0))
 out['anchors']={}
 for tag in ['prior','best','compact','robust','clock']:
  p,r,w=oldrule(m,tag)
  use=(v[:,0]==p)&(v[:,3]==r)&(v[:,4]==w)
  prev=old.get(work12/(names[m]+'-checks.json'))[tag]
  ix=np.flatnonzero(use&(v[:,1]==0)&(v[:,2]==3))[0]
  for case,source in zip(z,['normal','buy','sell','both','reset']):
   np.testing.assert_allclose(case[ix],[prev[source][x] for x in metrics],rtol=1e-9,atol=1e-10)
  out['anchors'][tag]=report(use&(v[:,2]==3))
 out['custom']=report((spec[v[:,1],0]==10)&(spec[v[:,1],2]==0))
 out['capital']=[report(v[:,4]==s) for s in range(len(weights))]
 out['signals']=[report(spec[v[:,1],0]==u) for u in range(len(gates))]
 return out
def sweep(m):
 t=time.time();key=names[m];groups,v=grid(m)
 data,keys=corpus(m)
 print(key,len(v),groups,flush=True)
 z=[]
 for k in scene:
  a=batch(start,T,v,k,data)
  z.append(a)
  np.save(work12/(key+'-sweep-'+str(k)),a)
  print(key,k,round(time.time()-t,2),flush=True)
 result=catalog(m,v,np.stack(z),data,keys)
 save(work12/(key+'-search.json'),result)
 print(key,result['met'],result['qualified'],result['joint'],flush=True)
 for tag,item in [('best',result['best']),('lower',result['lower']),('robust',result['robust']),('safer',result['safer']),('entries',result['entries']['best']),('same',result['same']['best'])]:
  if item:
   s=item['stats'][0]
   print(key,tag,item['rule'],label(m,item['rule'][1]),[round(t['ret']*100,3) for t in item['stats']],round(s['dd']*100,3),round(s['mdd']*100,3),s['count'],flush=True)
if __name__=='__main__':
 for m in range(3):sweep(m)
