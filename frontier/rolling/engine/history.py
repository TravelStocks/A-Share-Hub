from market import *
import json,gzip,hashlib
from collections import Counter
import warnings
warnings.filterwarnings('ignore',category=RuntimeWarning)
def grid(df,col,default=np.nan,dtype=np.float32,day='date'):
 arr=np.full((D,N),default,dtype)
 ii,jj=dates.get_indexer(pd.to_datetime(df[day])),codes.get_indexer(df.stock_code)
 m=(ii>=0)&(jj>=0)
 arr[ii[m],jj[m]]=df[col].values[m];return arr
def roll(a,n,mode='mean'):
 return getattr(pd.DataFrame(a).rolling(n),mode)().to_numpy(dtype=np.float32)
def lag(a,n=1):
 d=np.full_like(a,np.nan);d[n:]=a[:-n];return d
def fill(a):
 return pd.DataFrame(a).ffill().to_numpy()
def px(x):return np.floor(x.astype(np.float64)*100+.50001)/100
def day():
 df=pd.read_parquet(b/'daily.parquet',filters=[('date','>=',dates[0])])
 cl,hi,lo,op,vol,amt=[grid(df,k) for k in ['close','high','low','open','volume','amount']]
 df=pd.read_parquet(b/'valuation.parquet',columns=['stock_code','date','is_st'],filters=[('date','>=',dates[0])])
 st=grid(df,'is_st')
 af=pd.read_parquet(b/'adj_factor.parquet')
 af['ex_date']=pd.to_datetime(af.ex_date)
 af=af.sort_values('ex_date',kind='stable')
 af.loc[af.ex_date<dates[0],'ex_date']=dates[0]
 af=af.drop_duplicates(['ex_date','stock_code'],keep='last')
 fac=np.nan_to_num(fill(grid(af,'back_factor',dtype=np.float64,day='ex_date')),nan=1)
 ratios=fac[1:]/fac[:-1];print('factor range',np.nanmin(ratios),np.nanmax(ratios),np.sum(ratios>1.5),flush=True)
 assert fac[dates.get_loc('2024-05-21'),codes.get_loc('002572')]/fac[dates.get_loc('2024-05-20'),codes.get_loc('002572')]<1.06
 index=pd.read_parquet(b/'index_daily.parquet').pivot(index='date',columns='index_code',values='close').reindex(dates)
 idx=index[['000300','000001']].to_numpy(copy=True)
 sw=pd.read_csv(SOURCE/'raw/all-industry.csv',dtype=str,keep_default_na=False)
 sw['id']=pd.factorize(sw.industry,sort=True)[0]+1
 sw.loc[sw.industry=='','id']=0
 sw['date']=pd.to_datetime(sw.date)
 sw.loc[sw.date<dates[0],'date']=dates[0]
 sw=sw.drop_duplicates(['date','stock_code'],keep='last')
 groups=np.nan_to_num(fill(grid(sw,'id'))).astype(np.int16)
 tail=dict(np.load(SOURCE/'cache/daily.npz'))
 pack=dict(cl=cl,hi=hi,lo=lo,op=op,vol=vol,amt=amt,st=st,fac=fac,idx=idx,groups=groups)
 for key,mat in pack.items():
  v=tail[key]
  mat[-len(v):]=v
 old=codes.get_loc('300114');new=codes.get_loc('302132')
 first=dates.get_loc('2023-09-01')
 for a in (cl,op,lo,hi,amt,st,vol):a[:first,old]=np.nan
 groups[:first,old]=0
 fac[:first,new]=fac[:first,old]
 assert np.isfinite(idx).all()
 np.savez(path/'daily',**pack)
def features():
 x=dict(np.load(path/'daily.npz'))
 cl,hi,lo,op,vol,amt,st,fac,idx,groups=[x[k] for k in ('cl','hi','lo','op','vol','amt','st','fac','idx','groups')]
 assert np.isfinite(idx[:cut]).all()
 g=np.array(codes.str.startswith(('30','68')))
 adj=(cl*fac).astype('f');ref=px(lag(fill(adj))/fac)
 change=cl/ref-1;advance=(change>.0001)
 up=px(ref*(1+np.where(g,.2,.1)))
 down=px(ref*(1-np.where(g,.2,np.where((dates.to_numpy()[:,None]<np.datetime64('2026-07-06'))&(st==1),.05,.1))))
 lmt=(cl>=up-.001)&(st==0)
 hit=(hi>=up-.001)&(st==0)
 r3=adj/lag(adj,3)-1;r5=adj/lag(adj,5)-1;r20=adj/lag(adj,20)-1
 ma5=roll(adj,5)/fac;ma20=roll(adj,20)/fac
 value=amt/1e8;v5=roll(value,5)
 vwap=np.clip(amt/vol,lo,hi)
 prev5high=roll(hi*fac,5,'max')/fac
 br=np.nansum(advance,axis=1)/np.maximum(1,np.nansum(abs(change)>.0001,axis=1))
 mg=groups.max()+1;lead=np.zeros_like(cl);width=np.zeros_like(cl);hot=np.zeros_like(cl)
 for t in range(D):
  z=groups[t];m=np.isfinite(r3[t])&(z>0)&(st[t]==0)
  def sums(y):return np.bincount(z[m],weights=y[m],minlength=mg)
  n=sums(np.ones(N));r=sums(np.clip(r3[t],-.3,.3))/np.maximum(n,1)
  w=sums(advance[t])/np.maximum(n,1)
  lead[t]=np.where(n>=4,r,0)[z];width[t]=np.where(n>=4,w,0)[z];hot[t]=sums(change[t]>=.03)[z]
 active=(st==0)&(cl>=2)&(value>=1)&(v5>=.5)&(roll(np.where(vol>0,adj,np.nan),21)>0)&(vol>0)
 pos=(cl-lo)/np.maximum(.01,hi-lo)
 priorlimit=roll(lmt.astype('f'),5,'max')>0
 ratio=value/v5
 # Three independent prior-close ranking methods. No use of today's cross section.
 m0=active&(value>=3)&(change>=.015)&(cl>=ma5*.995)&(hot>=2)&(lead>-.01)
 score0=5*lead+change*.9+.06*pos+.022*np.log(value)+.025*np.minimum(2,ratio)+.035*np.minimum(hot,5)+.015*lmt
 m1=active&~g&(priorlimit|hit|((change>.035)&(ratio>1.15)))&(hot>=2)&(groups>0)
 score1=lead*3+change+.07*lmt+.055*hit+.02*np.log(value)+.04*np.minimum(2,ratio)-.28*np.maximum(0,r5-.22)+.01*np.minimum(8,hot)
 m2=active&~g&(groups>0)&(lead>0)&(cl>=ma20)&(r5>-.025)&(r20>0)&(cl>=prev5high*.89)
 score2=lead*2.5+.16*width+.03*np.log(value)+.06*pos+.22*r5+.14*r20-.55*np.maximum(change-.055,0)
 rank=[]
 for mask,score in zip([m0,m1,m2],[score0,score1,score2]):
  # Limit picks per group. Ties broken by code.
  result=np.full((D,32),-1,np.int32)
  for i in range(offset-1,D):
   order=np.flatnonzero(mask[i]&np.isfinite(score[i]))
   used=Counter();k=0
   for j in order[np.argsort(-score[i,order],kind='stable')]:
    if used[groups[i,j]]>=3:continue
    result[i,k]=j;k+=1;used[groups[i,j]]+=1
    if k==32:break
  rank.append(result)
  print('pool',np.sum(result[offset-1:-1]>=0),flush=True)
 ma=roll(idx[:,0:1],20)[:,0]
 env=np.column_stack([br,idx[:,0]/ma-1,ma/lag(ma,5)-1,idx[:,1]/lag(idx[:,1])-1,lmt.sum(axis=1),((cl<=down+.001)&(st==0)).sum(axis=1)])
 np.savez(path/'features',ref=ref,up=up,down=down,change=change,vwap=vwap,high5=prev5high,lead=lead,width=width,ratio=ratio,rank=np.array(rank),env=env,growth=g,lmt=lmt,hit=hit,ma5=ma5)
if __name__=='__main__':
 day();features()
