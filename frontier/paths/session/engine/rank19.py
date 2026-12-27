"""One rank per symbol per clock. Later clocks do not influence earlier selection."""
from base19 import *
from scipy.stats import rankdata
from numba import njit
styles=get(raw/'names.json')['features'][-12:]
sizes=[300,800,2000,300]
pools=['全部形态，单根至少 300 万','全部形态，单根至少 800 万','全部形态，单根至少 2000 万','仅主形态，单根至少 300 万']
methods=['形态原分','历史隔夜表现','同行与量能','基础隔夜模型','增强隔夜模型','增强次日下午模型','短期线性模型','盈利信号','防守信号','短线综合','攻守综合','历史与预测','一致性优先','中期持有','隔夜净分','短线净分']
filters=['无额外过滤','两种隔夜模型的相对分数均为正','同行过半上涨且均涨高于市场','综合分和防守分均在前半区','增强隔夜分为正且盈利分在前四分之一','历史隔夜与短期线性分均在前半区']
climates=['不限市场','上涨占比至少 45%','上涨占比至少 55% 且均涨低于 1.25%','上涨占比至少 40% 且昨日涨停股平均溢价为正','上涨占比至少 45% 且涨停不少于跌停','上涨占比至少 40% 且较昨日改善','上涨占比 35% 至 65%','上涨占比至少 60% 且涨停封板率至少 60%']
timing=['09:35','14:15','14:45','从早到晚，首次通过','仅午后，首次通过','早盘优先，未选出则等到 14:45']
searches=[[0],[1],[2],[0,1,2],[1,2],[0,2]]
def env19():
 env=np.load(raw/'state.npz')['env'][:,slots,:].copy()
 b,r,c,idx,down,up,prem,disp,seal,repair=env.transpose(2,0,1)
 return env,np.stack([b>=0,b>=.45,(b>=.55)&(r<.0125),(b>=.4)&(prem>0),(b>=.45)&(up>=down),(b>=.4)&(c>0),(b>=.35)&(b<=.65),(b>=.60)&(seal>=.60)],axis=2)
@njit(cache=True)
def leaders(d,u,flags,cash,score,ok,ix,days):
 n=len(score[0]);nf=len(ok[0])
 best=np.full((days,3,4,n,nf),-1,np.int32)
 qty=np.zeros((days,3,4,nf),np.int32)
 second=best.copy()
 for i in range(len(d)):
  for p in range(4):
   if (p==1 and cash[i]<800) or (p==2 and cash[i]<2000) or (p==3 and not flags[i]&1):continue
   for f in range(nf):
    if not ok[i,f]:continue
    qty[d[i],u[i],p,f]+=1
    for a in range(n):
     j=best[d[i],u[i],p,a,f];k=second[d[i],u[i],p,a,f]
     if j<0 or score[i,a]>score[j,a]:
      second[d[i],u[i],p,a,f]=j
      best[d[i],u[i],p,a,f]=i
     elif k<0 or score[i,a]>score[k,a]:second[d[i],u[i],p,a,f]=i
 return best,second,qty
def main():
 t=time.time()
 rows,ids=rows19();d,ss,j,_=ids.T
 at=clock[ss]
 labels,x=fields(rows);x=dict(zip(labels,x.T))
 mem=np.load(out/'memory.npz')
 np.testing.assert_array_equal(rows,mem['rows'])
 x.update(dict(zip(mem['names'],mem['x'].T)))
 gross=np.full((len(ids),11),np.nan,'f')
 for s in slots:
  for tag,sl in [('plain',slice(0,4)),('full',slice(4,None))]:
   a=np.load(out/f'{tag}{s}.npz')
   np.testing.assert_array_equal(a['rows'],rows[ss==s])
   gross[ss==s,sl]=a['x']
 assert np.isfinite(gross[d>=qs[0]]).all()
 bar=tape19()[d,j,at]
 cash=bar[:,5]/100.
 form=np.memmap(raw/'scores.f32',mode='r',dtype='f4').reshape(-1,12)[rows]
 np.savez(out/'stock.npz',ids=ids,cash=cash,bar=bar,ret=x['ret'])
 for m in range(3):
  flags=(ids[:,3]>>(m*4))&15
  ix=np.flatnonzero((flags>0)&(d>=qs[0])&(cash>=300))
  signal=np.nanmax(form[ix,m*4:m*4+4],axis=1)
  def z(s):return x[s][ix]
  mat=np.column_stack([gross[ix],signal,cash[ix],*[z(s) for s in ('memGap20','memGap60','memGapEdge20','memVolumeGap60','memStrongGap60','sectorBreadth','sectorR','strong','activity','risk20','memGapSD20')]]).astype(float)
  akey=d[ix]*12+ss[ix]
  for i,h in zip(np.searchsorted(akey,np.unique(akey)),np.searchsorted(akey,np.unique(akey),side='right')):
   block=mat[i:h];count=np.isfinite(block).sum(0)
   ranks=(rankdata(block,axis=0,nan_policy='omit')-.5)/np.maximum(1,count)
   mat[i:h]=np.where(np.isfinite(ranks),ranks,.5)
  po,pp,pr,ps,eo,ep,w,loss,carry,ro,rp,style,volume,g20,g60,edge,vg,sg,width,excess,strong,active,risk,sd=mat.T
  history=(g20+g60+edge+vg+sg)/5
  sector=(width+excess+strong+active+volume)/5
  defense=(1-loss+1-risk+1-sd)/3
  linear=(ro+rp+pr+ps)/4
  fast=(po+eo+w+ro)/4
  balance=(fast+ep+defense)/3
  five=np.column_stack([po,eo,w,1-loss,ro])
  agg=five.mean(1)-.75*five.std(1)
  scores=np.column_stack([signal,history,sector,po,eo,ep,linear,w,defense,fast,balance,(history+2*fast)/3,agg,(carry+ep+rp)/3,gross[ix,4],(gross[ix,0]+gross[ix,4]+gross[ix,9])/3])
  ok=np.column_stack([np.ones(len(ix),bool),(gross[ix,0]>0)&(gross[ix,4]>0),(z('sectorBreadth')>=.5)&(z('sectorR')>0),(fast>=.5)&(defense>=.5),(gross[ix,4]>0)&(w>=.75),(history>=.5)&(linear>=.5)])
  assert scores.shape==(len(ix),len(methods)) and np.isfinite(scores).all()
  u=np.searchsorted(slots,ss[ix]);best,second,qty=leaders(d[ix],u,flags[ix],cash[ix],scores,ok,ix,T)
  # Use global row indices here and in the execution engine.
  ind=np.r_[ix,-1].astype(np.int32)
  np.savez(out/f'pick{m}.npz',win=ind[best],second=ind[second],qty=qty,ix=ix,scores=scores,ok=ok,flags=flags[ix])
  print(names[m],len(ix),qty[start:,:,:,0].mean(0),time.time()-t,flush=True)
if __name__=='__main__':main()
