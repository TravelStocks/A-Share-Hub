"""Prepare copies of the original calculation modules with a private data/output root."""
from pathlib import Path as P
import os,sys,json,numpy as np
root=P(__file__).resolve().parent
src=root.parent
if __name__=='__main__':
 assert (root/'release/universe.json').exists()
 ids=np.memmap(root/'build/ids.i32',mode='r',dtype='i4').reshape(-1,4)
 size=int((ids[:,1]==0).sum())
 print('new morning rows',size)
 sets={3:['market','history'],7:['scan','moon','bibabu','laiqu','plans'],8:['memory_features','inputs','train','choices8','sim8'],9:['capital','peer','opening','strategy']}
 for n,scripts in sets.items():
  d=root/f'round{n}'
  d.mkdir(exist_ok=True)
  for folder in ('build','release'):(d/folder).mkdir(exist_ok=True)
  for name in scripts:
   p=src/d.name/(name+'.py')
   code=p.read_text(encoding='utf-8-sig')
   if n==3 and name=='market':
    code=code.replace("ROOT.parent/'round2'","ROOT.parent.parent/'round2'").replace("path=ROOT/'cache'","path=ROOT.parent/'cache'")
    code=code.replace("np.memmap(path/'bars-all.i32',dtype=np.int32,mode=mode", "np.memmap(ROOT.parent.parent/'round3/cache/bars-all.i32',dtype=np.int32,mode='r'")
    code=code.split('def make():')[0]
    assert 'mode=mode' not in code
   if n==7 and name=='scan':
    code=code.replace("out=here/'build'","out=here.parent/'build'")
   if name=='memory_features':
    code=code.replace("HERE.parent/'round7/build/ids.i32'","HERE.parent/'build/ids.i32'").replace("CACHE = HERE.parent/'round3/cache'","CACHE = HERE.parent/'cache'").replace("CACHE/'bars-all.i32'","HERE.parent.parent/'round3/cache/bars-all.i32'")
   if name=='capital':
    code=code.replace("WORK/'round5/","WORK.parent/'round5/").replace("WORK/'round7/build/ids.i32'","WORK/'build/ids.i32'")
   if name=='peer':
    code=code.replace("ROOT/'round5/","ROOT.parent/'round5/").replace("ROOT/'round7/build/ids.i32'","ROOT/'build/ids.i32'").replace("CACHE = ROOT/'round3/cache'","CACHE = ROOT/'cache'").replace("CACHE/'bars-all.i32'","ROOT.parent/'round3/cache/bars-all.i32'")
   code=code.replace("==201583","=="+str(size))
   code=code.replace("str(ROOT/'ml')","str(ROOT.parent.parent/'round3/ml')")
   compile(code,name,'exec')
   (d/p.name).write_text(code,encoding='utf8')
 print('staged',sum(len(v) for v in sets.values()))
