"""Hold the voting and sizing parameters constant, but re-estimate rule memberships before each quarter."""
from choose31 import *
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle30(m,engine);state=market31(m);bank=get(work/f'team{m}.json')
  for key in ['front','full']:
   item=dict(bank[key],rolling=bank)
   if not (work/f'rollingchoose{m}-{key}.json').exists():evaluate(m,p,ex,state,item)
  del p,a;gc.collect()
