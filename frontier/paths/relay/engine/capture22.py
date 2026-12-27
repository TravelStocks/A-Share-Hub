"""Build the pre-open event list first, then scan each security left-to-right."""
from base22 import *
@njit(cache=True)
def draw(b,ref,up,dn,prior,ind,keep,pool,hit,lmt,ar,slots):
 n=b.shape[0];ng=ind.max()+1
 ok=keep.copy()
 tape=np.zeros((n,9))
 group=np.zeros((ng,10))
 pos=np.zeros((len(slots)*len(pool),2),np.int32)
 val=np.zeros((len(pos),30),np.float32)
 size=0;s=0
 for k in range(slots[-1]+1):
  if k==slots[s]:group[:,:]=0
  for j in range(n):
   if not ok[j]:continue
   o,h,l,c,v,a=b[j,k]
   if l<=0 or min(o,c)<l or max(o,c)>h or v<=0 or a<=0 or h>100*up[j]+.1 or l<100*dn[j]-.1:
    ok[j]=False
    continue
   q=tape[j];q[0]=max(h,q[0]);q[1]=min(l,q[1]) if k>0 else l
   q[2]+=v;q[3]+=a
   q[4]=min(q[4],c/q[0]-1.)
   q[5]=max(l,min(h,a*10000./v)) if k==0 else min(q[0],max(q[1],q[3]*10000/q[2]))
   q[6]=c/round(ref[j]*100)-1.
   q[7]=q[7] or (l<=round(ref[j]*100))
   q[8]+=(c>=q[5])
   if k==slots[s]:
    g=group[ind[j]]
    g[0]+=1;g[1]+=q[6];g[2]+=10000*c>10001*round(ref[j]*100);g[3]+=100*c>=102*round(ref[j]*100);g[4]+=c>=q[5];g[5]+=hit[j];g[6]+=hit[j]*q[6]
    g[7]+=lmt[j];g[8]+=lmt[j]*q[6];g[9]+=c>=up[j]*100-.1
  if k!=slots[s]:continue
  for j in pool:
   if not ok[j]:continue
   o,h,l,c,v,a=b[j,k]
   q=tape[j];g=group[ind[j]];p=g[0]-1
   if p<4 or a<30000 or c>=up[j]*100-.1 or c<=dn[j]*100+.1 or c<200 or q[3]<120000:continue
   x=val[size];pos[size,0]=s;pos[size,1]=j
   startpx=b[j,0,0]
   x[0]=q[6];x[1]=startpx/round(ref[j]*100)-1.;x[2]=c/startpx-1.;x[3]=c/q[5]-1.;x[4]=c/q[0]-1.;x[5]=c/q[1]-1.
   x[6]=c/(b[j,k-3,3] if k>=3 else startpx)-1.;x[7]=c/o-1.;x[8]=(c-l)/max(1,h-l)
   x[9]=v/max(1.,np.mean(b[j,max(0,k-5):k,4]) if k else prior[j]/48)
   x[10]=q[3]/1.e6;x[11]=a/1.e6;x[12]=q[2]/max(prior[j],1.);x[13]=q[4];x[14]=q[8]/(k+1)
   x[15]=q[7];x[16]=q[0]>=up[j]*100-.1;x[17]=c/(np.max(b[j,max(0,k-3):k,1]) if k else startpx)-1.
   x[18]=(g[1]-q[6])/p;x[19]=(g[2]-(10000*c>10001*round(ref[j]*100)))/p;x[20]=g[3]-(100*c>=102*round(ref[j]*100));x[21]=(g[4]-(c>=q[5]))/p
   x[22]=g[5]-hit[j];x[23]=(g[6]-hit[j]*q[6])/max(1.,x[22])
   x[24]=g[7]-lmt[j];x[25]=(g[8]-lmt[j]*q[6])/max(1.,x[24])
   if abs(x[25])<1.e-10:x[25]=0.
   x[26]=g[9]
   x[27]=c/(round(100.*ar[j]))-1.
   x[28]=p;x[29]=q[1]/round(ref[j]*100)-1.
   size+=1
  s+=1
 return pos[:size],val[:size]
intraday='ret gap move vwap fade bounce speed change pos pulse cash bar vol dd hold low openBoard break3 industry broad strong vwPeers touches premium limits lockedPremium peersUp distHigh peers trough'.split()
hist='yRet yGap yBody yVwap yAmount adv expansion r3 r5 r10 r20 risk lead yTurn yHit yLock count5 count10 streak failed5 yPeers groupSize growth slot'.split()
def process():
 a0,f0=matrices();a=dict(a0);f=dict(f0);gr=f['growth'];ad=a['fac']*a['cl']
 turn=np.load(past/'round5/floatdata/float.npz')['turnover']
 print(turn.shape,ad.shape)
 assert turn.shape==ad.shape
 ids=[];fx=[];b=tape19()
 for d in range(21,T):
  i=d+offset;p=i-1;g=a['groups'][p]
  ref=f['ref'][i];up=f['up'][i];dn=f['down'][i]
  active=(a['st'][p]==0)&(a['st'][i]==0)&(a['fac'][p]==a['fac'][i])&(g>0)&(ref>0)&np.isfinite(up)&np.isfinite(dn)&(np.abs(ref-a['cl'][p])<.004)
  amt=a['amt'][p]/1e8;avg=a['amt'][p-4:p+1].mean(0)/1e8
  ready=active&(amt>=.4)&(avg>=.5)&(ref>=2)&(a['vol'][p-20:p+1].min(0)>0)
  hit=f['hit'][p]&(a['st'][p]==0);lmt=f['lmt'][p]&(a['st'][p]==0)
  r5=ad[p]/ad[p-5]-1
  ok=(a['st'][p]==0)&np.isfinite(r5)&(g>0)
  ng=int(g.max()+1)
  def group(mask):return np.bincount(g[mask],minlength=ng)[g]
  relative=r5-np.bincount(g[ok],weights=r5[ok],minlength=ng)[g]/np.maximum(1,group(ok))
  peers=group(lmt)-lmt
  # Main-board peers, two most liquid recent leaders per industry, selected before today's open.
  alt=np.flatnonzero(ready&~gr&~hit&(peers>=1)&(relative>0)&(avg>=1.))
  order=np.lexsort((alt,-avg[alt],g[alt]));alt=alt[order]
  selected=np.r_[np.ones(min(len(alt),2),bool),g[alt[2:]]!=g[alt[:-2]]]
  eligible=ready&hit;eligible[alt[selected]]=True
  pool=np.flatnonzero(eligible)
  key,price=draw(b[d],ref,up,dn,a['vol'][p],g,active,pool,hit,lmt,a['hi'][p],clock)
  u,j=key.T
  cat=np.where(lmt[j],1+f['lmt'][p-1,j].astype('i'),np.where(hit[j],3,4))
  streak=np.cumprod(f['lmt'][p-9:p+1,j][::-1],0).sum(0)
  avgHit=f['lmt'][p-4:p+1,j].sum(0)
  vals=np.column_stack([f['change'][p,j],a['op'][p,j]/f['ref'][p,j]-1,a['cl'][p,j]/a['op'][p,j]-1,a['cl'][p,j]/f['vwap'][p,j]-1,amt[j],avg[j],amt[j]/avg[j],
    *[ad[p,j]/ad[p-h,j]-1 for h in [3,5,10,20]],np.std(f['change'][p-19:p+1,j],axis=0),relative[j],turn[p,j],hit[j],lmt[j],avgHit,
    f['lmt'][p-9:p+1,j].sum(0),streak,f['hit'][p-4:p+1,j].sum(0)-avgHit,peers[j],group(ok)[j],gr[j],u])
  fx.append(np.column_stack([price,vals]).astype('f'))
  ids.append(np.column_stack([np.full(len(j),d),u,j,cat]).astype('i'))
  if d%300==0:print(d,sum(map(len,ids)),flush=True)
 key=np.vstack(ids);key.tofile(work/'id.i32');np.vstack(fx).tofile(work/'base.f32')
 assert len(hist)+len(intraday)==fx[-1].shape[1]
 print(key.shape,np.bincount(key[:,3]),np.bincount(key[key[:,0]>=start,3]))
if __name__=='__main__':process()
