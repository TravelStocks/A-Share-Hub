"""Continuous quarter stitching. The sale rule belongs to the trade's original entry."""
from choose31 import *
fixed31={}
baseNames={}
for j,kind in enumerate(kinds):
 for k,title,row in [
  ('solo','首选',[1,1,0,0,4,45,45]),('pair','同刻两票',[4,2,0,0,4,45,45]),
  ('confirm','三票确认',[12,3,3,0,4,45,45]),('many','六票确认',[12,6,6,0,4,45,45]),
  ('hot','环境两项通过',[12,3,3,2,4,45,45]),('lean','环境弱时减量',[12,3,3,0,4,25,45]),
  ('flex','环境弱时减量且强时放大',[12,3,3,0,4,25,75]),('strict','同刻四票',[12,4,0,0,4,45,45])]:
  if kind=='spread' and k=='solo':continue
  name=kind+'_'+k;fixed31[name]=[j,*row,2,300];baseNames[name]=labels31[j]+' · '+title
leaders=dict(flex='逐季 · 综合选择',one='逐季 · 单规则',agree='逐季 · 多票确认',dispersed='逐季 · 减少重叠',base='逐季 · 原收益组',regime='逐季 · 双档仓位',limit='逐季 · 上限 45%',noHot='逐季 · 允许弱环境',noGate='逐季 · 不限环境分')
posts=dict(highest='事后 · 全期最高',balanced='事后 · 综合评分',spread='事后 · 去掉赢家优先',floor='事后 · 成交压力优先',gapTop='事后 · 上轮最高')
outer={f'o_{k}':name.replace('逐季','跨季验证') for k,name in leaders.items()}
rollpost={'r_highest':'事后 · 逐季更新的最高组','r_balanced':'事后 · 逐季更新的综合组','r_spread':'事后 · 逐季更新的分散组','r_floor':'事后 · 逐季更新的压力组'}
modes31=dict(reference='原方案 · 逐季选参',**baseNames,**leaders,**outer,**posts,**rollpost)
def assembly(m,p):
 banks=get(work/f'team{m}.json')
 choices={k:get(work/f'choose{m}-{k}.json') for k in banks}
 for key,bank in banks.items():
  if key.startswith('Q') and bank['hi']<qs[8]:continue
  choices['a'+key]=get(work/f'rollingchoose{m}-{key}.json')
 state=market31(m);t=defaultdict(dict)
 records={}
 for key,bank in banks.items():
  if key=='front':continue
  group=requests(bank,p)
  t[key]=group
  lo,hi=(bank['hi'],bank['end']) if key!='full' else (start,T)
  # The recorded recommendations are the first valid entries of each member.
  # A day with no agreement carries no order.
  packets={}
  for family,(_,pick,sale) in group.items():
   arr={}
   for d in range(lo,hi):
    events=[]
    for position,i in enumerate(pick[:,d]):
     if i<0:continue
     j,k,code0,_=p[0][0][i]
     assert j==d
     events.append([int(k),int(position),int(code0),int(sale[position,d]),int(i)])
    if events:arr[str(d-start)]=sorted(events)
   packets[family]=arr
  records[key]=packets
 def build(tag):
  facts=np.full((T,8),-1,'i');settings=[];keyset=[]
  if tag in ('reference','gapTop'):
   z=seq27(m) if tag=='reference' else path31(get(r30/'build'/f'sweep{m}-{T}.json')['highest']['plan'])
   return z,assemble27(z,p),facts,settings
  base=path31([0,0,0,0,0,5,0,2,300]);req=assemble27(base,p)
  if tag in posts:keyset=['full']
  else:keyset=[q for q in banks if q.startswith('Q')]
  for key in keyset:
   bank=banks[key];ch=choices[key]
   lo,hi=(bank['hi'],bank['end']) if key!='full' else (start,T)
   fallback=bool(tag in outer and lo<qs[8])
   if fallback:plan=None
   elif tag in outer:
    top=choices['a'+key]['leaders'][tag[2:]]['winner'];plan=top['plan'] if top else None
   elif tag in rollpost:plan=choices['afull']['representatives'][tag[2:]]['train']['plan']
   elif tag in posts:plan=ch['representatives'][tag]['train']['plan']
   elif tag in leaders:
    top=ch['leaders'][tag]['winner'];plan=top['plan'] if top else None
   else:plan=fixed31[tag]
   settings.append(dict(key=key,begin=int(lo-start),end=int(hi-start),plan=plan,fallback=fallback))
   if fallback:
    z=seq27(m);order=assemble27(z,p);f=np.full_like(facts,-1)
   elif plan is None:continue
   else:z,order,f=execute(p,bank,state,t[key],plan,lo,hi)
   base[lo:hi]=z[lo:hi]
   for target,source in zip([req[0],req[2][0],req[3][0],facts],[order[0],order[2][0],order[3][0],f]):target[lo:hi]=source[lo:hi]
  return base,req,facts,settings
 return build,banks,choices,records,state
def summaryBank(b):
 rec={k:v for k,v in b.items() if k!='members'}
 rec['members']={i:{k:v for k,v in t.items() if k not in ('stress',)} for i,t in b['members'].items()}
 return rec
def compact(c):
 s={k:v for k,v in c.items() if k not in ('leaders','representatives')}
 s['leaders']={k:dict(n=q['n'],accepted=q['accepted'],winner=None if q['winner'] is None else {u:q['winner'][u] for u in ('plan','base','floor','worst','omit','score')}) for k,q in c['leaders'].items()}
 if c['key'] in ('front','full'):s['representatives']=c['representatives']
 return s
def export(m,engine,ex):
 p,a=bundle30(m,engine);check(m,p,ex)
 z,ix,ids,tick,fc,prev,weak,valid=a
 case,banks,w,record,state=assembly(m,p)
 who=names[m];keys=z[:,0]*45+z[:,1];ticks=market();x=data()[1]
 pack=dict(days=[date(d) for d in range(start,T)],symbols={},accounts={},banks={k:summaryBank(b) for k,b in banks.items()},choices={k:compact(v) for k,v in w.items()},packets=record)
 sym=pack['symbols'];acc=pack['accounts']
 def reg(j):
  j=int(j)
  if j>=0 and str(j) not in sym:sym[str(j)]=[code(j),str(basic.stock_name.iloc[j])]
 for period in record.values():
  for group in period.values():
   for signals in group.values():
    for row in signals:reg(row[2])
 for bank in banks.values():
  for member in bank['members'].values():
   for item in member['winners']:reg(item[1])
 ref=case('reference')[1][3][0]
 for tag in modes31:
  rule,req,signals,settings=case(tag)
  sim=sim27(rule,p,ex,0,True,orders=req);cur=sim[3];st=stat(sim)
  scens=[metrics26(sim)]+[metrics26(sim27(rule,p,ex,k,orders=req)) for k in list(scenes.values())[1:]]
  for k in [17,18,19]:scens.append(metrics26(sim29(rule,p,ex,k,orders=req)))
  sel=req[3][0];source=req[2][0,:,3]
  assert (cur[:,6]==sel[start:]).all()
  picks=[];facts=[]
  for d in range(start,T):
   i=sel[d];tm,r,c,b=rule[d,:4]
   if i<0:
    picks.append([-1,-1,-1]);facts.append([]);continue
   day,k,j,age=z[i];reg(j)
   assert d==day and p[4][d,k,c] and p[5][tm,k] and valid[i,r]
   sale=source[d]
   picks.append([int(k),int(j),int(sale)])
   h=x[ix[i]];l,t=np.searchsorted(keys,[keys[i],keys[i]+1])
   fact=[int(ids[i]),int(age),int(t-l),float(p[2][i,r,b]),float(p[2][i,r,sale]),int((valid[l:t,r]&(p[2][l:t,r,b]>0)).sum()),float(ex[0][d-1,j]),p[0][1][d,j,k,3]/100.]
   fact+=[float(h[fields.index(v)]) for v in ('ret','vwap','industry','broad','bar','vol')]+[float(ticks[d,k,q0]) for q0 in (0,1,2,9)]
   fact+=state[d,k].tolist()
   facts.append(fact)
  for row in sim[4]:reg(row[2])
  h=sel[start:];b=ref[start:]
  flags0=dict(signals=int((h>=0).sum()),entries=int((cur[:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum()),swaps=int(((h>=0)&(b>=0)&(h!=b)).sum()),skipped=int(((h<0)&(b>=0)).sum()),added=int(((h>=0)&(b<0)).sum()))
  # The same process is rerun after omitting a trade or every signal for a code.
  pressure=score_policy(p,ex,rule,req,start,T)
  pressure.pop('stress')
  for j in pressure['codeTop']:reg(j)
  np.testing.assert_allclose(pressure['base'][:3],scens[0][:3],atol=1e-10)
  audit=contributions(sim[4])
  pressure['winners']=[[int(d-start),int(j),ret] for d,ret,j in audit if ret>0][:3]
  pressure['ids']=[[int(d-start) for d in u] for u in pressure['ids']]
  if tag in rollpost or tag in ('highest','balanced','spread','floor'):
   line=w['afull' if tag in rollpost else 'full']['representatives'][tag[2:] if tag in rollpost else tag]['train']
   assert line['path']==pressure['path']
   np.testing.assert_allclose(line['base'],pressure['base'],atol=1.e-10)
  acc[tag]=dict(plan=rule[start:].tolist(),selected=picks,stats=st,scenario=scens,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags0,facts=facts,signals=signals[start:].tolist(),settings=settings,pressure=pressure)
  if tag in ('reference','gapTop'):
   old=get(r30/'release'/f'{who}.json')['accounts']['reference' if tag=='reference' else 'highest']
   for key in ('daily','weekly','orders','reviews','scenario'):assert old[key]==acc[tag][key],key
  if tag in ['reference','raw_solo','three_solo','spread_confirm','flex','highest','gapTop']:
   print(who,tag,np.round(np.array(scens[0])[[0,1,2,6,7]]*100,3),'omit',np.round(np.array(pressure['omit'])[:,0]*100,3),flags0['entries'],flush=True)
 save(pub/f'{who}.json',pack)
 print(who,len(acc),sum(len(v['orders']) for v in acc.values()),flush=True)
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  if len(sys.argv)>1 and names[m] not in sys.argv[1:]:continue
  export(m,engine,ex);gc.collect()
