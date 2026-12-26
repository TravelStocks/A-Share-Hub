"""Pair all 602 exit rules to the original at unchanged picks and budget."""
from universe import *
from audit.paired import paired
@njit(cache=True,parallel=True)
def walk_all(l,h,v,data):
 result=np.empty((len(v),156))
 for i in prange(len(v)):
  result[i]=simulate(l,h,v[i:i+1],0,False,*data)[1]
 return result
def fit(m):
 meta,data=corpus(m);key=names[m]
 report={}
 for index,label in enumerate(['prior','ceiling']):
  pool=meta[index];v=grid([index],[pool['weight']])
  value=walk_all(start,T,v,data)
  np.testing.assert_allclose(value[pool['reference']],np.array(prior['models'][key]['accounts'][label]['weekly'])[:,0],atol=1e-9)
  out=paired(value,reference=pool['reference'])
  highs=np.max(value.mean(axis=1))
  print(key,label,highs,out['half'],out['optimism'],max(t['joint'][0] for t in out['rows']),flush=True)
  for row,x in zip(out['rows'],value):row['ret']=float(x.mean())
  out['ref']=pool['reference']
  report[label]=out
 old.write(dist/(key+'-paired.json'),report)
if __name__=='__main__':
 for m in range(3):fit(m)
