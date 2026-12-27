"""Out-of-period diagnostics for frozen parameters and paired return differences."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from export14 import *
def backward(m,tag,a,oldtrace,ref):
 r=a['quarters'][0];k,p,sz,limit,which=r['mix']
 assert k in [base_tags.index('high'),base_tags.index('resilient')] and p>=0
 first=oldtrace[base_tags[k]][0]
 rule=first['rule']
 assert all(item['rule']==rule for item in oldtrace[base_tags[k]])
 base=np.tile(np.array(rule,'i'),(T,1))
 if 'feature' in first:
  col,value=v12.cutoffs[first['feature']]
  xx=v12.raw_inputs(v12.corpus12(m)[0],rule[0])
  base[:,4]=np.where(xx[:,col]>=value,first['trueIndex'],rule[4])
 s=ref
 src=s[0].copy();src[k,:]=base;ctx=(src,*s[1:])
 assert np.array_equal(src[k,start:],s[0][k,start:])
 cfg=mix(ctx,r['mix'])
 lo=int(qs[0])
 assert np.array_equal(cfg[start:],mix(s,r['mix'])[start:])
 stat=[]
 for scenario in stress:
  z=run(lo,start,cfg,scenario,False,*ctx)[0];stat.append(describe(z))
 return dict(first=asday(lo),end=asday(start-1),stats=stat)
def main():
 report=old.get(dist/'report.json');ledger=old.get(dist/'ledger.json')['accounts']
 rng=np.random.default_rng(14016);idx=((rng.integers(0,156,(10000,39,1))+np.arange(4))%156).reshape(10000,-1)
 out={}
 for m,id0 in enumerate(names):
  s,oldtrace=merge(m);z={}
  for tag,a in report['models'][id0]['accounts'].items():
   book=id0+'-'+tag
   for k,v in a['stats'].items():
    if k in ledger[book]:np.testing.assert_allclose(ledger[book][k],v,atol=1.e-9,rtol=1.e-10,err_msg=book+' '+k)
   test=np.array(a['weekly'])
   def paired(ref):
    delta=test-np.array(ref['weekly'])
    diff=delta[idx].mean(axis=1)
    lo,hi=np.percentile(diff,[2.5,97.5],axis=0)
    return dict(ret=float(delta[:,0].mean()),dd=float(delta[:,1].mean()),ret95=[float(lo[0]),float(hi[0])],dd95=[float(lo[1]),float(hi[1])])
   record=dict(solo=paired(a['solo']),without=paired(a['without']) if a['without'] is not None else None)
   if tag in ['top','stableMix']:
    record['earlier']=backward(m,tag,a,oldtrace,s)
    print(book,record['without'],[round(item['ret']*100,3) for item in record['earlier']['stats']],flush=True)
   z[tag]=record
  out[id0]=z
 save(dist/'paired.json',dict(seed=14016,draws=10000,block=4,models=out))
if __name__=='__main__':main()
