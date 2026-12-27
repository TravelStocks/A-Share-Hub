"""Point-in-time industry tests, confidence in the original winner, and a replacement book."""
from context16 import *
from scipy.stats import rankdata
scoreNames=['原排序','同行即时强度','同行连续强度','行业内相对收益分','次日收益分','持有收益分','上行机会分','原排序＋同行即时','原排序＋同行连续','原排序＋行业内','原排序＋次日','原排序＋持有','原排序＋上行','同行强度＋行业内','同业与量价综合','强势行业内回踩','外部参照支持','原排序＋外部参照','同业延迟分','强行业优先','容量核心优先','同行转强','原排序＋同行转强','主板昨日行业','原排序＋昨日行业','成交活跃且有承接','风险分散排序','短长结合']
@lru_cache(None)
def features(m):
 rows,ids,sc,_,money=old.scores(m)
 extras={}
 for f in ['sector','core','fit']:
  z=np.load(work/(f+'.npz'))
  np.testing.assert_array_equal(z['rows'],rows)
  if f=='sector':sector=z['sector'];codes0=z['codes']
  if f=='fit':fit=z['x']
  else:extras.update(dict(zip(z['names'],z['x'].T)))
 quality=np.load(prev11.work/'quality.npz');np.testing.assert_array_equal(quality['rows'],rows)
 x=quality['x'];d=ids[:,0]
 # Original score, old peer score, new forecasts.
 extras.update(prior=sc[:,0],peer=sc[:,3],short=fit[:,0],long=fit[:,1],residual=fit[:,2],gain=fit[:,3],
               slow=x[:,0],loss=x[:,2],cash=money,sector=sector)
 lookup=np.full(len(old.read()[0]),-1,'i');lookup[rows]=np.arange(len(rows))
 return rows,ids,extras,lookup,codes0
def ranks(f,ix):
 # Ranks are peer percentiles in today's same-system pattern and liquidity pool.
 a=['prior','secBreadth','secExcess','secStrong','secCash20','secExcess5','secVWAP','secBreadthDelta','secMove','cash','peer','short','long','residual','gain','slow','loss','leader_ret','core_ret','edge3','amount_pct','stock_edge','breadth']
 v=np.column_stack([f[key][ix] for key in a])
 # Missing neutral rank only in continuous scores. Explicit gates never pass an unavailable comparison.
 r=rankdata(v,axis=0,nan_policy='omit')
 z=np.nan_to_num((r-.5)/np.maximum(np.isfinite(v).sum(0),1),nan=.5)
 orig,up,move,strong,cash,r5,vwap,change,intra,amt,peer,short,long,within,gain,slow,loss,leader,ref,r3,share,edge,yday=z.T
 now=(up+move+strong+cash+vwap)/5
 sustained=(now+r5+r3+yday)/4
 trend=(change+intra+vwap)/3
 support=.5*f['confirm'][ix]+.25*leader+.25*ref
 history=(r3+share+yday)/3
 pool=(amt+cash+vwap)/3
 s=np.column_stack([orig,now,sustained,within,short,long,gain,.5*(orig+now),.5*(orig+sustained),.5*(orig+within),.5*(orig+short),.5*(orig+long),.5*(orig+gain),
  .5*(now+within),(orig+peer+now+slow+within)/5,(r5+edge+trend+within+support)/5,support,.5*(orig+support),.5*(peer+slow),np.floor(now*4)+.99*orig,share+.25*now,trend,.5*(orig+trend),history,.5*(orig+history),pool,(orig+slow+within+gain+1-loss)/5,(short+long+within)/3])
 assert s.shape[1]==len(scoreNames) and np.isfinite(s).all()
 return s
def screens(f):
 checks={}
 def add(desc,x):
  assert desc not in checks
  checks[desc]=np.asarray(x,dtype=bool)
 br=f['secBreadth'];ex=f['secExcess'];strong=f['secStrong'];delta=f['secBreadthDelta'];lift=f['secCash20'];vw=f['secVWAP']
 confirm=f['confirm']>0;history=f['sector_ok']>0
 add('不附加行业门槛',br> -np.inf);checks['不附加行业门槛'][:]=True
 for q in [.35,.45,.50,.55,.60,.65,.70,.75,.80]:
  add(f'同行上涨占比≥{q:.0%}',br>=q)
 for q in [-.01,-.005,-.0025,0,.0025,.005,.01,.015]:
  add('同行均涨超市场≥'+format(q,'.2%'),ex>=q)
 for q in [.01,.02,.05,.08,.10,.15,.20]:
  add(f'同行强股占比≥{q:.0%}',strong>=q)
 for q in [.7,.85,1,1.15,1.3,1.5,1.75,2]:
  add('同行首根量额倍数≥'+str(q),lift>=q)
 for q in [.3,.4,.45,.5,.55,.6,.65]:
  add(f'同行站上均价≥{q:.0%}',vw>=q)
 for q in [-.15,-.1,-.05,0,.05,.1,.15]:
  add('同行上涨占比变化≥'+format(q*100,'.0f')+'个百分点',delta>=q)
 for q in [-.03,-.02,-.01,0,.01,.02,.03]:
  add('昨日同行五日超额≥'+format(q,'.0%'),f['secExcess5']>=q)
 for q in [1,2,3,5]:
  add(f'同行涨幅达2%至少{q}只',strong*f['secN']>=q-1e-5)
 add('昨日主板行业入围',history);add('昨日主板行业前三',f['top3']>0)
 add('昨日量价入围',f['stock_ok']>0);add('双参照确认',confirm)
 add('昨行业入围且双参照确认',history&confirm);add('前三行业且双参照确认',(f['top3']>0)&confirm)
 add('来去由心昨日名单与双参照代理',f['strict']>0)
 add('容量参照守稳',f['core_hold']>0);add('龙头参照守稳',f['leader_hold']>0)
 add('双参照均守稳',(f['core_hold']>0)&(f['leader_hold']>0))
 add('三日均额同行前两成',f['top20']>0)
 add('三日强于行业',f['stock_edge']>=0)
 add('行业三日跑赢沪深300',f['edge3']>0)
 add('同行均涨领先且双参照确认',(ex>=0)&confirm)
 add('同行转强且有承接',(delta>=0)&(vw>=.50))
 add('五日和首根均强于市场',(f['secExcess5']>=0)&(ex>=0))
 add('首根行业上涨家数过半且领先',(br>=.5)&(ex>=0))
 add('同行涨幅达2%至少两只且成交放大',(strong*f['secN']>=2-1e-5)&(lift>=1))
 add('同业强度与成交均确认',(br>=.55)&(ex>=0)&(lift>=1)&(vw>=.5))
 for x,y in itertools.product([.45,.55,.65,.75],[.8,1.,1.2,1.5]):
  add(f'同行上涨≥{x:.0%}且量额≥{y}倍',(br>=x)&(lift>=y))
 for x,y in itertools.product([.40,.50,.60],[-.005,0,.005]):
  add('同行站均价≥'+format(x,'.0%')+'且超额≥'+format(y,'.1%'),(vw>=x)&(ex>=y))
 return list(checks),np.array(list(checks.values())).T.copy()
@njit(cache=True)
def leaders(scores,passes,rows):
 best=np.full((passes.shape[1],scores.shape[1]),-1,'i')
 vals=np.full(best.shape,-1.e8)
 for i in range(len(rows)):
  for a in range(passes.shape[1]):
   if passes[i,a]:
    for b in range(scores.shape[1]):
     if scores[i,b]>vals[a,b]:
      vals[a,b]=scores[i,b];best[a,b]=rows[i]
 return best
@lru_cache(None)
def caches(m):
 rows,ids,f,lookup,stock=features(m)
 gates,passes=screens(f)
 return gates,passes,np.searchsorted(ids[:,0],np.arange(T+1))
@lru_cache(None)
def exclusions(m):
 return {ds.get_loc(pd.Timestamp(r['date'])):codes.get_loc(r['code']) for r in old.get(dist/'coverage.json')['changes'] if r['model']==names[m] and r['before'] and not r['after']}
def pool(m,p,floor,d):
 rows,ids,f,lookup,stock=features(m);gates,passes,bounds=caches(m)
 l,h=bounds[d:d+2];mask=(ids[l:h,3]>>(4*m))&15
 if d in exclusions(m):mask[ids[l:h,2]==exclusions(m)[d]]=0
 return l+np.flatnonzero(((mask>0) if p else (mask&1)>0)&(f['cash'][l:h]>=prev11.effective(m,floor)/10000.))
def build(m,p,floor):
 rows,ids,f,lookup,stock=features(m);gates,passes,bounds=caches(m)
 win=np.full((T,len(gates),len(scoreNames)),-1,'i');counts=np.zeros((T,len(gates)),'i')
 for d in range(qs[0],T):
  ix=pool(m,p,floor,d)
  if not len(ix):continue
  s=ranks(f,ix);counts[d]=passes[ix].sum(axis=0)
  win[d]=leaders(s,passes[ix],rows[ix])
  assert win[d,0,0]==rows[ix[np.argmax(f['prior'][ix])]]
 np.savez(work/f'{names[m]}-{p}-{floor}.npz',win=win,counts=counts)
 print(names[m],p,floor,len(gates),len(scoreNames),int(counts[start:,0].sum()),flush=True)
def main(m):
 tick=time.time()
 for p,k in [(0,1200),[(1,3000),(1,2000),(0,2000)][m]]:build(m,p,k)
 print(time.time()-tick,flush=True)
if __name__=='__main__':main(int(sys.argv[1]))
