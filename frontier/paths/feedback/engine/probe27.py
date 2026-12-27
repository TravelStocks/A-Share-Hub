"""Sensitivity of the 15-minute recovery seen in the historical search. All variants are post hoc."""
from search27 import *
from export26 import table
from compare27 import metricTitles
import hashlib
def hashed(sim):
 return hashlib.sha256(np.asarray(sim[4],dtype='<f8').tobytes()).hexdigest()
def hit(z):return z[0]>=.018 and z[1]>=-.03
def diagnose(m,p,ex):
 end=T;st=bars();br=market()[:,:,0]
 reference=[3,0,21,2,6,5,90,3,300]
 z=plan27(m,reference)
 base=sim27(z,p,ex,detail=True)
 original=hashed(base)
 # Each case changes only one detail of the reference plan. All declarations retained incl failures.
 rows=[];summary=[]
 def assess(label,q,plan,note):
  sim=[sim27(plan,q,ex,k,kind==0) for kind,k in enumerate(scenes.values())]
  vec=[metrics26(t) for t in sim]
  ss=hashed(sim[0])
  if label=='对照' or note=='15 分钟': assert ss==original
  summary.append(dict(category=label,setting=note,metrics=vec,plan=plan[start].tolist(),same=bool(ss==original),hash=ss,pass12=sum(hit(t) for t in vec)))
  for c,t in zip(scLabels,vec):rows.append([people[m],label,note,int(ss==original),c,*t])
 assess('对照',p,z,'昨日封板均涨幅较 15 分钟前提高')
 old=st[:,:,1];n=st[:,:,0,4]
 def changegate(label,note,mask):
  q=list(p);q[4]=mask[:,:,None]
  plan=z.copy();plan[:,2]=0
  assess(label,q,plan,note)
 def compare(lag=3,group=1,level=.45,margin=0.):
  v=st[:,:,group];check=(br>=level)&(v[:,:,0]>=(2 if group==3 else 5))
  test=np.zeros_like(check)
  test[:,lag:]=check[:,lag:]&(v[:,lag:,1]>v[:,:-lag,1]+margin)&(n[:,lag:]>=n[:,:-lag])
  if lag==3 and group==1 and level==.45 and margin==0.:np.testing.assert_array_equal(test,p[4][:,:,21])
  return test
 for lag in range(1,6):changegate('回看距离',f'{lag*5} 分钟',compare(lag=lag))
 for g in [0,2,3,4]:changegate('分组替换',groups27[g],compare(group=g))
 for level in [.35,.40,.425,.475,.5,.55,.6]:changegate('上涨比例下限',f'{level*100:g}%',compare(level=level))
 for d in [-10,-5,5,10,20]:changegate('均涨幅改善门槛',f'{d:+d} 基点',compare(margin=d/10000.))
 for budget in [20,30,40,50,60,70,80,85,95]:
  plan=z.copy();plan[:,6]=budget;assess('单笔预算',p,plan,f'{budget}%')
 for label,index,values in [('分歧扣分',1,[1,2,4,7,9]),('最多持股',7,[1,2]),('周内停买',8,[200,250,350,400]),('退出',4,[0,1,3,7,9])]:
  for val in values:
   plan=z.copy();plan[:,index]=val
   note={1:lambda:str(multipliers[val]),7:lambda:str(val)+' 只',8:lambda:f'{val/100:g}%',4:lambda:styles[val]}[index]()
   assess(label,p,plan,note)
 # Remove entry signals on the market outage without removing the day or altering exits.
 mask=p[4][:,:,21].copy();d=int(ds.searchsorted('2024-09-27'));assert date(d)=='2024-09-27'
 mask[d]=False;changegate('行情缺段','9 月 27 日停止新买',mask)
 mask=(p[4][:,:,21]&(st[:,:,0,0]>=.9*st[:,0:1,0,0]));changegate('行情缺段','有效股少于首根九成则不买',mask)
 # Compare against unchanged selection through the first 104 weeks. This interval is not blind.
 a=sim27(z,p,ex,lo=start,hi=anchor);b=sim27(z,p,ex,lo=anchor,hi=T)
 assert np.allclose(a[1],base[1][:104])
 years=[dict(first=i+1,last=i+52,ret=float(base[1][i:i+52].mean()),dd=float(base[2][i:i+52].mean())) for i in (0,52,104)]
 info=dict(rows=summary,early=metrics26(a),restart=metrics26(b),segments=years)
 print(names[m],len(summary),[u['pass12'] for u in summary[:6]],'peak',max(u['metrics'][0][0] for u in summary),flush=True)
 return info,rows
def winners(m,p,ex):
 who=names[m]
 examples=[]
 for t in [anchor,T]:
  ans=get(work/f'sweep{m}-{t}.json')
  if ans['hits']==0:examples.append([]);continue
  source=get(work/f'hit{m}-{t}.json')
  assert len(source)==ans['hits']
  rows=[]
  for u in source:
   z=plan27(m,u['plan'])
   sim=sim27(z,p,ex,detail=True,hi=t)
   stats=metrics26(sim)
   np.testing.assert_allclose(stats[:6],np.array(u['train'][0])[[0,1,2,5,3,7]],atol=1e-10)
   if t<T:full=u['hold']
   else:full=[metrics26(sim27(z,p,ex,k)) for k in scenes.values()]
   rows.append(dict(plan=u['plan'],training=stats,digest=hashed(sim),test=full,qualify=sum(hit(a) for a in full)))
  examples.append(rows)
  print(who,t,len(rows),len({a['digest'] for a in rows}),sum(hit(a['test'][0]) for a in rows),max(x['qualify'] for x in rows),flush=True)
 return examples
if __name__=='__main__':
 s=execution();ex=extra()
 out=dict(models={})
 rows=[['系统','改变条件','参数','交易与对照相同','成交情境',*metricTitles]]
 cuts=[['系统','筛选区间','核对区间','组号','交易路径','时点','分歧扣分','环境','计划卖出','续持条件','最长日数','预算百分比','最多持有','周停买基点','筛选周均','筛选回撤','检验情境',*metricTitles]]
 for m,who in enumerate(names):
  p,_=get27(m,s)
  extra0,logs=diagnose(m,p,ex);rows.extend(logs)
  a,b=winners(m,p,ex);out['models'][who]=dict(**extra0,trainHits=a,fullHits=b)
  for seq,source,target in [(a,'前104周','后52周'),(b,'全期','全期')]:
   paths={}
   for i,v in enumerate(seq):
    credit=paths.setdefault(v['digest'],len(paths)+1)
    tm,rank,g,sale,r,h,size,lim,stop=v['plan']
    for j,data in enumerate(v['test']):
     cuts.append([people[m],source,target,i+1,credit,timing[tm],multipliers[rank],labels[g],exits[sale],styles[r],h,size,lim,stop,*v['training'][:2],scLabels[j],*data])
  del p;gc.collect()
 save(pub/'probe.json',out)
 table(pub/'sensitivity.csv',rows)
 table(pub/'qualifiers.csv',cuts)
