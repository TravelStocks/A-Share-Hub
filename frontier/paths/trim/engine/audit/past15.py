"""Diagnostic only. The year prior to the test also enters the training history."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from export15 import *
def prepare(m,source,s,trace):
 k=base_tags.index(source)
 first=trace[source][0];rule=first['rule']
 assert all(item['rule']==rule for item in trace[source])
 base=np.tile(np.array(rule,'i'),(T,1))
 if 'feature' in first:
  col,value=v12.cutoffs[first['feature']]
  xx=v12.raw_inputs(v12.corpus12(m)[0],rule[0])
  base[:,4]=np.where(xx[:,col]>=value,first['trueIndex'],rule[4])
 assert np.array_equal(base[start:],s[0][k,start:])
 new=s[0].copy();new[k,:]=base
 return new
def main():
 minute15.expand()
 report=old.get(dist/'report.json');ledger=old.get(dist/'ledger.json');signals=old.get(dist/'signals.json')
 assert not ledger['errors'] and not signals['errors']
 before={}
 for m,id0 in enumerate(names):
  s,trace=prior.merge(m)
  for tag,a in report['models'][id0]['accounts'].items():
   name=id0+'-'+tag
   for k,v in a['stats'].items():
    if k in ledger['accounts'][name]:np.testing.assert_allclose(ledger['accounts'][name][k],v,atol=1.e-9,rtol=1.e-10,err_msg=name+' '+k)
  a=report['models'][id0]['accounts']['leader'];q=a['quarters'][0]
  assert all(p['mix']==q['mix'] and p['point']==q['point'] and p['times']==q['times'] for p in a['quarters'])
  ctx=(prepare(m,q['source'],s,trace),*s[1:])
  b=prior.mix(ctx,q['mix'])
  assert np.array_equal(b[start:],prior.mix(s,q['mix'])[start:])
  ss=duration.setup(ctx,b);cfg=duration.replace(b,np.tile(np.array(q['times'],'i'),(T,1)));pt=np.array([q['point']],'i')
  np.testing.assert_allclose(snapshot(ss,cfg,pt)[0]['weekly'],a['weekly'],rtol=1.e-10,atol=1.e-10)
  lo=int(qs[0])
  vals=[describe(run(lo,start,cfg,pt,kind,False,*ss)[0]) for kind in stress]
  print(name,[(round(v['ret']*100,4),round(v['dd']*100,4)) for v in vals],flush=True)
  before[id0]=dict(start=asday(lo),end=asday(start-1),stats=vals)
  del ctx
 save(dist/'earlier.json',before)
if __name__=='__main__': main()
