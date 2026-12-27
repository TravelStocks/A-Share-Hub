from select35 import *
import gc
groups35=['昨日成交额','按样本估计','按日期估计','混合估计与择时','逐季重选','全期事后']
def label32():
 presets={}
 for g,word in enumerate(groups35[:4]):
  for k,title in enumerate(modes):presets[f'g{g}m{k}']=word+' · '+title
 live=dict(aggressive='逐季 · 训练期收益领先',balanced='逐季 · 分段与回撤综合',robust='逐季 · 成交压力与集中度')
 live.update({f'walk{i}':'逐季 · '+title for i,title in enumerate(modes)})
 post={'highest':'事后 · 全期最高',**{f'top{i}':'事后 · '+title for i,title in enumerate(modes)}}
 return presets,live,post
presets,live,post=label32()
labels35=dict(**presets,**live,**post)
kinds35={tag:int(tag[1]) if tag in presets else 4 if tag in live else 5 for tag in labels35}
scenes35=scLabels+['买入按开价','买卖均按开价','买入用开价与均价较高者']
def row35(mode,tm,g,r,due=1,review=0,percent=45):
 key=np.ravel_multi_index((mode,tm,g,r),(10,len(starts),len(gates),len(ranks)))
 assert list(axes35[key])==[mode,tm,g,r]
 return daily35([key,due,review,percent])
def schedules(m,sel):
 walk=get(work/f'walk{m}.json');static=get(work/f'static{m}.json')
 def make(tag):
  if tag in presets:
   g=int(tag[1]);mode=int(tag[-1])
   plan=row35(mode,*[(0,0,6),(0,0,0),(0,0,1),(0,6,2)][g])
  elif tag in post:
   chosen=static['full'][0 if tag=='highest' else int(tag[-1])+1]['train']
   plan=chosen['plan'] if chosen else [int(tag[-1]),0,0,1,1,5,0,2,300,0,-1,-1]
  if tag in live:
   p=np.zeros((T,12),'i');p[:,5]=5;p[:,10:]=-1;p[:,7]=2;p[:,8]=300
   for q in walk:
    r=q['results'][tag]
    if r:p[q['begin']+start:q['stop']+start]=r['plan']
  else:p=np.tile(np.array(plan,'i'),(T,1))
  a=sel[p[:,10],np.arange(T)].copy();a[p[:,6]==0]=-1
  return p,a
 return make,walk,static
def build35(m,s,ex):
 sel=np.load(work/f'sel{m}.npy');z,x=records();pred=np.load(work/'pred.npy')
 make,walk,static=schedules(m,sel)
 ref=make('g0m1')[1][start:]
 fl=flags35(z,m);scores=score35(x,pred);allow=env35(m)
 ticks=z[:,0]*45+z[:,1]
 name=names[m];pack=dict(days=[date(d) for d in range(start,T)],accounts={},symbols={},walk=walk,static=static,facts={})
 data0=pack['facts']
 def reg(j):
  if j>=0:pack['symbols'][str(int(j))]=[code(j),str(basic.stock_name.iloc[int(j)])]
 for tag in labels35:
  p,a=make(tag)
  sim=simulate(p,a,s,ex,detail=True);st=stat(sim)
  scen=[metrics26(sim)]+[metrics26(simulate(p,a,s,ex,k)) for k in list(scenes.values())[1:]+[17,18,19]]
  h=a[start:];cur=sim[3]
  assert (h==cur[:,6]).all()
  flags=dict(signals=int((h>=0).sum()),entries=int((cur[:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum()),swaps=int(((h>=0)&(ref>=0)&(h!=ref)).sum()),skipped=int(((h<0)&(ref>=0)).sum()),added=int(((h>=0)&(ref<0)).sum()))
  pressure=remove35(sim,p,a,s,ex,start,T)
  picks=[];members=[]
  for d in range(start,T):
   i=a[d];row=p[d];mode,tm,g,b,r,horizon,sz,limit,stop,earliest,key,rank=row
   if i<0:picks.append([-1,-1,-1]);members.append([]);continue
   d1,k,j,raw=z[i];reg(j)
   assert d1==d and fl[i]&(1<<mode) and k>=starts[tm] and allow[d,k,g] and scores[i,rank]>0
   picks.append([int(k),int(j),int(b)])
   if str(i) not in data0:
    for idx in (64,74,87,92):reg(int(x[i,idx]))
    nxt=s[1][d,j,k+1]
    data0[str(i)]=[np.round(x[i].astype(float),9).tolist(),pred[i].tolist(),int(fl[i]),nxt.astype(int).tolist(),float(s[5][d,j])]
   l0,h0=np.searchsorted(ticks,[d*45+k,d*45+k+1])
   c=np.flatnonzero((fl[l0:h0]>>mode)&1)+l0
   y=c[scores[c,rank]>0];top=y[np.argsort(-scores[y,rank],kind='stable')[:3]]
   assert top[0]==i
   choices=[]
   for a0 in top:
    j1=int(z[a0,2]);reg(j1);choices.append([j1,float(scores[a0,rank]),*pred[a0,:3].tolist(),float(x[a0,6]),float(x[a0,47])])
   members.append([len(c),len(y),choices])
  if tag in post:
   prior=static['full'][0 if tag=='highest' else int(tag[-1])+1]['train']
   if prior is not None:
    for f in ['base','omit']:np.testing.assert_allclose(pressure[f],prior[f],atol=1.e-11)
   else:assert not flags['signals']
  queue=[scorecard(simulate(p,other,s,ex)) for other in contest(a,s,start,T)]
  pack['accounts'][tag]=dict(plan=p[start:].tolist(),selected=picks,stats=st,scenario=scen,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags,members=members,pressure=pressure,queue=queue)
  if tag in ('g0m0','g0m5','g1m0','robust','balanced','aggressive','highest'):print(name,tag,np.round(np.array(scen[0])[[0,1,2,6,7]]*100,3),flags['entries'],flush=True)
 print(name,len(data0),len(pack['accounts']),flush=True)
 save(pub/f'{name}.json',pack)
if __name__=='__main__':
 s,ex=engine35()
 for m in range(3):
  while not (work/f'static{m}.json').exists():time.sleep(3)
  build35(m,s,ex);gc.collect()
