from common18 import *
import subprocess
from concurrent.futures import ThreadPoolExecutor
def step(*args):
 cmd=[sys.executable,'-B','-u',*args]
 with (work/('-'.join(args)+'.log')).open('w',encoding='utf8') as f:
  subprocess.run(cmd,check=True,stdout=f)
 print('done',args,flush=True)
def more():
 step('micro18.py','--clean')
 step('grow18.py','1','clean')
def less():
 step('ridge18.py','--clean')
 step('grow18.py','0','clean')
if __name__=='__main__':
 with ThreadPoolExecutor(2) as pool:
  jobs=[pool.submit(f) for f in (less,more)]
  for job in jobs:job.result()
 step('select18.py','clean')
