"""Prior-week risk budget on two disagreement rules. Research extension, not blind validation."""
from penalty25 import *
def sizes(risk,b0,n,target):
 out=[]
 for i in range(b0,len(risk[0])):
  hist=risk[:,i-n:i]
  assert hist.shape==(5,n) and i-n>=0
  m=max(0.005,float(-hist.mean(1).min()))
  budget=int(np.clip(np.floor((40.*target/m+1.e-8)/5)*5,10,60))
  out.append([m,budget])
 return out
def main():
 s=execution();before=weeks[start]-weeks[start23]
 assert before>=52 and weeks[-1]-weeks[start]+1==156
 res=dict(lookbacks=[13,26,52],targets=[.015,.02,.025,.03],models={},scenarios=list(scenes))
 rows=[['系统','扣分倍数','回看周数','目标周内回撤幅度','成交情境','周均净收益','周均回撤','全程最大回撤','总收益','清仓笔数','最差周内回撤','末52周周均净收益','末52周周均回撤']]
 for m,who in enumerate(names):
  p=pack(m,s);entries=[]
  for method in [4,9]:
   fixed=np.tile([0,0,method,4,1,2,40,300,2],(T,1)).astype('i')
   reference=np.array([calc(fixed,p,c,False,start23,T)[2] for c in primary])
   ref=reference.tolist()
   variants=[]
   for n,tg in itertools.product(res['lookbacks'],res['targets']):
    steps=sizes(reference,before,n,tg);assert len(steps)==156
    cut=before+76;copy=reference.copy();copy[:,cut:]=-.95
    assert sizes(copy,before,n,tg)[:77]==steps[:77]
    plan=fixed.copy()
    plan[start:,6]=np.array([r[1] for r in steps])[weeks[start:]-weeks[start]]
    item=dict(n=n,target=tg,budgets=steps,stats=[])
    for label,k in scenes.items():
     sim=calc(plan,p,k);u=describe(sim[0]);wr,dd=sim[1:3]
     if k==0:item['weekly']=np.column_stack([wr,dd]).tolist()
     a=[u[q] for q in ['ret','dd','mdd','total','count','worst']]+[float(wr[-52:].mean()),float(dd[-52:].mean())]
     item['stats'].append(a);rows.append([['乌江望月','比巴卜作手','来去由心'][m],multipliers[method],n,tg,label,*a])
    variants.append(item)
    if n==13 and tg==.025:print(who,method,np.round(100*np.array(item['stats'][0])[[0,1,2,6,7]],3),flush=True)
   entries.append(dict(coefficient=multipliers[method],reference=ref,offset=int(before),variants=variants))
  res['models'][who]=entries;del p;gc.collect()
 save(pub/'risk.json',res)
 with (pub/'risk.csv').open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
if __name__=='__main__':main()
