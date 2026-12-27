import sys,time
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'round9'))
import opening as old
from opening import qs,T,asday,np,save
work=root/'round16/build'
dist=root/'round16/release'
if __name__=='__main__':
 end=time.monotonic()+240
 while not (root/'round8/build/training.json').is_file():
  assert time.monotonic()<end
  time.sleep(2)
 code=(root.parent/'round16/learn16.py').read_text(encoding='utf-8-sig')
 assert 'from catalog import *' in code
 exec(compile(code.replace('from catalog import *',''), 'learn16.py','exec'))
