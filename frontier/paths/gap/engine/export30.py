"""Publish controls, quarterly changes and explicitly marked retrospective parameter fits."""
from budget30 import *
from export29 import cases29
from collections import Counter
mth=dict(joint='逐季 · 隔夜评分',original='逐季 · 原排序',tail='逐季 · 大幅低开',relative='逐季 · 相对大盘',edge='逐季 · 隔夜收益',timing='逐季 · 首次与再次入池',opening='逐季 · 次日早盘',rank='逐季 · 同刻排序',defense='逐季 · 25% 上限',both='逐季 · 全部排序')
controlNames={op+str(g):checks[g]+' · 未通过则'+name for op,name in [('cut','取消'),('trim','减半')] for g in controls}
rescans={'r'+str(i):'重选 · '+titles[i] for i in range(4,44)}
posts={'highest':'事后 · 全期收益最高','floor':'事后 · 五情境优先','robust':'事后 · 兼顾分段','postmax':'事后 · 原信号再分配最高','postfloor':'事后 · 原信号再分配五情境','postrobust':'事后 · 原信号再分配稳健'}
modes30=dict(reference='原方案 · 按季度选参',**controlNames,**riskNames,**mth,**rescans,**posts)
def gateFor(tag,risk,d):
 if tag in controlNames:return [int(tag.lstrip('cutrim')),-1 if tag.startswith('trim') else 0,0,0,0]
 if tag.startswith('post'):return risk['post'][tag[4:]]['plan']
 if tag in riskNames:
  for v in risk['periods']:
   if v['start']<=date(d)<=v['end']:return v['methods'][tag]['plan']
 return None
def prepare(m,p,a):
 base=condition(m,p,a);w=get(work/f'walk{m}.json');risk=get(work/f'risk{m}.json');post=get(work/f'sweep{m}-{T}.json')
 def case(tag):
  if tag=='reference':return base[:2]
  if tag in controlNames:return adjust(base,[(start,T,gateFor(tag,risk,start))])
  if tag in mth:z=path([q['plan'] for q in w[tag]])
  elif tag in riskNames or tag.startswith('post'):return applyrisk(base,risk,tag)
  elif tag in posts:z=plan27(m,post[tag]['plan'])
  elif tag in rescans:z=frozen(m,int(tag[1:]))
  else:raise KeyError(tag)
  return z,assemble27(z,p)
 return case,w,risk,post,base[2]
def full(m,engine,ex):
 p,a=bundle30(m,engine);check(m,p,ex)
 z,ix,ids,tick,fc,prev,weak,valid=a
 case,w,risk,post,cond=prepare(m,p,a)
 who=names[m];keys=z[:,0]*45+z[:,1];ticks=market();x=data()[1]
 pack=dict(days=[date(d) for d in range(start,T)],symbols={},accounts={},quarters=w,post=post,early=get(work/f'sweep{m}-{anchor}.json'),risk=risk)
 sym=pack['symbols'];acc=pack['accounts']
 def reg(j):
  j=int(j)
  if j>=0 and str(j) not in sym:sym[str(j)]=[code(j),str(basic.stock_name.iloc[j])]
 ref=case('reference')[1][3][0]
 pack['passes']=[cond[:,d].astype('i').tolist() if ref[d]>=0 else [] for d in range(start,T)]
 for tag in modes30:
  rule,req=case(tag)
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
   facts.append(fact)
  for row in sim[4]:reg(row[2])
  h=sel[start:];b=ref[start:]
  flags0=dict(signals=int((h>=0).sum()),entries=int((cur[:,5]==1).sum()),kept=int((sim[5][:,14]==1).sum()),swaps=int(((h>=0)&(b>=0)&(h!=b)).sum()),skipped=int(((h<0)&(b>=0)).sum()),added=int(((h>=0)&(b<0)).sum()))
  acc[tag]=dict(plan=rule[start:].tolist(),selected=picks,stats=st,scenario=scens,weekly=np.column_stack(sim[1:3]).tolist(),daily=cur.tolist(),orders=sim[4].tolist(),reviews=sim[5].tolist(),flags=flags0,facts=facts)
  if len(acc)%20==0:print(who,len(acc),flush=True)
 print(who,len(acc),sum(len(v['orders']) for v in acc.values()),flush=True)
 save(pub/f'{who}.json',pack)
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  full(m,engine,ex);gc.collect()
