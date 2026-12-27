"""Rebuild the complete R7 time grid on a separate daily cache, read-only bar inputs."""
from pathlib import Path as P
import sys,json,time
import numpy as np,pandas as pd
here=P(__file__).resolve().parent
src=here.parent
sys.path.insert(0,str(src/'round7'))
import scan as S
import history as H
names=S.names
original=S.out
base=S.path
cache=here/'cache'
out=here/'build'
release=here/'release'
ds=S.ds
def setup():
 for p in (cache,out,release):p.mkdir(exist_ok=True)
 assert all(q.resolve().is_relative_to(here) for q in (cache,out,release))
 S.path=cache
 H.path=cache
 S.out=out
 S.dest=release
def daily():
 x=dict(np.load(base/'daily.npz'))
 records=pd.read_csv(S.SOURCE/'raw/all-industry.csv',dtype=str,keep_default_na=False)
 dates=S.dates
 def prior(code):
  part=records.loc[records.stock_code.eq(code)].set_index("date").industry
  part.index=pd.DatetimeIndex(part.index)
  assert part.index.is_unique
  return part.reindex(part.index.union(dates)).sort_index().ffill().reindex(dates)
 old=prior('300114')
 k=S.codes.get_loc("302132")
 g=pd.factorize(records.industry,sort=True)[1].get_loc("S6505")+1
 groups=x['groups']
 i=(groups[:,k]==0)&(old.to_numpy()=='S6505')
 ids=np.flatnonzero(i)
 assert str(dates[ids[-1]].date())=='2024-08-21'
 assert groups[ids[-1]+1,k]==g
 assert not np.any(groups[:,S.codes.get_loc('300114')])
 groups[i,k]=g
 np.savez(cache/'daily.npz',**x)
 print('fixed',dates[ids[0]],dates[ids[-1]],len(ids),int(np.sum(i & (x['vol'][:,k]>0))),flush=True)
 del x
 H.features()
 with np.load(base/'features.npz') as orig,np.load(cache/'features.npz') as corr:
  assert set(orig.files)==set(corr.files)
  for key in orig.files:
   if key not in ('lead','width','rank','env'):
    np.testing.assert_array_equal(orig[key],corr[key],err_msg=key)
def audit():
 S.out=original
 old,oscore,ox=S.read()
 S.out=out
 new,nscore,nx=S.read()
 def key(x):return (x[:,0].astype(np.int64)*S.S+x[:,1])*S.N+x[:,2]
 ko,kn=map(key,(old,new))
 assert (np.diff(ko)>0).all() and (np.diff(kn)>0).all()
 both,po,pn=np.intersect1d(ko,kn,assume_unique=True,return_indices=True)
 report=dict(start=str(ds[0].date()),end=str(ds[-1].date()),old=len(old),new=len(new),same=len(both),listed=[],models={})
 assert ox.shape[1]==nx.shape[1]
 changes=np.zeros((len(po),2),bool)
 for start in range(0,len(po),50000):
  a=slice(start,start+50000)
  for j,(x,y) in enumerate([(oscore,nscore),(ox,nx)]):
   l,r=x[po[a]],y[pn[a]]
   changes[a,j]=(~((l==r)|(np.isnan(l)&np.isnan(r)))).any(1)
 report['commonRowsChanged']={'scores':int(changes[:,0].sum()),'features':int(changes[:,1].sum())}
 for m,name in enumerate(names):
  left=(old[:,3]>>(m*4))&15
  right=(new[:,3]>>(m*4))&15
  orig=ko[left>0];corrected=kn[right>0]
  each={}
  for typ,idx,table,flags in [('added',np.searchsorted(kn,np.setdiff1d(corrected,orig,assume_unique=True)),new,right),('removed',np.searchsorted(ko,np.setdiff1d(orig,corrected,assume_unique=True)),old,left),('maskChanged',pn[(left[po]>0)&(right[pn]>0)&(left[po]!=right[pn])],new,right)]:
   a=table[idx];ts=a[:,0]>=S.start
   early=ts&(a[:,1]==0)
   each[typ]=dict(all=int(len(idx)),test=int(ts.sum()),early=int(early.sum()),other=int(ts.sum()-early.sum()),testDates=len(np.unique(a[ts,0])))
   for row in idx:
    d,u,j,mask=table[row]
    report['listed'].append([name,typ,str(ds[d].date()),int(u),int(S.clock[u]),str(S.codes[j]),int(flags[row])])
  report['models'][name]=each
  ref=json.loads((src/'round16/release/coverage.json').read_text(encoding='utf-8-sig'))['models'][name]
  for typ in ['added','removed']:assert each[typ]['early']==ref[typ],(each,ref)
  print(name,each,flush=True)
 assert all(row[2]<='2024-08-23' for row in report['listed'])
 print('events',report['old'],report['new'],report['commonRowsChanged'],flush=True)
 S.save(release/'universe.json',report)
if __name__=='__main__':
 setup()
 if 'audit' not in sys.argv:
  with np.errstate(all='ignore'):
   daily()
   S.build()
 audit()
