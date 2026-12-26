"""Execute in a fresh working directory containing the immutable data inputs."""
import time,json,hashlib,sys
from pathlib import Path
import market
if __name__=='__main__':
 start=time.time()
 if '--prepared' not in sys.argv:market.make()
 import build,verify
 verify.micro()
 verify.chronology()
 import tuning as t
 result={}
 for m,key in enumerate(t.keys):
  result[key]=t.tune(m)
  print('Frozen',key,result[key],time.time()-start,flush=True)
 freeze=t.out/'frozen.json'
 freeze.write_text(json.dumps(result,indent=2))
 import sensitivity
 sensitivity.challenge()
 print('Freeze checksum',hashlib.sha256(freeze.read_bytes()).hexdigest(),flush=True)
 import report,finalaudit
 report.main()
 finalaudit.audit()
 print('Completed',time.time()-start,flush=True)
