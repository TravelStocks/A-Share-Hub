"""Publish derived decisions and independent ledgers only. Never export raw market or intermediate model files."""
from engine import *
import shutil
from collections import Counter
dest=base/'release';dest.mkdir(exist_ok=True)
def dump(f,x):
 (dest/f).write_text(json.dumps(x,allow_nan=False,ensure_ascii=False,separators=(',',':')),encoding='utf8',newline='\n')
def num(x,dp=6):return round(float(x),dp) if np.isfinite(x) else None
def at(d,k):return f'{ds[int(d)]:%Y-%m-%d} {hh(int(k))}'
def rules(v):
 u,m,b,p,q,s,e,r,size=map(int,v)
 return [hh(times[u]+1),forms[m][p],universes[q],flavors[s],conditions[e],exits[r],float(budgets[size]),e,p]
def gate(e,env):
 br,avg,repair,ups,downs,prem,idx,seal,std,slope,adv,median=env
 fmt=[f'上涨 {br:.1%}',f'上涨 {br:.1%}',f'上涨 {br:.1%}，均涨 {avg:+.2%}',f'指数距月线 {idx:+.2%}，上涨 {br:.1%}',f'昨板均涨 {prem:+.2%}，封板率 {seal:.1%}',f'昨板 {prem:+.2%}，广度变化 {100*repair:+.1f} 个百分点',f'涨停 {ups:.0f} 家，跌停 {downs:.0f} 家',f'均涨 {avg:+.2%}',f'上涨 {br:.1%}，涨停 {ups:.0f} / 跌停 {downs:.0f}，波动 {std:.2%}',f'上涨 {br:.1%}，较昨 {repair*100:+.1f} 个百分点，均涨 {avg:+.2%}']
 return fmt[e]
def hist(m,wide=False):
 key=names[m];z=np.load(out/(key+('-wider' if wide else '-hist')+'.npz'))
 v=z['grid'];a=z['a'];valid=(a[:,7]>=72)&(a[:,2]>=-.04)
 winner=int(np.argmax(np.where(valid,a[:,1],-np.inf)))
 return dict(tried=len(a),nonempty=int(np.sum(a[:,7]>0)),valid=int(valid.sum()),passes=int(((a[:,1]>=.018)&(a[:,2]>=-.04)).sum()),top=metrics(a[winner]),label=describe(v[winner]))
def series(m,variant,features,ranker,ctx,okgrid):
 key=names[m];name=key+'-'+variant
 votes=np.zeros((T,3),np.int32);flo=None;inp=data()
 if variant=='forward':
  v=np.load(out/(key+'-plan.npy'));training=json.loads((out/(key+'-plan.json')).read_text(encoding='utf8'))
 elif variant in ('floor','refined'):
  import selective,refined
  v,inp,flo=(selective if variant=='floor' else refined).ruledata(m)
  training=json.loads((out/(name+'.json')).read_text(encoding='utf8'))
 else:
  z=np.load(out/(name+'.npz'));v=z['plans'];votes=z['votes'];training=None
 rec,picks,gatepass,tape,week,ratios,cl,dn,up,lot,ref,clock,sizes=inp
 answer=run(start,T,v,0,True,*inp)
 row,wr,dd,cd,marks,orders=answer
 checks=[metrics(run(start,T,v,k,False,*inp)[0]) for k in range(1,5)]
 assert len(wr)==156 and abs(np.prod(wr+1)-row[6]-1)<1.e-8 and (marks[:,1]>=0).all()
 assert np.all(dd<=cd+1.e-8)
 if row[15]==0:assert abs(row[6]*CASH-orders[:,19].sum())<.005
 buy={};sell={};mark={};positions={};entries=[];fees=[]
 sym={}
 def ticker(j):
  j=int(j)
  if j<0:return None
  code=codes[j];sym[code]=str(basic.stock_name.iloc[j])
  return code
 for a in orders:
  i,d,k,j=map(int,a[:4]);h=int(a[14]);hit=h>=0
  assert h>d or h<0
  assert a[6]<=.01*tape[d,j,k-1,4] and tape[d,j,k,0]==int(round(a[5]*100))
  assert a[6]>=lot[j] and a[6]%100==0
  assert m==0 or not codes[j].startswith(('30','68'))
  buy[d]=a
  for step in range(d+1,(h if hit else T-1)+1):positions[step]=a
  if hit:sell[h]=sell.get(h,[])+[dict(code=ticker(j),time=hh(int(a[15])),kind='清仓',price=num(a[16],2),qty=num(a[17],2),net=num(a[19],2),why=int(a[22]))]
  if a[9]>=0:
   l=int(a[9]);assert l>d
   sell[l]=[dict(code=ticker(j),time=hh(int(a[10])),kind='减仓',price=num(a[11],2),qty=num(a[12],2))]+sell.get(l,[])
  entries.append([at(d,k),codes[j],a[5],a[6],a[7],a[8],a[23],at(a[9],a[10]) if a[9]>=0 else None,*list(a[11:14]),at(h,a[15]) if hit else None,*([*a[16:20]] if hit else [None]*4),int(a[20]),int(a[22])])
 pd.DataFrame(entries,columns='entry code price qty cost weight participation trim trimPrice trimQty trimFee exit exitPrice exitQty exitFee net holding reason'.split()).to_csv(dest/(name+'-trades.csv'),index=False,float_format='%.12g')
 monday=ds[start]-pd.Timedelta(days=ds[start].day_of_week)
 pd.DataFrame(dict(monday=pd.date_range(monday,periods=len(wr),freq='7D'),ret=wr,dd=dd,closeDD=cd)).to_csv(dest/(name+'-weeks.csv'),index=False,float_format='%.12g')
 rows=[];library=[];diagnostics=[];last=CASH
 for d in range(start,T):
  a=marks[d-start];u,which,b,p,q,s,e,h,sz=map(int,v[d])
  held=ticker(a[6]);status=0
  item=dict(nav=num(a[0],2),ret=num(a[0]/last-1),weight=num(1-a[1]/a[0]),held=held,dd=num(a[2]),locked=bool(a[5]))
  if d in sell:item['sales']=sell[d]
  if u>=0:
   rule=rules(v[d])
   if rule not in library:library.append(rule)
   item.update(rule=library.index(rule),market=gate(e,ctx[d,u]),votes=int(votes[d,1]),gate=bool(gatepass[d,u,e]))
   if not item['gate']:status=1
   else:
    n=int(picks[d,u,m,b,p,q,s]);k=int(clock[u])+1
    if flo is not None:item['floor']=float(flo[d])
    if n<0:
     orig=int(data()[1][d,u,m,b,p,q,s])
     if orig>=0:
      status=7;item['below']=num(ranker[orig,3]);assert flo is not None and ranker[orig,3]<flo[d]
     else:status=2
    else:
     j=int(rec[n,2]);jname=ticker(j)
     if votes[d,1]>0:assert votes[d,0]==n
     low,high=okgrid[d*4+u:d*4+u+2]
     mask=features['eligible'][low:high,m,p].copy()
     if m>0:mask&=features['growth'][low:high]==0
     mm=rec[low:high,4]
     if q==0:mask&=(mm&1)>0
     elif q==1:mask&=(mm&2)>0
     elif q==2:mask&=mm==3
     assert n==low+int(np.argmax(np.where(mask,ranker[low:high,s],-np.inf)))
     f={z:num(features[z][n]) for z in ['ret','sectorR','sectorStrong','peerR','peerS','peerN','turnover','pct','activity','away','cash','gap','prior']}
     f.update(code=jname,ranked=int(mask.sum()),strength=num(ranker[n,s]),price=num(tape[d,j,k-1,3]/100,2),mode=int(rec[n,4]),flag=int(rec[n,3]))
     f['blend']=num(ranker[n,3]);item['candidate']=f
     if d in buy:
      o=buy[d];assert int(o[0])==n
      status=6;item.update(trade=[num(o[5],2),int(o[6]),num(o[8]),num(o[7],2)])
     elif d in positions and (int(positions[d][14])!=d or int(positions[d][15])>=k):status=3
     elif a[5]:status=4
     else:
      status=5
      o=tape[d,j,k,0]/100
      if tape[d,j,k,4]<=0:item['why']='下一根无成交量'
      elif not dn[d,j]+.001<o<up[d,j]-.001:item['why']='下一根开价触及涨跌停'
      elif abs(o/f['price']-1)>.010001:item['why']='下一根开价超出信号价上下 1%'
      else:item['why']='资金或信号根成交量不足一笔合规委托'
  item['status']=status
  assert (d in buy)==(status==6)
  rows.append(item);last=a[0]
  diagnostics.append([str(ds[d].date()),a[0],a[1],item['weight'],a[2],a[3],int(a[5]),held,status,item.get('candidate',{}).get('code')])
 assert sum(x['status']==5 for x in rows)==int(row[13])
 if variant=='forward':checks.append(json.loads((base/'partial/summary.json').read_text(encoding='utf-8-sig'))['accounts'][key]['participation'])
 elif (base/'partial/extra.json').exists():checks.append(json.loads((base/'partial/extra.json').read_text(encoding='utf-8-sig'))['accounts'][variant][key]['participation'])
 r=dict(id=name,summary=metrics(row),stress=checks,days=rows,library=library,tickers=sym,training=training)
 dump(name+'.json',r)
 pd.DataFrame(diagnostics,columns='date nav cash weight dd closeDD paused holding status topCode'.split()).to_csv(dest/(name+'-daily.csv'),index=False,float_format='%.12g')
 print(name,Counter(i['status'] for i in rows),r['summary']['ret'],flush=True)
 return r
def calibrate(m):
 key=names[m];v=np.load(out/(key+'-plan.npy'));inp=data()
 zoo={}
 for q,label in enumerate(universes):
  y=v.copy();y[:,4]=q
  zoo[label]=metrics(run(start,T,y,0,False,*inp)[0])
 if m==2:
  for e in [3,4,5]:
   y=v.copy();y[:,7]=e
   zoo[exits[e]]=metrics(run(start,T,y,0,False,*inp)[0])
 if m>0:
  y=v.copy();y[:,2]=1
  zoo['允许成长板']=metrics(run(start,T,y,0,False,*inp)[0])
 return zoo
def fixed_tests(m):
 v=np.array([[[0,0,0,0,3,3,2,0,2],[0,0,0,4,3,3,2,0,2]],[[2,1,0,3,3,3,1,6,2],[2,1,0,4,3,3,1,6,2]],[[2,2,0,3,3,3,1,3,2],[2,2,0,4,3,3,1,3,2]]],np.int32)[m]
 return [dict(name=describe(r),result=metrics(run(start,T,r[None,:],0,False,*data())[0])) for r in v]
def main():
 rec=data()[0];x=np.load(out/'X.npy',mmap_mode='r');ctx=np.load(out/'state.npy')
 feats={k:x[:,a] for a,k in enumerate(json.loads((out/'names.json').read_text()))};feats['eligible']=np.load(out/'eligibility.npy')
 loc=np.searchsorted(rec[:,0]*4+rec[:,1],np.arange(T*4+1));ranker=np.load(out/'ranking.npy')
 result=dict(days=[str(d.date()) for d in ds[start:]],models={})
 for m,key in enumerate(names):
  variants={}
  for mode in ['forward','vote2','vote3','floor','refined']:
   sample=series(m,mode,feats,ranker,ctx,loc);variants[mode]=sample['summary']
  result['models'][key]=dict(results=variants,matched=calibrate(m),specific=fixed_tests(m),hist=hist(m),extra=hist(m,True) if m else None)
  shutil.copyfile(out/(key+'-voters.json'),dest/(key+'-voters.json'))
 dump('index.json',result)
 for p in [out/'links.csv',out/'training.json',base/'verify/audit.json',base/'floatdata/quality.json',base/'themes/coverage.json']:
  if p.exists():shutil.copyfile(p,dest/p.name)
if __name__=='__main__':main()
