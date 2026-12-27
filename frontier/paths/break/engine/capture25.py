"""Prior closing limit event is fixed before the open. Never read today's high/low or closing price for selection."""
from base25 import *
@njit(cache=True)
def draw(b,ref,up,dn,prior,ind,keep,pool,hit,lmt,ar,slots,strong):
 n=b.shape[0];ng=ind.max()+1
 ok=keep.copy()
 tape=np.zeros((n,9))
 group=np.zeros((ng,10))
 pos=np.zeros((len(slots)*len(pool),2),np.int32)
 val=np.zeros((len(pos),30),np.float32)
 mkt=np.zeros((45,14))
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
    market=mkt[k]
    market[0]+=q[6]>.0001;market[1]+=q[6];market[2]+=c>=q[5]
    market[3]+=hit[j]*q[6];market[4]+=lmt[j]*q[6]
    if strong[j]:
     market[5]+=c/b[j,0,0]-1
     market[12]+=q[6]>0
    market[6]+=q[0]>=up[j]*100-.1
    market[7]+=c>=up[j]*100-.1
    market[8]+=c<=dn[j]*100+.1
    market[9]+=c>round(ar[j]*100)
    market[10]+=1;market[11]+=q[3]/1.e6
    market[13]+=strong[j]
    g=group[ind[j]]
    g[0]+=1;g[1]+=q[6];g[2]+=10000*c>10001*round(ref[j]*100);g[3]+=100*c>=102*round(ref[j]*100);g[4]+=c>=q[5];g[5]+=hit[j];g[6]+=hit[j]*q[6]
    g[7]+=lmt[j];g[8]+=lmt[j]*q[6];g[9]+=c>=up[j]*100-.1
  if k!=slots[s]:continue
  for j in pool:
   if not ok[j]:continue
   o,h,l,c,v,a=b[j,k]
   q=tape[j];g=group[ind[j]];p=g[0]-1
   if c<=o or c<q[5] or c<=round(100*ar[j]):continue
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
  x=mkt[k];total=max(1.,x[10])
  x[3]/=max(1.,group[:,5].sum());x[4]/=max(1.,group[:,7].sum())
  x[5]/=max(1.,x[13]);x[12]/=max(1.,x[13]);x[6]=(x[6]-x[7])/max(1.,x[6])
  for n0 in (0,1,2,7,8,9):x[n0]/=total
  s+=1
 return pos[:size],val[:size],mkt[:,:13]
@njit(cache=True)
def trajectory(b,keys,prior):
 out=np.zeros((len(keys),19),np.float32)
 for i in range(len(keys)):
  k,j=keys[i];level=round(prior[j]*100.)
  first=-1;num=0;streak=0;falls=0;over=0;reclaim=0;retest=0;prev=False;mx=0;lo=1.e10;cross=0
  for t in range(k+1):
   o,h,l,c,v,a=b[5,j,t]
   if t<k:mx=max(mx,h)
   if c>level:
    num+=1;streak+=1
    if not prev:cross+=1
    if first<0:first=t
    elif not prev:reclaim+=1
   else:
    if prev:falls+=1
    if h>level:over+=1
    streak=0
   if first>=0 and t>first:
    lo=min(lo,l)
    if l<=level:retest+=1
   prev=c>level
  assert first>=0
  p=out[i]
  p[0]=first;p[1]=streak;p[2]=num;p[3]=falls;p[4]=over;p[5]=reclaim;p[6]=retest;p[7]=k-first
  p[8]=b[5,j,k-1,3]/level-1 if k else b[5,j,0,0]/level-1
  p[9]=b[5,j,k,3]/mx-1 if mx>0 else 0.
  p[10]=b[5,j,first,3]/level-1
  p[11]=lo/level-1 if k>first else 0.
  p[12]=b[5,j,k,3]/b[5,j,first,3]-1
  p[13]=p[14]=np.nan
  cur=0.;past=0.;time=0.;valid=True
  for u in range(6):
   time+=b[u,j,k,4] if u<5 else 0.
   for t in range(k+1):
    if b[u,j,t,4]<=0 or b[u,j,t,5]<=0:valid=False
    if u<5:past+=b[u,j,t,4]
    else:cur+=b[u,j,t,4]
  if valid and min(time,past)>0:
   p[13]=b[5,j,k,4]*5./time;p[14]=cur*5./past
  p[15]=np.max(b[5,j,max(0,k-4):k+1,1])/max(1,np.min(b[5,j,max(0,k-4):k+1,2]))-1
  p[16]=h/c-1;p[17]=l/level-1;p[18]=cross
 return out



import gc
def process():
 a0,f0=matrices();a=dict(a0);f=dict(f0);gr=f['growth'];ad=a['fac']*a['cl']
 turn=np.load(past/'round5/floatdata/float.npz')['turnover']
 assert turn.shape==ad.shape
 b=tape19();factor=a['fac'];adjhi=a['hi']*factor;adjlo=a['lo']*factor
 market=np.zeros((T,45,13),np.float64)
 ids=[];fx=[];counts=[];started=time.time()
 for d in range(21,T):
  i=d+offset;p=i-1;g=a['groups'][p]
  ref=f['ref'][i];up=f['up'][i];dn=f['down'][i]
  active=(a['st'][p]==0)&(a['st'][i]==0)&(factor[p]==factor[i])&(g>0)&(ref>0)&np.isfinite(up)&np.isfinite(dn)&(np.abs(ref-a['cl'][p])<.004)
  amt=a['amt'][p]/1e8;avg=a['amt'][p-4:p+1].mean(0)/1e8
  ready=active&(amt>=.6)&(avg>=1.2)&(ref>=2)&(a['vol'][p-20:p+1].min(0)>0)
  hit=f['hit'][p]&(a['st'][p]==0);lmt=f['lmt'][p]&(a['st'][p]==0)
  r5=ad[p]/ad[p-5]-1.
  ok=(a['st'][p]==0)&np.isfinite(r5)&(g>0)
  ng=int(g.max()+1)
  def group(mask):return np.bincount(g[mask],minlength=ng)[g]
  relative=r5-np.bincount(g[ok],weights=r5[ok],minlength=ng)[g]/np.maximum(1,group(ok))
  peers=group(lmt)-lmt
  prev=f['lmt'][i-10:i][::-1]
  ages=prev.argmax(0)+1
  match=prev.any(0)&(ages>1)&~f['hit'][p]&(a['st'][i-10:i]==0).all(0)
  pool=np.flatnonzero(ready&match)
  key,price,market[d]=draw(b[d],ref,up,dn,a['vol'][p],g,active,pool,hit,lmt,a['hi'][p],clock,r5>=.10)
  u,j=key.T
  age=ages[j];e=i-age
  assert np.all((age>=2)&(age<=10)&f['lmt'][e,j])
  streak=np.cumprod(f['lmt'][e[:,None]-np.arange(10),j[:,None]],axis=1).sum(1)
  avgHit=f['lmt'][p-4:p+1,j].sum(0)
  vals=np.column_stack([f['change'][p,j],a['op'][p,j]/f['ref'][p,j]-1,a['cl'][p,j]/a['op'][p,j]-1,a['cl'][p,j]/f['vwap'][p,j]-1,amt[j],avg[j],amt[j]/avg[j],
    *[ad[p,j]/ad[p-h,j]-1 for h in [3,5,10,20]],np.std(f['change'][p-19:p+1,j],axis=0),relative[j],turn[p,j],hit[j],lmt[j],avgHit,
    f['lmt'][p-9:p+1,j].sum(0),np.zeros(len(j)),f['hit'][p-4:p+1,j].sum(0)-avgHit,peers[j],group(ok)[j],gr[j],u])
  close=ad[e,j];o=a['op'][e,j];cash=a['amt'][e,j];pclose=ad[p,j]
  since=pclose/close-1
  after=np.arange(1,10)[:,None]<age[None,:]
  hi=np.where(after,adjhi[i-9:i,j][::-1],-np.inf)
  low=np.where(after,adjlo[i-9:i,j][::-1],np.inf)
  histc=ad[i-9:i,j][::-1]
  pre=np.max(adjhi[e[:,None]-np.arange(1,11),j[:,None]],axis=1)
  stars=match&ready
  extra=np.column_stack([age,f['change'][e,j],o/f['ref'][e,j]-1,a['cl'][e,j]/o-1,cash/1e8,turn[e,j],streak,adjlo[e,j]/close-1,close/pre-1,
   a['vol'][e,j]/np.mean(a['vol'][e[:,None]-np.arange(1,6),j[:,None]],axis=1),close/ad[e-5,j]-1,
   np.max(hi,0)/close-1,np.min(low,0)/close-1,since,np.min(np.where(after,histc,np.inf),0)/close-1,
   np.min(np.where(after,f['change'][i-9:i,j][::-1],np.inf),0),np.sum(np.where(after,histc,0.),0)/(age-1)/close-1,
   a['amt'][p,j]/cash,np.argmax(hi,0)+1,np.argmin(low,0)+1,np.sum(after&f['hit'][i-9:i,j][::-1],0),
   pclose/np.max(hi,0)-1,pclose/np.max(adjhi[i-20:i,j],0)-1,*[pclose/ad[i-h:i,j].mean(0)-1 for h in [5,10,20]],
   pclose/adjhi[p,j]-1,group(stars)[j]-1,group(stars&(ages<=4))[j]-(ages[j]<=4),pclose/pre-1,a['vol'][p,j]/a['vol'][e,j]])
  trace=trajectory(b[d-5:d+1],key,a['hi'][p])
  block=np.column_stack([price,vals,extra,trace]).astype('f')
  assert block.shape[1]==len(fields)
  fx.append(block);ids.append(np.column_stack([np.full(len(j),d),u,j,age]).astype('i'))
  counts.append([d,int(match.sum()),len(pool),len(np.unique(j)),len(j)])
  if d%200==0:print(date(d),sum(map(len,ids)),round(time.time()-started,2),flush=True)
 np.save(work/'market',market)
 key=np.vstack(ids);np.save(work/'rows',key);del ids,ad,turn,a,f,adjlo,adjhi
 ar=np.vstack(fx);del fx;ar[~np.isfinite(ar)]=np.nan;np.save(work/'feats',ar)
 valid=key[:,0]>=start
 save(pub/'universe.json',dict(names=fields,days=counts,counts=np.bincount(key[valid,3],minlength=11).tolist(),rows=int(valid.sum()),nonfinite=np.isnan(ar[valid]).sum(0).tolist()))
 print(key.shape,np.bincount(key[valid,3]),flush=True)
 del ar;gc.collect()
if __name__=='__main__':
 process()
 z,_=data();y=returns(z,*info19(),clock);np.save(work/'y',y)
 print('outcomes',y.shape,np.isfinite(y).all((1,2)).sum(),flush=True)
