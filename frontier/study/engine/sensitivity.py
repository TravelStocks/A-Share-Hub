"""Post-hoc local sensitivity to broad participation. Not a live rule."""
from report import *
import shutil
levels=list(itertools.product([.4,.45,.5,.525,.55,.575,.6,.625,.65],[.0075,.01,.0125,.015,.0175,.02,.025]))
alloc=np.array([[.6,1,.035],[.8,1,.035],[.9,1,.035],[.95,1,.035],[.9,2,.035]])
def make_data():
 p,_,*args=learned();env=np.load(out/'pool.npz')['env'][:,:4]
 br,avg=env[:,:,0],env[:,:,1]
 return (p,np.stack([(br>=x)&(avg<y) for x,y in levels],axis=2),*args[:-1],alloc)
def review(m,data):
 key=masters[m]
 v=np.array(list(itertools.product(range(2),range(m*4,m*4+4),[0,1,3,4],range(len(levels)),[0,1,2,4,5],range(len(alloc)))),np.int32)
 a=sweep(start,T,v,.001,0,False,data)
 ok=(a[:,2]>=-.04)&(a[:,6]>=90)
 i=int(np.argmax(np.where(ok,a[:,1],-np.inf)))
 assert ok[i]
 chosen=v[i:i+1];u,p,f,e,h,s=chosen[0];date=hh(times[u]+1)
 q,cap=levels[e];exit_at=hh(holds[h]) if h<5 else '最长三日'
 name=f'{date} · {patterns[m][p%4]} · {est[f]} · 上涨占比 ≥ {q:.1%}，市场均涨 < {cap:.2%} · {exit_at} · 预算{alloc[s,0]:.0%}，每日尝试{alloc[s,1]:.0f}只'
 both=(a[:,1]>=.018)&(a[:,2]>=-.04)
 idx=np.flatnonzero(both)
 scenarios={};survived=np.ones(len(idx),bool)
 for label,slip,delay,strict in [('cost',.002,0,False),('delay',.001,1,False),('liquidity',.001,0,True)]:
  b=sweep(start,T,np.vstack([chosen,v[idx]]),slip,delay,strict,data)
  scenarios[label]=stat(b[0])
  survived&=(b[1:,1]>=.018)&(b[1:,2]>=-.04)
 years={};prev=100000.
 row,wr,wd,tr,logs=run(start,T,chosen,.001,0,False,True,*data)
 assert np.allclose(row,a[i]) and np.min(tr[:,3])>=-1.e-6 and abs(np.prod(1+wr)-1-row[5])<1.e-9
 for year in [2024,2025,2026]:
  nav=tr[ds[start:].year==year,0][-1]
  years[str(year)]=nav/prev-1;prev=nav
 pre=stat(run(int(ds.searchsorted('2023')),start,chosen,.001,0,False,False,*data)[0])
 d=ds[start]-pd.Timedelta(days=ds[start].day_of_week)
 pd.DataFrame(dict(monday=pd.date_range(d,periods=len(wr),freq='7D'),weeklyReturn=wr,weeklyDrawdown=wd)).to_csv(dest/(key+'-retrospective-weeks.csv'),index=False,float_format='%.12g')
 recs=[]
 for l in logs:
  day,k,j=map(int,l[:3]);sold=l[8]>=0
  recs.append([stamp(day,k),codes[j],l[4],int(l[5]),l[6],l[7],stamp(l[8],l[9]) if sold else None,*([l[10],l[14],l[11],l[12]] if sold else [None]*4)])
 pd.DataFrame(recs,columns='entry code buy shares weight feeIn exit sell eqShares feeOut net'.split()).to_csv(dest/(key+'-retrospective-trades.csv'),index=False,float_format='%.12g')
 peers=np.where((v[:,[0,1,2,4,5]]==chosen[0,[0,1,2,4,5]]).all(axis=1))[0]
 assert len(peers)==len(levels)
 heat=[float(z) for z in a[peers,1]]
 print(key,len(v),name,a[i,:7].round(6),'pass',len(idx),'survived',sum(survived),'stress',[round(s['ret'],5) for s in scenarios.values()],'prev',round(pre['ret'],5),'year',years,flush=True)
 np.savez(out/(key+'-sensitivity'),v=v,a=a)
 return dict(count=len(v),eligible=int(ok.sum()),passes=len(idx),survived=int(survived.sum()),label=name,v=chosen[0].tolist(),stats=stat(a[i]),tests=scenarios,annual=years,pre=pre,heat=heat)
if __name__=='__main__':
 dest=Path(__file__).resolve().parent/'release'
 data=make_data();result={key:review(m,data) for m,key in enumerate(masters)}
 shutil.copyfile(__file__,dest/'engine'/'sensitivity.py')
 (dest/'sensitivity.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
