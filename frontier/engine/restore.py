from market import *
def restore(tape,cl,op,hi,lo,vol,amt,st):
 # Rebuild delist series separately. Direct vendor observations have priority over aggregation.
 unknown=~(cl[offset:cut]>0).any(axis=0)
 n=0;m=0;records=[];extra_rows=0
 for src in Path('laiqu/extra').glob('minutes*.parquet'):
  df=pd.read_parquet(src)
  tm=pd.to_datetime(df.datetime).to_numpy(dtype='datetime64[m]').astype(int)
  d=dates.get_indexer(tm.astype('datetime64[m]').astype('datetime64[D]'))
  j=codes.get_indexer(df.stock_code.astype(str).str.zfill(6))
  t=ticks(tm%1440)
  vals=df[['open','high','low','close','volume','amount']].to_numpy(dtype=float,copy=True)
  ok=(d>=offset)&(d<cut)&(t>=0)&(t<48)&(j>=0)&unknown[j]&(vals[:,4]>0)&(vals[:,:4].min(1)>0)&np.isfinite(vals).all(axis=1)
  vals[:,:4]=np.rint(vals[:,:4]*100);vals[:,5]=np.rint(vals[:,5]/100)
  extra_rows+=int((tape[d[ok]-offset,j[ok],t[ok],3]==0).sum())
  tape[d[ok]-offset,j[ok],t[ok]]=vals[ok].astype(np.int32)
 for j in np.where(unknown)[0]:
  a=tape[:cut-offset,j,:,:]
  active=(a[:,:,3]>0).any(axis=1)
  if not active.any():continue
  m+=1
  for d in np.flatnonzero(active):
   r=a[d];r=r[r[:,4]>0];i=d+offset
   if not len(r):continue
   op[i,j]=r[0,0]/100;cl[i,j]=r[-1,3]/100;hi[i,j]=r[:,1].max()/100;lo[i,j]=r[:,2].min()/100
   vol[i,j]=r[:,4].sum();amt[i,j]=r[:,5].sum()*100.;n+=1
  records.append((codes[j],int(sum(active))))
 pd.DataFrame(records,columns=['stock_code','days']).to_csv(path/'rebuilt.csv',index=False)
 extra=Path('bibabu/extra/daily.csv');count=0
 if not extra.exists():extra=Path('bibabu/extra/st.csv')
 if extra.exists():
  df=pd.read_csv(extra,dtype={'stock_code':str})
  ii=dates.get_indexer(pd.to_datetime(df.date));jj=codes.get_indexer(df.stock_code)
  ok=(ii>=offset)&(ii<cut)&(jj>=0)&unknown[jj]
  st[ii[ok],jj[ok]]=df.is_st.to_numpy()[ok];count=int(ok.sum())
  if 'close' in df:
   ok&=(df.tradestatus==1).to_numpy()&(df.volume>0).to_numpy()&(df.close>0).to_numpy()
   for name,arr in zip(('open','high','low','close','volume','amount'),(op,hi,lo,cl,vol,amt)):
    arr[ii[ok],jj[ok]]=df[name].to_numpy()[ok]
   print('vendor daily additions',ok.sum(),flush=True)
 print('restored',m,n,'ST rows',count,'new bars',extra_rows,flush=True)
