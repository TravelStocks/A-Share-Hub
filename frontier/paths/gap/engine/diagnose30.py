"""Separate evaluation of prediction from account P/L. No strategy imports this module."""
from fit30 import *
import csv
def export():
 q=np.load(work/'fc.npz');a=np.load(work/'observed.npz');audit=np.load(work/'gapcheck.npz')
 a=dict(a);audit=dict(audit);src=q['src'];z,x=data();d,k,j,age=z[src].T
 np.testing.assert_array_equal(src,audit['src'])
 np.testing.assert_allclose(a['y'][:,0],audit['gapCent'],atol=1e-11,equal_nan=True,rtol=0)
 np.testing.assert_array_equal(a['ok'],audit['valid'])
 pred=q['pred'];prior=q['prior'];y=a['y']
 old=np.load(r29/'build/input.npz')['pred'][:,2]
 u=get(r29/'release/priors.json')
 oldp=np.asarray(u['priors'],'f')[np.maximum(0,np.searchsorted(qs,d,side='right')-1),np.searchsorted(u['edges'],k,side='right')-1,2]
 bits=np.column_stack([np.isin(src,np.load(old25/'build'/f'policy{m}.npz')['ix']) for m in range(3)])
 rows={};sym={};sel=np.flatnonzero(d>=start)
 def rnd(x):return round(float(x),9) if np.isfinite(x) else None
 def vec(v):return list(map(rnd,v))
 with (pub/'candidates.csv').open('w',encoding='utf-8-sig',newline='') as f:
  out=csv.writer(f);out.writerow(['日期','代码','名称','首次入池','可用模型位标记','信号价',*['预判'+s for s in series],*['同段历史'+s for s in series],'收盘转弱预判','收盘转弱历史','收盘','次日开盘','复权比率',*['实现'+s for s in series],'按日线开盘','按尾根收盘','日线与分时收盘不同','日线与分时开盘不同'])
  for i in sel:
   stock=int(j[i]);mask=sum(1<<m for m in range(3) if bits[i,m])
   if stock not in sym:sym[stock]=[code(stock),str(basic.stock_name.iloc[stock])]
   valid=a['ok'][i]
   row=[int(d[i]-start),stock,int(k[i]),int(mask),rnd(a['signal'][i]),*vec(pred[i]),*vec(prior[i]),rnd(old[i]),rnd(oldp[i]),rnd(a['close'][i]),rnd(a['opening'][i]) if valid else None,rnd(a['ratio'][i]) if valid else None,*vec(y[i]),rnd(audit['gapDaily'][i]) if valid else None,rnd(audit['gapBar'][i]) if valid else None,int(audit['closeDiff'][i]),int(audit['openDiff'][i])]
   rows[int(i)]=row;out.writerow([date(d[i]),*sym[stock],times[k[i]],*row[3:]])
 save(pub/'events.json',dict(rows=rows,symbols=sym))
 period=['全部','2024','2025','2026','前 104 周','后 52 周']
 active=[d>=start,(d>=qs[4])&(d<qs[8]),(d>=qs[8])&(d<qs[12]),d>=qs[12],(d>=start)&(d<anchor),d>=anchor]
 obj=dict(period=period,results={},rates=['隔夜收益','低开率','高开率','信号至收盘','开盘至 10 点','相对大盘','隔夜对资金贡献','单笔净收益'])
 segments=np.load(r29/'build/segments.npy')
 matrix=np.column_stack([y,segments[:,1],segments[:,4]])
 lines=[['条件','期间','预判目标','五分组','样本数','平均估计','同段基准','实际值',*obj['rates']]]
 for m,group in enumerate(['all']+names):
  result=[];obj['results'][group]=result
  for i,allowed in enumerate(active):
   pool=allowed&a['ok']
   if m:pool&=bits[:,m-1]
   cases=[]
   for t in range(6):
    use=np.flatnonzero(pool&np.isfinite(y[:,t]));u0=pred[use,t];truth=y[use,t]
    order=use[np.argsort(u0,kind='stable')]
    both=np.corrcoef(u0,truth)[0,1]
    quality=float(1-np.mean((u0-truth)**2)/np.mean((prior[use,t]-truth)**2))
    bins=[]
    for n,ids in enumerate(np.array_split(order,5)):
     b=dict(n=len(ids),pred=float(pred[ids,t].mean()),prior=float(prior[ids,t].mean()),actual=float(y[ids,t].mean()),rates=np.nanmean(matrix[ids],0).tolist())
     lines.append([(['共同池']+list(people))[m],period[i],series[t],n+1,b['n'],b['pred'],b['prior'],b['actual'],*b['rates']]);bins.append(b)
    item=dict(n=len(use),corr=float(both),skill=quality,bins=bins)
    if t in [1,2]:
     from scipy.stats import rankdata
     r=rankdata(u0);count=int(truth.sum())
     item['auc']=float((r[truth==1].sum()-count*(count+1)/2)/(count*(len(use)-count)))
    cases.append(item)
   result.append(cases)
  print(group,[(round(q['corr'],3),round(q['skill'],3)) for q in result[0]],flush=True)
 table(pub/'calibration.csv',lines)
 save(pub/'diagnostics.json',obj)
if __name__=='__main__':export()
