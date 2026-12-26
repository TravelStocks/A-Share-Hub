"""Build competing sets of eligible signals without looking past the indicated bar."""
from links import *
from history import lag,roll
import warnings
warnings.filterwarnings('ignore',category=RuntimeWarning)
times=np.array([0,2,6,38],dtype=np.int32)
names=['moon','bibabu','laiqu']
labels=['大额换手','强股分歧','加速再起','低位首冲','接力换手','反包修复','趋势过顶','强势回踩','板块补涨']
def hh(k):
 m=570+5*k+(90 if k>=24 else 0)
 return f'{m//60:02d}:{m%60:02d}'
def build():
 x=dict(np.load(path/'daily.npz'));f=dict(np.load(path/'features.npz'))
 graph=dict(np.load(out/'links.npz'));tape=loadbars()
 g=x['groups'];st=x['st'];c=x['cl'];o=x['op'];fac=x['fac'];a=x['amt']/1.e8
 adj=(c*fac).astype('f');ch=f['change'].astype('f')
 r3=adj/lag(adj,3)-1;r5=adj/lag(adj,5)-1;r10=adj/lag(adj,10)-1;r20=adj/lag(adj,20)-1
 am5=roll(a,5);am20=roll(a,20);ma10=roll(adj,10)/fac;ma20=roll(adj,20)/fac
 gap=(o/f['ref']-1).astype('f');limit=f['lmt'];hit=f['hit']
 num5=roll(hit.astype('f'),5,'sum');num20=roll(limit.astype('f'),20,'sum')
 old_high=roll(x['hi']*fac,20,'max')/fac;old_low=roll(x['lo']*fac,20,'min')/fac
 rvol=roll(ch,20,'std');pv=roll(ch,5,'std')
 over=roll(gap,10);intraday=roll((c/o-1),10);prevck=roll(c/f['vwap']-1,10)
 recentHigh=roll(ch,5,'max');recentLow=roll(ch,5,'min')
 tradeable=(st==0)&(g>0)&(c>=2)&(a>=.4)&(am5>=.5)&(roll((x['vol']>0).astype('f'),21)==1)&np.isfinite(r20)
 stack=[];records=[];nmax=int(g.max())+1
 env=np.zeros((T,len(times),12))
 timevol=np.zeros((20,len(times),N))
 begin=time.time()
 for d in range(T):
  i=offset+d;y=i-1;group=g[y];ref=f['ref'][i];up=f['up'][i];dn=f['down'][i]
  bars=tape[d];op=bars[:,0,0]/100;todaygap=op/ref-1
  valid=tradeable[y]&(st[i]==0)&(fac[i]==fac[y])&(op>0)&(op>=dn-.001)&(op<=up+.001)
  h=np.zeros(N);l=np.full(N,np.inf);cash=np.zeros(N);vol=np.zeros(N);lastk=-1
  prior=ch[y];leading=(r5[y]>=.025)&(c[y]>.98*ma20[y])&(r20[y]>=-.05)
  historic=(st[y-1]==0)&(g[y-1]>0)&(abs(prior)<=.21)
  prevbr=(historic&(prior>.0001)).sum()/max(1,(historic&(abs(prior)>.0001)).sum())
  week=mapweek[d];peers=graph['index'][week];sim=graph['corr'][week]
  for u,k in enumerate(times):
   seg=bars[:,lastk+1:k+1];lastk=k
   h=np.maximum(h,seg[:,:,1].max(axis=1)/100)
   l=np.minimum(l,np.where(seg[:,:,2]>0,seg[:,:,2],9999999).min(axis=1)/100)
   cash+=seg[:,:,5].sum(axis=1)/1.e6;vol+=seg[:,:,4].sum(axis=1)
   hist=timevol[:,u]
   volq=(hist<vol).sum(axis=0)/20
   volratio=vol/np.maximum(100,hist.mean(axis=0))
   timevol[d%20,u,:]=vol
   last=bars[:,k,3]/100;ret=last/ref-1;ok=(last>0)&(st[y]==0)&(group>0)&np.isfinite(ret)&(abs(ret)<=.21)
   total=(ok&(abs(ret)>.0001)).sum()
   if total<1500 or d<20:continue
   br=(ok&(ret>.0001)).sum()/total;avg=ret[ok].mean();hi=last>=up-.001;lo=last<=dn+.001
   lastboard=ok&limit[y];prem=ret[lastboard].mean() if lastboard.any() else 0.
   limitcount=(ok&hi).sum();downs=(ok&lo).sum();seal=limitcount/max(1,(ok&(h>=up-.001)).sum())
   env[d,u]=br,avg,br-prevbr,limitcount,downs,prem,f['env'][y,1],seal,ret[ok].std(),f['env'][y,2],(lastboard&hi).sum()/max(1,lastboard.sum()),np.median(ret[ok])
   t0=bars[:,max(0,k-3),3]/100 if k>=3 else op
   speed=last/t0-1;move=last/op-1;fade=last/h-1;lift=last/l-1
   vw=np.clip(cash*1.e8/vol,l,h);away=last/vw-1
   candidate=ok&valid&(cash>=.12)&(bars[:,k,4]>0)&(last>dn+.005)&(last<up-.005)&(last>=2)&(abs(speed)<.25)&(vol>0)&(vw>0)
   strong=ret>=.02
   def net(values):return np.bincount(group[ok],weights=values[ok],minlength=nmax)[group]-values.astype('f')
   count=net(ok);n=count.clip(min=1);ind=net(ret)/n-avg
   leaders=net(strong);bulls=net(hi);spread=net(ret>.0001)/n
   high5=f['high5'][y];ma=f['ma5'][y]
   rules=np.stack([
    (ret>=.04)&(cash>=.65)&(away>=-.005)&(volratio>=.9),
    ((num5[y]>=1)|(r5[y]>.06))&(am5[y]>=2)&(ret<.025)&(ret>-.07)&(lift>.004)&(cash>=.5),
    (r5[y]>=.02)&(cash>=.8)&(ret>=.01)&(move>=.008)&(last>=ma)&(last>vw),
    (num5[y]==0)&(r20[y]<.28)&(ret>.028)&(move>.004)&(volratio>=1.25)&(away>=-.003),
    (limit[y]|hit[y])&(r10[y]<.34)&(todaygap>-.05)&(todaygap<.078)&(away>-.008)&(lift>.003),
    (num5[y]>=1)&(~limit[y])&(prior<.025)&(ret>.01)&(last>=vw)&(move>=.006)&(c[y]>ma10[y]*.92),
    (c[y]>=ma20[y])&(ma>=ma20[y])&(last>=high5)&(ret>.01)&(volratio>=1.15)&(away>=-.002),
    leading&(l<=ma*1.015)&(last>=ma*.98)&(lift>=.004)&(speed>=-.008)&(ret<.03),
    (c[y]>ma20[y]*.98)&(r20[y]>-.05)&(ret<.04)&(ret>-.04)&(ret<avg+.009)&(lift>.004)&(away>-.006)])
   sel=np.flatnonzero(candidate&rules.any(axis=0))
   if not len(sel):continue
   ix=peers[sel];w=sim[sel]
   m=(ix>=0)&ok[ix]&(w>.22)
   nb=m.sum(axis=1);w=np.where(m,w,0);ws=w.sum(axis=1).clip(min=.01)
   def pool(z):return np.sum(np.where(m,z[ix],0.)*w,axis=1)/ws
   peerret=pool(ret)-avg
   peerstrong=np.sum(m&strong[ix],axis=1)
   peerbull=np.sum(m&hi[ix],axis=1)
   peerwidth=np.sum(m&(ret[ix]>.0001),axis=1)/np.maximum(nb,1)
   peerlead=np.max(np.where(m,ret[ix],-.21),axis=1)
   industry=(ind[sel]>0)&(leaders[sel]>=1)&(count[sel]>=4)
   linked=(peerret>.001)&(peerstrong>=1)&(nb>=5)
   watch=(industry|linked)
   if not watch.any():continue
   j=sel[watch];interval=bars[:,k]
   prg=np.sum(rules[:,j]*(1<<np.arange(9))[:,None],axis=0)
   mode=industry[watch].astype(int)+linked[watch].astype(int)*2
   records.append(np.column_stack([np.full(len(j),d),np.full(len(j),u),j,prg,mode]).astype(np.int32))
   raw=dict(growth=f['growth'],prior=prior,r3=r3[y],r5=r5[y],r10=r10[y],r20=r20[y],vol20=rvol[y],vol5=pv[y],prevGap=gap[y],gap10=over[y],in10=intraday[y],avg10=prevck[y],peak5=recentHigh[y],bottom5=recentLow[y],hit5=num5[y],sealed20=num20[y],turn=am5[y]/am20[y],prvMoney=np.log(a[y]),avgMoney=np.log(am5[y]),priorVW=c[y]/f['vwap'][y]-1,priorHigh=c[y]/x['hi'][y]-1,priorLow=c[y]/x['lo'][y]-1,priorLead=f['lead'][y],priorWidth=f['width'][y],
     gap=todaygap,ret=ret,rel=ret-avg,drift=move,speed=speed,fade=fade,lift=lift,away=away,amplitude=(h-l)/ref,pct=volq,activity=np.log(volratio),cash=np.log(cash),flow=cash/am5[y],volshare=interval[:,4]/vol,latest=interval[:,3]/interval[:,0]-1,near=(up-last)/ref,firstTouch=(h>=up-.001),price=np.log(last),deviation=ret/np.maximum(.008,rvol[y]),auction=todaygap/np.maximum(.008,rvol[y]),M5=last/ma-1,M10=last/ma10[y]-1,M20=last/ma20[y]-1,high5=last/high5-1,high20=last/old_high[y]-1,low20=last/old_low[y]-1,
     sectorR=ind,sectorN=count,sectorStrong=leaders,sectorUp=bulls,sectorW=spread,sectorPush=net(np.nan_to_num(move))/n)
   linkedraw=dict(peerR=peerret,peerN=nb,peerS=peerstrong,peerUp=peerbull,peerW=peerwidth,peerHigh=peerlead,peerMove=pool(move),peerDelta=ret[sel]-avg-peerret,peerSpeed=pool(speed),peerMix=ws/np.maximum(nb,1),peerY=pool(prior),peerGap=pool(todaygap),peerActive=pool(volratio),peerVW=pool(away))
   features={key:val[j] for key,val in raw.items()};features.update({key:val[watch] for key,val in linkedraw.items()})
   stack.append(np.column_stack(list(features.values())).astype('f'))
  if d%120==0:print(d,round(time.time()-begin,1),sum(len(s) for s in stack),flush=True)
 allrows=np.vstack(records);X=np.vstack(stack);X[~np.isfinite(X)]=np.nan
 np.save(out/'signals',allrows);np.save(out/'features',X);np.save(out/'state',env)
 (out/'columns.json').write_text(json.dumps(list(features),indent=2))
 print('done',X.shape,flush=True)
if __name__=='__main__':build()
