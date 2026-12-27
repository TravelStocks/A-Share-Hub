"""Keep the old first pick, holding period and clock. Cancel an order only on facts known at its signal."""
from base25 import *
import csv
rules=['保持原条件','首次收过昨高','连续两根站上','曾跌回昨高再收复','首破后低点始终高于昨高','本根量 ≥ 同刻均量 1.5 倍且累计量不低于均量','高出昨高不超 1% 且偏离均价不超 1.5%','收在本根顶部两成且上影不超 0.3%','本根成交至少 800 万','同刻至少两套首选相同','突破模型合成净分为正','突破模型线性和浅树均为正','同刻同股且合成净分为正','前五日强股均涨且炸板率不高于一半','突破同业扩散','突破模型线性与浅树分歧不超 0.5 个百分点']
def main():
 anchor=get(pub/'anchor.json')
 z,x=data();features=dict(zip(fields,x.T))
 keys=(z[:,0]*45+z[:,1])*N+z[:,2]
 assert np.all(np.diff(keys)>0)
 alpha=np.load(work/'alpha.npz');prior=alpha['prior'];pred=alpha['pred'];climate=market()
 original=[anchor['models'][name]['now'] for name in names]
 core=execution()
 out=dict(rules=rules,models={},sizes=[25,35,45,55],scenes=list(scenes))
 for m,name in enumerate(names):
  raw=original[m];r=raw['days']
  rows=[];criteria=[];refs=[];src=np.zeros((1,T,5),'i');sel=np.full((1,T),-1,'i')
  cfg=np.zeros((T,7),'i');cfg[:,1]=2;cfg[:,2:4]=-1;cfg[:,6]=300
  protect=np.zeros((1,8),'i');protect[0,5]=1
  for i,v in enumerate(r):
   code,signal=v[:2]
   if not code:continue
   d=start+i;k=times.index(signal);j=codes.get_loc(code);sale=v[3]
   a=int(np.searchsorted(keys,(d*45+k)*N+j))
   assert list(z[a,:3])==[d,k,j]
   sel[0,d]=len(rows);src[0,d,3]=sale;rows.append(a)
   lin,tree=pred[a,:2,sale]+prior[45*d+k,sale];mix=.36*lin+.64*tree
   f={s:float(h[a]) for s,h in features.items()}
   votes=sum(leg['days'][i][:2]==[code,signal] for leg in original)
   cond=[True,f['barsSince']==0,f['streakAbove']>=2,f['reclaims']>0,f['barsSince']>=1 and f['retrace']==0,
       f['sameBar']>=1.5 and f['sameTotal']>=1,f['distHigh']<=.01 and f['vwap']<=.015,f['pos']>=.8 and f['wick']<=.003,f['bar']>=.08-1e-8,votes>=2,
       mix>0,min(lin,tree)>0,votes>=2 and mix>0,climate[d,k,5]>0 and climate[d,k,6]<=.5,
       f['broad']>=.5 and f['vwPeers']>=.5 and f['strong']>=2,abs(lin-tree)<=.005]
   assert len(cond)==len(rules)
   criteria.append(cond)
   refs.append([i,code,signal,sale,votes,float(lin),float(tree),float(mix),missing(f['sameBar']),missing(f['sameTotal']),sum(1<<i for i,u in enumerate(cond) if u)])
  selected=z[rows];n=len(rows);accept=np.array(criteria,bool)
  s=list(core);s[0]=selected;s[9]=np.zeros(n,'i1');s[10]=ends;s[11]=np.arange(n,dtype='i');s[12]=selected[:,1,None].astype('i1')
  ds0=selected[:,0];result=[]
  for q,sz in enumerate(out['sizes']):
   cfg[:,5]=sz;one=[]
   for ix,mask in enumerate(accept.T):
    take=sel.copy();take[0,ds0[~mask]]=-1
    timeseries=[];stats=[];opened=[]
    for label,scene in scenes.items():
     sim=run(start,T,cfg,protect,scene,not scene,src,take,*s)
     u=describe(sim[0]);stats.append([u[k] for k in ['ret','dd','mdd','total','count','worst']])
     if not scene:
      timeseries=np.column_stack(sim[1:3]).tolist()
      opened=np.flatnonzero(sim[3][:,5]==1).tolist()
      assert set(opened)<=set((ds0[mask]-start).tolist())
     if ix==0 and sz==45:
      np.testing.assert_array_equal(np.column_stack(sim[1:3]),raw['scenarioWeekly'][label])
    one.append(dict(count=int(mask.sum()),stats=stats,weekly=timeseries,opened=opened))
   result.append(one)
  out['models'][name]=dict(signals=refs,results=result)
  print(name,n,'45%',np.round([100*h['stats'][0][0] for h in result[2]],3),flush=True)
 save(pub/'admit.json',out)
if __name__=='__main__':main()
