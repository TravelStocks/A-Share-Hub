"""Shortlist created using only the clock-matched, rolling forecasts from round 19."""
from pathlib import Path
import sys
base=Path(__file__).resolve().parent
previous=base.parent/'round19'
sys.path.insert(0,str(previous))
from sim19 import *
from functools import lru_cache
work=base/'build'
pub=base/'release'
first=int(qs[2]) # score from 2023 Q3 using at least two quarters of earlier R19 forecasts
anchor=int(ds.searchsorted('2025-12-29'))
ranks=[0,1,2,3,4,5,8,9,10,12,13,15]
picks=[methods[i] for i in ranks]
proposals=['综合排序','次日净值','多日净值','线性与树模型一致','同日相对强度','保守隔夜','按历史形态','选股共识','稳健延迟','行业与资金','短线综合','中期持有']
@lru_cache(None)
def basefields():
 z=np.load(out/'stock.npz');rows,ids=rows19()
 assert np.array_equal(ids,z['ids'])
 names_,x=fields(rows)
 table=dict(zip(names_,x.T))
 clock1=np.searchsorted(slots,ids[:,1]);cash=z['cash']
 forecasts=np.full((len(ids),11),np.nan,'f')
 for u in slots:
  ix=np.flatnonzero(ids[:,1]==u)
  for tag,j in [('plain',slice(0,4)),('full',slice(4,None))]:
   dat=np.load(out/f'{tag}{u}.npz')
   np.testing.assert_array_equal(dat['rows'],rows[ix])
   forecasts[ix,j]=dat['x']
 scoreKeys=['openBase','pmBase','ridgeOpen','ridgePm','openFull','pmFull','win','loss','carry','linearOpen','linearPm']
 table.update(dict(zip(scoreKeys,forecasts.T)))
 return ids,cash,clock1,table
def shortlist(m):
 ids,cash,when,table=basefields()
 v=np.load(out/f'pick{m}.npz')
 # Rank 1 and 2 on each pre-existing screen, taken only in the systems' own pools.
 mix=np.stack([v['win'][:,:,:,ranks,0],v['second'][:,:,:,ranks,0]],axis=0)
 rows=np.unique(mix[mix>=0])
 src=np.searchsorted(v['ix'],rows)
 assert np.array_equal(v['ix'][src],rows)
 d,u,j,mask=ids[rows].T;k=when[rows];flags=(mask>>(m*4))&15
 assert d.min()==qs[0] and flags.min()>=1 and cash[rows].min()>=300
 win=mix[0,d,k];second=mix[1,d,k]
 lead=(win==rows[:,None,None]);runner=(second==rows[:,None,None])
 ixwin=lead.sum((1,2));ixalt=runner.sum((1,2))
 # Cross-screen votes are descriptive; overlapping pools are not independent ballots.
 qual=np.bincount(d*3+k,minlength=T*3).reshape(T,3)
 result=dict(ix=rows,top=ixwin,alt=ixalt,flags=flags,qual=qual)
 nameList=[];features=[]
 def add(n,x):
  assert x.shape==(len(d),) and n not in nameList
  nameList.append(n);features.append(x.astype('f'))
 for i in range(3):add('time'+str(i),k==i)
 for a in range(4):add('shape'+str(a),(flags&(1<<a))>0)
 for i,a in enumerate(ranks):
  add('rank'+str(a),lead[:,:,i].sum(1))
 add('vote',np.log1p(ixwin));add('second',np.log1p(ixalt));add('pool',np.log(qual[d,k]))
 add('liquidity',np.log(cash[rows]))
 sc=v['scores'][src]
 for a in [1,2,3,4,5,6,7,8,9,10,12,13]:add('score'+str(a),sc[:,a])
 for f in ['growth','gap','ret','move','away','bounce','fade','speed','sectorR','sectorBreadth','strong','boards','r3','r5','r10','r20','lead','prior','turn','risk20','limit','hit','sealed5','hit5','activity','pulse','amt','barShare','avg5','expansion','proximity','range_','reversal','sectorAdj','inBar','breakout','daypos','rel5','rel20','dist5','dist20','vel','gapZ','breadth','market','change','index','down','up','premium','dispersion','seal','repair','openBase','pmBase','ridgeOpen','ridgePm','openFull','pmFull','win','loss','carry','linearOpen','linearPm']:
  add(f,table[f][rows])
 for fn in ['memory','prefix']:
  item=np.load(out/(fn+'.npz'))
  for key,col in zip(item['names'],item['x'][rows].T):
   if fn=='memory' and key not in ('memGap20','memGapSD20','memGapUp20','memGapEdge20','memVolumeGap60','memStrongGap60','memDay20','memEdge5','memPeerMarket5'):continue
   add(key,col)
 env=np.column_stack([table[f][rows] for f in ['openFull','pmFull','carry','openBase','pmBase','linearOpen','linearPm']])
 add('predictMean',env.mean(1));add('disagreement',env.std(1))
 keep=(ixwin>0)
 x=np.column_stack(features)
 assert np.isfinite(x[~np.isnan(x)]).all()
 np.savez(work/f'short{m}.npz',**result,scores=sc.astype('f'),x=x,cols=np.array(nameList))
 print(names[m],len(rows),x.shape,keep.sum(),(d>=start).sum(),qual[start:].mean(0),flush=True)
if __name__=='__main__':
 for m in range(3):shortlist(m)
