"""Read the market one five-minute bar at a time. Prior board cohorts are fixed before the open."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'round26'))
from model26 import *
root=Path(__file__).resolve().parent
work=root/'build';pub=root/'release';r26=root.parent/'round26'
groups27=['当日有效股','昨日封板','昨日首板','昨日连板','昨日炸板']
columns27=['有效只数','平均涨幅','平均开盘缺口','相对开盘平均涨幅','上涨占比','高于开盘占比','跌幅至少5%','涨幅至少5%','当日曾触板占比','当前封板占比','当前跌停占比','累计成交亿元']
@njit(cache=True)
def state27(b,ref,up,dn,keep,sealed,continued,touched):
 v=np.zeros((45,5,12))
 for j in range(len(ref)):
  if not keep[j]:continue
  level=round(ref[j]*100.)
  g1=(1 if sealed[j] else (4 if touched[j] else -1))
  g2=(3 if continued[j] else 2) if sealed[j] else -1
  top=up[j]*100.-.1;bottom=dn[j]*100.+.1
  opening=b[j,0,0];cash=0.;hit=False
  for k in range(45):
   o,h,l,c,vol,a=b[j,k]
   if l<=0 or min(o,c)<l or max(o,c)>h or vol<=0 or a<=0 or h>100*up[j]+.1 or l<100*dn[j]-.1:break
   cash+=a;hit=hit or h>=top
   for g in (0,g1,g2):
    if g<0:continue
    row=v[k,g]
    row[0]+=1;row[1]+=c/level-1;row[2]+=opening/level-1;row[3]+=c/opening-1
    row[4]+=c>level;row[5]+=c>opening;row[6]+=100*c<=95*level;row[7]+=100*c>=105*level
    row[8]+=hit;row[9]+=c>=top;row[10]+=c<=bottom;row[11]+=cash/1.e6
 for k in range(45):
  for g in range(5):
   v[k,g,1:11]/=max(v[k,g,0],1.)
 return v
def build():
 a,f=matrices()
 st,fac,grp,cl=(a[t] for t in ('st','fac','groups','cl'))
 ref,up,dn,seal,hit=(f[t] for t in ('ref','up','down','lmt','hit'))
 tape=tape19();v=np.zeros((T,45,5,12));checks=0
 for d in range(21,T):
  i=d+offset;p=i-1
  ok=(st[p]==0)&(st[i]==0)&(fac[p]==fac[i])&(grp[p]>0)&(ref[i]>0)&np.isfinite(up[i])&np.isfinite(dn[i])&(np.abs(ref[i]-cl[p])<.004)
  args=ref[i],up[i],dn[i],ok,seal[p],seal[p-1],hit[p]
  v[d]=state27(tape[d],*args)
  if d%47==0 or d in [start,T-1,anchor]:
   k=(d*13)%44
   mod=tape[d].copy();mod[:,k+1:]=0
   np.testing.assert_array_equal(v[d,:k+1],state27(mod,*args)[:k+1]);checks+=1
  if d%200==0:print(date(d),v[d,0,:,0],flush=True)
 old=market()
 assert np.all(v[start:,:,0,4]>=old[start:,:,0]-1.e-9)
 for m,n,g in [(1,1,0),(4,1,1),(7,9,0),(8,10,0),(10,0,0),(11,11,0)]:
  np.testing.assert_allclose(v[21:,:,g,n],old[21:,:,m],atol=1.e-9)
 np.testing.assert_array_equal(v[:,:,1,0],v[:,:,2,0]+v[:,:,3,0])
 assert np.isfinite(v).all()
 np.save(work/'state',v)
 save(pub/'calendar.json',dict(groups=groups27,columns=columns27,days=[date(d) for d in range(start,T)],times=times,slots=int((T-start)*45),
          activeDays=int((v[start:,:,0,0].max(axis=1)>0).sum()),truncated=checks,fromDay=date(21),lastDay=date(T-1),start=start))
 print('ready',v.shape,checks,flush=True)
if __name__=='__main__':build()
