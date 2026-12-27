"""As-of-only intraday approaches to the upper price limit. Local end-of-bar timestamps, no labels here."""
from pathlib import Path
import os,sys,time
root=Path(__file__).resolve().parent
for n in range(19,32):sys.path.insert(0,str(root.parent/f'round{n}'))
from model26 import *
from numba import set_num_threads
import json
root=Path(__file__).resolve().parent;work=root/'build';pub=root/'release'
t0=60
from common18 import dates,pd
from market27 import state27
def eligible34():
 trading=np.arange(len(dates))[:,None] >= dates.searchsorted(pd.to_datetime(basic.ipo_date)).reshape(1,-1)+5
 return trading & (np.asarray(codes)[None,:]!='600182')
def market34():return np.load(work/'state.npy')
def rebuild():
 daily,f=matrices()
 st,fac,grp,cl=(daily[t] for t in ('st','fac','groups','cl'))
 ref,up,dn,seal,hit=(f[t] for t in ('ref','up','down','lmt','hit'))
 allow=eligible34();tape=tape19();v=np.zeros((T,45,5,12));checked=0
 for d in range(t0,T):
  i=d+offset;p=i-1
  ok=allow[i]&(st[p]==0)&(st[i]==0)&(fac[p]==fac[i])&(grp[p]>0)&(ref[i]>0)&(up[i]>ref[i])&(dn[i]>0)&(np.abs(ref[i]-cl[p])<.004)
  args=ref[i],up[i],dn[i],ok,seal[p]&allow[p],seal[p-1]&allow[p-1],hit[p]&allow[p]
  v[d]=state27(tape[d],*args)
  if d%47==0 or d in [start,T-1,anchor34()]:
   k=(d*13)%44
   mod=tape[d].copy();mod[:,k+1:]=0
   np.testing.assert_array_equal(v[d,:k+1],state27(mod,*args)[:k+1]);checked+=1
 np.testing.assert_array_equal(v[:,:,1,0],v[:,:,2,0]+v[:,:,3,0])
 assert np.isfinite(v).all()
 np.save(work/'state',v)
 delta=np.load(root.parent/'round27/build/state.npy')[start:]-v[start:]
 print('market',checked,int(np.max(delta[:,:,0,0])),int(np.sum(delta[:,:,0,0])),flush=True)
def code(j):return str(codes[int(j)]).zfill(6)
def raw34():
 a,f=matrices()
 prior=[a[k] for k in ('cl','hi','lo','vol','amt','groups','fac','st')]
 daily=[f[k] for k in ('ref','up','down','lmt','hit')]
 daily[-1]=daily[-1]&eligible34();daily[-2]=daily[-2]&eligible34()
 main=np.array([x.startswith(('00','60')) for x in codes],bool)
 return tuple(prior+daily+[main,eligible34()])
fields34=('last ref vwap open low high ret gap againstOpen vsVwap bounce draw body delta1 delta3 delta6 amount cumAmount volShare cashShare barShare wick spread prior1 prior3 prior5 prior10 prior20 priorAmt priorRelative priorRange dist20 highDist boards touches age streak boardDay brokenDay '
          'sector peerMean peerOpen peerUp peerHot peerN peerDelta relative peerEx strongRatio '
          'mkt avg breadth broadOpen mktRise boardMean boardOpen boardN boardRed firstMean contMean failedMean failedOpen '
          'limit room progress vsLimit priorTouch priorClosed hit closed wasClosed sinceFirst sinceLast breaks freeBars peerLocks peerHits allLocks allHits volumeShock vwapSlope yesterdayHigh step mode barHigh barLow').split()
@njit(cache=True)
def day34(b,d,i,cl,hi,lo,vol,amt,sector,fac,st,ref,up,dn,lmt,hit,main,allowed,marketrow,K,minCash=8e7):
 n=len(b);p=i-1
 ok=np.zeros(n,np.int8);style=np.zeros(n,np.int8);out=np.zeros((n*10,4),np.int32);xout=np.zeros((n*10,86),np.float32)
 daily=np.zeros((n,16));prev=np.zeros((n,45));sums=np.zeros((45,180,8));trend=np.zeros(n)
 nb=0;allLimits=np.zeros((45,2))
 for j in range(n):
  y=cl[p,j];g=int(sector[p,j])
  if not allowed[i,j] or g<1 or st[p,j]!=0 or st[i,j]!=0 or fac[i,j]!=fac[p,j] or not(y>0 and ref[i,j]>0 and abs(ref[i,j]-y)<.004 and up[i,j]>y>dn[i,j]>0):continue
  ok[j]=1
  if y<2 or y>280 or amt[p,j]<minCash or vol[p,j]<=0:continue
  if not(cl[p-20,j]>0 and fac[p-20,j]>0):continue
  peak=0.;spread=0.;cash=0.;boards=0;touches=0;age=30;cnt=0;streak=0
  for t in range(20):
   q=p-t
   if not(cl[q,j]>0 and hi[q,j]>=cl[q,j]>=lo[q,j]>0 and fac[q,j]>0 and amt[q,j]>0):continue
   peak=max(peak,hi[q,j]*fac[q,j]/fac[p,j]);cnt+=1
   if t<10:spread+=hi[q,j]/lo[q,j]-1;cash+=amt[q,j]
   if lmt[q,j]:
    boards+=1;age=min(age,t+1)
    if t==streak:streak+=1
   if hit[q,j]:touches+=1
  if cnt!=20 or not(peak>0 and cash>0):continue
  r1=y*fac[p,j]/(cl[p-1,j]*fac[p-1,j])-1.
  r3=y*fac[p,j]/(cl[p-3,j]*fac[p-3,j])-1.
  r5=y*fac[p,j]/(cl[p-5,j]*fac[p-5,j])-1.
  r10=y*fac[p,j]/(cl[p-10,j]*fac[p-10,j])-1.
  r20=y*fac[p,j]/(cl[p-20,j]*fac[p-20,j])-1.
  high=y/peak-1
  mask=0
  if amt[p,j]>=2.0e8 and (r5>=.045 or r10>=.09 or r20>=.15 or amt[p,j]>=8e8) and high>=-.18:mask|=1
  if main[j] and (hit[p,j] or age<=5) and r10<.80 and high>=-.22:mask|=2
  if main[j] and high>=-.18:mask|=4
  if mask==0:continue
  style[j]=mask;daily[j]=np.array([r1,r3,r5,r10,r20,amt[p,j]/1e8,amt[p,j]*10/cash,spread*.1,high,hi[p,j]/y-1,boards,touches,age,streak,int(lmt[p,j]),int(hit[p,j] and not lmt[p,j])])
 for j in range(n):
  if not ok[j]:continue
  ref0=round(ref[i,j]*100.);g=int(sector[p,j]);opening=b[j,0,0]
  hitEver=False
  for k in range(K):
   o,h,l,c,v,a=b[j,k]
   if l<=0 or min(o,c)<l or max(o,c)>h or v<=0 or a<=0 or h>100*up[i,j]+.1 or l<100*dn[i,j]-.1:break
   r=c/ref0-1;prev[j,k]=r+1.
   m=sums[k,g];m[0]+=1;m[1]+=r;m[2]+=c/opening-1;m[3]+=int(r>.0001);m[4]+=int(r>=.02);m[5]+=int(r>=.05)
   if h>=round(up[i,j]*100.):hitEver=True
   if c>=round(up[i,j]*100.):m[6]+=1;allLimits[k,0]+=1
   if hitEver:m[7]+=1;allLimits[k,1]+=1
 for j in range(n):
  if style[j]==0:continue
  ref0=round(ref[i,j]*100.);g=int(sector[p,j]);opening=b[j,0,0];cumv=0.;cuma=0.;low=1.e9;high=0.;initialHigh=0.;seen=np.zeros(3,np.int32)
  previousAv=0.;lastC=opening;volSum=0.
  touched=False;sealed=False;lastHit=-1;firstHit=-1;wasClosed=False;breaks=0;freeBars=0
  ceiling=round(up[i,j]*100.);room=ceiling-ref0
  if room<ref0*.075 or room>ref0*.22:continue
  for k in range(K):
   if prev[j,k]==0:break
   o,h,l,c,v,a=b[j,k]
   cumv+=v;cuma+=a;av=cuma*10000./cumv;low=min(low,l);high=max(high,h)
   gain=c/ref0-1.;openMove=c/opening-1.;progress=(c-ref0)/room
   tick=h>=ceiling;closed=c>=ceiling
   if tick and firstHit<0:firstHit=k
   if wasClosed and not closed:breaks+=1
   if touched and not closed:freeBars+=1
   flags=0
   if not touched and not tick and c>o and c>lastC and c>=av:
    if progress>=.50:flags|=1
    if progress>=.70:flags|=2
    if progress>=.85:flags|=4
    if progress>=.95:flags|=8
   if tick and not closed and not touched and progress>=.70:flags|=16
   if wasClosed and not closed and progress>=.65:flags|=32
   if touched and not wasClosed and not closed and c>o and c>lastC and c>=av:
    if progress>=.70:flags|=64
    if progress>=.90:flags|=128
   if closed and not sealed:flags|=256
   group=sums[k,g];num=group[0]-1
   otherLocks=group[6]-int(closed);otherHit=group[7]-int(touched or tick)
   if not tick and not touched and c>o and c>lastC and c>=av and progress>=.35 and otherLocks>=1:flags|=512
   if flags and num>=2 and a>=25000 and cuma>=120000 and (h>l or closed):
    peer=(group[1]-gain)/num;peerop=(group[2]-openMove)/num;peerpos=(group[3]-int(gain>.0001))/num;peerhot=group[4]-int(gain>=.02)
    kp=max(0,k-3);old=sums[kp,g];past=(old[1]-(prev[j,kp]-1))/max(1.,old[0]-1)
    market0=marketrow[k];whole=market0[0];board=market0[1];rbase=whole[1]
    mask=style[j]
    if cuma<200000:mask&=6
    if num<5 or peer<=rbase or peerhot<1 or peerpos<.45:mask&=3
    encoded=0
    for mm in range(3):
     if mask&(1<<mm):
      fresh=flags&(~seen[mm])
      if fresh:
       seen[mm]|=fresh;encoded|=fresh<<(10*mm)
    if encoded:
     out[nb]=np.array([d,k,j,encoded])
     x=xout[nb];v0=lastC/ref0-1.
     x[:23]=np.array([c/100,ref0/100,av/100,opening/100,low/100,high/100,gain,opening/ref0-1.,openMove,c/av-1.,c/low-1.,c/high-1.,c/o-1.,gain-v0,gain-prev[j,kp]+1,gain-prev[j,max(0,k-6)]+1,a/1.e6,cuma/1.e6,cumv/vol[p,j],100*cuma/amt[p,j],a/cuma,(h-c)/c,h/l-1.])
     x[23:39]=daily[j]
     x[39:49]=np.array([float(g),peer,peerop,peerpos,peerhot,num,peer-past,gain-peer,peer-rbase,(group[5]-int(gain>=.05))/num])
     x[49:62]=np.array([whole[0],rbase,whole[4],whole[5],whole[4]-marketrow[kp,0,4],board[1],board[3],board[0],board[4],market0[2,1],market0[3,1],market0[4,1],market0[4,3]])
     x[62:75]=np.array([ceiling/100,room/ref0,progress,c/ceiling-1.,int(touched),int(sealed),int(tick),int(closed),int(wasClosed),float(k-firstHit if firstHit>=0 else -1),float(k-lastHit if lastHit>=0 else -1),float(breaks),float(freeBars)])
     x[75:86]=np.array([otherLocks,otherHit,allLimits[k,0],allLimits[k,1],v*k/max(1.,volSum),av/max(1.,previousAv)-1,hi[p,j],float(k),float(flags),h/100,l/100])
     nb+=1
   if tick:touched=True;lastHit=k
   if closed:sealed=True
   wasClosed=closed;lastC=c;previousAv=av;volSum+=v
 return out[:nb].copy(),xout[:nb].copy()

def events():
 print('fields',len(fields34),fields34[-9:],flush=True);assert len(fields34)==86
 a=raw34();tape=tape19();mt=market34();t=time.time()
 nrows=0;checks=0;slots=np.zeros((T,3),int)
 with (work/'rows.bin').open('wb') as jf,(work/'feats.bin').open('wb') as ff:
  for d in range(t0,T):
   z,x=day34(tape[d],d,d+offset,*a,mt[d],45)
   ix=np.lexsort((z[:,2],z[:,1]))
   if d%73==0 or d in [start,T-1,anchor34()]:
    for k in [3,14,24,36]:
     b=tape[d].copy();b[:,k:]=0
     alt=mt[d].copy();alt[k:]=np.nan
     zz,xx=day34(b,d,d+offset,*a,alt,45)
     np.testing.assert_array_equal(zz,z[z[:,1]<k]);np.testing.assert_array_equal(xx,x[z[:,1]<k]);checks+=len(zz)
   assert np.isfinite(x).all()
   z[ix].tofile(jf);x[ix].tofile(ff);nrows+=len(z)
   for m in range(3):slots[d,m]=np.sum((z[:,3]&(1023<<(m*10)))>0)
   if d%100==0:print(d,nrows,slots[d],round(time.time()-t,2),flush=True)
 save(pub/'coverage.json',dict(rows=nrows,first=date(t0),start=date(start),last=date(T-1),days=T-start,columns=fields34,checks=checks,counts=slots[start:].sum(0).tolist(),dates=(slots[start:]>0).sum(0).tolist()))
 print(nrows,checks,slots[start:].sum(0),flush=True)
def anchor34():return int(ds.searchsorted('2024-09-27'))
def records():
 return np.memmap(work/'rows.bin',dtype='i4',mode='r').reshape(-1,4),np.memmap(work/'feats.bin',dtype='f4',mode='r').reshape(-1,len(fields34))
if __name__=='__main__':rebuild();events()
