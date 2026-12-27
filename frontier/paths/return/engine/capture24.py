"""Prior closing limit event is fixed before the open. Never read today's high/low or closing price for selection."""
from base24 import *
import gc
def process():
 a0,f0=matrices();a=dict(a0);f=dict(f0);gr=f['growth'];ad=a['fac']*a['cl']
 turn=np.load(past/'round5/floatdata/float.npz')['turnover']
 assert turn.shape==ad.shape
 b=tape19();factor=a['fac'];adjhi=a['hi']*factor;adjlo=a['lo']*factor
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
  if not len(pool):continue
  key,price=draw(b[d],ref,up,dn,a['vol'][p],g,active,pool,hit,lmt,a['hi'][p],clock)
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
  block=np.column_stack([price,vals,extra]).astype('f')
  assert block.shape[1]==len(fields)
  fx.append(block);ids.append(np.column_stack([np.full(len(j),d),u,j,age]).astype('i'))
  counts.append([d,int(match.sum()),len(pool),len(np.unique(j)),len(j)])
  if d%200==0:print(date(d),sum(map(len,ids)),round(time.time()-started,2),flush=True)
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
