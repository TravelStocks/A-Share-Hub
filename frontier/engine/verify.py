from tuning import *
from signals import scan
def micro():
 t=np.full((4,1,48,6),1000,np.int32);t[:,:,:,4]=1000000
 sig=np.zeros((3,4,2,14));n=np.zeros((3,4),np.int32)
 sig[0,0,0]=[0,2,0,1,0,.58,.12,3,.7,.05,.02,1.2,10,10];n[0,0]=1
 a=(sig,n,t,np.array([0,0,0,1],np.int32),np.ones((4,1)),np.array([100],np.int32),np.full((4,1),10.,np.float32),np.full((4,1),11.),np.full((4,1),9.),np.ones((4,1),np.int16),np.ones((4,6)))
 def go():return replay(0,np.array(base[0],float),0,4,.001,True,*a)
 t[0,0,3,0]=1004;t[0,0,5,3]=925
 t[1,0,1:,0]=900;t[1,0,0,3]=930
 x=go()
 assert x[3][0,1]==3 and x[3][0,7]==10.04
 assert tuple(x[3][0,11:15])==(2.,0.,10.,1.) and x[0][12]==47
 t[0,0,3,0]=1100
 assert not len(go()[3])
 t[0,0,3,0]=1004;t[0,0,2,4]=10
 assert not len(go()[3])
 t[0,0,2,4]=1000000
 a[4][1,0]=2.;a[6][1:,0]=5.;t[1:,:,:,:4]=500;a[8][1:]=4.5
 assert abs(go()[3][0,15])<100
 print('OK signal delay, T+1, limit down deferral, upper lock, volume cap, ex-date')
def chronology():
 f=dict(np.load(path/'features.npz'));x=dict(np.load(path/'daily.npz'));s=dict(np.load(path/'signals.npz'))
 t=loadbars()
 assert len(dates[offset:])==723 and (x['idx']>0).all()
 assert np.all(np.diff(dates[offset:].to_numpy())>np.timedelta64(0,'D'))
 assert np.all(np.isfinite(f['env'][offset:]))
 unknown=0
 for m in range(3):
  for d in range(len(t)):
   for z in s['sig'][m,d,:s['n'][m,d]]:
    k,j=int(z[1]),int(z[2]);y=offset+d-1
    assert x['st'][y,j]==0 and x['cl'][y,j]>0
    assert f['rank'][m,y,int(z[4])]==j
    assert abs(t[d,j,k,3]/100.-z[13])<.0001
 # Truncate at 10:30 and overwrite today's end of day values, all later bars and knowledge.
 for i in (86,306,512,720):
  cut=12
  a=t[i:i+1].copy();a[:,:,cut:]=0
  keys='cl ref up down groups st rank ma5 vwap high5 lead width change hit lmt env amt fac vol'.split()
  both={**f,**x}
  sub=[both[k][:,offset+i-1:offset+i+1].copy() if k=='rank' else both[k][offset+i-1:offset+i+1].copy() for k in keys]
  for k,v in zip(keys,sub):
   if k not in ['ref','up','down','fac','rank']:v[1]=0
  h,c,_=scan(a,1,*sub)
  for m in range(3):
   z=s['sig'][m,i,:s['n'][m,i]]
   v=h[m,0,:c[m,0]]
   assert np.allclose(v[np.lexsort((v[:,4],v[:,1])),1:],z[z[:,1]<cut,1:])
 print('OK full signal ranks, ST, times and four intraday prefix tests')
if __name__=='__main__':micro();chronology()
