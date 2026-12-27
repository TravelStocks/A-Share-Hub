"""One observed event per security, trading day, style and condition. All other inputs lag the week."""
from network35 import *
fields35=('last ref vwap open low high ret gap againstOpen vsVwap bounce draw body delta1 delta3 delta6 amount cumAmount volShare cashShare barShare wick spread prior1 prior3 prior5 prior10 prior20 priorAmt priorRelative priorRange dist20 highDist boards touches age streak boardDay brokenDay '
          'sector peerMean peerOpen peerUp peerHot peerN peerDelta relative peerEx strongRatio '
          'mkt avg breadth broadOpen mktRise boardMean boardOpen boardN boardRed firstMean contMean failedMean failedOpen '
          'limit linked leader leaderRet mean positive hot locked similarity leaderScore leaderPrev leaderCash prior priorRet priorNow change crossSector volumeShock vwapSlope yesterdayHigh step mode barHigh barLow '
          'sectorN sectorLead sectorRet sectorPos sectorAvg matchedN matchedLead matchedRet matchedPos matchedAvg').split()
@njit(cache=True)
def day35(b,d,i,cl,hi,lo,vol,amt,sector,fac,st,ref,up,dn,lmt,hit,main,allowed,marketrow,K,peers,corr,minCash=8e7):
 n=len(b);p=i-1
 ok=np.zeros(n,np.int8);style=np.zeros(n,np.int8);out=np.zeros((n*10,4),np.int32);xout=np.zeros((n*10,96),np.float32)
 daily=np.zeros((n,16));prev=np.zeros((n,45));sums=np.zeros((45,180,8));trend=np.zeros(n)
 nb=0;allLimits=np.zeros((45,2))
 for j in range(n):
  y=cl[p,j];g=int(sector[p,j])
  if not allowed[i,j] or g<1 or st[p,j]!=0 or st[i,j]!=0 or fac[i,j]!=fac[p,j] or not(y>0 and ref[i,j]>0 and abs(ref[i,j]-y)<.004 and up[i,j]>y>dn[i,j]>0):continue
  if not(amt[p,j]>0 and vol[p,j]>0):continue
  ok[j]=1
  if y<2 or y>280 or amt[p,j]<minCash or vol[p,j]<=0:continue
  if not(cl[p-20,j]>0 and fac[p-20,j]>0 and amt[p-20,j]>0 and vol[p-20,j]>0):continue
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
  ceiling=round(up[i,j]*100.);room=ceiling-ref0
  if room<ref0*.075 or room>ref0*.22 or peers[0,j,0]<0:continue
  peerBefore=-1.;leadBefore=-1;selfBefore=0.
  for k in range(K):
   if prev[j,k]==0:break
   o,h,l,c,v,a=b[j,k]
   cumv+=v;cuma+=a;av=cuma*10000./cumv;low=min(low,l);high=max(high,h)
   gain=c/ref0-1.;openMove=c/opening-1.;progress=(c-ref0)/room
   flags=0
   group=sums[k,g];num=group[0]-1;kp=max(0,k-3)
   if num>=2 and a>=35000 and cuma>=160000 and c>o and c>lastC and c>=av and c<ceiling and progress<.94 and -.015<=gain<=.115:
    peer=(group[1]-gain)/num;peerop=(group[2]-openMove)/num;peerpos=(group[3]-int(gain>.0001))/num;peerhot=group[4]-int(gain>=.02)
    old=sums[kp,g];past=(old[1]-(prev[j,kp]-1))/max(1.,old[0]-1)
    market0=marketrow[k];whole=market0[0];board=market0[1];rbase=whole[1]
    mask=style[j]
    if cuma<200000:mask&=6
    if num<5 or peer<=rbase or peerhot<1 or peerpos<.45:mask&=3
    if gain>.095:mask&=1
    if mask>0:
     h1=-1.;leader=-1;linked=0;positive=0;hot=0;locked=0;allmean=0.;similarity=0.;leaderCorr=0.;leaderPrev=0.;leadCash=0.;prior=-1;priorGain=-1.;medianCash=0.;chg=0.
     for z0 in range(8):
      lnk=peers[0,j,z0]
      if lnk<0:continue
      if k and prev[lnk,k-1]>0 and prev[lnk,k-1]-1.>priorGain:
       priorGain=prev[lnk,k-1]-1.;prior=lnk
      if prev[lnk,k]<=0:continue
      ret=prev[lnk,k]-1.
      linked+=1;positive+=int(ret>1.e-6);hot+=int(ret>=.02-1.e-9);locked+=int(b[lnk,k,3]>=round(up[i,lnk]*100.))
      allmean+=ret;similarity+=corr[0,j,z0];medianCash+=amt[p,lnk];chg+=ret-prev[lnk,kp]+1.
      if ret>h1:
       h1=ret;leader=lnk;leaderCorr=corr[0,j,z0];leaderPrev=prev[lnk,max(0,k-1)]-1.;leadCash=amt[p,lnk]/1e8
     if linked>=5:
      allmean/=linked;similarity/=linked;medianCash/=linked;chg/=linked
      strong=allmean>rbase and positive*2>=linked and h1>=.04-1e-9
      lag=strong and gain>=.005-1.e-9 and gain<=h1-.01+1e-9
      lastgain=lastC/ref0-1.
      pgain=prev[prior,k]-1. if prior>=0 and prev[prior,k]>0 else -1.
      follow=k>0 and prior>=0 and priorGain>=.04-1.e-9 and priorGain-lastgain>=.02-1.e-9 and gain>=0 and gain-lastgain>=.006-1.e-9
      if gain>=.035-1.e-9 and gain>=h1-1.e-9 and hot>=2 and allmean>rbase:flags|=1
      if lag:flags|=2
      if follow and pgain>=.035-1.e-9 and gain-lastgain-(pgain-priorGain)>=.004-1.e-9 and allmean>rbase:flags|=4
      if k and lastC<=previousAv and strong and gain<=h1-.01+1.e-9:flags|=8
      if hot>=3 and allmean>=rbase+.01 and gain>=.005 and chg>.003:flags|=16
      if lag and int(sector[p,leader])!=g:flags|=128
      if lag and amt[p,j]>=medianCash and amt[p,j]>=3.e8:flags|=256
      if follow and pgain>-.5 and pgain<priorGain-.01 and pgain>=.01:flags|=512
      comp=np.zeros((2,5))
      for kind in range(1,3):
       n2=0;h2=-1.;l2=-1;pos2=0;avg2=0.
       for z0 in range(8):
        lnk=peers[kind,j,z0]
        if lnk<0 or prev[lnk,k]<=0:continue
        r2=prev[lnk,k]-1.;n2+=1;pos2+=int(r2>1.e-6);avg2+=r2
        if r2>h2:l2=lnk;h2=r2
       avg2/=max(1,n2);comp[kind-1]=np.array([n2,l2,h2,pos2,avg2])
       if n2>=5 and avg2>rbase and pos2*2>=n2 and h2>=.04-1.e-9 and gain>=.005-1.e-9 and gain<=h2-.01+1.e-9:flags|=1<<(kind+4)
      encoded=0
      for mm in range(3):
       if mask&(1<<mm):
        fresh=flags&(~seen[mm])
        if fresh:
         seen[mm]|=fresh;encoded|=fresh<<(10*mm)
      if encoded:
       out[nb]=np.array([d,k,j,encoded])
       x=xout[nb];v0=lastgain
       x[:23]=np.array([c/100,ref0/100,av/100,opening/100,low/100,high/100,gain,opening/ref0-1.,openMove,c/av-1.,c/low-1.,c/high-1.,c/o-1.,gain-v0,gain-prev[j,kp]+1,gain-prev[j,max(0,k-6)]+1,a/1.e6,cuma/1.e6,cumv/vol[p,j],100*cuma/amt[p,j],a/cuma,(h-c)/c,h/l-1.])
       x[23:39]=daily[j]
       x[39:49]=np.array([float(g),peer,peerop,peerpos,peerhot,num,peer-past,gain-peer,peer-rbase,(group[5]-int(gain>=.05))/num])
       x[49:62]=np.array([whole[0],rbase,whole[4],whole[5],whole[4]-marketrow[kp,0,4],board[1],board[3],board[0],board[4],market0[2,1],market0[3,1],market0[4,1],market0[4,3]])
       x[62:79]=np.array([ceiling/100,linked,leader,h1,allmean,positive,hot,locked,similarity,leaderCorr,leaderPrev,leadCash,prior,priorGain,pgain,chg,int(sector[p,leader])!=g])
       x[79:86]=np.array([v*k/max(1.,volSum),av/max(1.,previousAv)-1,hi[p,j],float(k),float(flags),h/100,l/100])
       x[86:91]=comp[0];x[91:96]=comp[1];nb+=1
   lastC=c;previousAv=av;volSum+=v
 return out[:nb].copy(),xout[:nb].copy()

def events():
 print('fields',len(fields35),fields35[-9:],flush=True);assert len(fields35)==96
 a=raw34();tape=tape19();mt=market34();t=time.time()
 peers=np.load(work/'peers.npy');corr=np.load(work/'corr.npy')
 nrows=0;checks=0;slots=np.zeros((T,3),int)
 with (work/'rows.bin').open('wb') as jf,(work/'feats.bin').open('wb') as ff:
  for d in range(t0,T):
   z,x=day35(tape[d],d,d+offset,*a,mt[d],45,peers[block[d]],corr[block[d]])
   ix=np.lexsort((z[:,2],z[:,1]))
   if d%73==0 or d in [start,T-1,anchor34()]:
    for k in [3,14,24,36]:
     b=tape[d].copy();b[:,k:]=0
     alt=mt[d].copy();alt[k:]=np.nan
     zz,xx=day35(b,d,d+offset,*a,alt,45,peers[block[d]],corr[block[d]])
     np.testing.assert_array_equal(zz,z[z[:,1]<k]);np.testing.assert_array_equal(xx,x[z[:,1]<k]);checks+=len(zz)
   assert np.isfinite(x).all(),(d,np.where(~np.isfinite(x)))
   z[ix].tofile(jf);x[ix].tofile(ff);nrows+=len(z)
   for m in range(3):slots[d,m]=np.sum((z[:,3]&(1023<<(m*10)))>0)
   if d%100==0:print(d,nrows,slots[d],round(time.time()-t,2),flush=True)
 save(pub/'events.json',dict(rows=nrows,first=date(t0),start=date(start),last=date(T-1),days=T-start,columns=fields35,checks=checks,counts=slots[start:].sum(0).tolist(),dates=(slots[start:]>0).sum(0).tolist()))
 print(nrows,checks,slots[start:].sum(0),flush=True)
def anchor34():return int(ds.searchsorted('2024-09-27'))
def records():
 return np.memmap(work/'rows.bin',dtype='i4',mode='r').reshape(-1,4),np.memmap(work/'feats.bin',dtype='f4',mode='r').reshape(-1,len(fields35))
if __name__=='__main__':events()
