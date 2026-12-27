"""Isolated rebuild for volume-unit discontinuities. No writes to any previous round."""
from common18 import *
import subprocess,shutil
dest=root/'clean'
cache=dest/'cache'
old=parent/'round17'
def patch():
 cache.mkdir(exist_ok=True,parents=True)
 src=loadbars()
 for n in ['daily.npz','features.npz']:
  if not (cache/n).exists():shutil.copyfile(old/'cache'/n,cache/n)
 out=cache/'bars-all.i32'
 if not out.exists():shutil.copyfile(parent/'round3/cache/bars-all.i32',out)
 assert out.stat().st_size==src.nbytes and not out.samefile(parent/'round3/cache/bars-all.i32')
 tape=np.memmap(out,dtype=np.int32,mode='r+',shape=src.shape)
 j=codes.get_loc('689009')
 q=src[:,j].astype(float)
 r=1e4*q[:,:,5]/np.maximum(1.,q[:,:,4]*q[:,:,3])
 valid=(r>.008)&(r<.02)&(q[:,:,4]>0)
 assert valid.sum()==27976 and not (q[:,:,4][valid]%100).any()
 tape[:,j,:,4][valid]=src[:,j,:,4][valid]//100
 tape.flush()
 for d in range(0,len(ds),32):
  a=src[d:d+32].copy()
  idx=valid[d:d+32]
  a[:,j,:,4][idx]//=100
  np.testing.assert_array_equal(a,tape[d:d+32])
 print('volume audit passed',valid.sum(),flush=True)
def source(nrows=201591):
 for v in (3,7,8,9,16):
  base=old/f'round{v}';to=dest/f'round{v}'
  for folder in [to/'build',to/'release']:folder.mkdir(exist_ok=True,parents=True)
  for p in base.glob('*.py'):
   text=p.read_text(encoding='utf-8-sig')
   for name in ('ROOT','HERE'):
    text=text.replace(f"{name}.parent.parent/'round3/cache/bars-all.i32'",f"{name}.parent/'cache/bars-all.i32'")
   text=text.replace("ROOT.parent/'round3/cache/bars-all.i32'","ROOT/'cache/bars-all.i32'").replace('WORK.parent / "round3/cache/bars-all.i32"','WORK / "cache/bars-all.i32"')
   text=text.replace(".parent/'round5/",".parent.parent/'round5/").replace("ROOT.parent.parent/'round3/ml'","ROOT.parent.parent.parent/'round3/ml'").replace("ROOT.parent.parent/'round2'","ROOT.parent.parent.parent/'round2'")
   text=text.replace('201591',str(nrows))
   if p.name=="scan.py":text=text.replace("here.parent.parent/", "here.parent.parent.parent/")
   compile(text,p.name,'exec')
   (to/p.name).write_text(text,encoding='utf8')
def call(path):
 env=os.environ.copy()
 env['PYTHONPATH']=str(dest/'round3');env['NUMBA_NUM_THREADS']='4'
 with (work/('clean-'+Path(path).stem+'.log')).open('w',encoding='utf8') as f:
  subprocess.run([sys.executable,'-B','-u',str(dest/path)],check=True,stdout=f,env=env)
 print('done',path,flush=True)
def compare():
 def one(base):
  a=np.memmap(base/'build/ids.i32',mode='r',dtype='i4').reshape(-1,4)
  return a,(a[:,0].astype('i8')*12+a[:,1])*N+a[:,2]
 a,b=one(old);u,v=one(dest)
 same,i,j=np.intersect1d(b,v,assume_unique=True,return_indices=True)
 changes=[]
 for tag,x,idx in [('added',u,np.flatnonzero(~np.isin(v,b))),('removed',a,np.flatnonzero(~np.isin(b,v))),('changed',u,j[a[i,3]!=u[j,3]])]:
  for d,k,s,f in x[idx]:changes.append([tag,date(d),int(k),str(codes[s]),int(f)])
 info=dict(before=len(a),after=len(u),common=len(i),earlyBefore=int((a[:,1]==0).sum()),earlyAfter=int((u[:,1]==0).sum()),changes=changes)
 save(dist/'clean.json',info)
 print('candidates',len(a),len(u),len(changes),flush=True)
 return info['earlyAfter']
def main():
 if len(sys.argv)==1:patch()
 if "post" not in sys.argv:source();call('round7/scan.py')
 source(compare())
 from concurrent.futures import ThreadPoolExecutor
 jobs=['round8/memory_features.py','round8/inputs.py','round9/capital.py','round9/peer.py']
 with ThreadPoolExecutor(2) as pool:list(pool.map(call,jobs))
 with ThreadPoolExecutor(2) as pool:list(pool.map(call,['round16/sector16.py','round16/core16.py']))
 print('ready',flush=True)
if __name__=='__main__':main()
