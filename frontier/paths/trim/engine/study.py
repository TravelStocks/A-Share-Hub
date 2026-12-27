from engine15 import *
sys.path.insert(0,str(root.parent/'round14'))
import export14 as prior
baseline=old.get(prior.dist/'report.json')
stress=[0,10,11,3,12]
nothing=[0,0,0,0,0,1,0,0]
none=np.array([nothing],'i')
def model(m):
 s,previous=prior.merge(m)
 traces=prior.load_paths(m)[0]
 books={tag:prior.setup(m,traces[tag],s,previous)[0] for tag in prior.modes}
 return s,previous,traces,books
def check(m):
 s,previous,traces,books=model(m)
 n=0
 print(names[m],prior.reference,start,T,qs,books['prior'][start],s[0][prior.reference,qs[0]],flush=True)
 for tag,b in books.items():
  orig=baseline['models'][names[m]]['accounts'][tag]
  for label,k in scenarios.items():
   x,w,d,_,o=run(start,T,b,none,k,True,*s)
   actual=describe(x);expected=orig['scenario'][label] if k else orig['stats']
   np.testing.assert_allclose([actual[c] for c in expected],list(expected.values()),atol=1.e-10,rtol=1.e-11)
   if not k:np.testing.assert_allclose(np.c_[w,d],orig['weekly'],atol=1.e-10,rtol=1.e-11)
   assert not x[29:].any() and not o[:,16].any()
   n+=1
 x=batch(start,T,books['stableMix'],np.array([nothing,[200,300,4,150,1,2,0,0]],'i'),0,s)
 print(names[m],n,'matched',x[:,[1,2,29,30]],flush=True)
if __name__=='__main__':
 for m in (2,1,0):check(m)
