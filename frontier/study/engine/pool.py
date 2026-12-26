"""Cross-sectional hypotheses. The decision uses no future bar or daily closing data."""
from market import *
from history import lag,roll
from numba import njit
import json,time,warnings
from pathlib import Path
warnings.filterwarnings('ignore',category=RuntimeWarning)
out=Path(__file__).resolve().parent/'build'
out.mkdir(exist_ok=True)
times=[0,2,5,14,29,41,44]
masters=['moon','bibabu','laiqu']
patterns=[['同业扩散','大额承接','高位换手','强股分歧'],['低位首板预备','昨日首板晋级','炸板回流','均线回踩'],['强行业共振','领涨股回踩','趋势突破','强行业补涨']]
ranks=['策略原序','抢先走强','成交集中','缩量企稳','分歧低吸','近板加速','回撤承接','低位放量','流动性收缩','板块优先']
@njit(cache=True)
def leaders(ok,score,group):
 n=ok.shape[0]
 z=np.full((n,len(score),3),-1,np.int32)
 for p in range(n):
  for f in range(len(score)):
   # First three different industries. Choose using signal data only, not subsequent fills.
   for s in range(3):
    best=-1.e12;j=-1
    for i in range(len(group)):
     if ok[p,i] and score[f,i]>best:
      if s and group[i]==group[z[p,f,0]]:continue
      if s==2 and group[i]==group[z[p,f,1]]:continue
      best=score[f,i];j=i
    if j<0:break
    z[p,f,s]=j
 return z
def make(export=False):
 x=dict(np.load(path/'daily.npz'));f=dict(np.load(path/'features.npz'))
 o,h,l,c,v,a,st,fac,g=[x[k] for k in ['op','hi','lo','cl','vol','amt','st','fac','groups']]
 a=a/1.e8;v5=roll(a,5);v20=roll(a,20);adj=(c*fac).astype('f')
 r5=adj/lag(adj,5)-1;r20=adj/lag(adj,20)-1
 ma20=roll(adj,20)/fac
 use=(st==0)&(v5>=.5)&(a>=.4)&(c>=2)&(roll((v>0).astype('f'),21)==1)&np.isfinite(r20)&(g>0)
 hot5=roll(f['hit'].astype('f'),5,'max')>0
 trend=(c>=ma20)&(f['ma5']>=ma20)
 lowfirst=f['lmt']&(~lag(f['lmt'].astype('f')).astype(bool))&(r20<.45)
 main=~f['growth'];tape=loadbars()
 T=len(tape);S=len(times)
 picks=np.full((T,S,12,len(ranks),3),-1,np.int32)
 env=np.zeros((T,S,6),np.float32)
 counts=np.zeros((T,S,12),np.int32)
 if export:
  gaph=roll((o/f['ref']-1).astype('f'),20);intrah=roll(c/o-1,20)
  risk=roll(f['change'],20,'std');liq=roll((np.abs(f['change'])/a).astype('f'),20)
  boom=roll((f['lmt']).astype('f'),20);gap1=o/f['ref']-1
  horizon=roll((c/f['vwap']-1).astype('f'),20)
  days=[];frames=[]
 begin=time.time();mg=int(g.max())+1
 for d in range(T):
  i=offset+d;y=i-1;group=g[y];ref=f['ref'][i];up=f['up'][i];dn=f['down'][i]
  day=tape[d];op=day[:,0,0]/100;gap=op/ref-1
  mask=use[y]&(st[i]==0)&(fac[i]==fac[y])&(op>0)&(ref>0)&(op>=dn-.001)&(op<=up+.001)
  high=np.zeros(N);low=np.full(N,np.inf);vol=np.zeros(N);amt=np.zeros(N)
  prev=-1
  change=f['change'][y];breadth=(st[y-1]==0)&(g[y-1]>0)&(abs(change)<=.21)
  old_br=np.sum(breadth&(change>.0001))/max(1,np.sum(breadth&(abs(change)>.0001)))
  for u,k in enumerate(times):
   if export and u>=4:break
   new=day[:,prev+1:k+1]
   high=np.maximum(high,new[:,:,1].max(axis=1)/100)
   low=np.minimum(low,np.where(new[:,:,2]>0,new[:,:,2],99999999).min(axis=1)/100)
   vol+=new[:,:,4].sum(axis=1);amt+=new[:,:,5].sum(axis=1)/1.e6;prev=k
   last=day[:,k,3]/100;ret=last/ref-1
   valid=(last>0)&(st[y]==0)&np.isfinite(ret)&(group>0)&(abs(ret)<=.21)
   tot=(valid&(abs(ret)>.0001)).sum()
   if tot<1500:continue
   br=(valid&(ret>.0001)).sum()/tot;avg=ret[valid].mean()
   env[d,u]=br,avg,br-old_br,f['env'][y,1],(valid&(last<=dn+.001)).sum(),(valid&(last>=up-.001)).sum()
   def sums(r):return np.bincount(group[valid],weights=r[valid],minlength=mg)[group]
   peers=sums(valid)-1;others=np.maximum(1,peers)
   rel=(sums(ret)-ret)/others-avg;push=sums(ret>=.02)-(ret>=.02)
   wide=(sums(ret>.0001)-(ret>.0001))/others
   boards=sums(last>=up-.001)-(last>=up-.001)
   vw=np.clip(amt*1.e8/vol,low,high)
   speed=last/(day[:,k-3,3]/100 if k>=3 else op)-1
   rng=(high-low)/ref;bounce=last/low-1;fade=last/high-1
   relvw=last/vw-1;rv=amt/v5[y]/((k+1)/48)**.70
   drift=last/op-1;volm=np.log(np.maximum(.02,rv));money=np.log(np.maximum(.02,amt))
   cut=(up-last)/ref
   fresh=mask&valid&(vol>0)&(day[:,k,4]>0)&(last>dn+.005)&(last<up-.005)&(peers>=4)&(amt>=.15)&(last>=2)&np.isfinite(speed)&(abs(speed)<.25)
   strong=(rel>=.001)&(push>=1)
   leader=(f['lead'][y]>0)&(r5[y]>-.04)&trend[y]
   ma=f['ma5'][y];prior=f['change'][y]
   rules=[
    strong&(ret>.01)&(last>=vw)&(drift>0)&(amt>.6),
    (v5[y]>=3)&(amt>=1)&(fade<-.012)&(bounce>.002)&(rel>-.003)&(prior>0)&(ret>-.05),
    (push>=1)&(ret>=.045)&(amt>.8)&(rv>=1)&(last>=vw)&(high<up-.001),
    ((r5[y]>=.06)|hot5[y])&(ret<.01)&(bounce>.003)&(v5[y]>=2)&(rel>=0),
    main&~hot5[y]&(r20[y]<.25)&(push>=1)&(ret>.028)&(last>=vw)&(rv>1.05),
    main&lowfirst[y]&(gap>=-.045)&(gap<=.075)&(high>low)&(last>=vw*.99),
    main&(high>=up-.001)&(ret>=.04)&(push>=1)&(r20[y]<.5)&(op<up-.001),
    main&trend[y]&(r5[y]>0)&(low<=ma*1.008)&(last>=ma*.99)&(bounce>.002)&(v5[y]>=1),
    main&leader&strong&(last>=vw)&(ret>0)&(wide>.45)&(r5[y]>=f['lead'][y]),
    main&leader&(rel>0)&(push>=1)&(r5[y]>.035)&(fade<-.01)&(bounce>.002)&(ret<.03),
    main&leader&(push>=1)&(last>=f['high5'][y])&(last>vw)&(rv>=1),
    main&(f['lead'][y]>0)&(r20[y]>-.12)&(rel>.003)&(push>=2)&(wide>.55)&(ret<avg+rel)&(ret>-.055)&(last>=low*1.002)]
   ok=np.array(rules)&fresh
   counts[d,u]=ok.sum(axis=1)
   if export:
    w=np.where(ok.any(axis=0))[0]
    if not len(w):continue
    flag=np.sum(ok[:,w]*(1<<np.arange(12))[:,None],axis=0)
    days.append(np.column_stack([np.full(len(w),d),np.full(len(w),u),w,flag]).astype(np.int32))
    past=day[:,max(k-1,0),3]/100 if k else op
    a5=day[:,k,5]/1.e6
    ah=h[y]-l[y]
    feats=[gap,drift,ret,ret-avg,cut,bounce,fade,speed,relvw,rng,rel,push,wide,boards,volm,money,a5/amt,amt/a[y],last/past-1,last/(day[:,k,0]/100)-1,day[:,k,4]/vol,np.log(last),np.log(v5[y]),v5[y]/v20[y],prior,r5[y],r20[y],f['lead'][y],f['width'][y],f['ratio'][y],hot5[y],f['growth'],boom[y],last/f['high5'][y]-1,last/ma-1,last/ma20[y]-1,gaph[y],intrah[y],gap1[y],risk[y],liq[y],horizon[y],c[y]/f['vwap'][y]-1,(c[y]-l[y])/np.maximum(.01,ah),ah/c[y],(high>=up-.001),drift/np.maximum(.01,risk[y]),gap/np.maximum(.01,risk[y]),ret/np.maximum(.01,risk[y]),(low>=op-.001)]
    frames.append(np.column_stack([*(f1[w] for f1 in feats),np.tile(np.r_[k,env[d,u]],(len(w),1))]).astype('f'))
    continue
   sec=rel*60+np.minimum(push,6)*.12+wide*.45+np.minimum(boards,3)*.22
   edge=relvw*18+speed*8+fade*5
   strength=ret*18+edge
   active=.45*money+.35*volm
   snap=fade*4+speed*6-18*relvw-14*ret
   gapfree=-abs(gap)*15
   for m in range(3):
    base=[sec+money*.7+strength*.55,sec*.6+volm*.55+gapfree-r20[y]*1.2+strength*.6,sec+f['lead'][y]*10+money*.28+edge*.6][m]
    factors=[base,strength+volm*.25,active+sec*.25,-volm+speed*10+gapfree,snap+sec*.25, -cut*38+drift*6+volm*.2, -drift*18+speed*12+prior*6,volm*.9-r20[y]*3+drift*4,-np.log(v20[y])-.4*volm+gapfree,sec+strength*.15]
    picks[d,u,4*m:4*m+4]=leaders(ok[4*m:4*m+4],np.array(factors),group)
  if d%150==0:print(d,round(time.time()-begin,1),flush=True)
 if export:
  data=np.vstack(frames);data[~np.isfinite(data)]=np.nan
  np.save(out/'X',data);np.save(out/'records',np.vstack(days))
  print('rows',data.shape,flush=True);return
 np.savez(out/'pool',picks=picks,env=env,counts=counts)
 print('sample days', (counts[484:]>0).sum(axis=0),flush=True)
if __name__=='__main__':make('--export' in sys.argv)
