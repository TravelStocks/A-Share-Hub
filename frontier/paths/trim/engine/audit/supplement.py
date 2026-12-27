"""A controlled replay of a matched portfolio with secondary picks removed."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from export15 import *
def study_off(m,report,ix):
 s,prev,traces,_=model(m)
 id0=names[m];accounts=report['models'][id0]['accounts']
 ans={}
 for t,a in accounts.items():
  if not any(r['add'] for r in a['quarters']):continue
  src=a['origin']
  b,off,q=prior.setup(m,traces[src],s,prev)
  pt=np.tile(none,(T,1));idx=np.zeros((T,2),'i')
  for l,h,row in zip(qs[4:-1],qs[5:],a['quarters'],strict=True):
   pt[l:h]=row['point'];idx[l:h]=row['times']
  rows={}
  for use,cfg in [('on',b),('off',off)]:
   ss=duration.setup(s,cfg);plan=duration.replace(cfg,idx)
   if use=='off':
    assert not (cfg[:,0]>=prior.offset).any()
    assert np.array_equal(cfg[b[:,0]<prior.offset],b[b[:,0]<prior.offset])
   runs=[snapshot(ss,plan,pt,k)[0] for k in stress]
   if use=='on':
    np.testing.assert_allclose(runs[0]['weekly'],a['weekly'],rtol=1e-11,atol=1e-10)
    for x,y in zip(runs,[a['stats']]+[a['scenario'][j] for j in ['buy','sell','both','reset']],strict=True):
     np.testing.assert_allclose(list(x['stats'].values()),list(y.values()),rtol=1e-10,atol=1e-9)
   rows[use]=runs
  diff=np.array(rows['on'][0]['weekly'])-np.array(rows['off'][0]['weekly'])
  def interval(v):return np.quantile(v[ix].mean(axis=1),[.025,.975]).tolist()
  ans[t]=dict(**rows['off'][0],ret95=interval(diff[:,0]),dd95=interval(diff[:,1]),other=[z['stats'] for z in rows['off'][1:]])
  if t in ('plain','walkMix','clock','leader'):print(id0,t,*[round(100*rows[on][0]['stats'][k],3) for on in ['on','off'] for k in ['ret','dd']],np.round(100*np.array(ans[t]['ret95']),3),flush=True)
 return ans
if __name__=='__main__':
 minute15.expand()
 rng=np.random.default_rng(1516);ix=((rng.integers(0,156,(20000,39,1))+np.arange(4))%156).reshape(20000,-1)
 r=old.get(dist/'report.json')
 ans={names[i]:study_off(i,r,ix) for i in [2,1,0]}
 save(dist/'supplement.json',ans)
