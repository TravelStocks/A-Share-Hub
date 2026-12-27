"""Read only reconciled time-stamped inputs. Slot numbers refer to closed five-minute intervals."""
from pathlib import Path
import numpy as np,json,time,sys,os
here=Path(__file__).resolve().parent
prev=here.parent/'round18'
sys.path.insert(0,str(prev))
from common18 import T,N,ds,start,qs,offset,codes,basic,date,get,save,names
dest=here/'release';out=here/'build';raw=prev/'clean/build';cache=prev/'clean/cache'
slots=[0,10,11];bars=[0,38,44];times=['09:35','14:15','14:45']
clock=np.array([0,1,2,3,5,8,11,17,22,29,38,44],np.int32)
def rows19():
 ids=np.memmap(raw/'ids.i32',mode='r',dtype='i4').reshape(-1,4)
 rows=np.flatnonzero(np.isin(ids[:,1],slots))
 return rows,ids[rows]
def tape19():
 return np.memmap(cache/'bars-all.i32',mode='r',dtype='i4').reshape((T,N,48,6))
def info19():
 day=np.load(cache/'daily.npz');f=np.load(cache/'features.npz')
 lots=np.where(codes.str.startswith('68'),200,100).astype('i')
 return tape19(),day['fac'][offset:].astype(float),lots,day['cl'][offset:],f['up'][offset:],f['down'][offset:]
def fields(rows):
 labels=get(raw/'names.json')['features']
 x=np.memmap(raw/'input.f32',mode='r',dtype='f4').reshape(-1,len(labels))[rows]
 return labels,x
def stats(ids,y):
 res=[]
 for m in range(3):
  for u in slots:
   i=(ids[:,0]>=start)&(ids[:,1]==u)&(((ids[:,3]>>(4*m))&15)>0)&np.isfinite(y).all((1,2))
   b=y[i,0];active=b[:,0]!=0.
   n=np.bincount(ids[i,0],minlength=T);z=n>0
   cluster=[np.mean(np.bincount(ids[i,0],r,minlength=T)[z]/n[z]) for r in b.T]
   res.append(dict(system=names[m],time=times[slots.index(u)],rows=int(i.sum()),days=int(z.sum()),filled=int(active.sum()),mean=b.mean(0).tolist(),active=b[active].mean(0).tolist(),equalDay=cluster))
 return res
if __name__=='__main__':
 sys.path.insert(0,str(here.parent/'round8'))
 from inputs import returns
 rows,ids=rows19()
 y=returns(ids,*info19(),clock)
 assert len(y)==738134 and np.isnan(y[ids[:,0]+7>=T]).all()
 np.save(out/'labels.npy',y)
 res=stats(ids,y)
 for q in res:print(q['system'],q['time'],q['days'],q['filled'],np.round(np.array(q['equalDay'])*100,3))
 save(dest/'baseline.json',dict(start=date(start),end=date(T-1),days=T-start,complete=int(np.isfinite(y).all((1,2)).sum()),rows=len(ids),bySlot=res))
