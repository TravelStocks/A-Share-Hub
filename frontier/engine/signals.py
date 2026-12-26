from market import *
from numba import njit
import json
@njit(cache=True)
def scan(tape,offset,cl,ref,up,down,groups,st,rank,ma5,vwap,hi5,lead,width,chg,hit,lmt,env,amt,fac,vol):
 T,N=tape.shape[:2]
 # d,signal bar,symbol,pattern,rank,breadth,repair,peer count,group width,market trend,early return,volume ratio,anchor,signal close
 signals=np.empty((3,T,200,14),np.float64)
 cnt=np.zeros((3,T),np.int32)
 qc=np.zeros((T,8),np.int64)
 for d in range(T):
  i=d+offset;y=i-1
  rises=np.zeros(48);falls=np.zeros(48);ups=np.zeros(48);downs=np.zeros(48)
  hot=np.zeros((48,512))
  for j in range(N):
   pv=ref[i,j]
   if cl[i,j]>0 and vol[i,j]>0:
    qc[d,0]+=1
    if tape[d,j,47,3]>0:
     qc[d,1]+=1
     if abs(tape[d,j,47,3]-.0-cl[i,j]*100)>1.01:qc[d,2]+=1
    if not cl[y,j]>0:qc[d,3]+=1
   if st[y,j]==0:qc[d,4]+=1
   if groups[y,j]>0 and cl[y,j]>0:qc[d,5]+=1
   for k in range(48):
    c=tape[d,j,k,3]/100.
    if c<=0:continue
    qc[d,6]+=1
    if not pv>0 or st[y,j]!=0:continue
    if c>pv+.001:rises[k]+=1
    if c<pv-.001:falls[k]+=1
    if c>=pv*1.02:hot[k,groups[y,j]]+=1
    if c>=up[i,j]-.001:ups[k]+=1
    if c<=down[i,j]+.001:downs[k]+=1
  qc[d,7]=int(rises[2]+falls[2])
  for who in range(3):
   for r in range(32):
    j=rank[who,y,r]
    if j<0:break
    if fac[y,j]!=fac[i,j] or groups[y,j]==0:continue
    pv=ref[i,j];avg=vwap[y,j];key=hi5[y,j]
    if not (avg>0 and pv>0 and key>0):continue
    o=tape[d,j,0,0]/100.
    if o<pv*.94 or o>pv*1.091:continue
    a=avg*.65+pv*.35 if chg[y,j]>=.06 else avg
    b=tape[d,j]
    first=0.;top=0.;low=1e8;vv=0.;cash=0.;highest=0.;prev=0.;prevavg=0.;seen=0;dip=False;retested=False
    for k in range(45):
     c=b[k,3]/100.;v=b[k,4];h=b[k,1]/100.;l=b[k,2]/100.
     if c<=0 or v<=0:break
     vv+=v;cash+=b[k,5]*100;mid=cash/vv
     if k<3:first=max(first,h)
     if k>=2 and l<=mid*1.004 and c>pv*.983:dip=True
     if l<=a*1.008 and l>=a*.966:retested=True
     low=min(low,l)
     br=rises[k]/max(1,rises[k]+falls[k]);peers=hot[k,groups[y,j]]-(1 if c>=pv*1.02 else 0)
     repair=br-env[y,0]
     vr=v*min(k,5)/max(1,b[max(0,k-5):k,4].sum())
     if k>=2 and c>=mid*.999 and c<up[i,j]*.994 and c>down[i,j]*1.01 and rises[k]+falls[k]>=1500 and br>=.26:
      pat=0;anchor=0.
      if who==0 and env[y,3]>-.025 and downs[k]<max(28.,ups[k]*1.6) and k<=40:
       if retested and a*.993<=c<=a*1.018 and c>prev and prev>b[k-2,3]/100. and low>a*.961:
        pat=1;anchor=a
       elif dip and c>=mid and c>=pv*.992 and c<=pv*1.04 and c>b[k-1,1]/100. and prev<=prevavg*1.004 and vr>=.7:
        pat=2;anchor=mid
       elif k>=3 and c>first and c>top and c<pv*1.061 and low>=pv*.965 and vr>=1.15:
        pat=3;anchor=first
      if who==1 and peers>=1 and br>=.31 and downs[k]<max(25.,ups[k]*1.5):
       if k>=3 and k<24 and dip and c>first and c>top and c>o and c>=pv*1.01 and c<pv*1.083 and vr>=1.05:
        pat=1;anchor=first
       elif k<22 and (hit[y,j] or chg[y,j]>.045) and o<=pv*1.03 and low<pv*1.006 and c>=pv*1.006 and c>b[k-1,1]/100. and c>o and vr>=1.1:
        pat=2;anchor=pv
       elif k>=36 and c>mid and c>prev and c>o and c>pv*1.005 and c<pv*1.06 and prev<prevavg*1.006 and vr>=1.15:
        pat=3;anchor=mid
      if who==2 and ((6<=k<=22) or (26<=k<=41)) and lead[y,j]>.001 and width[y,j]>=.35:
       if c>key and highest<=key and vr>=1.3 and c<=key*1.025 and br>=.45:
        pat=1;anchor=key
       elif env[y,1]>=0 and avg*.99<=b[k-1,2]/100.<=avg*1.01 and b[k-1,4]*5<b[k-6:k-1,4].sum() and c>max(b[k-1,1]/100.,avg) and c<=avg*1.03 and l>=avg*.97:
        pat=2;anchor=avg
       elif env[y,1]>=0 and dip and c>mid and c>prev and c>b[k-1,1]/100. and c>=pv and c<=pv*1.035 and vr>=1.15:
        pat=3;anchor=mid
      if pat and (seen&(1<<pat))==0:
       seen|=1<<pat
       z=signals[who,d,cnt[who,d]]
       z[0]=d;z[1]=k;z[2]=j;z[3]=pat;z[4]=r;z[5]=br;z[6]=repair;z[7]=peers;z[8]=width[y,j];z[9]=env[y,1];z[10]=c/pv-1;z[11]=vr;z[12]=anchor;z[13]=c
       cnt[who,d]+=1
     prev=c;prevavg=mid;highest=max(highest,c);top=max(top,h)
 return signals,cnt,qc
def build():
 d=dict(np.load(path/'daily.npz'));f=dict(np.load(path/'features.npz'))
 args={**d,**f}
 sig,n,q=scan(loadbars(),offset,*[args[k] for k in 'cl ref up down groups st rank ma5 vwap high5 lead width change hit lmt env amt fac vol'.split()])
 for m in range(3):
  for t in range(len(q)):
   z=sig[m,t,:n[m,t]]
   z[:]=z[np.lexsort((z[:,4],z[:,1]))]
   sig[m,t,n[m,t]:]=0
  print(m,n[m].sum(),np.bincount(sig[m,:,:,3].astype(int).ravel()),(n[m]>0).sum())
 df=pd.DataFrame(q,index=dates[offset:],columns='daily joint differs resumes known_st grouped bars breadth0945'.split())
 df.to_csv(path/'quality.csv',index_label='date')
 print(df.sum());print(df.nsmallest(4,'bars'))
 np.savez(path/'signals',sig=sig,n=n)
if __name__=='__main__':build()
