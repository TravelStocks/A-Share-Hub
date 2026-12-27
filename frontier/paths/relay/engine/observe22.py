from capture22 import *
@njit(cache=True)
def vwap(b):
 return min(b[1]/100.,max(b[2]/100.,b[5]*100./max(1,b[4])))
@njit(cache=True)
def charges(val,side):
 return max(5.,val*.0003)+val*(.00101+.0005*side)
@njit(cache=True,parallel=True)
def returns(ids,tape,fac,lots,cl,up,dn,times):
 # Train with a 70k notional order, capped on both sides. A session t+7 is the final possible label.
 z=np.full((len(ids),2,4),np.nan,dtype=np.float32)
 for i in prange(len(ids)):
  day,u,j,flags=ids[i];t=times[u]
  if day+7>=len(tape):continue
  s=tape[day,j,t];base=s[3]/100.
  for lag in (0,1):
   b=tape[day,j,t+1+lag];o=b[0]/100.;p=vwap(b)
   take=int(min(70000./(base*1.01*1.00131),s[4]*.01,b[4]*.01)/100)*100
   if take<lots[j] or not dn[day,j]+.001<o<up[day,j]-.001 or abs(o/base-1)>.01000001:
    z[i,lag,:]=0.;continue
   basis=take*p+charges(take*p,0)
   for r in range(4):
    quantity=float(take);gross=0.
    trigger=(0 if r==0 else 6 if r==1 else 42 if r==2 else 90)+lag
    for k in range(trigger,7*48):
     d=day+1+k//48
     if k==trigger:quantity*=fac[d,j]/fac[day,j]
     elif k%48==0:quantity*=fac[d,j]/fac[d-1,j]
     bar=tape[d,j,k%48]
     if bar[0]/100.<=dn[d,j]+.001 or bar[4]==0:continue
     qty=quantity if quantity<=bar[4]*.01 else min(int(quantity//100),int(bar[4])//10000)*100.
     if qty<=0:continue
     gross+=qty*vwap(bar)-charges(qty*vwap(bar),1)
     quantity-=qty
     if quantity<=0:
      z[i,lag,r]=min(.25,max(-.25,(gross-basis)/70000.));break
 return z
def data():
 z=np.memmap(work/'id.i32','i4','r').reshape(-1,4)
 x=np.memmap(work/'base.f32','f4','r').reshape(len(z),len(hist+intraday))
 return z,x
if __name__=='__main__':
 z,x=data()
 print(z.shape,np.bincount(z[:,3]))
 print('nonfinite',dict(zip(intraday+hist,(~np.isfinite(x)).sum(0).tolist())))
 print('range',np.nanpercentile(x,[10,90],axis=0).round(4))
 yy=returns(z,*info19(),clock)
 print('complete',np.isfinite(yy).all((1,2)).sum())
 np.save(work/'y',yy)
