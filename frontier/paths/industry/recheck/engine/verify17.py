from pathlib import Path as P
import numpy as np,json
import market as M
root=P(__file__).resolve().parent
r=root/'release'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
f=load(r/'fixed.json')
b=load(root.parent/'round16/release/report.json')
symbols=set()
for model,accts in f.items():
 for tag,x in accts.items():
  orig=load(root.parent/'round16/release'/(model+'-'+tag+'.json'))['daily']
  symbols.update(x['picks'])
  assert all((row[6]==p) for d,row,p in zip(b['days'],orig,x['picks'],strict=True) if d>='2026-10-08')
  assert sum(p!=row[6] for row,p in zip(orig,x['picks']))==x['pickChanges']
  assert sum(p!=(row[6] if row[5]==1 else '') for row,p in zip(orig,x['buys']))==x['buyChanges']
symbols.discard('')
save(r/'names.json',{c:str(M.basic.stock_name.iloc[M.codes.get_loc(c)]) for c in sorted(symbols)})
def fresh(folder):
 p=np.load(folder/'round8/build/memory.npz')['rows']
 ids=np.memmap((folder/'build' if folder==root else folder/'round7/build')/'ids.i32',mode='r',dtype='i4').reshape(-1,4)[p]
 y=np.load(folder/'round8/build/outcomes.npy')
 x=np.load(folder/'round8/build/predictions.npy')
 l=np.load(folder/'round16/build/fit.npz')['x']
 return ids,y,x,l
i,a,b1,c=fresh(root.parent)
j,d,e,g=fresh(root)
key=lambda z:(z[:,0].astype('i8')*12+z[:,1])*M.N+z[:,2]
_,ia,ib=np.intersect1d(key(i),key(j),return_indices=True,assume_unique=True)
np.testing.assert_array_equal(a[ia],d[ib])
day=int(M.dates.searchsorted('2026-10-08')-M.offset)
np.testing.assert_array_equal(i[i[:,0]>=day],j[j[:,0]>=day])
np.testing.assert_array_equal(b1[i[:,0]>=day],e[j[:,0]>=day])
np.testing.assert_array_equal(c[i[i[:,1]==0,0]>=day],g[j[j[:,1]==0,0]>=day])
print('identical labels on common rows',len(ia),'old',len(i),'new',len(j),'common forecasts Q4',sum(i[:,0]>=day),sum((i[:,1]==0)&(i[:,0]>=day)))
print('stocks',len(symbols))
