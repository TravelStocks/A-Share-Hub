from market import *
import json,os,hashlib
os.environ['NUMBA_CACHE_DIR']=str(path/'jit')
sys.path.append(str(SOURCE))
import engine as old
ref=json.loads((SOURCE/'results/results.json').read_text(encoding='utf-8'))
frozen=json.loads((SOURCE/'results/frozen.json').read_text(encoding='utf8'))
now=np.load(path/'signals.npz');prior=np.load(SOURCE/'cache/signals.npz')
split=dates.searchsorted('2024-01-02')-offset
evidence={}
for m,k in enumerate(['moon','bibabu','laiqu']):
 def get(s,i):
  return {(d,int(z[1]),int(z[2]),int(z[3])) for d in range(723) for z in s['sig'][m,d+i,:int(s['n'][m,d+i])]}
 a,b0=[dict(sig=q['sig'],n=q['n']) for q in (prior,now)]
 before,after=get(a,0),get(b0,split)
 results={}
 for label,start in [('full',split),('test',old.ix('2026-01-01'))]:
  metrics,ws,daily,log=old.run(m,frozen[k]['params'],start,D-offset,detail=True)
  expected=ref['models'][k]['stats'][label]
  origtrades=ref['models'][k]['trades' if label=='full' else 'testTrades']
  assert len(log)==len(origtrades)
  for tx,r in zip(origtrades,log):
   assert tx['exit'][:10]==str(dates[int(r[11])+offset].date())
   h=570+int(r[12])*5+(90 if r[12]>=24 else 0)
   assert tx['exit'][11:]==f'{h//60:02d}:{h%60:02d}'
   assert abs(tx['sell']-r[13])<1e-8 and abs(tx['net']-r[16])<1e-9
  got={(dates[int(r[0])+offset].strftime('%Y-%m-%d'),codes[int(r[2])],float(r[7]),int(r[8])) for r in log}
  priorfills={(r['entry'][:10],r['code'],r['buy'],r['shares']) for r in origtrades}
  results[label]=dict(weekly=float(metrics[1]),dd=float(metrics[2]),count=int(metrics[6]),changed=len(got^priorfills),maxDiff=max(abs(float(v)-expected[j]) for j,v in zip(old.names,metrics)))
 evidence[k]=dict(previous=len(before),now=len(after),overlap=len(before&after),removed=len(before-after),added=len(after-before),**results)
 print(k,evidence[k])
(path/'recheck.json').write_text(json.dumps(evidence,indent=2))
