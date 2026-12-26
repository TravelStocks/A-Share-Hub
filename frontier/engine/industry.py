from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from collections import defaultdict
import pandas as pd,hashlib
archive=Path('raw/shenwan.zip').read_bytes()
assert hashlib.sha256(archive).hexdigest()=='6ffbbb601c3be02fe5e069b4e98dba73196cd2ca6762d71068e3719765c2e8d8'
with ZipFile(BytesIO(archive)) as z:
 def load(k):
  df=pd.read_parquet(BytesIO(z.read('shenwan_industry/industry_'+k+'.parquet')))
  return df.loc[df.level==2]
 events=pd.concat([load('initial').assign(action='ADD'),load('changes')])
 final=load('latest')
active=defaultdict(set);rows=[]
for day,batch in events.groupby('date',sort=True):
 for r in batch.itertuples(index=False):
  if r.action=='ADD':active[r.symbol].add(r.industry_code)
  elif r.action=='REMOVE':active[r.symbol].remove(r.industry_code)
  else:raise ValueError(r.action)
 for symbol in sorted(batch.symbol.unique()):
  if symbol.endswith(('.SH','.SZ')) and symbol[:2] in ('00','60','30','68'):
   gs=active[symbol];rows.append([day,symbol[:6],next(iter(gs)) if len(gs)==1 else ''])
assert {(s,g) for s,v in active.items() for g in v}==set(zip(final.symbol,final.industry_code))
df=pd.DataFrame(rows,columns=['date','stock_code','industry'])
df.to_csv('raw/all-industry.csv',index=False)
print(df.date.max(),df.stock_code.nunique())
