"""Use only the first 104 weeks to choose parameters. Rebuild the final year without inherited holdings."""
from research26 import *
def prices(plan,history,n=13,target=.025):
 reference=np.asarray(history)
 assert reference.shape==(5,156)
 new=[]
 for i in range(104,156):
  loss=max(.005,float(-reference[:,i-n:i].mean(1).min()))
  new.append(int(np.clip(np.floor((plan[6]*target/loss+1.e-8)/5)*5,10,plan[6])))
 return new
def exp(m,p,ex,plan):
 tag=np.array(plan,'i')
 sm=[replay(m,p,ex,tag,k,False,hi=anchor) for k in primary]
 hist=[replay(m,p,ex,tag,k,False) for k in primary]
 bt=[metrics26(t) for t in sm]
 for a,b in zip(sm,hist):
  for i in (1,2):np.testing.assert_allclose(a[i],b[i][:104],atol=1.e-12)
 risk=np.array([v[2] for v in hist])
 xx=prices(plan,risk)
 for t in [104,118,129,155]:
  mod=risk.copy();mod[:,t:]=-.7
  assert prices(plan,mod)[:t-103]==xx[:t-103]
 sets=[]
 for size in [[plan[6]]*52,[int(plan[6]//10*5)]*52,xx]:
  grid=np.tile(tag,(T,1)).astype('i')
  grid[anchor:,6]=np.array(size)[weeks[anchor:]-weeks[anchor]]
  ss=[replay(m,p,ex,grid,k,False,lo=anchor) for k in scenes.values()]
  sets.append(dict(size=size,metrics=[metrics26(x)[:6] for x in ss],weekly=np.column_stack(ss[0][1:3]).tolist()))
 return dict(plan=plan,train=[a[:6] for a in bt],variants=sets)
def main():
 s=execution();ex=extra()
 tests=dict(models={},methods=['原仓位','约一半仓位','过去 13 周校准'],cases=list(scenes))
 for m,who in enumerate(names):
  p=getpack(m,s);r=get(work/f'search{m}-{anchor}.json')
  if r['hit'] and not (work/f'qualified{m}.npz').exists():
   search(m,p,ex,baseline(m)[0],anchor)
   assert get(work/f'search{m}-{anchor}.json')==r
  planned={}
  def record(plan):
   if tuple(plan) not in planned:planned[tuple(plan)]=exp(m,p,ex,plan)
   return planned[tuple(plan)]
  leaders={}
  for tag in ['highest','lowest','robust']:
   row=record(r[tag]['plan'])
   np.testing.assert_allclose(row['variants'][0]['metrics'],np.asarray(r[tag]['validation'])[:,:6],atol=1e-10)
   leaders[tag]=row
  allgood=[]
  if r['hit']:
   src=np.load(work/f'qualified{m}.npz')
   for choice,training in zip(src['plans'],src['train']):
    row=record(choice.tolist())
    np.testing.assert_allclose(row['train'][0],training[[0,1,2,5,3,7]],atol=1.e-10)
    allgood.append(row)
  assert len(allgood)==r['hit']
  def ok(u):return u[0]>=.018 and u[1]>=-.03
  both5=[i for i,a in enumerate(allgood) if all(ok(u) for u in a['train'])]
  print(who,'training hits',r['hit'],'unique',len(set(tuple(x['plan']) for x in allgood)),'five',both5,flush=True)
  splits=[]
  for n in range(3):
   v=[a['variants'][n]['metrics'] for a in allgood]
   base=[a[0] for a in v]
   vv=leaders['highest']['variants'][n]['metrics'][0]
   z=dict(hits=sum(ok(u) for u in base),five=sum(all(ok(b) for b in a[:5]) for a in v),
     preserved=sum(all(ok(b) for b in v[i][:5]) for i in both5),ddOK=sum(u[1]>=-.03 for u in base),
     positive=sum(u[0]>0 for u in base),median=float(np.median([u[0] for u in base])) if base else None)
   print(n,who,np.round(np.array(vv)[:2]*100,3),z,flush=True)
   splits.append(z)
  tests['models'][who]=dict(leaders=leaders,all=allgood,counts=splits,strong=both5)
  del p;gc.collect()
 save(pub/'freeze.json',tests)
 with (pub/'freeze.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f)
  w.writerow(['系统','组别或序号','择时','分歧扣分','市场条件','卖出时点','续持规则','最长日数','入场仓位%','持仓上限','停买基点','前104周周均','前104周周均回撤','前104周五情境全达标','仓位控制','情境','后52周周均','后52周周均回撤','后52周最大回撤','后52周累计','清仓数','最差周内回撤'])
  for m,who in enumerate(names):
   x=tests['models'][who]
   for tag,row in list(zip(['基准优先','五情境优先','兼顾分段'],x['leaders'].values()))+list(enumerate(x['all'],1)):
    t,r,c,b,rule,h,sz,mx,stop=row['plan']
    base=[people[m],tag,timing[t],multipliers[r],rules20[m] if c==3 else gates20[c],exits[b],styles[rule],h,sz,mx,stop,*row['train'][0][:2],int(all(ok(u) for u in row['train']))]
    for a,v in zip(tests['methods'],row['variants']):
     for scene,metrics in zip(scLabels,v['metrics']):w.writerow(base+[a,scene,*metrics])
if __name__=='__main__':main()
