"""Verify that a zero-wait trigger replicates all preceding round accounts under matched scenes."""
from fill import *
bands=np.array([.0025,.005,.0075,.01,.015,.02,.03,.05])
ref=old.get(prev11.dest/'report.json')
scenario={'normal':0,'buy':10,'sell':11,'both':3,'reset':12,'resetBuy':13,'ten':14,'tenReset':16,'lateCost':15,'cost':2,'small':6,'band':1,'reserve':7}
def zero(cols):
 return np.column_stack([cols[:,0],np.zeros(len(cols),int),np.full(len(cols),3),cols[:,1:]]).astype('i')
def check(m):
 data,keys=prev11.expand(m);ix=np.zeros(len(data[1]),'i')
 args=(*data,ix,np.zeros((1,1),'i1'),bands)
 pool=ref['models'][names[m]]['accounts']
 rows={}
 for tag,v in pool.items():
  cfg=zero(prev11.plan(v['quarters']))
  r={}
  for label,k in scenario.items():
   x,w,d,day,events=simulate(start,T,cfg,k,k==0,*args)
   if label in ('normal','both','cost','small','band','reserve'):
    cmp=v['stats'] if not k else v['stress']['delay' if k==3 else label]
    np.testing.assert_allclose(x,[cmp[c] for c in metrics],rtol=1.e-9,atol=1.e-10)
    if not k:
     np.testing.assert_allclose(np.column_stack([w,d]),v['weekly'],atol=1.e-11,rtol=0)
     base=old.get(prev11.dest/(names[m]+'-'+tag+'.json'))['daily']
     np.testing.assert_allclose(day[:,:3],np.array([a[:3] for a in base]),atol=.0000051,rtol=0)
   r[label]=stats(x)
  rows[tag]=r
  if tag in ('prior','best','robust','compact','walk'):
   print(names[m],tag,[(round(100*row['ret'],3),row['count'],row['denied']) for row in list(r.values())[:6]],flush=True)
 save(work12/(names[m]+'-checks.json'),rows)
if __name__=='__main__':
 for m in range(3):check(m)
