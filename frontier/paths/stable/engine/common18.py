"""Point-in-time inputs on two independently reconstructed snapshots."""
from pathlib import Path
import os,sys,json,time
import numpy as np
root=Path(__file__).resolve().parent
parent=root.parent
work=root/'build'
dist=root/'release'
sys.path.insert(0,str(parent/'round3'))
from market import codes,dates,offset,loadbars,basic,pd,N
sys.path.insert(0,str(parent/'round3/ml'))
ds=dates[offset:]; T=len(ds); start=int(ds.searchsorted('2024-01-01'))
qs=np.array([int(ds.searchsorted(d)) for d in pd.date_range('2023-01-01','2027-01-01',freq='QS')])
names=['moon','bibabu','laiqu']
def date(day):return str(ds[day].date())
def get(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
def dirs(snap):
 assert snap in ('base','fix','clean')
 top=root/'clean' if snap=='clean' else parent/'round17' if snap=='fix' else parent
 raw=top/'build' if snap!='base' else top/'round7/build'
 return top,raw
def read(snap):
 top,raw=dirs(snap)
 ids=np.memmap(raw/'ids.i32',mode='r',dtype='i4').reshape(-1,4)
 rows=np.flatnonzero(ids[:,1]==0)
 return rows,ids[rows]
def dataset(snap,more):
 top,raw=dirs(snap);rows,ids=read(snap)
 mem=np.load(top/'round8/build/memory.npz');which=np.searchsorted(mem['rows'],rows)
 assert np.array_equal(mem['rows'][which],rows)
 cols=get(raw/'names.json')['features']
 rawx=np.memmap(raw/'input.f32',mode='r',dtype='f4').reshape(-1,len(cols))
 X=[rawx[rows],mem['x'][which]]
 cols+=mem['names'].tolist()
 y=np.load(top/'round8/build/outcomes.npy')[which]
 for fn in [top/'round9/build/capital.npz',top/'round9/build/peer.npz',top/'round16/build/sector.npz',top/'round16/build/core.npz']+([work/('micro-'+snap+'.npz')] if more else []):
  z=np.load(fn);assert np.array_equal(z['rows'],rows)
  X.append(z['x']);cols+=z['names'].tolist()
 x=np.column_stack(X).astype('f4')
 assert x.shape==(len(rows),len(cols)) and not np.isinf(x).any()
 return rows,ids,cols,x,y
