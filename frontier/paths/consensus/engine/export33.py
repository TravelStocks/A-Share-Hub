from size33 import *
labels={'all':'全组','origin':'单来源不加过滤','family':'跨轮提名','single':'较少提名','styles':'跨风格','mixed':'合并候选','lost':'排除收复后失守','small':'预算不超过45%','profit':'训练收益领先','balance':'分段综合'}
groups33=['原方案筛选','合并候选筛选','逐季重选','逐季调仓','事后固定仓位','事后调仓']
sets=[{f'{g}{i}':pre+t for i,t in enumerate(extraNames)} for g,pre in [('r','原方案 · '),('m','合并 · ')]]
sets+= [{'w_'+k:'逐季 · '+v for k,v in labels.items()},{'d_'+k:'逐季调仓 · '+labels[k] for k in ('profit','balance')},{'p_'+k:'事后 · '+labels[k] for k in list(labels)[:8]},{'df_'+k:'事后调仓 · '+labels[k] for k in ('profit','balance')}]
modes33={tag:v for g in sets for tag,v in g.items()}
kinds33={tag:i for i,g in enumerate(sets) for tag in g}
def assemble(m):
 sel=np.load(work/f'policy{m}.npy');e=np.load(work/f'events{m}.npy');f=np.load(work/f'features{m}.npy');x=strengths(m)
 ext=extraFilters(e,f)
 ref=get(old/'round28/release'/f'{names[m]}.json')['accounts']['reference']
 walk=get(work/f'walk{m}.json')
 static={tag:get(work/f'static{m}-{tag}.json') for tag in ['front','full']}
 dynamic=get(work/f'size{m}.json')
 def make(tag):
  kind=kinds33[tag];extra=0;changes=[]
  p,a=fixed33([0,1,1,45],sel)
  p[start:,4:9]=np.array(ref['plan'],'i')[:,4:9]
  p[start:,3]=np.maximum(0,np.array(ref['selected'],'i')[:,2])
  if kind<=1:
   if kind==1:p,a=fixed33([9504,1,1,45],sel)
   extra=int(tag[1]);a[~ext[extra,a]]=-1
  elif kind==4:
   v=static['full']['table'][tag[2:]]['train']
   p[:]=v['plan'];a=sel[p[0,10]].copy()
  elif kind==5:
   row=dynamic['full'][tag[3:]]['key'];p,a=moving(row,sel,x)
   changes.append([0,row])
  else:
   for q in walk:
    u=slice(q['begin']+start,q['stop']+start)
    if kind==2:
     v=q['results'][tag[2:]]
     if v:p[u]=v['plan'];a[u]=sel[v['plan'][10],u]
     else:p[u,6]=0;a[u]=-1
    else:
     row=dynamic[q['start']][tag[2:]]['key'];b,c=moving(row,sel,x)
     p[u]=b[u];a[u]=c[u];changes.append([q['begin'],row])
  return np.column_stack([p,np.full(T,extra,'i')]),a,changes
 return make,e,f,sel,ref,walk,static,dynamic
def build33(m,s,ex):
 make,e,f,sel,ref,walk,static,dynamic=assemble(m)
 name=names[m];pack=dict(days=[date(d) for d in range(start,T)],accounts={},symbols={},walk=walk,static=static,dynamic=dynamic)
 pack['events']=[[] for _ in range(T-start)]
 for i,row in enumerate(e):
  d,k,j=map(int,row[:3])
  if str(j) not in pack['symbols']:pack['symbols'][str(j)]=[code(j),str(basic.stock_name.iloc[j])]
  pack['events'][d-start].append(row[1:8].tolist()+row[18:21].tolist()+[int(f[i,7]),round(float(f[i,0]),2),round(float(f[i,2]),4)])
 anchors=sel[0,start:]
 for tag in modes33:
  p,a,changes=make(tag)
  sim=simulate(p,a,s,ex,detail=True);st=stat(sim)
  scen=[metrics26(sim)]+[metrics26(simulate(p,a,s,ex,k)) for k in list(scenes.values())[1:]+[17,18,19]]
  h=a[start:];cur=sim[3]
  assert (h==cur[:,6]).all()
  flags=dict(signals=int((h>=0).sum()),entries=int((cur[:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum()),swaps=int(((h>=0)&(anchors>=0)&(h!=anchors)).sum()),skipped=int(((h<0)&(anchors>=0)).sum()),added=int(((h>=0)&(anchors<0)).sum()))
  pressure=remove32(sim,p,a,s,ex,start,T)
  picks=[];members=[]
  for d in range(start,T):
   i=a[d];b=p[d,3];raw=sel[p[d,10],d]
   if i<0:picks.append([-1,-1,-1])
   else:
    d1,k,j=e[i,:3];assert d==d1 and raw==i
    picks.append([int(k),int(j),int(b)])
   members.append(int(raw) if p[d,6] else -1)
  if tag=='r0':
   assert picks==ref['selected']
   for key,y in [('weekly',np.column_stack(sim[1:3])),('orders',sim[4][:,:9]),('daily',cur[:,:6])]:
    np.testing.assert_allclose(y,np.array(ref[key])[:,:y.shape[1]],atol=1.e-8)
  if tag.startswith('p_') or tag.startswith('df_'):
   prior=static['full']['table'][tag[2:]]['train'] if tag.startswith('p_') else dynamic['full'][tag[3:]]
   for field in ['base','omit']:np.testing.assert_allclose(pressure[field],prior[field],atol=1.e-11)
  pack['accounts'][tag]=dict(plan=p[start:].tolist(),selected=picks,stats=st,scenario=scen,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags,pressure=pressure,changes=changes,members=members)
  if tag in ('r0','r4','m0','w_all','d_balance','df_profit','p_all'):print(name,tag,np.round(np.array(scen[0])[:3]*100,3),flags['entries'],flush=True)
 used=sorted(set(i for v in pack['accounts'].values() for i in v['members'] if i>=0))
 src=np.load(work/f'source{m}.npy')
 pack['facts']={str(i):[e[i].tolist(),np.round(f[i],9).tolist(),np.flatnonzero(src[:,e[i,0]]==i).tolist()] for i in used}
 print(name,len(used),len(pack['accounts']),flush=True);save(pub/f'{name}.json',pack)
if __name__=='__main__':
 orig=execution();ex=extra()
 for m in range(3):
  while not (work/f'size{m}.json').exists():time.sleep(2)
  build33(m,engine33(m,orig),ex);gc.collect()
