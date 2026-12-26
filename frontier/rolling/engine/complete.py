"""Overlay only absent sessions for the former ticker. No raw cache is overwritten."""
from market import *
import hashlib,json
j=codes.get_loc('302132')
x=dict(np.load(path/'daily.npz'))
a=loadbars('r+')
report={}
for year in [2024,2023,2022]:
 p=ROOT/f'{year}-300114.parquet'
 df=pd.read_parquet(p)
 df=df.sort_values(['trade_date','minute'])
 keys=['open','high','low','close','volume_source','amount_source']
 df[keys]=df[keys].astype(float)
 g=df.groupby('trade_date',sort=True)
 ii=dates.get_indexer(pd.to_datetime(list(g.groups)))
 assert (g.size()==241).all() and set(df.symbol)=={'SZ.300114'} and not df.duplicated(['trade_date','minute']).any()
 assert np.all(ii>=offset)
 check=[np.sum(np.abs(v-x[k][ii,j])<.011).item() for k,v in zip(['op','hi','lo','cl'],[g.open.first(),g.high.max(),g.low.min(),g.close.last()])]
 assert min(check[1:])==len(ii) and check[0]>=len(ii)-int(year==2022)
 ratio=g.volume_source.sum()*100/x['vol'][ii,j];amount=g.amount_source.sum()/x['amt'][ii,j]
 assert .995<ratio.median()<1.005 and .995<amount.median()<1.005
 valid=df[df.minute!='0930'].copy()
 times=np.array(valid.minute.str[:2].astype(int)*60+valid.minute.str[2:].astype(int))
 assert np.array_equal(np.unique(times),np.r_[571:691,781:901])
 valid['slot']=ticks(((times+4)//5)*5)
 tf=valid.groupby(['trade_date','slot'],sort=True)
 bars=tf.agg(dict(open='first',high='max',low='min',close='last',volume_source='sum',amount_source='sum')).to_numpy().reshape(len(ii),48,6)
 bars[:,:,:5]=np.rint(bars[:,:,:5]*100)
 bars[:,:,5]=np.rint(bars[:,:,5]/100)
 assert bars.max()<2**31
 empty=~(a[ii-offset,j,:,3]>0).any(axis=1)
 if year==2024:
  original=np.memmap(SOURCE/'cache/bars-all.i32',mode='r',dtype=np.int32,shape=(723,N,48,6))
  empty=~(original[:len(ii),j,:,3]>0).any(axis=1)
 a[ii[empty]-offset,j,:,:]=bars[empty]
 report[year]=dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),days=len(ii),match=check,lotRatio=float(ratio.median()),amountRatio=float(amount.median()),filled=int(empty.sum()),rows=int(len(df)))
 print(year,report[year],flush=True)
a.flush()
counts=[]
for d in range(len(a)):
 i=offset+d
 obs=x['vol'][i]>0;rows=a[d,:,:,3]>0
 counts.append([int(obs.sum()),int((obs&rows.any(axis=1)).sum()),int((obs&rows.all(axis=1)).sum()),int(rows.sum())])
q=pd.DataFrame(counts,index=dates[offset:],columns=['traded','hasBars','has48','bars'])
q.to_csv(path/'coverage.csv',index_label='date')
print(q.groupby(q.index.year).sum(),q.loc['2024':].sum())
report['source']='https://huggingface.co/datasets/yuanbosz/a-share-minute-bars/tree/64bd5cd55f5c30ab414f615f348226fec1afebce/tables/minute_bars/year%3D2024'
(path/'coverage.json').write_text(json.dumps(report,indent=2))
