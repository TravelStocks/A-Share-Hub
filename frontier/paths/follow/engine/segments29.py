"""Attribute a standalone order to its actual buy, overnight, next session and charges.
Fill price is the amount-weighted proxy. Mark missing next openings at prior close."""
from sample29 import *
def derive(s,ex,sim):
 z,tape,ratio,lot,cl,up,dn=s[:7]
 use=np.flatnonzero(z[:,0]>=start)
 d,k,j,_=z[use].T
 q=sim[use,0];b=tape[d,j,k+1].astype('d')
 px=np.clip(b[:,5]*100./np.maximum(1.,b[:,4]),b[:,2]/100,b[:,1]/100)
 qty=np.rint(q[:,6]*100000/np.where(px>0,px,1.))
 np.testing.assert_allclose(qty*px/100000,q[:,6],atol=1e-12)
 cost=q[:,5]/100000
 first=cl[d,j].astype('d')
 missing=(first<=0)|~np.isfinite(first)
 if missing.any():
  for ix in np.flatnonzero(missing):
   v=tape[d[ix],j[ix],k[ix]+1:,3]
   first[ix]=v[v>0][-1]/100 if (v>0).any() else px[ix]
 tomorrow=np.minimum(T-1,d+1)
 opening=tape[tomorrow,j,0,0].astype('d')/100.*ratio[tomorrow,j]
 unavailable=(d==T-1)|~np.isfinite(opening)|(opening<=0)|(tape[tomorrow,j,0,4]<=0)
 opening[unavailable]=first[unavailable]
 same=qty*(first-px)/1e5;gap=qty*(opening-first)/1e5
 later=q[:,0]+cost-same-gap
 items=np.column_stack([same,gap,later,-cost,q[:,0]])
 np.testing.assert_allclose(items[:,:4].sum(1),q[:,0],atol=1e-12)
 # Independent reconciliation for single, unadjusted sale at the first scheduled exit.
 t=tape[tomorrow,j,6].astype('d')
 take=(qty>0)&(q[:,2]>0)&(ratio[tomorrow,j]==1)&(t[:,4]*.01>=qty)&(t[:,0]>dn[tomorrow,j]*100+.1)&(t[:,4]>0)
 p2=np.clip(t[:,5]*100./np.maximum(1.,t[:,4]),t[:,2]/100,t[:,1]/100)
 np.testing.assert_allclose(later[take],(qty*(p2-opening))[take]/1e5,atol=1e-12)
 a=np.zeros((len(z),5));a[use]=items
 ans=dict(count=len(use),openMissing=int((unavailable&(qty>0)).sum()),dayMissing=int((missing&(qty>0)).sum()),verified=int(take.sum()))
 return a,ans
def main():
 sim=np.load(work/'standalone.npy')
 s=engine29()
 a,meta=derive(s,extra(),sim)
 np.save(work/'segments',a)
 src=np.load(work/'input.npz')['src'];pred=np.load(work/'input.npz')['pred']
 y=np.load(work/'labels.npy');d,k,j,_=s[0].T
 obj=get(pub/'diagnostics.json');obj['checks']=meta
 fields=['买入至当日收盘','收盘至次日开盘','次日开盘至卖出或期末','全部费用贡献','单笔占账户净收益']
 table0=[['系统','区间','目标','五分组','样本数',*fields]]
 obj['splitNames']=fields
 for m,who in enumerate(obj['groups']):
  g=(d>=start)
  if m:g&=np.isin(src,np.load(old25/'build'/f'policy{m-1}.npz')['ix'])
  for period,mask in enumerate([g,g&(d<anchor),g&(d>=anchor),g&(k==y[:,1]),g&(k>y[:,1]),g&(k<6),g&(k>=6)]):
   for u in range(4):
    good=np.flatnonzero(mask&(y[:,2+u]>=0)&np.isfinite(pred[:,u]))
    order=good[np.argsort(pred[good,u],kind='stable')]
    for i,r in enumerate(np.array_split(order,5)):
     item=obj['models'][who][period][u]['bins'][i];values=a[r].mean(0)
     np.testing.assert_allclose(item['rates'][0],values[4],atol=1e-11)
     item['split']=values.tolist()
     table0.append(['公共池' if not m else people[m-1],obj['periods'][period],obj['labels'][u],i+1,len(r),*values])
  print(who,np.round(np.array([v['split'] for v in obj['models'][who][0][2]['bins']])*10000,2),flush=True)
 print(meta)
 save(pub/'diagnostics.json',obj);table(pub/'segments.csv',table0)
if __name__=='__main__':main()
