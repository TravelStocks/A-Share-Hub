"""The history resets daily and advances only when an eligible screen fires."""
from base21 import *
@njit(cache=True)
def progress(z,cash,ret,sector,flags,scores,clock,n):
 # Integer references into a single system's own ordered panel, never into a later slice.
 seen=np.zeros(n,'i');last=np.full(n,-1,'i');first=last.copy();hits=np.zeros(n,'i')
 run=np.zeros(n,'i');bits=np.zeros(n,'i');active=-1
 rows=np.empty((len(z),6),np.int32);v=np.zeros((len(z),11),np.float32)
 for i in range(len(z)):
  d,u,j,_=z[i]
  if d!=active:
   active=d;seen[:]=0
  a=flags[i]
  if not seen[j]:
   first[j]=i;run[j]=1;bits[j]=a;hits[j]=0;p=-1
  else:
   p=last[j];assert z[p,0]==d and z[p,1]<u
   f=first[j];run[j]=run[j]+1 if z[p,1]==u-1 else 1
   v[i,0]=ret[i]-ret[f];v[i,1]=ret[i]-ret[p]
   v[i,2]=sector[i]-sector[f];v[i,3]=sector[i]-sector[p]
   v[i,4]=np.log(cash[i]/cash[f]);v[i,5]=np.log(cash[i]/cash[p])
   v[i,6]=clock[u]-clock[z[f,1]];v[i,7]=clock[u]-clock[z[p,1]]
   v[i,8]=scores[i]-scores[f];v[i,9]=int((a&bits[j])==0);v[i,10]=int((a&flags[p])>0)
   bits[j]|=a
  hits[j]+=int(cash[i]>=800)
  seen[j]+=1;last[j]=i
  rows[i,0]=first[j];rows[i,1]=p;rows[i,2]=seen[j];rows[i,3]=run[j];rows[i,4]=bits[j];rows[i,5]=hits[j]
 return rows,v
def features(m):
 ix=slim(m);z=ids[ix];d,u,j,f=z.T;a=f>>(4*m)&15;ret=x[ix,col('ret')];sector=x[ix,col('sectorR')]
 cash=np.load(work/'cash.npy')[ix];style=np.nanmax(form[ix,m*4:m*4+4],axis=1)
 state,xx=progress(z,cash,ret,sector,a,style,clock,N)
 for cut in [0,1,4,7,9,11]:
  # Recompute after physically deleting the rest of every session; map the row references back.
  test=np.flatnonzero((d>=start)&(u<=cut)&((d-start)%13==0))
  check,v=progress(z[test],cash[test],ret[test],sector[test],a[test],style[test],clock,N)
  for k in (0,1):check[:,k]=np.where(check[:,k]<0,-1,test[check[:,k]])
  np.testing.assert_array_equal(check,state[test]);np.testing.assert_allclose(v,xx[test],rtol=1.e-6,atol=1.e-7)
 one,prev,n,streak,bits,big=state.T
 typ=np.where(n==1,0,np.where(streak>=2,1,2)).astype('i1')
 count=np.bincount(12*d+u,minlength=T*12)
 seen=np.bincount(12*d+u,weights=n>=2,minlength=T*12)
 width=np.bincount(12*d+u,weights=ret>=.04,minlength=T*12)
 aux=np.column_stack([xx,n,streak,big,style,np.log(cash),np.log(count[12*d+u]),(seen/np.maximum(1,count))[12*d+u],(width/np.maximum(count,1))[12*d+u],(ret-sector)-(ret[one]-sector[one]),n/(u+1),u-z[one,1],u,np.log1p(np.load(work/'bar.npy',mmap_mode='r')[ix,4])]).astype('f')
 labels=['changeFirst','changeLast','groupFirst','groupLast','moneyFirst','moneyLast','sinceFirst','sinceLast','scoreMove','newForm','sameForm','seen','streak','large','raw','logCash','pool','repeatRate','strongRate','relativeMove','density','timeGap','clock','logVolume']
 assert aux.shape[1]==len(labels) and np.isfinite(aux).all()
 np.savez(work/f'seq{m}.npz',ix=ix,state=state,aux=aux,labels=labels,kind=typ,style=style)
 print(names[m],len(ix),np.bincount(typ[d>=start]),np.unique(np.diff(12*d+u))[:7],flush=True)
 return dict(count=int(len(ix)),valid=int(sum(d>=start)),cases=np.bincount(typ[d>=start]).tolist(),slots=np.bincount(u[d>=start]).tolist(),sampleDays=len(range(start,T,13)),cuts=[0,1,4,7,9,11],fields=labels)
if __name__=='__main__':
 results={names[m]:features(m) for m in range(3)}
 save(pub/'sequence.json',dict(times=times,models=results))
