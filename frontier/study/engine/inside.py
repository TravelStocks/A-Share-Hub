"""With the orders frozen, inspect intrabar drawdowns of all passing one-stock overnight paths."""
from sensitivity import *
from pathlib import Path
import shutil
def check(v,data):
 row,wr,wd,tr,logs=run(start,T,v,.001,0,False,True,*data)
 d=logs[:,0].astype(int);j=logs[:,2].astype(int);cash=logs[:,15]-logs[:,4]*logs[:,5]-logs[:,7]
 assert np.all(logs[:,1]==1) and np.all(logs[:,8]==d+1) and np.all(logs[:,9]==0) and np.all(np.diff(d)>=1)
 tape=data[2];z=tape[d,j,1:,:4]/100.
 zero=(z[:,:,3]<=0);missing=int(zero.sum())
 assert np.all(z[:,0,0]>0)
 for k in range(1,47):
  z[zero[:,k],k,:]=z[zero[:,k],k-1,3,None]
 assert np.all(z>0) and np.all(z[:,:,2]<=z[:,:,3]+.000001) and np.all(z[:,:,1]>=z[:,:,3]-.000001)
 z[:,:,3][:,-1]=data[5][d,j]
 groups=weeks[d]-weeks[start];sells=weeks[d+1]-weeks[start]
 path=np.zeros((4,len(wr)))
 for k,order in enumerate([[3],[2,3],[0,2,1,3],[0,1,2,3]]):
  nav=logs[:,15]+logs[:,12]
  val=cash[:,None]+z[:,:,order].reshape((len(logs),-1))*logs[:,5,None]
  last=100000.
  for w in range(len(wr)):
   marks=[last]
   for n in np.flatnonzero((groups==w)|(sells==w)):
    if groups[n]==w:marks.extend(val[n])
    if sells[n]==w:marks.append(nav[n])
   marks=np.asarray(marks);path[k,w]=np.min(marks/np.maximum.accumulate(marks)-1)
   assert abs(marks[-1]/last-1-wr[w])<1.e-7
   last=marks[-1]
 assert np.allclose(path[0],wd,atol=1.e-8)
 assert np.all(path[3]<=path[2]+1.e-10)
 floor,ceiling=levels[v[0,3]]
 return [floor,ceiling,data[-1][v[0,5],0],row[1],*path.mean(axis=1),int(row[6]),missing],path
def inspect():
 z=np.load(out/'moon-sensitivity.npz')
 a=z['a'];v=z['v'];data=make_data()
 ix=np.where((a[:,1]>=.018)&(a[:,2]>=-.04))[0]
 checks=[]
 for i in ix:
  rec,draw=check(v[i:i+1],data)
  assert np.allclose(rec[3:5],a[i,1:3])
  checks.append(rec)
 names=['floor','ceiling','budget','ret','close','low','lowHigh','highLow','closed','carriedBars']
 df=pd.DataFrame(checks,columns=names).sort_values('ret',ascending=False)
 print(df.round(6).to_string(index=False),flush=True)
 dest=Path(__file__).resolve().parent/'release'
 df.to_csv(dest/'drawdown.csv',index=False,float_format='%.12g')
 for source,target in [('inside.py','engine/inside.py'),('attribution/verify_sensitivity.py','engine/attribution/verify_sensitivity.py'),('attribution/posthoc-check.json','posthoc-check.json'),('attribution/replay-check.json','replay-check.json')]:
  shutil.copyfile(root/source,dest/target)
 print((df.iloc[:,4:8]>=-.04).sum(),flush=True)
if __name__=='__main__':inspect()
