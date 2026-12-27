"""One new account per entry at fixed 45%, no future-driven removal, same T+1 sale."""
from decision29 import *
import csv
def engine29():
 s=list(execution());z=data()[0][np.load(work/'input.npz')['src']]
 s[0]=z;s[9]=np.zeros(len(z),'i1');s[10]=ends
 s[11]=np.arange(len(z),dtype='i');s[12]=z[:,1,None].astype('i1')
 return tuple(s)
@njit(cache=True,parallel=True)
def singles(s,ex,kinds,lo,hi):
 z=s[0]
 out=np.full((len(z),len(kinds),8),np.nan)
 cfg=np.zeros((hi,7),'i');cfg[:,1]=2;cfg[:,2]=-1;cfg[:,3]=-1;cfg[:,5]=45;cfg[:,6]=300
 source=np.zeros((1,hi,5),'i');source[0,:,3]=1
 protect=np.zeros((1,8),'i');protect[0,5]=1
 review=np.zeros((hi,2),'i');review[:,1]=5
 for i in prange(len(z)):
  d=z[i,0]
  if d<lo:continue
  sel=np.full((1,hi),-1,'i');sel[0,d]=i
  for f in range(len(kinds)):
   a=run26(d,min(hi,d+8),cfg,review,ex[0],ex[1],protect,kinds[f],False,source,sel,*s)[0]
   out[i,f,0]=a[5];out[i,f,1]=a[4];out[i,f,2]=a[6]
   out[i,f,3]=a[11];out[i,f,4]=a[12];out[i,f,5]=a[18];out[i,f,6]=a[15];out[i,f,7]=a[14]
 return out
def evaluate():
 tic=time.time();s=engine29();ex=extra()
 a=singles(s,ex,np.array([0,10,11,3,12,2,6],'i'),start,T)
 np.save(work/'standalone',a)
 use=s[0][:,0]>=start
 assert np.isfinite(a[use]).all() and (a[use,:,2:5].sum(-1)==1).all()
 print(len(a[use]),a[use,:,2:5].sum(0),round(time.time()-tic,2),flush=True)
def binned(mask,p,y,bench,sim):
 ind=np.flatnonzero(mask&(y>=0)&np.isfinite(p))
 v=p[ind];a=y[ind];prior=bench[ind]
 n=len(a);pos=int(a.sum());neg=n-pos
 r=np.argsort(v,kind='stable')
 vals,ix,cnt=np.unique(v[r],return_index=True,return_counts=True)
 mid=np.repeat(ix+(cnt+1)/2,cnt)
 auc=float((mid[a[r]==1].sum()-pos*(pos+1)/2)/(pos*neg)) if pos*neg else None
 brier=float(np.mean((v-a)**2))
 original=float(np.mean((prior-a)**2))
 buckets=[]
 for q in np.array_split(ind[r],5):
  line=dict(n=len(q),estimate=float(p[q].mean(dtype='d')),actual=float(y[q].mean()),prior=float(bench[q].mean(dtype='d')),fromScore=float(p[q].min()),toScore=float(p[q].max()),rates=sim[q,:,0].mean(0).tolist(),filled=int(sim[q,0,2:4].sum()),open=int(sim[q,0,3].sum()),gain=int((sim[q,0,0]>0).sum()),risk=float(sim[q,0,1].mean()))
  buckets.append(line)
 return dict(n=n,pos=pos,auc=auc,brier=brier,prior=original,skill=1.-brier/original,bins=buckets)
def report():
 t=np.load(work/'input.npz');src=t['src'];pred=t['pred']
 y=np.load(work/'labels.npy');terminal=np.load(work/'terminal.npy')
 np.testing.assert_equal(y[:,0],src)
 assert hsh(y)==get(pub/'labels_audit.json')['sha256']==get(pub/'fit.json')['signature']
 z,x=data();d,k,j,_=z[src].T
 sim=np.load(work/'standalone.npy');qi=np.maximum(0,np.searchsorted(qs,d,side='right')-1)
 slot=np.searchsorted(bands29,k,side='right')-1;prior=priors()[qi,slot]
 gates=np.column_stack([np.isin(src,np.load(old25/'build'/f'policy{m}.npz')['ix']) for m in range(3)])
 out=dict(models={},scenarios=[scLabels[t] for t in (0,1,2,3,4,5,6)],groups=['all',*names],labels=outcomes,periods=['全部 156 周','前 104 周','后 52 周','首次便收过昨高','先突破再入池','前 6 根入池','第 7 根起入池'])
 rs=[['系统','区间','目标','样本','正例数','AUC','均方误差','分时基准误差','相对改善','五分组','组内样本','预测均值','实际占比','可成交数','未平仓数','盈利数','单笔最大回撤均值',*out['scenarios']]]
 for who,use in zip(out['groups'],[np.ones(len(y),bool),*gates.T]):
  g=use&(d>=start)
  rec=[]
  for period,mask in enumerate([g,g&(d<anchor),g&(d>=anchor),g&(k==y[:,1]),g&(k>y[:,1]),g&(k<6),g&(k>=6)]):
   org=[]
   for u in range(4):
    a=binned(mask,pred[:,u],y[:,2+u],prior[:,u],sim);org.append(a)
    for b,r in enumerate(a['bins'],1):
     rs.append([people[names.index(who)] if who in names else '公共池',out['periods'][period],outcomes[u],a['n'],a['pos'],a['auc'],a['brier'],a['prior'],a['skill'],b,r['n'],r['estimate'],r['actual'],r['filled'],r['open'],r['gain'],r['risk'],*r['rates']])
   rec.append(org)
  out['models'][who]=rec
  print(who,int(g.sum()),[(round(c['auc'],3),round(c['skill'],3),[round(v['rates'][0]*100,3) for v in c['bins']]) for c in rec[0]],flush=True)
 out['n']=int((d>=start).sum());out['open']=int(np.nansum(sim[:,0,3]));out['fills']=int(np.nansum(sim[:,0,2:4]))
 save(pub/'diagnostics.json',out);table(pub/'calibration.csv',rs)
 with (pub/'candidates.csv').open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f)
  writer.writerow(['日期','证券代码','名称','首次收过昨高','首次入池','昨日高价','信号价','收盘价','后续根数','高于昨高根数',*people,*[a+'估计' for a in outcomes],*[a+'实际' for a in outcomes],*['训练时段频率'+a for a in outcomes],'是否清仓','是否未平仓','是否未成交','模拟费用','单笔最大回撤','实际初始权重',*out['scenarios']])
  for i in np.flatnonzero(d>=start):
   base,close,high,count,bars=terminal[i]
   unk=y[i,2]<0
   writer.writerow([date(d[i]),code(j[i]),str(basic.stock_name.iloc[j[i]]),times[y[i,1]],times[k[i]],high/100.,base/100.,'' if unk else close/100.,bars,'' if unk else count,*gates[i].astype(int),*[q if np.isfinite(q) else '' for q in pred[i]],*[int(q) if q>=0 else '' for q in y[i,2:]],*[q if q>=0 else '' for q in prior[i]],*sim[i,0,2:6],sim[i,0,1],sim[i,0,6],*sim[i,:,0]])
if __name__=='__main__':
 if not (work/'standalone.npy').exists():evaluate()
 report()
