"""Export the independent, derived dataset used by the public comparison."""
from regime import *
import shutil
root=Path(__file__).resolve().parent
dest=root/'release';dest.mkdir(exist_ok=True)
def load(fp):return json.loads(Path(fp).read_text(encoding='utf-8-sig'))
def save(name,x):
 (dest/name).write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
def stamp(d,k):
 return f'{ds[int(d)]:%Y-%m-%d} {hh(int(k))}'
def trial(m,which):
 key=masters[m]
 if which=='annual':
  steps=load(out/(key+'-annual.json'))
  v=np.load(out/(key+'-annual.npy'));a=np.load(out/(key+'-new-eval.npy'));grid=newgrid(m);data=newdata()
  fmt=detail
 else:
  pre='ml' if which=='rank' else ''
  fit=np.load(out/(key+'-'+pre+'fit.npz'));idx=int(fit['order'][0])
  grid=fit['v'];v=grid[idx:idx+1];frozen=load(out/(pre+'frozen.json'))[key]
  assert frozen['rule']==v[0].tolist()
  steps=[dict(year=2024,first="2024-01-02",lastObserved="2023-12-29",desc=frozen['description'],rule=frozen['rule'])]
  a=np.load(out/(key+'-'+pre+'eval.npy'));data=learned() if pre else inputs()
  fmt=describe if pre else title
 ok=(a[:,2]>=-.04)&(a[:,6]>=90)
 best=np.argmax(np.where(ok,a[:,1],-50));passes=(a[:,1]>=.018)&(a[:,2]>=-.04)
 he=dict(tested=len(grid),eligible=int(ok.sum()),passes=int(passes.sum()),anyAbove=int((a[:,1]>=.018).sum()),example=fmt(grid[best]),rule=grid[best].tolist(),stats=stat(a[best]))
 res=run(start,T,v,.001,0,False,True,*data)
 row,wr,wd,track,logs=res
 if which!='annual':assert np.allclose(row,a[idx])
 assert np.isfinite(row).all() and len(wr)==156 and len(track)==723 and (track[:,3]>=-1e-7).all() and (track[:,4]<=1.).all()
 assert np.all(wd<=0) and abs(np.prod(wr+1)-1-row[5])<1e-9 and abs(row[1]-wr.mean())<1e-9
 assert len(logs)==row[6]+row[13]
 if row[13]==0:assert abs(logs[:,12].sum()-row[5]*100000)<1e-5
 rng=np.random.default_rng(297)
 ix=(rng.integers(0,len(wr),(10000,len(wr)//4,1))+np.arange(4))%len(wr)
 ci=np.quantile(wr[ix].mean(axis=(1,2)),[.025,.975])
 kk=key+'-'+which
 frames=[]
 for l in logs:
  i,k,j=map(int,l[:3]);h=int(l[8]);alive=h<0
  r=v[i] if len(v)>1 else v[0]
  assert (alive or h>i) and l[5]%100==0 and 0<l[6]<=.81 and k==times[r[0]]+1
  assert l[5]<=data[2][i,j,k-1,4]*.01 and data[2][i,j,k,0]==round(l[4]*100)
  if not alive:
   assert abs(l[12]-(l[14]*l[10]-l[5]*l[4]-l[7]-l[11]))<1e-6
  frames.append([stamp(i,k),codes[j],patterns[m][r[1]%4],l[3],l[4],int(l[5]),l[6],l[7],None if alive else stamp(h,l[9]),*([None]*5 if alive else [l[10],l[14],l[11],l[12],l[13]])])
 pd.DataFrame(frames,columns='entry code setup signalPrice buy shares weight feeIn exit sell eqShares feeOut net returnOnCost'.split()).to_csv(dest/(kk+'-trades.csv'),index=False,float_format='%.12g')
 d0=ds[start]-pd.Timedelta(days=ds[start].day_of_week)
 pd.DataFrame(dict(monday=pd.date_range(d0,periods=len(wr),freq='7D'),weeklyReturn=wr,weeklyDrawdown=wd)).to_csv(dest/(kk+'-weeks.csv'),index=False,float_format='%.12g')
 df=pd.DataFrame(track,index=ds[start:],columns='nav fromPeak weekDD cash weight paused'.split());df.index.name='date'
 df.to_csv(dest/(kk+'-daily.csv'),float_format='%.12g')
 annual=[];last=100000.
 for year,g in df.groupby(df.index.year):
  final=float(g.nav.iloc[-1])
  annual.append(dict(year=int(year),ret=final/last-1,profit=final-last))
  last=final
 scenarios={}
 for name,slip,delay,strict in [('cost',.002,0,False),('delay',.001,1,False),('liquidity',.001,0,True)]:
  scenarios[name]=stat(run(start,T,v,slip,delay,strict,False,*data)[0])
 print(kk,'count',len(logs),'ret/dd/worst/total',row[[1,2,3,5]].round(5),'stress',np.round([s['ret'] for s in scenarios.values()],5),'best',he['stats']['ret'],'passes',he['passes'],flush=True)
 return dict(id=which,stats=stat(row),tests=scenarios,range=ci.tolist(),annual=annual,steps=steps,hindsight=he)
def build():
 old=load(root/'attribution/attribution.json')['accounts']
 fil=pd.read_csv(root/'liquidity/filters_summary.csv').set_index('variant')
 data={}
 for m,key in enumerate(masters):
  versions=[trial(m,ver) for ver in ['clock','rank','annual']]
  accounts=[]
  for prev in old:
   if prev['id'].startswith(key+'-'):
    summary=prev['summary']
    assert abs(sum(summary[f] for f in ['intraday','overnight','afterOpen'])-summary['friction']-summary['net'])<.001
    accounts.append(dict(id=prev['id'],label=prev['variant'],values=[summary[k] for k in ['intraday','overnight','afterOpen','friction','net']],remove5=prev['sensitivity']['removeBest5'],fast=summary['firstSaleNet'],count=summary['trades'],annual=prev['annual']))
  names=[['base','filtered'],['base','filtered'],['extreme','moderate']][m]
  checks=[{k:float(fil.loc[key+'_'+sub,k]) for k in ('ret','dd','count','mdd')} for sub in names]
  data[key]=dict(versions=versions,accounts=accounts,filters=checks)
  assert len(accounts)==3
 save('report.json',data)
 for name in ['attribution/trades.csv','attribution/annual.csv','attribution/byMode.csv','liquidity/summary.csv','liquidity/filters_summary.csv','build/training.json','build/frozen.json','build/mlfrozen.json']:
  shutil.copyfile(root/name,dest/Path(name).name)
 for name in ['pool.py','replay.py','ranker.py','select_rank.py','regime.py','report.py','attribution/attribute.py','attribution/verify_replay.py','liquidity/filters.py','liquidity/audit.py']:
  f=dest/'engine'/name;f.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/name,f)
if __name__=='__main__':build()
