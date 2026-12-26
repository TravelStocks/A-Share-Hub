"""Controlled experiments and serial account output. Read trial winners only after all annual choices."""
from select_rules import *
def dump(fname,obj):
 (dest/fname).write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
def fit(m,mode):
 key=names[m]+'-'+mode
 a=np.load(out/(key+'-fit.npz'))
 return a['plans'],json.loads((out/(key+'-fit.json')).read_text(encoding='utf8'))
def report(name,plans,data,mode,fitlog):
 assert all(z['cutoff']<z['first'] and int(z['first'][:4])==z['year'] for z in fitlog)
 for z in fitlog:
  l,h=period(z['year']),period(z['year']+1)
  assert (plans[l:h]==np.array(z['rule'])).all() or (plans[l:h]==-1).all()
 a,ret,dd,daily,fills=run(start,T,plans,0,True,*data)
 assert abs(np.prod(1+ret)-a[5]-1)<1e-7 and len(ret)==156
 assert a[16]<=.01000000001 and a[17]<=.01000000001
 log=[]
 for d,k,j,side,wanted,done,price,cost,cash,why,owner in fills:
  d,k,j,owner=map(int,(d,k,j,owner))
  assert done/data[2][d,j,k,4]<=.0100000001
  desc=describe(plans[owner])
  if not side:
   u,p,s,e,h,sz=plans[owner]
   assert d==owner and k==clock[u]+1 and data[0][owner,u,p,s]==j and data[1][owner,u,e]
   if not name.startswith('moon'):assert not codes[j].startswith(('68','30'))
  else:assert d>owner
  log.append([f'{days[d]:%Y-%m-%d} {hh(k)}',codes[j],'S' if side else 'B',wanted,done,price,cost,cash,['开仓','分批','清仓'][int(why)],desc])
 pd.DataFrame(log,columns='time code side requested qty price fee cash reason entryrule'.split()).to_csv(dest/(name+'-fills.csv'),index=False,encoding='utf-8-sig')
 pd.DataFrame(dict(monday=pd.date_range('2024-01-01',periods=len(ret),freq='7D'),ret=ret,dd=dd)).to_csv(dest/(name+'-weeks.csv'),index=False)
 pd.DataFrame(dict(date=days[start:],nav=daily[:,0],cash=daily[:,1],dd=daily[:,2],holding=[codes[int(j)] if j>=0 else '' for j in daily[:,3]],paused=daily[:,4].astype(int))).to_csv(dest/(name+'-daily.csv'),index=False)
 annual=[];last=100000.
 for year in [2024,2025,2026]:
  n=daily[period(year+1)-start-1,0]
  annual.append(n/last-1);last=n
 # Vary the pricing, delay, and participation assumptions while holding rule selection fixed.
 scenarios={label:stats(run(start,T,plans,i,False,*data)[0]) for i,label in [(1,'band'),(2,'cost'),(3,'delay'),(4,'ohlc'),(6,'half'),(7,'reserve')]}
 print(name,np.round(a[[1,2,4,5,6]],6),np.round(annual,4),flush=True)
 return dict(id=name,mode=mode,account=stats(a),stress=scenarios,annual=annual,plans=fitlog)
def retrospect(m,mode):
 v=grid(m)
 b,c=[np.load(out/(names[m]+'-'+mode+'-full'+str(i)+'.npy')) for i in [0,1]]

 def best(mat,mask,r):
  z=np.argmax(np.where(mask,r,-np.inf))
  return dict(index=int(z),description=describe(v[z]),eligible=int(mask.sum()),passing=int(((mat[:,1]>=.018)&(mat[:,2]>=-.04)).sum()),stats=stats(mat[z]))
 ok=(b[:,6]>=72)&(b[:,2]>=-.04)
 ok2=(c[:,6]>=72)&(c[:,2]>=-.04)
 pair=best(b,ok&ok2,np.minimum(b[:,1],c[:,1]))
 pair['conditional']=stats(c[pair['index']])
 return dict(tests=len(v),primary=best(b,ok,b[:,1]),band=best(c,ok2,c[:,1]),pair=pair)
def main():
 records={}
 modes=sys.argv[1:] or ['legacy','vwap','aligned','full']
 for mode in modes:
  data=universe(mode)
  for m,key in enumerate(names):
   plans,log=fit(m,mode)
   cases=records.setdefault(key,{})
   cases[mode]=report(key+'-'+mode,plans,data,mode,log)
   if mode=='aligned':
    plain,former=fit(m,'legacy')
    cases['fixed']=report(key+'-fixed',plain,data,mode,former)
    # Only activate the entire account when historical scores net of drawdown penalties are positive.
    active=plans.copy()
    for z in log:
     if z['score']<=0:active[period(z['year']):period(z['year']+1)]=-1
    cases['positive']=report(key+'-positive',active,data,mode,log)
 if len(modes)==4:
  proof={mode:json.loads(((prev if mode=='legacy' else work/'rank' if mode=='vwap' else work/'rank'/mode)/'training.json').read_text(encoding='utf8')) for mode in modes}
  for group in proof.values():
   assert all(x['lastLabel']<x['first'] for x in group)
  grids={key:{mode:retrospect(m,mode) for mode in modes} for m,key in enumerate(names)}
  dump('selection.json',dict(records=records,grids=grids,training=proof))
if __name__=='__main__':main()
