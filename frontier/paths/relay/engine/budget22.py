"""Only size responds to the preceding four quarters. Stock ranking and timing remain fixed."""
from walk22 import *
def replay(m,p):
 report=get(pub/'report.json')['models'][names[m]]['accounts']
 tags=['p0','fixed']+['p'+str(i) for i in range(2,10)]+['linear','noSequence']+['time'+str(i) for i in range(12)]
 grid=np.array([plans[t] for t in tags],'i')
 levels=list(range(5,96,5))
 params=np.repeat(grid,len(levels),axis=0)
 params[:,6]=np.tile(levels,len(tags))
 sizes=np.array(levels)
 bands=[.02,.025,.03]
 data={t:dict(plan=plans[t],calibration=[],policies=[]) for t in tags}
 for a,b in zip(qs[4:-1],qs[5:]):
  pre=int(qs[list(qs).index(a)-4])
  v=np.stack([evaluate(pre,a,params,*p,k) for k in primary],axis=1)
  v=v.reshape(len(tags),len(levels),5,11)
  for t,yy in zip(tags,v):
   lows=yy[:,:,1].min(1)
   minN=yy[:,:,3].min(1)
   scores=[int(sizes[(lows>=-r)&(minN>=16)].max(initial=0)) for r in bands]
   data[t]['calibration'].append(dict(lo=date(pre),hi=date(a-1),start=date(a),end=date(b-1),dd=lows.tolist(),n=minN.astype(int).tolist(),budget=scores))
 for t in tags:
  plans0=np.array(plans[t],dtype='i')[None,:]
  np.testing.assert_allclose(calc(plans0,p)[1],np.array(report[t]['weekly'])[:,0],atol=1.e-10)
  for i,r in enumerate(bands):
   budgets=[a['budget'][i] for a in data[t]['calibration']]
   seq=path([[*plans[t][:6],sz,*plans[t][7:]] for sz in budgets])
   runs=[calc(seq,p,k,False) for k in scenes.values()]
   z=[describe(b[0]) for b in runs]
   weekly=runs[0][1]
   row=dict(target=r,cases=z,weekly=np.column_stack(runs[0][1:3]).tolist(),average=float(np.mean(budgets)),
       annual=weekly.reshape(3,-1).mean(1).tolist(),minimum=min(b['ret'] for b in z[:5]),
       minimum12=min(b['ret'] for b in z),worstDD=min(b['dd'] for b in z),minTrades=min(b['count'] for b in z))
   data[t]['policies'].append(row)
 rows=[(item['cases'][0]['ret'],k,item) for k,o in data.items() for item in o['policies'] if item['worstDD']>=-.03 and item['minTrades']>=72]
 best=max(rows,key=lambda q:q[0])
 print(names[m],len(rows),best[1],best[2]['target'],*[round(100*f,3) for f in [best[0],best[2]['worstDD'],best[2]['minimum12']]],flush=True)
 return data
if __name__=='__main__':
 s=execution()
 results=dict(levels=list(range(5,96,5)),targets=[.02,.025,.03],models={who:replay(m,load22(m,s)) for m,who in enumerate(names)})
 save(pub/'budget.json',results)
