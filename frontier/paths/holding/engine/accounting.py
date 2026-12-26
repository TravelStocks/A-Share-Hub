from pathlib import Path
import subprocess,sys,shutil
for script in ['emit.py','audit/ledger.py','audit/attribution.py']:
 subprocess.run([sys.executable,'-B',script],check=True)
for old,new in zip(['summary','audit','labels'],['attribution','ledger','labels']):
 shutil.copyfile(Path('audit',old+'.json'),Path('release',new+'.json'))
