"""Test annual reselection with the pre-specified score and a separate opportunity set."""
from select_rank import *
filters=['指数站上月线且上涨占比 ≥ 45%','月线上行且指数站上月线','广度回升且上涨占比 ≥ 40%','上涨占比 ≥ 55% 且均涨不超 1.5%','跌停不足 10 家且上涨占比 ≥ 40%','市场均涨 0 至 1%','指数站上月线且跌停不足 20 家','涨停 ≥ 15 家且较昨日收盘广度回升','指数高于月线 1% 至 6%','涨跌停之差 ≥ 15 且上涨占比 ≥ 45%']
@lru_cache(None)
def newdata():
 p,_,*args=learned()
 a=np.load(out/'pool.npz')['env'][:,:4]
 br,avg,repair,index,down,up=a.transpose(2,0,1)
 slope=np.load(path/'features.npz')['env'][offset-1:-1,2,None]
 gate=np.stack([(index>0)&(br>=.45),(slope>0)&(index>0),(repair>.05)&(br>=.4),(br>=.55)&(avg<.015),(down<10)&(br>=.4),(avg>0)&(avg<=.01),(index>0)&(down<20),(up>=15)&(repair>0),(index>=.01)&(index<=.06),(up-down>=15)&(br>=.45)],axis=2)
 return (p,gate,*args)
def detail(v):
 u,p,f,e,h,s=v
 return describe([u,p,f,0,h,s]).replace(gates[0],filters[e])
def newgrid(m):
 return np.array(list(itertools.product(range(4),range(m*4,m*4+4),[0,1,3,4,8,9],range(10),[0,1,2,4,5],[0,1,2,3])),np.int32)
def annual(m):
 key=masters[m];v=newgrid(m)
 scores=[];past=[];steps=[];dynamic=np.full((T,6),-1,np.int32)
 top=0
 for year in [2023,2024,2025]:
  lo=int(ds.searchsorted(str(year)));hi=int(ds.searchsorted(str(year+1)))
  nextend=int(ds.searchsorted(str(year+2)))
  a=sweep(lo,hi,v,.001,0,False,newdata());b=sweep(lo,hi,v,.002,1,False,newdata())
  scores.append(.65*score(a)+.35*score(b));past.append((a[:,2]>=-.04)&(a[:,6]>=24))
  # Require repeatability across exit choices, so a single lucky exit cannot carry an otherwise weak rule.
  perf=np.array(scores)
  z=.45*perf.mean(axis=0)+.3*perf.min(axis=0)+.25*perf[-1]
  nearby=np.median(z.reshape(-1,5,4),axis=1,keepdims=True)
  z=.65*z+.35*np.broadcast_to(nearby,(len(v)//20,5,4)).ravel()
  z[~np.all(past,axis=0)]=-np.inf
  best=int(np.argmax(z));assert np.isfinite(z[best])
  dynamic[hi:nextend]=v[best]
  step=dict(year=year+1,first=str(ds[hi].date()),lastObserved=str(ds[hi-1].date()),rule=v[best].tolist(),desc=detail(v[best]),train=stat(a[best]),score=float(z[best]))
  steps.append(step)
  print(key,year+1,step['desc'],round(z[best],5),flush=True)
 np.save(out/(key+'-annual'),dynamic)
 (out/(key+'-annual.json')).write_text(json.dumps(steps,ensure_ascii=False,indent=2),encoding='utf8')
 ev=run(start,T,dynamic,.001,0,False,True,*newdata())[0]
 a=sweep(start,T,v,.001,0,False,newdata())
 np.save(out/(key+'-new-eval'),a)
 best=int(np.argmax(np.where((a[:,2]>=-.04)&(a[:,6]>=90),a[:,1],-10)))
 print(key,'annual',ev[:6].round(5),'expost',detail(v[best]),a[best,:6].round(5),'passes',sum((a[:,2]>=-.04)&(a[:,1]>=.018)),flush=True)
if __name__=='__main__':
 for m in range(3):annual(m)
