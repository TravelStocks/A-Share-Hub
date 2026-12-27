"""Select at 09:35 using returns on completed training windows only."""
from common18 import *
from scipy.stats import rankdata
from functools import lru_cache
methods=['形态分','岭回归·隔夜','岭回归·次日下午','岭回归·多日','岭回归合成','浅树·隔夜','浅树·次日下午','浅树·多日','浅树合成','近期开收盘','盈利概率','低亏损概率','短线表决','持有表决','强势表决','均衡表决','低波动表决','形态与表决','短线弱项优先','量价领涨','均价承接','低拥挤度','模型中位数','分歧扣分']
pools=['主形态 1200 万','主形态提高成交额门槛','本系统四形态 2000 万','本系统四形态 6000 万']
gates=['不限','上涨≥55% 且均涨<1.25%','上涨≥45%','上涨≥60%','上涨≥50% 且昨日涨停股平均溢价为正','上涨≥40% 且较昨改善','涨停数≥跌停数且上涨≥45%','上涨≥50% 且昨沪深300在线上','上涨≥35% 且均涨<1%','上涨≥65% 且均涨<1.5%']
filters=['不限','五票中至少三票排前两成','五票中至少四票排前半区','隔夜和尾盘均排前半区','两组预测均为正','盈利分高于亏损分','成交额分位不低于一半','同行上涨不少于一半且均涨不低于市场','双参照确认','岭回归与行业强度同时靠前']
def climate(env):
 b,r,c,idx,down,up,premium,*_=env.T
 return np.column_stack([b>=0,(b>=.55)&(r<.0125),b>=.45,b>=.6,(b>=.5)&(premium>0),(b>=.4)&(c>0),(up>=down)&(b>=.45),(idx>0)&(b>=.5),(b>=.35)&(r<.01),(b>=.65)&(r<.015)])
def state(snap):
 top,raw=dirs(snap);rows,ids=read(snap)
 tape=loadbars() if snap!='clean' else np.memmap(root/'clean/cache/bars-all.i32',mode='r',dtype='i4').reshape((T,N,48,6))
 bar=tape[ids[:,0],ids[:,2],0]
 cash=bar[:,5]/100. # ten thousand yuan
 v=np.memmap(raw/'scores.f32',mode='r',dtype='f4').reshape(-1,12)[rows]
 cols=get(raw/'names.json')['features']
 rawx=np.memmap(raw/'input.f32',mode='r',dtype='f4').reshape(-1,len(cols))[rows]
 f={k:rawx[:,n] for n,k in enumerate(cols)}
 for p in (top/'round16/build/sector.npz',top/'round16/build/core.npz',top/'round9/build/capital.npz'):
  z=np.load(p)
  np.testing.assert_array_equal(rows,z['rows'])
  f.update(dict(zip(z['names'],z['x'].T)))
 x=[]
 for name in ('ridge','trees','microtrees'):
  z=np.load(work/(name+'-'+snap+'.npz'))
  np.testing.assert_array_equal(rows,z['rows']);x.append(z['x'])
 models=np.column_stack(x)
 assert models.shape==(len(ids),9) and np.isfinite(models[ids[:,0]>=qs[0]]).all()
 env=np.load(raw/'state.npz')['env'][:,0]
 return ids,f,cash,v,models,bar,env
def scores(m,ix,data):
 ids,f,cash,v,matrix,bar,env=data
 source=matrix[ix]
 form=np.nanmax(v[ix,4*m:4*m+4],axis=1)
 def field(k):return f[k][ix]
 # Non-overlapping model families are still correlated. Scores below are ranks, never probabilities of gain.
 a=np.column_stack([source,form,cash[ix],field('secBreadth'),field('secExcess'),field('secVWAP'),field('openTurnPct20'),field('away'),field('lead'),field('risk20'),field('strong'),field('capPct'),field('openCashPrev')]).astype(float)
 a[:,8]*=-1
 ranks=rankdata(a,axis=0,nan_policy='omit')
 vals=np.nan_to_num((ranks-.5)/np.maximum(np.isfinite(a).sum(axis=0),1),nan=.5)
 op,pm,days,to,tp,td,rec,win,low,form,money,br,ex,vw,pulse,away,lead,risk,strong,cap,part=vals.T
 peer=(br+ex+vw+strong)/4
 fast=(op+to+rec+win)/4
 carry=(days+td+pm+tp)/4
 ridge=(op+pm+days)/3
 tree=(to+tp+td)/3
 vote=np.column_stack((ridge,tree,rec,win,low))
 mix=vote.mean(1);dev=vote.std(1)
 leadscore=(pulse+lead+money+peer+part)/5
 support=(vw+br+peer+low+1-away)/5
 cool=(1-risk+1-pulse+low+cap+1-away)/5
 value=np.column_stack((form,op,pm,days,ridge,to,tp,td,tree,rec,win,low,fast,carry,(2*fast+carry+leadscore)/4,mix,(mix+low+1-risk)/3,(form+2*mix)/3,vote.min(1),leadscore,support,cool,np.median(vote,axis=1),mix-.60*dev))
 n=len(ix)
 order=np.argsort(-vote,axis=0,kind='stable')
 place=np.argsort(order,axis=0,kind='stable')+1
 top=(place<=np.ceil(.2*n)).sum(1)
 half=(place<=np.ceil(.5*n)).sum(1)
 # The ordinal votes are for each day's candidate set, not the whole exchange.
 ok=np.column_stack([np.ones(n,bool),top>=3,half>=4,(op>=.5)&(pm>=.5),(source[:,0]>0)&(source[:,3]>0),source[:,7]>source[:,8],money>=.5,(field('secBreadth')>=.50)&(field('secExcess')>=0),field('confirm')>0,(ridge>=.5)&(peer>=.5)])
 assert value.shape==(n,len(methods)) and ok.shape==(n,len(filters)) and np.isfinite(value).all()
 return value,ok,np.column_stack((vote,form,peer,top,half))
def pool(ix,ids,cash,m,p):
 mask=(ids[ix,3]>>(4*m))&15
 return ix[((mask&1>0) if p<2 else (mask>0))&(cash[ix]>=[1200,12000 if m==0 else 3000,2000,6000][p])]
def main(snap):
 t=time.time();data=state(snap);ids,f,cash,v,x,bar,env=data
 bounds=np.searchsorted(ids[:,0],np.arange(T+1))
 for m in range(3):
  win=np.full((T,len(pools),len(methods),len(filters)),-1,'i')
  count=np.zeros((T,len(pools)),int)
  for d in range(qs[0],T):
   j=np.arange(bounds[d],bounds[d+1])
   for p in range(len(pools)):
    ix=pool(j,ids,cash,m,p);count[d,p]=len(ix)
    if not len(ix):continue
    val,ok,_=scores(m,ix,data)
    win[d,p]=np.where(ok.any(axis=0)[None,:],ix[np.argmax(np.where(ok[:,None,:],val[:,:,None],-np.inf),axis=0)],-1)
  np.savez(work/f'{snap}-{m}.npz',ids=ids,win=win,count=count,climate=climate(env),env=env)
  print(snap,names[m],count[start:].sum(0),round(time.time()-t,2),flush=True)
if __name__=='__main__':
 for name in sys.argv[1:]:main(name)
