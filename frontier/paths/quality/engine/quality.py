"""Ex ante quality estimates. The 09:35 input never contains a later bar of the same session."""
from pathlib import Path
import sys,itertools,json,time
here11=Path(__file__).resolve().parent
sys.path.insert(0,str(here11.parent/'round10'))
import timing as prev
from engine import old,simulate,batch,stats,metrics,np,pd,weights,market_inputs,qs,ds,start,T,asday,stamp,names,codes,kinds
work=here11/'build'
dest=here11/'release'
for p in (work,dest):p.mkdir(exist_ok=True)
def save(p,x):
 p.write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,default=lambda z:z.item(),separators=(',',':')),encoding='utf8')
def train():
 tic=time.time()
 rows,ids,base,y,_=old.source()
 cols=old.get(old.build8/'training.json')['features']
 for part in ['capital','peer']:
  z=np.load(old.build/(part+'.npz'))
  np.testing.assert_array_equal(z['rows'],rows)
  base=np.column_stack([base,z['x']]);cols+=z['names'].tolist()
 assert base.shape[1]==len(cols) and not np.isinf(base).any()
 d=ids[:,0]
 good=np.isfinite(y).all((1,2))
 # Label only. Equal clock comparison, not an oracle choice of the best future horizon.
 z=np.tensordot(y,[.30,.35,.23,.12],axes=(2,0))
 weak=z.min(axis=1);quick=z[:,0];late=z[:,1]
 samples=np.maximum(1,np.bincount(d[good],minlength=T))
 def relative(t):
  return t-np.bincount(d[good],weights=t[good],minlength=T)[d]/samples[d]
 targets=[relative(late),relative(weak), (weak<-.02).astype(float), (weak>.015).astype(float), (np.abs(quick-late)>.015).astype(float)]
 outputs=np.full((len(d),len(targets)),np.nan,np.float32)
 info=[]
 for a,b in zip(qs[:-1],qs[1:]):
  past=(d>=max(a-500,0))&(d<a-7)&good
  live=(d>=a)&(d<b)
  assert d[past].max()+7<a and d[live].min()>=a
  w=np.exp(-.0015*(a-d[past]))/np.sqrt(np.maximum(10,samples[d[past]]))
  w/=w.mean()
  for k,y0 in enumerate(targets):
   opts=dict(objective='binary' if k>=2 else 'regression',num_leaves=12,min_data_in_leaf=200,max_bin=63,
      learning_rate=.055,num_threads=4,max_depth=5,bagging_freq=4,feature_fraction=.88,bagging_fraction=.83,
      lambda_l2=14,seed=1133+k,verbosity=-1,deterministic=True,force_col_wise=True)
   hist=old.lgb.Dataset(base[past],label=y0[past],weight=w)
   m=old.lgb.train(opts,hist,num_boost_round=60)
   outputs[live,k]=m.predict(base[live],num_threads=4)
   del m,hist
  info.append(dict(start=asday(a),end=asday(b-1),firstTrain=asday(d[past].min()),lastTrain=asday(d[past].max()),lastLabel=asday(d[past].max()+7),train=int(past.sum()),live=int(live.sum())))
  print(info[-1],round(time.time()-tic,2),flush=True)
 assert np.isfinite(outputs[d>=qs[0]]).all()
 np.savez(work/'quality.npz',rows=rows,x=outputs)
 save(dest/'training.json',dict(n=len(d),targets=['late','weak','loss','gain','sensitive'],features=cols,quarters=info,complete=int(good.sum())))
if __name__=='__main__':train()
