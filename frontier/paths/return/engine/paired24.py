"""Fixed-price confirmation vs positive five-minute candle. Same calendar blocks in both arms."""
from base24 import *
def compare():
 data=get(pub/'contrast.json')
 report=get(pub/'report.json')
 rng=np.random.default_rng(24055)
 ids=rng.integers(0,39,size=(20000,39))
 out={}
 for name,rows in data.items():
  book=report['models'][name]['accounts']
  def arm(k):return np.array(rows[str(k)]['weekly'])[:,0]
  def cases(k):
   row=rows[str(k)];return np.array([[v['ret'],v['dd']] for v in [row['stats']]+row['limits']])
  q=[]
  for p in range(6):
   k=p*18+2;v=cases(k);w=arm(k)
   np.testing.assert_array_equal(w,np.array(book['c'+str(p)]['weekly'])[:,0])
   delta=w-arm(2)
   lower,upper=np.percentile(delta.reshape(39,4).mean(1)[ids].mean(1),[2.5,97.5])
   q.append(dict(name=report['pools'][0][p+10],change=float(delta.mean()),lower=float(lower),upper=float(upper),higher=int((delta>0).sum()),lowerWeeks=int((delta<0).sum()),equal=int((delta==0).sum()),annual=delta.reshape(3,52).mean(1).tolist()))
  grid=[]
  for k in range(18):
   row=rows[str(k+18)];baseline=rows[str(k)];both=cases(k+18);diff=both-cases(k)
   grid.append(dict(time=row['plan'][0],size=row['plan'][6],count=row['stats']['count'],ret=both[0,0],dd=both[0,1],minRet=float(both[:,0].min()),worstDD=float(both[:,1].min()),delta=diff[0,0],base=baseline['stats']['ret'],minDelta=float(diff[:,0].min()),baseCount=baseline['stats']['count']))
  out[name]=dict(cases=q,grid=grid)
  print(name,'uplift',np.round([q[1][k]*100 for k in ['change','lower','upper']],4),'out of 18',*[sum(u[k]>0 for u in grid) for k in ('ret','minRet','delta','minDelta')])
  print('selected',[(tag,round(book[tag]['stats']['ret']*100,3),round(book[tag]['stats']['dd']*100,3),round(book[tag]['minimum']*100,3),book[tag]['stats']['count']) for tag in ('walk','shared','sharedBreak','c0','c1','maxRet')])
 save(pub/'paired.json',out)
if __name__=='__main__':compare()
