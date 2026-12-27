"""As-of-only intraday reversal events. Local end-of-bar timestamps, no labels here."""
from pathlib import Path
import os,sys,time
root=Path(__file__).resolve().parent
for n in range(19,32):sys.path.insert(0,str(root.parent/f'round{n}'))
from model26 import *
from numba import set_num_threads
import json
root=Path(__file__).resolve().parent;work=root/'build';pub=root/'release'
t0=60
def market32():return np.load(root.parent/'round27/build/state.npy')
def code(j):return str(codes[int(j)]).zfill(6)
def raw32():
 a,f=matrices()
 prior=[a[k] for k in ('cl','hi','lo','vol','amt','groups','fac','st')]
 daily=[f[k] for k in ('ref','up','down','lmt','hit')]
 main=np.array([x.startswith(('00','60')) for x in codes],bool)
 return tuple(prior+daily+[main])
fields32=('last ref vwap open low high ret gap againstOpen vsVwap bounce draw body delta1 delta3 delta6 amount cumAmount volShare cashShare barShare wick spread prior1 prior3 prior5 prior10 prior20 priorAmt priorRelative priorRange dist20 highDist boards touches age streak boardDay brokenDay '
          'sector peerMean peerOpen peerUp peerHot peerN peerDelta relative peerEx strongRatio '
          'mkt avg breadth broadOpen mktRise boardMean boardOpen boardN boardRed firstMean contMean failedMean failedOpen '
          'dipVW dipOpen dipRef barsVW barsOpen barsRef gapVW gapOpen gapRef volumeShock vwapSlope morningRange yesterdayHigh step mode').split()
# last six fields are signal-only inputs, mode is first seen bitmask before style restrictions.
@njit(cache=True)
def day32(b,d,i,cl,hi,lo,vol,amt,sector,fac,st,ref,up,dn,lmt,hit,main,marketrow,K):
 n=len(b);p=i-1
 ok=np.zeros(n,np.int8);style=np.zeros(n,np.int8);out=np.zeros((n*7,4),np.int32);xout=np.zeros((n*7,79),np.float32)
 daily=np.zeros((n,16));prev=np.zeros((n,45));sums=np.zeros((45,180,6));trend=np.zeros(n)
 nb=0
 for j in range(n):
  y=cl[p,j];g=int(sector[p,j])
  if g<1 or st[p,j]!=0 or st[i,j]!=0 or fac[i,j]!=fac[p,j] or not(y>0 and ref[i,j]>0 and abs(ref[i,j]-y)<.004 and up[i,j]>y>dn[i,j]>0):continue
  ok[j]=1
  if y<2 or y>280 or amt[p,j]<8e7 or vol[p,j]<=0:continue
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
  if amt[p,j]>=2.0e8 and (r5>=.08 or r10>=.14 or r20>=.22) and high>=-.16:mask|=1
  if main[j] and (hit[p,j] or age<=5) and r10<.80 and high>=-.22:mask|=2
  if main[j] and (r5>=.025 or r10>=.045 or r20>=.09 or age<=10) and high>=-.15:mask|=4
  if mask==0:continue
  style[j]=mask;daily[j]=np.array([r1,r3,r5,r10,r20,amt[p,j]/1e8,amt[p,j]*10/cash,spread*.1,high,hi[p,j]/y-1,boards,touches,age,streak,int(lmt[p,j]),int(hit[p,j] and not lmt[p,j])])
 for j in range(n):
  if not ok[j]:continue
  ref0=round(ref[i,j]*100.);g=int(sector[p,j]);opening=b[j,0,0]
  for k in range(K):
   o,h,l,c,v,a=b[j,k]
   if l<=0 or min(o,c)<l or max(o,c)>h or v<=0 or a<=0 or h>100*up[i,j]+.1 or l<100*dn[i,j]-.1:break
   r=c/ref0-1;prev[j,k]=r+1.
   m=sums[k,g];m[0]+=1;m[1]+=r;m[2]+=c/opening-1;m[3]+=int(r>.0001);m[4]+=int(r>=.02);m[5]+=int(r>=.05)
 for j in range(n):
  if style[j]==0:continue
  ref0=round(ref[i,j]*100.);g=int(sector[p,j]);opening=b[j,0,0];cumv=0.;cuma=0.;low=1.e9;high=0.;initialHigh=0.;seen=np.zeros(3,np.int32)
  minGap=np.zeros(3);before=np.zeros(3);down=np.zeros(3);had=np.zeros(3,np.bool_);previousAv=0.;lastC=opening;lowAt=0;volSum=0.;stood=False
  for k in range(K):
   if prev[j,k]==0:break
   o,h,l,c,v,a=b[j,k]
   cumv+=v;cuma+=a
   av=cuma*10000./cumv
   if l<=low:low=l;lowAt=k
   high=max(high,h)
   if k<6:initialHigh=high
   gain=c/ref0-1.;openMove=c/opening-1.
   gaps=np.array([c/av-1.,openMove,gain])
   crosses=0
   if k>0:
    for t in range(3):
     if had[t] and before[t]<=0 and gaps[t]>0:crosses|=1<<t
   if k>=2 and c/low>=1.018 and lowAt>=1 and lowAt<k and c>lastC and c>av:crosses|=8
   if k>=2 and c/low>=1.015 and low/ref0<=.97 and c>lastC and c>av and gain<.01:crosses|=16
   if k>=1:crosses|=32
   lost=stood and before[0]>0 and gaps[0]<0 and c<lastC and c<o
   if crosses&1:stood=True
   flags=64 if lost else crosses
   if (lost or (flags and c>o and c>lastC)) and abs(gain)<.15 and h-l>0 and c<up[i,j]*100.-.1 and c>dn[i,j]*100.+.1 and a>=20000 and cuma>=150000:
    group=sums[k,g];num=group[0]-1
    if num>=2:
     peer=(group[1]-gain)/num;peerop=(group[2]-openMove)/num;peerpos=(group[3]-int(gain>.0001))/num;peerhot=group[4]-int(gain>=.02)
     kp=max(0,k-3);old=sums[kp,g];past=(old[1]-(prev[j,kp]-1))/max(1.,old[0]-1)
     market0=marketrow[k];whole=market0[0];board=market0[1];rbase=whole[1]
     mask=style[j]
     if gain<-.06 or gain>.105 or cuma<200000:mask&=6
     if gain<-.065 or gain>.095:mask&=5
     if gain<-.06 or gain>.055 or num<5 or peer<=rbase or peerhot<1 or peerpos<.45:mask&=3
     flags=0;encoded=0;types=0
     for mm in range(3):
      if mask&(1<<mm):
       fresh=(64 if lost else crosses)&(~seen[mm])
       if fresh:
        seen[mm]|=fresh;flags|=fresh;encoded|=(fresh&63)<<(9+6*mm);encoded|=(fresh>>6)<<(27+mm);types|=1<<mm
     if types:
      out[nb]=np.array([d,k,j,(flags&63)+64*types+encoded])
      x=xout[nb]
      v0=lastC/ref0-1.
      x[:23]=np.array([c/100,ref0/100,av/100,opening/100,low/100,high/100,gain,opening/ref0-1.,openMove,c/av-1.,c/low-1.,c/high-1.,c/o-1.,gain-v0,gain-prev[j,kp]+1,gain-prev[j,max(0,k-6)]+1,a/1.e6,cuma/1.e6,cumv/vol[p,j],100*cuma/amt[p,j],a/cuma,(h-c)/c,h/l-1.])
      x[23:39]=daily[j]
      x[39:49]=np.array([float(g),peer,peerop,peerpos,peerhot,num,peer-past,gain-peer,peer-rbase,(group[5]-int(gain>=.05))/num])
      x[49:62]=np.array([whole[0],rbase,whole[4],whole[5],whole[4]-marketrow[kp,0,4],board[1],board[3],board[0],board[4],market0[2,1],market0[3,1],market0[4,1],market0[4,3]])
      x[62:65]=minGap;x[65:68]=down;x[68:71]=before
      x[71:77]=np.array([v*k/max(1.,volSum),av/max(1.,previousAv)-1,initialHigh/opening-1,hi[p,j],float(k),float(flags)])
      nb+=1
   for t in range(3):
    if gaps[t]<=-.002:had[t]=True
    minGap[t]=min(minGap[t],gaps[t]);down[t]+=int(gaps[t]<0)
    before[t]=gaps[t]
   lastC=c;previousAv=av;volSum+=v
   if seen[0]==127 and seen[1]==127 and seen[2]==127:break
 return out[:nb].copy(),xout[:nb,:77].copy()
def events():
 print('fields',len(fields32),fields32[-9:],flush=True);assert len(fields32)==77
 a=raw32();tape=tape19();mt=market32();t=time.time()
 nrows=0;checks=0;slots=np.zeros((T,3),int)
 with (work/'rows.bin').open('wb') as jf,(work/'feats.bin').open('wb') as ff:
  for d in range(t0,T):
   z,x=day32(tape[d],d,d+offset,*a,mt[d],45)
   ix=np.lexsort((z[:,2],z[:,1]))
   if d%73==0 or d in [start,T-1,anchor32()]:
    for k in [3,14,24,36]:
     b=tape[d].copy();b[:,k:]=0
     alt=mt[d].copy();alt[k:]=np.nan
     zz,xx=day32(b,d,d+offset,*a,alt,45)
     np.testing.assert_array_equal(zz,z[z[:,1]<k]);np.testing.assert_array_equal(xx,x[z[:,1]<k]);checks+=len(zz)
   assert np.isfinite(x).all()
   z[ix].tofile(jf);x[ix].tofile(ff);nrows+=len(z)
   for m in range(3):slots[d,m]=np.sum((z[:,3]&(64<<m))>0)
   if d%150==0:print(d,nrows,slots[d],round(time.time()-t,2),flush=True)
 save(pub/'coverage.json',dict(rows=nrows,first=date(t0),start=date(start),last=date(T-1),days=T-start,columns=fields32,checks=checks,counts=slots[start:].sum(0).tolist(),dates=(slots[start:]>0).sum(0).tolist()))
 print(nrows,checks,slots[start:].sum(0),flush=True)
def anchor32():return int(ds.searchsorted('2024-09-27'))
def records():
 return np.memmap(work/'rows.bin',dtype='i4',mode='r').reshape(-1,4),np.memmap(work/'feats.bin',dtype='f4',mode='r').reshape(-1,len(fields32))
if __name__=='__main__':events()
