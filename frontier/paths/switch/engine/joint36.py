"""Simultaneous bands across all fixed group choices and both benchmarks."""
from export36 import *
import csv
def effect(x,y):
 return np.asarray(x,dtype=float)-np.asarray(y,dtype=float)
def intervals(d):
 rng=np.random.default_rng(36123)
 out=[]
 for b in (2,4,8,13):
  totals=np.vstack([np.roll(d,-i,axis=0) for i in range(b)]).reshape(b,156,-1).sum(0)
  draws=[]
  for z in range(20):
   index=rng.integers(0,len(d),(500,(len(d)+b-1)//b))
   row=totals[index].sum(1)
   for r in range(len(d)-(index.shape[1]-1)*b,b):row-=d[(index[:,-1]+r)%len(d)]
   draws.append(row/len(d))
  samples=np.vstack(draws);diff=d.mean(0);se=samples.std(0,ddof=1)
  z=np.abs(samples-diff)/np.where(se>1.e-12,se,np.inf)
  q=float(np.quantile(z.max(1),.95))
  bounds=np.column_stack((diff-q*se,diff+q*se))
  out.append(dict(block=b,critical=q,above=int((bounds[:,0]>1e-12).sum()),bounds=bounds.tolist(),valid=int((se>1e-12).sum())))
 return out
def diagnostic():
 joint=dict(models={},tests=[],bands=[],criteria=['自选相对固定原股','自选相对同刻原股'])
 data=[];shocks=[];records=[]
 for m,who in enumerate(names):
  p=pub/f'{who}.json'
  while not p.exists():time.sleep(2)
  time.sleep(2)
  book=get(p);a=book['accounts']
  opt=joint['models'][who]=dict(hits=[],profiles={})
  sel=np.load(work/f'sel{m}.npy',mmap_mode='r');rows=np.load(work/'rows.npy',mmap_mode='r')
  # Trailing and front sample high-scoring parameter equivalence, using the entire nomination path.
  for phase in ['front','full']:
   matches=get(work/f'hits{m}-{phase}.json')
   paths={}
   for j,x in enumerate(matches):
    plan=x['train']['plan']
    v=sel[plan[10],start:].copy();seq=rows[v,1:3].copy();seq[v<0]=-1
    k=(seq.tobytes(),tuple(plan[3:9]));paths.setdefault(k,len(paths)+1)
    opt['hits'].append(dict(phase=phase,no=j+1,path=paths[k],plan=plan,base=x['train']['base'],later=x['hold']['base'] if phase=='front' else None,worst=min(y[0] for y in x['train']['stress'])))
  for tag,v in a.items():
   r=v['switches'];chosen=np.array(v['weekly'])[:,0]
   np.testing.assert_allclose(chosen,r[0]['weekly'],atol=1.e-12)
   np.testing.assert_allclose(v['scenario'][0],r[0]['stats'],atol=1.e-12)
   assert not np.any(r[-1]['weekly'])
   for h,x in enumerate(r):
    records.append([people[m],labels36[tag],variants[h],x['signals'],x['swaps'],x['entries'],*x['stats']])
    assert abs(np.mean(x['weekly'])-x['stats'][0])<1e-11
   if tag not in presets:continue
   group=kinds36[tag];mode=int(tag[-1]);base=a[f'g0m{mode}']
   common=effect(chosen,np.array(base['weekly'])[:,0])
   disp=effect(chosen,r[1]['weekly'])
   direct=effect(r[1]['weekly'],np.array(base['weekly'])[:,0])
   np.testing.assert_allclose(common,disp+direct,atol=1e-12)
   profile=opt['profiles'][tag]=dict(full=float(common.mean()),switch=float(disp.mean()),filter=float(direct.mean()),slices=[float(u.mean()) for u in np.split(common,3)],idx=[])
   if group==0:
    np.testing.assert_array_equal(disp,0)
    old=get(prior/'build/view'/f'{who}.json')['db']['models'][who][f'g2m{mode}']['weekly']
    np.testing.assert_allclose(old,v['weekly'],atol=1e-11)
    continue
   for t,u in enumerate([common,disp]):
    profile['idx'].append(len(data));data.append(u);joint['tests'].append([who,tag,t])
  print(who,len(opt['hits']),len(data),flush=True)
 assert len(data)==180
 joint['bands']=intervals(np.stack(data,axis=1))
 print([(b['block'],b['above'],b['valid']) for b in joint['bands']],flush=True)
 save(pub/'joint.json',joint)
 with (pub/'decisions.csv').open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f);writer.writerow(['风格','策略','替代决策','信号','改买','开仓','周均净收益','周均回撤','最大回撤','累计收益','平仓','最差周回撤','末52周周均','末52周回撤']);writer.writerows(records)
if __name__=='__main__':diagnostic()
