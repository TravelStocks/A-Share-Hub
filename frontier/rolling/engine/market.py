import os,sys
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
from datetime import date
b=Path(os.environ['STOCKDATA'])
ROOT=Path(__file__).resolve().parent
SOURCE=Path(os.environ.get('ROUND2',ROOT.parent/'round2'))
path=ROOT/'cache';path.mkdir(exist_ok=True)
cal=pd.read_parquet(b/'trade_calendar.parquet')
dates=pd.DatetimeIndex(cal.date[cal.is_trading_day & cal.date.between('2021-09-01','2026-12-25')])
basic=pd.read_parquet(b/'stock_basic.parquet').sort_values('stock_code').reset_index(drop=True)
basic=pd.concat([basic,pd.read_csv(SOURCE/'raw/new.csv',dtype={'stock_code':str})],ignore_index=True)
codes=pd.Index(basic.stock_code)
D,N=len(dates),len(codes)
offset=dates.searchsorted('2022-01-01')
cut=dates.searchsorted('2026-12-11')
lookup=np.full(1000000,-1,np.int32);lookup[codes.astype(int)]=np.arange(N)
def loadbars(mode='r'):
 return np.memmap(path/'bars-all.i32',dtype=np.int32,mode=mode,shape=(D-offset,N,48,6))
def ticks(minute):
 return ((minute-570-(minute>720)*90)//5-1)
def make():
 print(D,N,dates[offset],dates[cut],dates[-1],flush=True)
 data=loadbars('w+')
 seconds=dates.asi8//(10**9 if dates.unit=='ns' else 10**6)
 daynums=dates.to_numpy(dtype='datetime64[D]').astype(int)
 dateidx=np.full(max(daynums)+1,-1,np.int32);dateidx[daynums]=np.arange(D)-offset
 import pyarrow.compute as pc
 for y in range(2022,2024):
  f=pq.ParquetFile(b/f'5min_clean_year={y}_part-0.parquet')
  n=bad=0
  for batch in f.iter_batches(batch_size=450000):
   sym=lookup[pc.cast(batch.column('stock_code'),'int32').to_numpy()]
   tm=batch.column('datetime').to_numpy().astype('datetime64[m]').astype(int)
   d=dateidx[tm//1440];t=ticks(tm%1440)
   a=np.column_stack([batch.column(k).to_numpy(zero_copy_only=False) for k in ['open','high','low','close','volume','amount']])
   mis=~np.isfinite(a[:,5])|(a[:,5]<=0);a[mis,5]=a[mis,:4].mean(axis=1)*a[mis,4]
   valid=(sym>=0)&(d>=0)&(t>=0)&(t<48)&(tm%5==0)&(a[:,:4].min(axis=1)>0)&np.isfinite(a).all(axis=1)&(a[:,4]>0)
   a[:,:4]=np.rint(a[:,:4]*100)
   a[:,5]=np.rint(a[:,5]/100)
   data[d[valid],sym[valid],t[valid]]=a[valid].astype(np.int32)
   n+=len(t);bad+=int((~valid).sum())
   if n%9000000==0:print(y,n,bad,flush=True)
  data.flush()
  print(y,'total',n,'invalid',bad,flush=True)
 start=dates.searchsorted('2024-01-01')-offset
 prev=np.memmap(SOURCE/'cache/bars-all.i32',mode='r',dtype=np.int32,shape=data[start:].shape)
 for k in range(start,len(data),24):
  data[k:k+24]=prev[k-start:k-start+24]
 data.flush()
 print('Tail aligned',len(prev),len(data),flush=True)
if __name__=='__main__':make()
