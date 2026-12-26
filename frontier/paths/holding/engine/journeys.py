"""Join independent attribution to executions. Separate changes on shared and displaced trades."""
from inputs import *
import csv,hashlib
def csv_rows(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def load(p):return json.loads(p.read_text(encoding='utf8'))
def paths():
 pack=load(public/'pack.json')
 old=load(public/'attribution.json')['round8']
 allrows=csv_rows(work/'audit/trades.csv')
 for id,m in pack['models'].items():
  for name,o in m['accounts'].items():
   key=id+'-'+name
   bars=csv_rows(public/(key+'-fills.csv'))
   trades=[row for row in allrows if row['round']=='round8' and row['account']==key]
   assert len(trades)==old[key]['entries']
   units=[];pos=0
   for t in trades:
    entry=bars[pos];assert entry['time']==t['entry'] and entry['side']=='B' and entry['code']==t['code']
    j=codes.get_loc(t['code'])
    pos+=1
    last=pos+int(t['sellFills'])
    sells=[]
    for b in bars[pos:last]:
     assert b['side']=='S' and b['code']==t['code']
     sells.append([b['time'],round(float(b['qty']),3),round(float(b['price']),5),round(float(b['fee']),2)])
    assert not sells or sells[-1][0]==t['exit'] or float(t['openQty'])>0
    pos=last
    shares=float(t['entryShares']);price=float(t['entryPrice']);before=float(t['entryEquity'])
    amt=[float(t[v]) for v in ('sameDay','overnight','later','costs','net')]
    assert abs(sum(amt[:4])-amt[4])<.00001
    units.append(dict(code=t['code'],name=str(basic.stock_name.iloc[j]),time=t['entry'],end=t['exit'],duration=int(t['daysHeld']),price=round(price,5),qty=int(shares),fee=round(float(entry['fee']),2),weight=round(price*shares/before,7),amounts=[round(v,5) for v in amt],due=entry['due'],sales=sells))
   assert pos==len(bars)
   if name=='prior':baseline=trades
   groups=None
   if name not in ('smart','fast','swing','free','guard'):
    origin={t['entry']:t for t in baseline};now={t['entry']:t for t in trades}
    groups={k:{'count':0,'delta':0.} for k in ('added','missed','common')}
    for date in sorted(set(origin)|set(now)):
     p=origin.get(date);q=now.get(date)
     if p and q:assert p['code']==q['code']
     g=groups['common' if p and q else 'added' if q else 'missed']
     g['count']+=1;g['delta']+=(float(q['net']) if q else 0)-(float(p['net']) if p else 0)
    assert abs(sum(g['delta'] for g in groups.values())-(old[key]['end_nav']-old[id+'-prior']['end_nav']))<1.e-5
   write(public/(key+'.json'),dict(key=key,trades=units,groups=groups))
 print('verified',len(old),'accounts',sum(a['entries'] for a in old.values()),'positions')
if __name__=='__main__':paths()
