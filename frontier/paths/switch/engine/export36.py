from select36 import *
import gc
groups36=['保留原股','强且未封就换','成对比较','同风格换股','逐季重选','全期事后']
def label32():
 presets={}
 for g,word in enumerate(groups36[:4]):
  for k,title in enumerate(modes):presets[f'g{g}m{k}']=word+' · '+title
 live=dict(aggressive='逐季 · 训练期收益领先',balanced='逐季 · 分段与回撤综合',robust='逐季 · 成交压力与集中度')
 live.update({f'walk{i}':'逐季 · '+title for i,title in enumerate(modes)})
 post={'highest':'事后 · 全期最高',**{f'top{i}':'事后 · '+title for i,title in enumerate(modes)}}
 return presets,live,post
presets,live,post=label32()
labels36=dict(**presets,**live,**post)
kinds36={tag:int(tag[1]) if tag in presets else 4 if tag in live else 5 for tag in labels36}
scenes36=scLabels+['买入按开价','买卖均按开价','买入用开价与均价较高者']
def row36(mode,tm,g,r,due=1,review=0,percent=45):
 key=np.ravel_multi_index((mode,tm,g,r),(10,len(starts),len(gates),len(ranks)))
 assert list(axes36[key])==[mode,tm,g,r]
 return daily36([key,due,review,percent])
def schedules(m,sel):
 walk=get(work/f'walk{m}.json');static=get(work/f'static{m}.json')
 def make(tag):
  if tag in presets:
   g=int(tag[1]);mode=int(tag[-1])
   plan=row36(mode,*[(0,0,0),(0,0,1),(0,0,7),(0,0,10)][g])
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
variants=['实际决策','全留原股','全换同组股','更强且未封才换股','同组股封住就放弃','只买未封的强股','只执行原股决定','只执行换股决定','全部放弃']
def alternatives(p,a,s,ex,z,x,v):
 # Freeze the original pair, signal time, exits and budgets. No re-nomination.
 mask=(a>=0)&(np.arange(T)>=start)
 i=a[mask]//2
 orig=i*2;peer=orig+1;locked=v[i,14]>0;strong=x[i,65]>x[i,6]+1.e-7
 alts=[a[mask],orig,peer,np.where(locked|~strong,orig,peer),np.where(locked,-1,a[mask]),np.where((~locked)&strong,peer,-1),np.where(a[mask]%2==0,orig,-1),np.where(a[mask]%2==1,peer,-1),np.full(len(i),-1)]
 rows=[]
 for b in alts:
  t=np.full(T,-1,'i');t[mask]=b
  sim=simulate(p,t,s,ex,detail=True);result=metrics26(sim)
  rows.append(dict(stats=result,signals=int((b>=0).sum()),swaps=int((b%2==1)[b>=0].sum()),entries=int((sim[3][:,5]==1).sum()),weekly=sim[1].tolist()))
 return rows
def build36(m,s,ex):
 sel=np.load(work/f'sel{m}.npy');z,x=records();v,pred,base=inputs36()
 make,walk,static=schedules(m,sel)
 ref=make('g0m1')[1][start:]
 fl=flags36(z,m);scores,choices0=score36(m,x,v,pred,base);allow=env36(m)
 ticks=z[:,0]*45+z[:,1]
 name=names[m];pack=dict(days=[date(d) for d in range(start,T)],accounts={},symbols={},walk=walk,static=static,facts={})
 data0=pack['facts']
 def reg(j):
  if j>=0:pack['symbols'][str(int(j))]=[code(j),str(basic.stock_name.iloc[int(j)])]
 for tag in labels36:
  p,a=make(tag)
  sim=simulate(p,a,s,ex,detail=True);st=stat(sim)
  scen=[metrics26(sim)]+[metrics26(simulate(p,a,s,ex,k)) for k in list(scenes.values())[1:]+[17,18,19]]
  h=a[start:];cur=sim[3]
  assert (h==cur[:,6]).all()
  flags=dict(signals=int((h>=0).sum()),entries=int((cur[:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum()),swaps=int(((h>=0)&(ref>=0)&(h!=ref)).sum()),skipped=int(((h<0)&(ref>=0)).sum()),added=int(((h>=0)&(ref<0)).sum()))
  pressure=remove36(sim,p,a,s,ex,start,T)
  picks=[];members=[]
  for d in range(start,T):
   event=a[d];i=event//2;row=p[d];mode,tm,g,b,r,horizon,sz,limit,stop,earliest,key,rank=row
   if i<0:picks.append([-1,-1,-1]);members.append([]);continue
   d1,k,original,raw=z[i];reg(original)
   j=s[0][event,2];reg(j);leader=int(x[i,64]);reg(leader)
   assert int(choices0[i,rank])==event%2 and j==(leader if event%2 else original)
   assert d1==d and fl[i]&(1<<mode) and k>=starts[tm] and allow[d,k,g] and scores[i,rank]>0
   picks.append([int(k),int(j),int(b)])
   if str(event) not in data0:
    for idx in (64,74,87,92):reg(int(x[i,idx]))
    nxt=s[1][d,j,k+1]
    data0[str(event)]=[np.round(x[i].astype(float),9).tolist(),pred[i].tolist(),int(fl[i]),nxt.astype(int).tolist(),float(s[5][d,j]),int(original),v[i].tolist(),base[i,8:].tolist(),s[1][d,original,k+1].astype(int).tolist(),s[1][d,leader,k+1].astype(int).tolist()]
   l0,h0=np.searchsorted(ticks,[d*45+k,d*45+k+1])
   c=np.flatnonzero((fl[l0:h0]>>mode)&1)+l0
   y=c[scores[c,rank]>0];top=y[np.argsort(-scores[y,rank],kind='stable')[:3]]
   assert top[0]==i
   choices=[]
   for a0 in top:
    j1=int(z[a0,2]);reg(j1);j2=int(x[a0,64]);reg(j2)
    choices.append([j1,j2,int(choices0[a0,rank]),float(scores[a0,rank]),float(x[a0,6]),float(x[a0,65]),float(v[a0,14])])
   members.append([len(c),len(y),choices])
  if tag in post:
   prior=static['full'][0 if tag=='highest' else int(tag[-1])+1]['train']
   if prior is not None:
    for f in ['base','omit']:np.testing.assert_allclose(pressure[f],prior[f],atol=1.e-11)
   else:assert not flags['signals']
  switches=alternatives(p,a,s,ex,z,x,v)
  queue=[scorecard(simulate(p,other,s,ex)) for other in contest(a,s,start,T)]
  pack['accounts'][tag]=dict(plan=p[start:].tolist(),selected=picks,stats=st,scenario=scen,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags,members=members,pressure=pressure,queue=queue,switches=switches)
  if tag in ('g0m0','g0m5','g1m0','robust','balanced','aggressive','highest'):print(name,tag,np.round(np.array(scen[0])[[0,1,2,6,7]]*100,3),flags['entries'],flush=True)
 print(name,len(data0),len(pack['accounts']),flush=True)
 save(pub/f'{name}.json',pack)
if __name__=='__main__':
 s,ex=engine36()
 for m in range(3):
  while not (work/f'static{m}.json').exists():time.sleep(3)
  build36(m,s,ex);gc.collect()
