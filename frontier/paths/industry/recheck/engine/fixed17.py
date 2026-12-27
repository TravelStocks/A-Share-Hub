"""Change only the market data snapshot. Hold quarterly choices at their reported values."""
from stock17 import *
def signed(y):
 return [str(codes[int(v)]) if v>=0 else '' for v in y]
def evaluate(m,a,tags,rawdata,paths,prior_run=None):
 even,ids,f,gate,cut,due,markets,env=rawdata
 selected=np.unique(paths[paths>=0])
 s=list(a.s)
 signal=np.full((len(selected),405),-1,'i1')
 event=np.full(len(ids),-1,'i')
 for pos,i in enumerate(selected):
  d,u,j,_=ids[i];assert u==0 and d>=start
  b=s[3][d,j,:42]
  signal[pos,:404]=trigger.route(m,b,len(trigger.gates),s[7][d,j],trigger.spec)
  event[i]=pos
  if prior_run is None:
   assert due[i]==s[11][even[i]]
   np.testing.assert_array_equal(signal[pos,:404],s[14][s[13][even[i]],:404])
 s[2]=ids;s[11]=due;s[13]=event;s[14]=signal
 if prior_run is not None:
  feat=np.load(home/'cache/daily.npz')['groups']
  s[16]=np.ascontiguousarray(feat[-T-1:-1],dtype=s[16].dtype)
  s[17]=np.ascontiguousarray(env[:,0],dtype=s[17].dtype)
 assert s[16].shape==a.s[16].shape and s[17].shape==a.s[17].shape
 assert not a.size.any()
 record={}
 for tag,pick in zip(tags,paths):
  olda=report['models'][names[m]]['accounts'][tag]
  assert olda['from15']=='walk'
  cfg=a.cfg.copy()
  for q,l,h in zip(olda['quarters'],qs[4:-1],qs[5:]):
   assert q['limit']==1 and q['pool']==[0,1200] and 'varGate' not in q
   cfg[l:h,5]=q['risk'][0]
   cfg[l:h,6]=q['risk'][2]
  def call(k):
   return run(start,T,cfg,a.guard,k,k==0,s[0],pick[None],*s[2:])
  curve=call(0)
  stats0=describe(curve[0])
  weekly=np.column_stack(curve[1:3])
  days=curve[3]
  assert len(days)==len(report['days'])
  signal=signed(np.where(pick>=0,ids[pick,2],-1)[start:])
  buys=[c if row[5]==1 else '' for c,row in zip(signal,days)]
  policies={k:describe(call(v)[0]) for k,v in scenarios.items() if v}
  if prior_run is None:
   np.testing.assert_allclose(weekly,olda['weekly'],rtol=1e-10,atol=1e-10)
   for k,x in [('normal',stats0),*policies.items()]:
    base=olda['stats'] if k=='normal' else olda['scenario'][k]
    for col in x:np.testing.assert_allclose(x[col],base[col],atol=1e-9,rtol=1e-10)
  item=dict(weekly=weekly.tolist(),stats=stats0,scenario=policies,picks=signal,buys=buys)
  if prior_run is not None:
   prev=prior_run[tag]
   item['pickChanges']=sum(x!=y for x,y in zip(signal,prev['picks']))
   item['buyChanges']=sum(x!=y for x,y in zip(buys,prev['buys']))
   item['minimum']=min(stats0['ret'],*[policies[k]['ret'] for k in ['buy','sell','both','reset']])
   item['worstMean']=min(stats0['dd'],*[policies[k]['dd'] for k in ['buy','sell','both','reset']])
   print(names[m],tag,item['pickChanges'],item['buyChanges'],round(stats0['ret']*100,3),round(stats0['dd']*100,3),round(item['minimum']*100,3),flush=True)
  record[tag]=item
 return record
def main():
 results={}
 for m in range(3):
  tags,a,olddata,v=checks(m)
  state=evaluate(m,a,tags,olddata,v)
  print('verified full curves and fills',names[m],flush=True)
  data=raw(home,m)
  assert np.isfinite(data[2]['long'][data[1][:,0]>=start]).all()
  y,w=choose(m,a,data,True,tags)
  result=evaluate(m,a,tags,data,y,state)
  results[names[m]]=result
  save(home/'build'/(names[m]+'-fixed.json'),result)
 save(home/'release/fixed.json',results)
if __name__=='__main__':main()
