"""Build dated, reproducible stock books. All cutoffs exclude the current session."""
from quality import *
from functools import lru_cache
from scipy.stats import rankdata
ranks=['原预测','同业联动','延迟收益','两时点较弱收益','两时点获利','原预测与延迟各半','同业与延迟各半','三项综合','风险调整']
guards=['不筛首名','延迟分不低于过去20分位','延迟分不低于过去40分位','较弱收益分不低于过去20分位','较弱收益分不低于过去40分位','亏损风险不高于过去80分位','时点敏感度不高于过去80分位','时点敏感度不高于过去60分位','盈利分不低于过去20分位','延迟与较弱收益的当日排名都在前半','剔除当日亏损风险最高的约两成','延迟分≥过去20分位且时点敏感度≤过去80分位']
climates=['上涨≥55%且均涨<1.25%','上涨≥55%且均涨<2%','沪深300昨收在20日均线之上且上涨≥45%','上涨≥60%且均涨<1.25%']
floors=[1200,2000,3000]
settings=list(itertools.product([0,1],floors,range(4)))
nr=len(ranks);ng=len(guards)
def book(p,f,e,r=0,g=0):return (settings.index((p,f,e))*nr+r)*ng+g
def unpack(i):
 a,t=divmod(int(i),nr*ng)
 return (*settings[a],*divmod(t,ng))
def effective(m,f):return {1200:1200,2000:8000,3000:12000}[f] if m==0 else f
def anchors(m):
 return book(0,1200,0),[book(0,1200,3),book(1,2000,2,1),book(0,2000,1)][m]
def clock(m):
 return np.array([[0,-1,-1,0],[1,0,0,0],[1,42,42,0],[1,186,186,0],[3,42,186,0],
  [[0,0,38,0],[3,42,189,0],[1,190,190,0]][m]],np.int32)
def descriptions(m):
 return ['按预测择期','次日09:30','次日14:30','第4日14:30','收盘盈利则第4日14:30，否则次日14:30',
  ['按预测天数，次早09:30，其余14:10','收盘盈利则第4日14:45，否则次日14:30','第4日14:50'][m]]
def info(m,cfg):
 i,r,s=cfg
 if i<0:return dict(description='本季暂停开仓',weight=0.)
 p,f,e,a,g=unpack(i);f=effective(m,f)
 out=dict(pattern=old.sets[p] if p else old.styles[m],liquidity=f,climate=climates[e],rank=ranks[a],guard=guards[g],exit=descriptions(m)[r],weight=float(weights[s]))
 out['description']=' · '.join([out['pattern'],out['climate'],'首根≥'+str(f)+'万元' if f else '无附加金额限制',out['rank'],out['guard'],out['exit'],'预算'+format(out['weight'],'.0%')])
 return out
def snapshot():
 br,avg,_,ma=np.load(old.out/'state.npz')['env'][:,0,:4].T
 return np.array([(br>=.55)&(avg<.0125),(br>=.55)&(avg<.02),(ma>0)&(br>=.45),(br>=.60)&(avg<.0125)])
def screen(scores):
 # [session, ranker, five forecasts]. Compare only to the same ranker's preceding, eligible first picks.
 q=np.full_like(scores,-1.)
 for d in range(qs[0],T):
  past=scores[max(qs[0],d-120):d]
  count=np.isfinite(past).sum(axis=0)
  q[d]=np.divide((past<=scores[d]).sum(axis=0),count,out=q[d],where=(count>=20)&np.isfinite(scores[d]))
 a,b,c,f,t=q.transpose(2,0,1)
 cut=np.stack([a>=-1,a>=.2,a>=.4,b>=.2,b>=.4,(c>=0)&(c<=.8),(t>=0)&(t<=.8),(t>=0)&(t<=.6),f>=.2,a>=-1,a>=-1,(a>=.2)&(t>=0)&(t<=.8)],axis=2)
 return q,cut
def generate(m):
 rows,ids,prevscores,cap,cash=old.scores(m)
 quality=np.load(work/'quality.npz');np.testing.assert_array_equal(rows,quality['rows'])
 x=quality['x'].astype('d')
 edge=np.searchsorted(ids[:,0],np.arange(T+1))
 env=snapshot()
 picks=np.full((len(settings)*nr*ng,T),-1,np.int32)
 for p,f in itertools.product([0,1],floors):
  win=np.full((T,nr),-1,np.int32);raw=np.full((T,nr,5),np.nan)
  count=np.zeros(T,np.int32);pos=np.zeros((T,nr,7),float)
  for d in range(qs[0],T):
   l,h=edge[d:d+2];flag=(ids[l:h,3]>>(4*m))&15
   ix=np.flatnonzero(flag if p else flag&1)+l
   ix=ix[cash[ix]>=effective(m,f)/10000.]
   n=count[d]=len(ix)
   if not n:continue
   score=np.column_stack([prevscores[ix,0],prevscores[ix,3],x[ix]])
   assert np.isfinite(score).all()
   # High rank = better, except predicted loss and sensitivity where high rank means more risk.
   u=rankdata(score,axis=0,method='average')/n
   v,h0,late,weak,loss,gain,sens=u.T
   vals=np.column_stack([v,h0,late,weak,gain,v+late,h0+late,v+h0+late,v+h0+late+weak-loss-sens])
   w=np.argmax(vals,axis=0)
   win[d]=rows[ix[w]];raw[d]=x[ix[w]];pos[d]=u[w]
  q,ok=screen(raw)
  ok[:,:,9]=(pos[:,:,2]>.5)&(pos[:,:,3]>.5)
  # Worst fifth rounded down, so a singleton always passes.
  ok[:,:,10]=(pos[:,:,4]*count[:,None]<=count[:,None]-(count[:,None]//5)+1.e-8)
  for e in range(len(climates)):
   i=book(p,f,e)
   picks[i:i+nr*ng]=np.where(ok&env[e,:,None,None],win[:,:,None],-1).reshape(T,-1).T
  np.savez(work/(names[m]+f'-trace-{p}-{f}.npz'),win=win,count=count,q=q,raw=raw,pos=pos,ok=ok)
 a,b=anchors(m)
 assert np.array_equal(picks[a],old.pickdata(m)[0][old.keyindex(0)])
 ref=old.get(prev.engine/(names[m]+'-clock.json'))['raw']['rule']
 assert np.array_equal(picks[b],old.variant(m)[1][0][ref[0]])
 assert (market_inputs()[-1][picks[picks>=0]]>=0).all()
 assert (market_inputs()[0][picks[picks>=0],0]==np.broadcast_to(np.arange(T),picks.shape)[picks>=0]).all()
 np.save(work/(names[m]+'-book'),picks)
 print(names[m],picks.shape,np.unique(picks[:,start:],axis=0).shape,flush=True)
def corpus(m):
 picks=np.load(work/(names[m]+'-book.npy'))
 return (picks,*market_inputs()[:-2],weights,market_inputs()[-1],clock(m),*prev.closing())
if __name__=='__main__':
 for m in range(3):generate(m)
