"""First admission is the latest observation available to the gap forecast.
Labels and explanatory variables use separate arrays. No final count or realised prices enter decisions."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'round29'))
from fit29 import *
import warnings
root=Path(__file__).resolve().parent
r29=root.parent/'round29';work=root/'build';pub=root/'release'
series=['隔夜均值','低开至少 2%','高开至少 2%','信号至收盘','开盘至 10:00','相对大盘的隔夜收益']
buckets=[0,1,3,6,12,24,33,37,45]
def inputs():
 z,x=data();files=np.load(r29/'build/input.npz');src=files['src']
 assert np.array_equal(src,np.sort(np.unique(z[:,0].astype('i8')*10000+z[:,2],return_index=True)[1]))
 return z,x,src,files['ix']
def outcomes30():
 z,x,src,ix=inputs();d,k,j,_=z[src].T
 s=execution()
 tape,ratio,_,cl,up,dn=s[1:7]
 t=np.minimum(d+1,T-1)
 today=np.round(cl[d,j].astype('d'),2)
 row=tape[t,j,0]
 first=row[:,0].astype('d')/100.
 def possible(r,idx):
  o,h,l,c,v,a=r.T
  return (v>0)&(a>0)&(l>0)&(o>=l)&(c>=l)&(h>=o)&(h>=c)&(l>=dn[idx,j]*100.-.1)&(h<=up[idx,j]*100.+.1)
 ok=(d<T-1)&np.isfinite(today)&(today>0)&np.isfinite(ratio[t,j])&(ratio[t,j]>0)&possible(row,t)
 gap=np.where(ok,first*ratio[t,j]/today-1,np.nan)
 close=possible(tape[d,j,47],d)&(abs(tape[d,j,47,3]*.01-today)<.004)
 signal=tape[d,j,k,3].astype('d')/100.
 now=np.where((today>0)&(signal>0),today/signal-1,np.nan)
 ten0=tape[t,j,5];ten=np.where(ok&possible(ten0,t),ten0[:,3]*.01/np.maximum(.01,first)-1,np.nan)
 bench=bars()[t,0,0,2]
 excess=np.where(ok&(bars()[t,0,0,0]>=1000),gap-bench,np.nan)
 y=np.column_stack([gap,np.where(ok,gap<=-.02+1e-10,np.nan),np.where(ok,gap>=.02-1e-10,np.nan),now,ten,excess])
 print('labels',len(src),'n',np.isfinite(y).sum(0),'n2024',np.isfinite(y[d>=start]).sum(0),'last',sum(d==T-1),'adjusted',sum(ok&(ratio[t,j]!=1)),'invalid',sum(~ok&(d<T-1)),'preclose',sum(~close))
 print('gap range',np.nanpercentile(gap,[0,5,50,95,100]))
 np.savez(work/'observed.npz',y=y,idx=z[src],close=today,signal=signal,opening=first,ratio=ratio[t,j],ok=ok,agree=close)
if __name__=='__main__':outcomes30()
