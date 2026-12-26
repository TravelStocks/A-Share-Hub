from market import *
import json,subprocess,hashlib
KEYS=['moon','bibabu','laiqu']
def collect():
 raw=np.load(path/'signals.npz')
 alln=raw['n'];allsig=raw['sig']
 samples=[];finger={}
 for m,key in enumerate(KEYS):
  f=ROOT/key/'research.py';folder=path/key;folder.mkdir(exist_ok=True)
  env=dict(os.environ,**{key.upper()+'_OUT':str(folder)})
  subprocess.run([sys.executable,str(f)],env=env,check=True,cwd=ROOT)
  finger[key]=hashlib.sha256(f.read_bytes()).hexdigest()
  tmp=np.load(folder/'events.npz')
  n=tmp['n'];sig=tmp['sig']
  assert len(n)==D-offset
  rows=[]
  for i in range(len(n)):
   old=allsig[m,i,:alln[m,i]].copy()
   z=sig[i,:n[i]].copy()
   z[:,3]+=3
   z=np.vstack([old,z])
   assert np.isfinite(z).all() and np.all(z[:,0]==i)
   assert ((z[:,1]>=2)&(z[:,1]<=45)).all()
   z=z[np.lexsort((z[:,2],z[:,4],z[:,1]))]
   rows.append(z)
  arr=np.vstack(rows)
  samples.append(np.column_stack([arr,np.full(len(arr),m)]))
  print('Built',key,len(arr),flush=True)
 gathered=np.vstack(samples)
 np.save(path/'gathered.npy',gathered)
 (path/'modules.json').write_text(json.dumps(finger))
if __name__=='__main__':collect()
