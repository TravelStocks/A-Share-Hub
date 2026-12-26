"""Paired comparisons by calendar week, together with daily signal identities."""
from stability import *
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'release'
def main():
 index=block_indices(156)
 report=read(root/'report.json')
 pairs={}
 for name,rows in report['models'].items():
  a=rows['accounts']
  pairs[name]={}
  for tag,base in [('retry','skip'),('compact','omit'),('fixed','prior'),('walk','base'),('robust','clock'),('replace','clock'),('best','clock')]:
   target,control=[read(root/(name+'-'+k+'.json')) for k in [tag,base]]
   delta=np.array(a[tag]['weekly'])[:,0]-np.array(a[base]['weekly'])[:,0]
   diff=sum(x[5]!=y[5] for x,y in zip(target['daily'],control['daily'],strict=True))
   if tag in ('retry','compact'):
    assert a[tag]['flow']['switched']==diff
    assert all(t.get('books',[t['rule'][0]])[0]==c['rule'][0] and t['rule'][1:]==c['rule'][1:] for t,c in zip(a[tag]['quarters'],a[base]['quarters'],strict=True))
    for x,y,why in zip(target['daily'],control['daily'],target['why'],strict=True):
     if x[5]!=y[5]:assert not y[5] and x[5]==why[4][0] and not why[3][1] and why[4][1]
   ci=interval(delta[index].mean(axis=1))
   pairs[name][tag]=dict(base=base,mean=float(delta.mean()),ci=ci,dates=diff,
     buys=sum(x[5]!=y[5] and x[6]=='开仓' for x,y in zip(target['daily'],control['daily'])),
     delay=a[tag]['stress']['delay']['ret']-a[base]['stress']['delay']['ret'])
   if tag in ('retry','compact'):print(name,tag,pairs[name][tag])
 (root/'pairs.json').write_text(json.dumps(pairs,allow_nan=False,separators=(',',':')),encoding='utf8')
if __name__=='__main__':main()
