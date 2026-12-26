"""Compare frozen opening plans and extended windows, including inventory displacement, cost and size changes."""
from pathlib import Path
import json,csv,shutil
import numpy as np
here=Path(__file__).resolve().parent;dest=here/'release'
def report(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def csvfile(path):
 with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def book(name,accounts,closed):
 rows=report(dest/(name+'.json'))['orders']
 acct=accounts[name];d={}
 for r in rows:
  if r['action']=='开仓':
   date=r['date']
   assert date not in d
   d[date]=dict(time=r['time'],code=r['code'],pnl=None)
 for r in closed:
  if r['account']==name:
   day=r['entry'][:10]
   assert d[day]['code']==r['code']
   d[day].update(pnl=float(r['net']))
 opens=[x for x in d.values() if x['pnl'] is None]
 assert len(opens)==acct['open']
 if opens:opens[0]['pnl']=acct['openPnl']
 assert abs(sum(x['pnl'] for x in d.values())+100000-acct['end_nav'])<.0001
 daylog=csvfile(dest/(name+'-daily.csv'))
 before={r['date']:daylog[i-1]['holding'] if i else '' for i,r in enumerate(daylog)}
 halted={r['date']:int(r['paused']) for r in daylog}
 cleared={r['date']:r['time'] for r in rows if r['action']=='清仓'}
 def unavailable(day):
  if before[day] and cleared.get(day,'99:99')>='09:35':return '原仓未清'
  if halted[day]:return '周内暂停'
  return '下单约束'
 return d,unavailable
def compare(key,accounts,closed):
 base,baseWhy=book(key+'-fixed',accounts,closed)
 new,newWhy=book(key+'-extend',accounts,closed)
 entries=[];groups={};reason={}
 for day in sorted(set(base)|set(new)):
  prior=base.get(day);extra=new.get(day)
  cause=''
  if prior and extra:
   kind='shared';assert prior['code']==extra['code'] and prior['time']==extra['time']=='09:35'
  elif prior:kind='missed';cause=newWhy(day)
  elif extra['time']=='09:35':kind='restored';cause=baseWhy(day)
  else:kind='later'
  if cause:reason[kind+cause]=reason.get(kind+cause,0)+1
  a=prior['pnl'] if prior else 0.;b=extra['pnl'] if extra else 0.
  x=groups.setdefault(kind,dict(n=0,before=0.,after=0.,difference=0.))
  x['n']+=1;x['before']+=a;x['after']+=b;x['difference']+=b-a
  entries.append([day,(prior or extra)['code'],(prior or extra)['time'],kind,cause,a,b,b-a])
 delta=accounts[key+'-extend']['end_nav']-accounts[key+'-fixed']['end_nav']
 assert abs(sum(x['difference'] for x in groups.values())-delta)<.00001
 with (dest/(key+'-pairs.csv')).open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow('date code time group absentReason openingNet extendedNet difference'.split());w.writerows(entries)
 return dict(groups=groups,reasons=reason,delta=delta)
def main():
 audit=report(here/'audit/audit.json')
 assert not audit['errors'] and len(audit['accounts'])==24
 source=report(dest/'report.json')
 closed=csvfile(here/'audit/trades.csv')
 # Circular moving-block percentile intervals describe uncertainty of the observed return path.
 rng=np.random.default_rng(72026)
 grid=((rng.integers(0,156,(20000,39,1))+np.arange(4))%156).reshape(20000,156)
 def interval(x):return np.quantile(x[grid].mean(axis=1),[.025,.975]).tolist()
 rows={}
 for key,item in source['models'].items():
  def weekly(v):return np.array([float(t['ret']) for t in csvfile(dest/(key+'-'+v+'-weeks.csv'))])
  fixed=weekly('fixed')
  pair=compare(key,audit['accounts'],closed);rows[key]=pair
  pair['sample']={}
  for case,r in item['cases'].items():
   z=weekly(case)
   a=audit['accounts'][key+'-'+case];s=r['summary']
   for field in ('ret','dd','worst','mdd','fees'):assert abs(a[field]-s[field])<1.e-6
   assert a['trades']==s['count'] and a['buys']==r['entries']
   pair['sample'][case]=dict(range=interval(z),delta=float(np.mean(z-fixed)),paired=interval(z-fixed))
  print(key,pair['groups'],pair['reasons'],pair['sample']['extend'])
 print('verified fills',sum(v['buys']+v['sells'] for v in audit['accounts'].values()),'closed',len(closed))
 for file in ['audit.json','prefix.json']:
  shutil.copyfile(here/'audit'/file,dest/file)
 (dest/'pairs.json').write_text(json.dumps(rows,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
if __name__=='__main__':main()
