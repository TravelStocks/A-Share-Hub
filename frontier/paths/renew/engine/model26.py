"""Use the same selection before comparing conditional exits. No future bars decide entry."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round25'))
from policy25 import *
from penalty25 import pack as pack25,multipliers
from engine26 import run26
from common18 import basic
import csv,gc
root=Path(__file__).resolve().parent;old25=root.parent/'round25'
work=root/'build';pub=root/'release'
people=['乌江望月','比巴卜作手','来去由心']
styles=['原定卖点','仍封涨停','浮盈为正','盈利且守住均价','涨幅够强且少回吐','守住突破位与均价','盈利且回吐有限','突破位与市场同强','守住突破位','封板或大幅浮盈','均价与市场同强','亏损小于 3%','固定延长','贴近高点且守住均价','亏损但守住突破位','小幅浮亏','窄幅震荡']
conditions=['不续持，到原卖点按计划卖出。','收线价达到当日涨停价。','收线价高于买入均价。','收线价高于成本且不低于当日成交均价。','浮盈至少 3%，距观察期收线高点回落不超过 1.5%。','不低于突破前一交易日最高价，且不低于当日均价。','浮盈为正，距观察期收线高点回落不超过 2.5%。','不低于突破位，市场至少半数上涨。','收线价不低于突破位。','封板，或浮盈至少 5% 且不低于当日均价。','不低于均价，市场至少 45% 上涨。','浮动收益率高于 −3%。','维持到约定的最晚退出日，缺少有效收线则不再续持。','不低于均价，距观察期收线高点回落不超过 1.5%，浮动收益率高于 −1%。','浮亏且不低于突破位。','浮亏且亏损幅度不超过 4%。','未封板，浮动收益率位于 −2% 至 +3%。']
distinct=[3,4,5]
scLabels=['基准成交','买晚 5 分钟','卖晚 5 分钟','买卖都晚 5 分钟','都晚 5 分钟并更新买入参照','滑点翻倍','可成交量减半','按涨停价预留','买卖都晚 10 分钟','都晚 10 分钟并更新买入参照','都晚 5 分钟且滑点翻倍','均价也限制在 1% 内']
def extra():
 return np.load(cache/'daily.npz')['hi'][offset:],np.ascontiguousarray(market()[:,:,0])
def getpack(m,s):
 return pack25(m,s)
# All systems enter at the first acceptable R25 five-minute breakout. Regimes are separate controls.
def package(m,engine,rank=9,env=1,time=0,sale=4):
 p=getpack(m,engine);return p,prepare(p,rank,env,time,sale)
def prepare(p,rank=9,env=1,time=0,sale=4):
 plan=np.tile([time,0,rank,sale,env,2,40,300,2],(T,1)).astype('i')
 return assemble(start23,T,plan,*p[1:])
def signal(p,rank,env,tm,sale):
 return prepare(p,rank,env,tm,sale)[2:]
def baseline(m,rank=9,n=13,risk=.025):
 q=get(old25/'release/risk.json')['models'][names[m]][int(rank==9)]
 ref=np.array(q['reference']);w0=q['offset']
 assert ref.shape==(5,208) and w0==52 and q['coefficient']==multipliers[rank]
 budgets=np.full(T,40,'i')
 for d in range(start23,T):
  w=weeks[d]-weeks[start23]
  if w>=n:
   r=max(.005,-ref[:,w-n:w].mean(1).min())
   budgets[d]=int(np.clip(np.floor((40*risk/r+1.e-8)/5)*5,10,60))
 v=next(v for v in q['variants'] if v['target']==risk and v['n']==n)
 np.testing.assert_array_equal(budgets[start:],np.array(v['budgets'])[weeks[start:]-weeks[start],1])
 return budgets,v
def run_case(s,ex,orders,rule=0,days=5,budget=40,maxpos=2,stop=300,kind=0,detail=True,lo=start,hi=T):
 cfg,protect,src,sel=orders
 cfg=cfg.copy();cfg[:,1]=maxpos;cfg[:,5]=budget;cfg[:,6]=stop
 rv=np.zeros((T,2),'i');rv[:,0]=rule;rv[:,1]=days
 return run26(lo,hi,cfg,rv,*ex,protect,kind,detail,src,sel,*s)
def stat(sim):
 a=describe(sim[0])
 a['lastRet']=float(np.mean(sim[1][-52:]));a['lastDD']=float(np.mean(sim[2][-52:]))
 return a
def metrics26(curve):
 u=stat(curve)
 return [u[k] for k in ['ret','dd','mdd','total','count','worst','lastRet','lastDD']]
def smoke(m,s,ex):
 t=time.time()
 p,orders=package(m,s)
 sizes,v=baseline(m)
 print('ready',m,T,start,start23,ends.tolist(),names,scenes,flush=True)
 for ik,k in enumerate(scenes.values()):
  sim=run_case(p[0],ex,orders,budget=sizes,kind=k,detail=(ik==0))
  np.testing.assert_allclose(metrics26(sim),v['stats'][ik],atol=1.e-10,rtol=1.e-10)
  if ik==0:
   plan=np.tile([0,0,9,4,1,2,40,300,2],(T,1)).astype('i')
   plan[:,6]=sizes
   old=calc(plan,p,k,True)
   for h in range(5): np.testing.assert_array_equal(sim[h],old[h])
   print('exact R25',names[m],len(sim[4]),len(sim[5]),flush=True)
 for j in range(len(styles)):
  q=run_case(p[0],ex,orders,j,budget=sizes)
  v=metrics26(q)
  print(m,j,np.round(np.array(v)[[0,1,2,6,7]]*100,3),v[4],sum(q[5][:,14]==1),round(time.time()-t,2),flush=True)
if __name__=='__main__':
 s=execution();ex=extra()
 for m in range(3):smoke(m,s,ex)
