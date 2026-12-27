from decision29 import *
def collect():
 z=data()[0];y=np.load(work/'labels.npy');d,k,j,_=z[y[:,0]].T
 q=np.zeros((len(qs)-1,len(bands29)-1,4))
 for i,(lo,hi) in enumerate(zip(qs[:-1],qs[1:])):
  tr=(d>=max(21,lo-484))&(d+7<lo)
  for b,(start0,stop) in enumerate(zip(bands29[:-1],bands29[1:])):
   for t in range(4):
    s=y[tr&(k>=start0)&(k<stop)&(y[:,2+t]>=0),2+t]
    q[i,b,t]=float(np.mean(s)) if len(s)>0 else -1.
    if t<3:assert len(s)>0
 save(pub/'priors.json',dict(priors=q.tolist(),edges=bands29))
if __name__=='__main__':collect()
