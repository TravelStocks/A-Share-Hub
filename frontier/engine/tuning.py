from engine import *
from itertools import product
import time,json,hashlib
out=Path('results');out.mkdir(exist_ok=True)
keys=['moon','bibabu','laiqu']
base=[
 [1,10,0,.033,.06,2,.12,.30,.025,40,0,.04],
 [7,12,2,.035,.07,2,.10,.20,.025,44,1,.04],
 [3,9,1,.035,.075,3,.20,.35,.03,41,0,.04]]
exits=[[.025,.05,1,0.],[.035,.08,2,.025],[.048,.12,3,.045],[.04,.15,5,.04],[.06,.18,7,.06]]
def tune(m):
 # No holdout values are requested by this module.
 rows=[];seen=set()
 def evaluate(p,stage):
  p=tuple(p)
  if p in seen:return
  seen.add(p)
  a=run(m,p,*train)[0];b=run(m,p,*valid)[0]
  scoreA=utility(a);scoreB=utility(b)
  obj=.55*min(scoreA,scoreB)+.225*(scoreA+scoreB)
  rows.append([stage,obj,scoreA,scoreB,*p,*a,*b])
 def utility(a):
  _,ret,dd,worst,mdd,total,count,win,loss,sd,exposure,denied,blocked,openp,best=a
  return ret+.11*dd+.016*mdd-.045*sd-.28*max(0,-.04-dd)-.003*max(0.,1-count/30)-.04*max(0.,-worst-.08)-.25*max(0.,-mdd-.16)
 def frame():
  return pd.DataFrame(rows,columns=['stage','score','trainScore','validScore']+params+['train_'+k for k in names]+['valid_'+k for k in names])
 def finalists(num,signature):
  df=frame();ok=df[(df.train_count>=22)&(df.valid_count>=22)&(df.train_dd>=-.04)&(df.valid_dd>=-.04)]
  ok=ok.sort_values('score',ascending=False,kind='stable').drop_duplicates(signature)
  print(m,'n',len(rows),'available',len(ok),'top',ok[['score','train_ret','valid_ret']].head(1).round(6).values,flush=True)
  return ok.head(num)[params].to_numpy().tolist()
 evaluate(base[m],0)
 for mask,top,market,confirm,e in product(([1,2,3,4,5,6,7] if m!=2 else [1,2,3,5,6,7]),[9,24],range(6),[0,1,2,3,4],[0,1,2,3,4]):
  sl,tp,h,tr=exits[e]
  evaluate([mask,top,market,sl,tp,h,.20,.50,tr,[40,44,41][m],confirm,.04],1)
 for p in finalists(22,['mask','market','confirm']):
  for top,hold,stop,last,tr in product([6,16,32],[1,2,4,6],[.023,.04,.055],[[11,23,40],[11,23,44],[22,35,41]][m],[.02,.04]):
   q=p.copy();q[1]=top;q[3]=stop;q[5]=hold;q[9]=last;q[8]=tr
   evaluate(q,2)
 for p in finalists(24,['mask','top','market','confirm','hold']):
  for target,brake,w,g in product([.04,.075,.12,.20],[.022,.035,.04],[.12,.2,.28,.35],[.35,.6,.8]):
   q=p.copy();q[4]=target;q[6]=w;q[7]=g;q[11]=brake
   evaluate(q,3)
 for p in finalists(15,['mask','top','market','confirm','hold']):
  for market,confirm,cap,holding in product([p[2],6,7,8,9],[p[10],5,6,7],[.2,.28,.35],[1,2,3,5]):
   q=p.copy();q[2]=market;q[10]=confirm;q[6]=cap;q[5]=holding
   evaluate(q,4)
 for p in finalists(12,['mask','top','market','confirm','hold']):
  for sl,tp,brk,tr,w in product([.02,.035,.05],[.04,.07,.11,.15],[.025,.04],[0.,.025,.05],[.2,.35]):
   q=p.copy();q[3]=sl;q[4]=tp;q[11]=brk;q[8]=tr;q[6]=w
   evaluate(q,5)
 p=finalists(1,['mask'])[0]
 df=frame();df.to_csv(out/(keys[m]+'-trials.csv'),index=False,float_format='%.10g')
 return dict(params=p,n=len(rows),file_sha256=hashlib.sha256((out/(keys[m]+'-trials.csv')).read_bytes()).hexdigest())
if __name__=='__main__':
 t=time.time()
 result={}
 for m,key in enumerate(keys):
  print('default',key,run(m,base[m],*train)[0],flush=True)
  result[key]=tune(m)
  print(key,result[key],'elapsed',time.time()-t,flush=True)
 (out/'frozen.json').write_text(json.dumps(result,indent=2))
