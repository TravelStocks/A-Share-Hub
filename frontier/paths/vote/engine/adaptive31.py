"""Choose the outer thresholds strictly from earlier quarters' forward recommendations."""
from choose31 import *
if __name__=='__main__':
 engine=execution();ex=extra()
 for m in range(3):
  p,a=bundle30(m,engine);state=market31(m);bank=get(work/f'team{m}.json')
  for key,window in bank.items():
   if not key.startswith('Q') or window['hi']<qs[8]:continue
   left=max(start,window['hi']-360)
   source={k:q for k,q in bank.items() if k.startswith('Q') and q['hi']<window['hi'] and q['end']>left}
   assert max(q['end'] for q in source.values())==window['hi']
   item=dict(window,rolling=source,lo=left)
   if not (work/f'rollingchoose{m}-{key}.json').exists():evaluate(m,p,ex,state,item)
  del p,a;gc.collect()
