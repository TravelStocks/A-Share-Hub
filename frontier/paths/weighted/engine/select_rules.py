"""Re-score the same trading rules using two execution assumptions and costs, without using the evaluation window."""
from simulate import *
def period(y):return int(days.searchsorted(str(y)))
def grade(z):
 # Return dominates. Penalize average drawdown, full drawdown, volatility, bad weeks and the worst path.
 pen=z[:,:,1]+.095*z[:,:,2]+.013*z[:,:,4]-.023*z[:,:,8]+.008*z[:,:,3]-.003*z[:,:,10]/z[:,:,0]
 v=.35*pen.min(axis=0)+.65*pen.mean(axis=0)
 return v
def selection(records):
 z=np.array(records)
 scores=np.stack([grade(a) for a in z])
 quality=.45*scores.mean(axis=0)+.3*scores.min(axis=0)+.25*scores[-1]
 # Rank the whole family of budgets and sell times, then rank individuals.
 anchors=np.repeat(np.median(quality.reshape(-1,16),axis=1),16)
 perf=.60*quality+.40*anchors
 valid=np.all((z[:,0,:,6]>=22)&(z[:,0,:,2]>=-.04)&(z[:,1,:,6]>=14),axis=0)
 perf[~valid]=-np.inf
 i=int(np.argmax(perf))
 assert np.isfinite(perf[i])
 return i,float(perf[i]),int(valid.sum())
def generate(mode,m,data):
 key=names[m]+'-'+mode
 v=grid(m)
 hist=[];fit=[]
 plans=np.full((T,6),-1,np.int32)
 for year in [2023,2024,2025]:
  l,h=period(year),period(year+1)
  z=np.array([sweep(l,h,v,k,data) for k in (0,1,2,3)])
  hist.append(z)
  i,score,n=selection(hist)
  plans[h:period(year+2)]=v[i]
  record=dict(year=year+1,cutoff=str(days[h-1].date()),first=str(days[h].date()),rule=v[i].tolist(),description=describe(v[i]),score=score,eligible=n,previous=stats(z[0,i]))
  fit.append(record)
  print(key,year+1,round(score,6),n,record['description'],flush=True)
 # The full history sweep is a separate retrospective diagnostic. Do not feed its outputs to selection.
 np.savez(out/(key+'-fit'),plans=plans,hist=np.array(hist),grid=v)
 (out/(key+'-fit.json')).write_text(json.dumps(fit,ensure_ascii=False),encoding='utf8')
 for k in [0,1]:
  raw=sweep(start,T,v,k,data)
  valid=(raw[:,6]>=72)&(raw[:,2]>=-.04)
  best=int(np.argmax(np.where(valid,raw[:,1],-np.inf)))
  passed=(raw[:,1]>=.018)&(raw[:,2]>=-.04)
  print('full',key,k,len(v),sum(passed),sum(valid),max(raw[:,1]),raw[best,1],raw[best,2],describe(v[best]),flush=True)
  np.save(out/(key+'-full'+str(k)),raw)
 a=run(start,T,plans,0,True,*data)[0]
 print('running',key,a[:7],flush=True)
def main():
 for mode in sys.argv[1:] or ['legacy','vwap']:
  data=universe(mode)
  for m in range(3):generate(mode,m,data)
if __name__=='__main__':main()
