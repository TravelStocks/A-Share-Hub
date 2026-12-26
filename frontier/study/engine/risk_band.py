"""For all 15 passing configurations, check adjacent sizing under the same OHLC stress."""
from inside import *
def band():
 import sensitivity as sen
 grid=np.load(out/'moon-sensitivity.npz');a=grid['a'];v=grid['v']
 ix=np.where((a[:,1]>=.018)&(a[:,2]>=-.04))[0]
 targets=sorted(set(v[ix,3]))
 # Keep the signal and exit the same. Only vary budget, from 81 to 89 percent.
 sen.alloc=np.array([[s/100,1,.035] for s in range(81,90)])
 my=make_data()
 spec=np.array([[0,2,3,t,0,s] for t in targets for s in range(9)],np.int32)
 series=[]
 for slip,delay,strict in [(.001,0,False),(.002,0,False),(.001,1,False),(.001,0,True)]:
  series.append(sweep(start,T,spec,slip,delay,strict,my))
 sets=[]
 for i,r in enumerate(spec):
  m=series[0][i]
  if m[13]>0 or m[12]>0:raise ValueError('Unsupported open or delayed')
  vals,pathmark=check(spec[i:i+1],my)
  vals[2]=my[-1][r[5],0]
  vals.extend(y[i,1] for y in series[1:])
  sets.append(vals)
  if vals[3]>=.018 and vals[7]>=-.04:
   st=spec[i:i+1]
   mm,wr,wd,tr,logs=run(start,T,st,.001,0,False,True,*my)
   assert abs(np.prod(wr+1)-1-mm[5])<1.e-9 and abs(logs[:,12].sum()-mm[5]*100000)<.001
   print("risk",stat(mm),flush=True)
   d=ds[start]-pd.Timedelta(days=ds[start].day_of_week)
   pd.DataFrame(dict(monday=pd.date_range(d,periods=len(wr),freq='7D'),weeklyReturn=wr,close=wd,low=pathmark[1],lowHigh=pathmark[2],highLow=pathmark[3])).to_csv(root/'release/moon-risk-weeks.csv',index=False,float_format='%.12g')
   item=[]
   for l in logs:
    day,k,j=map(int,l[:3]);assert day+1==l[8] and l[9]==0 and l[6]<.85
    item.append([stamp(day,k),codes[j],l[4],int(l[5]),l[6],l[7],stamp(l[8],l[9]),l[10],l[14],l[11],l[12]])
   pd.DataFrame(item,columns='entry code buy shares weight feeIn exit sell eqShares feeOut net'.split()).to_csv(root/'release/moon-risk-trades.csv',index=False,float_format='%.12g')
   print("income by year",pd.Series(tr[:,0],index=ds[start:]).resample("YE").last().to_dict(),flush=True)
 names=['floor','ceiling','budget','ret','close','low','lowHigh','highLow','closed','carriedBars','double','delay','strict']
 df=pd.DataFrame(sets,columns=names).sort_values('ret',ascending=False)
 print(df[(df.ret>=.018)&(df.highLow>=-.04)].round(6).to_string(index=False))
 print(len(df),'mean-close passes',((df.ret>=.018)&(df.close>=-.04)).sum(),'strict risk and all return scenarios',((df.ret>=.018)&(df.highLow>=-.04)&(df.double>=.018)&(df.delay>=.018)&(df.strict>=.018)).sum())
 dest=root/'release'
 df.to_csv(dest/'budget.csv',index=False,float_format='%.12g')
 shutil.copyfile(root/'risk_band.py',dest/'engine/risk_band.py')
if __name__=='__main__':band()
