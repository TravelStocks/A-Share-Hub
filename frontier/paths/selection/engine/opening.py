"""Quarterly 09:35 selection models. Every target uses actual outcomes strictly before prediction."""
import sys,time,os,json
from pathlib import Path
lab=Path(__file__).resolve().parent
sys.path.insert(0,str(lab.parent/'round8'))
from sim8 import *
sys.path.insert(0,str(ROOT/'ml'))
import lightgbm as lgb
build=lab/'build';release=lab/'release'
for folder in [build,release]:folder.mkdir(exist_ok=True)
def get(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def source():
 allrows,allids=select()
 keep=allids[:,1]==0;rows=allrows[keep];ids=allids[keep]
 raw=read()[2][rows]
 extra=np.load(build8/'memory.npz')
 assert np.array_equal(extra['rows'][keep],rows)
 x=np.column_stack([raw,extra['x'][keep]]).astype('f')
 label=np.load(build8/'outcomes.npy')[keep]
 score=np.load(build8/'predictions.npy')[keep].astype(float)
 assert len(ids)==len(x)==len(label)==201583
 return rows,ids,x,label,score
def dataset():
 rows,ids,x,y,pred=source();d=ids[:,0]
 active=(d>=qs[0]);valid=np.isfinite(y).all((1,2))
 # Costed P&L labels at four different holding periods, haircuts for downside, relative to the concurrent opportunity set.
 both=y[:,0]*.55+y[:,1]*.45
 before=both.astype(float)@np.array([.30,.35,.23,.12])
 center=np.bincount(d[valid],weights=before[valid],minlength=T)/np.maximum(1,np.bincount(d[valid],minlength=T))
 target=before-center[d]-.12*np.maximum(-.03-before,0)
 return rows,ids,x,y,pred,valid,target
def fit(group):
 rows,ids,x,y,pred,valid,target=dataset();d=ids[:,0];flags=ids[:,3]
 cols=get(build8/'training.json')['features']
 for name in ['capital','peer']:
  if group=='both' or group=='style' or group=='rank' or group==name:
   z=np.load(build/(name+'.npz'))
   assert np.array_equal(z['rows'],rows)
   x=np.column_stack([x,z['x']]);cols=cols+z['names'].tolist()
 assert not np.isinf(x).any() and x.shape[1]==len(cols)
 scope=[];model_score=np.full((len(rows),3),np.nan,dtype='f')
 imp=np.zeros((3,x.shape[1]))
 mcount=3 if group=='style' else 1
 starttime=time.time()
 for first,end in zip(qs[:-1],qs[1:]):
  train=(d>=max(0,first-500))&(d<first-7)&valid
  test=(d>=first)&(d<end)
  assert d[train].max()+7<first
  sizes=[]
  for m in range(mcount):
   same=(flags&(15<<(m*4)))>0
   subset=train&same if mcount>1 else train
   live=test&same if mcount>1 else test
   n=np.maximum(1,np.bincount(d[subset],minlength=T))
   wt=np.exp(-.0018*(first-d[subset]))/np.sqrt(np.maximum(10,n[d[subset]]))
   wt/=wt.mean()
   sizes.append(int(subset.sum()))
   t=target[subset].copy()
   if mcount>1:
    # The same date has the same realized center; this removes the style day's mean as well.
    t-=np.bincount(d[subset],weights=t,minlength=T)[d[subset]]/n[d[subset]]
   if group=='rank':
    # Within-day percentile target. Exact ties share a rank.
    t=pd.Series(t).groupby(d[subset]).rank(method='average',pct=True).values-.5
   mdata=lgb.Dataset(x[subset],label=t,weight=wt)
   options=dict(objective='regression',num_leaves=13,min_data_in_leaf=90 if mcount>1 else 185,max_bin=63,learning_rate=.052,num_threads=4,max_depth=5,bagging_freq=5,feature_fraction=1.,bagging_fraction=.85,lambda_l2=12,seed=9301,verbosity=-1,deterministic=True,force_col_wise=True)
   model=lgb.train(options,mdata,num_boost_round=72)
   z=model.predict(x[live],num_threads=4)
   if mcount==1:model_score[live]=z[:,None]
   else:model_score[live,m]=z
   imp[m]+=model.feature_importance('gain')
   assert np.isfinite(z).all()
   del model,mdata
  scope.append(dict(start=asday(first),end=asday(end-1),firstTrain=asday(d[train].min()),lastTrain=asday(d[train].max()),lastLabel=asday(d[train].max()+7),n=sizes,scored=int(test.sum())))
  if first==qs[0] or first==qs[-2]:print(group,asday(first),sizes,round(time.time()-starttime,1),flush=True)
 for m in range(3):
  hit=(flags&(15<<(m*4)))>0
  assert np.isfinite(model_score[(d>=qs[0])&hit,m]).all()
 np.save(build/(group+'-scores'),model_score)
 write(build/(group+'-train.json'),dict(group=group,scope=scope,features=cols,importance=imp.tolist(),candidates=len(rows),complete=int(valid.sum())))
if __name__=='__main__':
 for model in sys.argv[1:] or ['base','capital','peer','both','style','rank']:fit(model)
