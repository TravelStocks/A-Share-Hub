"""Export reasons for each session, including skipped orders, with the contemporaneous rival count."""
from plans import *
import csv
def run_export():
 ids,raw,x=read()
 y=np.load(out/'pred.npy')
 ranked=np.load(out/'ranked.npy')
 env=np.load(out/'state.npz')['env']
 gate=env_gates(env)
 keys=ids[:,0]*S+ids[:,1]
 edges=np.searchsorted(keys,np.arange(T*S+1))
 def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
 def pool(d,u,m,p,s):
  k=d*S+u;l,h=edges[k:k+2]
  flags=(ids[l:h,3]>>(m*4))&15
  ok=(flags&(1<<p))!=0 if p<4 else flags!=0
  if p==5:
   if not u:return 0
   earlier=ids[edges[k-1]:l];bits=np.zeros(N,np.int32)
   bits[earlier[:,2]]=(earlier[:,3]>>(m*4))&15
   ok&=(bits[ids[l:h,2]]&flags)!=0
  if s in (4,5):
   r,n,w=y[l:h].T
   ok&=n>0 if s==4 else (.5*r.astype(float)+.5*n.astype(float)+.016*(w.astype(float)-.35))>=.003
  return int(ok.sum())
 for m,key in enumerate(names):
  first=np.load(out/(key+'-first.npy'))
  for mode in json.loads((dest/'report.json').read_text(encoding='utf8'))['models'][key]['cases']:
   label=key+'-'+mode
   base=json.loads((dest/(label+'.json')).read_text(encoding='utf8'))
   daily=rows(dest/(label+'-daily.csv'))
   fills=rows(dest/(label+'-fills.csv'))
   buys={a['time'][:10]:a for a in fills if a['side']=='B'}
   sells={a['time'][:10]:a['time'][11:] for a in fills if a['side']=='S'}
   entries_today=0;log=[]
   for d in range(start,T):
    day=str(ds[d].date());a=daily[d-start]
    assert a['date']==day
    prev=daily[d-start-1] if d>start else {}
    plan=next(q for q in base['quarters'] if q['first']<=day<=q['end'])
    if plan['index']<0:
     log.append([day,'本季暂停开仓']);continue
    rule,r,size=plan['rule'];p,s,window,e=entries[rule]
    ix=first[rule,d]
    if ix<0:
     low,high=windows[window]
     passes=int(gate[d,low:high+1,e].sum())
     log.append([day,'环境条件未通过' if not passes else '环境通过，但无合格候选',passes,high-low+1]);continue
    _,u,j,_=ids[ix]
    count=pool(d,u,m,p,s)
    assert count>0 and ix==ranked[d,u,m,p,s] and gate[d,u,e]
    at=stamp(clock[u]+1)
    weight=None
    if day in buys:
     b=buys[day]
     assert b['time'][11:]==at and b['code']==codes[j]
     cost=float(b['price'])*float(b['qty'])
     weight=round(cost/(float(b['cash'])+cost+float(b['fee'])),6)
     status='开仓';entries_today+=1
    elif prev.get('holding') and sells.get(day,'24:00')>=at:status='原仓未清'
    elif (weeks[d]==weeks[d-1] and prev.get('paused')=='1') or a['paused']=='1':status='周内暂停'
    else:status='未满足成交约束'
    br,avg,change,ma,down,up,prem,std,seal,repair=env[d,u]
    ev=['不限',f'上涨 {br:.1%}',f'上涨 {br:.1%}，均涨 {avg:.2%}',f'指数昨在线上，上涨 {br:.1%}',f'涨停 {int(up)} 家，跌停 {int(down)} 家',f'上涨占比较昨增 {100*change:.1f} 个百分点',f'昨日封板股均涨 {prem:.2%}',f'上涨占比较首根增 {100*repair:.1f} 个百分点',f'上涨 {br:.1%}'][e]
    z=x[ix]
    log.append([day,status,at,str(codes[j]),str(basic.stock_name.iloc[j]),count,rankers[s],ev,round(float(z[2]),6),round(float(z[8]),6),round(float(np.exp(z[26])),3),round(float(np.exp(z[28])),3),weight])
   assert len(buys)==entries_today and len(log)==723
   save(dest/(label+'-signals.json'),log)
   print(label,entries_today)
if __name__=='__main__':run_export()
