"""Generate independent style scores from completed five-minute prefixes, excluding the security from peer counts."""
import sys,time,json
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'round3'))
from market import *
from history import roll,lag
import moon,bibabu,laiqu
from numba import njit,prange,set_num_threads,config
set_num_threads(min(4,config.NUMBA_NUM_THREADS))
out=here/'build';out.mkdir(exist_ok=True)
dest=here/'release';dest.mkdir(exist_ok=True)
names=['moon','bibabu','laiqu'];books=[moon,bibabu,laiqu]
titles=sum([z.TITLES for z in books],[])
clock=np.array([0,1,2,3,5,8,11,17,22,29,38,44],np.int32)
ds=dates[offset:];T=len(ds);S=len(clock);start=int(ds.searchsorted('2024'))
def stamp(m):
 t=570+int(m)*5+(90 if m>=24 else 0)
 return f'{t//60:02d}:{t%60:02d}'
def save(p,x):
 p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
def prepare(x,f):
 c=x['cl'];a=x['amt']/1e8;fac=x['fac'];grp=x['groups'];ad=(c*fac).astype('f')
 vals={f'r{n}':ad/lag(ad,n)-1 for n in [3,5,10,20]}
 lead=np.full(c.shape,np.nan,dtype=np.float32)
 for t in range(20,len(dates)):
  z=grp[t];r=vals['r5'][t];ok=np.isfinite(r)&(x['st'][t]==0)&(z>0)
  means=np.bincount(z[ok],weights=r[ok],minlength=z.max()+1)/np.maximum(1,np.bincount(z[ok],minlength=z.max()+1))
  lead[t]=r-means[z]
 vals.update(amt=a,adv5=roll(a,5),adv20=roll(a,20),lead=lead,ma5=f['ma5'],ma10=roll(ad,10)/fac,ma20=roll(ad,20)/fac,
 high20=roll(x['hi']*fac,20,'max')/fac,low5=roll(x['lo']*fac,5,'min')/fac,yLow=x['lo'],yHigh=x['hi'],high5=f['high5'],
 prior=f['change'],limit=f['lmt'],hit=f['hit'],first=f['lmt']&(lag(f['lmt'].astype('f'))==0),sealed5=roll(f['lmt'].astype('f'),5,'sum'),
 hit5=roll(f['hit'].astype('f'),5,'sum'),risk20=roll(f['change'],20,'std'),turn=np.load(here.parent/'round5/floatdata/float.npz')['turnover'])
 active=(x['st']==0)&(c>=2)&(a>=.4)&(vals['adv5']>=.5)&(roll((x['vol']>0).astype('f'),21)==1)&np.isfinite(vals['r20'])&(grp>0)
 return vals,active
def mean_px(value,amount,low,high):return np.clip(value*1e8/np.maximum(1,amount),low,high)
def build():
 t=time.time()
 x=dict(np.load(path/'daily.npz'));f=dict(np.load(path/'features.npz'));v,usable=prepare(x,f)
 tape=loadbars();ng=int(x['groups'].max())+1
 env=np.zeros((T,S,10),np.float64)
 volhist=np.zeros((20,S,N),np.float64)
 count=np.zeros((T,S,12),np.int32);size=0
 rawf=(out/'input.f32').open('wb');raws=(out/'scores.f32').open('wb');rawr=(out/'ids.i32').open('wb')
 for d in range(T):
  i=d+offset;y=i-1;b=tape[d];g=x['groups'][y];ref=f['ref'][i];dn=f['down'][i];up=f['up'][i]
  op=b[:,0,0]/100.;gap=op/ref-1
  valid=usable[y]&(x['st'][i]==0)&(x['fac'][i]==x['fac'][y])&(op>0)&(op>=dn-.001)&(op<=up+.001)
  broad=(x['st'][y]==0)&(g>0)&(ref>0)
  common={name:a[y] for name,a in v.items()}
  common.update(main=~f['growth'],growth=f['growth'],ref=ref,up=up,down=dn,op=op,gap=gap)
  yret=common['prior'];old=(x['st'][y-1]==0)&(x['groups'][y-1]>0)&(abs(yret)<=.21)
  previous=(old&(yret>.0001)).sum()/max(1,(old&(abs(yret)>.0001)).sum())
  vol=np.zeros(N);amt=np.zeros(N);high=op;low=np.where(op>0,op,np.inf);k0=0
  for u,k in enumerate(clock):
   part=b[:,k0:k+1]
   def mn(z):return np.min(np.where(z>0,z,np.inf),axis=1)/100.
   ph=high;pl=low
   if k>k0:
    ph=np.maximum(high,part[:,:-1,1].max(axis=1)/100.)
    pl=np.minimum(low,mn(part[:,:-1,2]))
   bar=b[:,k];o=bar[:,0]/100.;h=bar[:,1]/100.;l=bar[:,2]/100.;last=bar[:,3]/100.
   high=np.maximum(ph,h);low=np.minimum(pl,np.where(l>0,l,np.inf))
   vol+=part[:,:,4].sum(axis=1);amt+=part[:,:,5].sum(axis=1)/1.e6;k0=k+1
   rv=vol/np.maximum(volhist[:,u].mean(axis=0),100.)
   volhist[d%20,u]=vol
   if d<20:continue
   ret=last/ref-1;ok=broad&(last>0)&(abs(ret)<=.21);n=(ok&(abs(ret)>.0001)).sum()
   if n<1500:continue
   br=(ok&(ret>.0001)).sum()/n;avg=ret[ok].mean();sealed=last>=up-.001
   leaders=ok&common['limit']
   env[d,u]=[br,avg,br-previous,f['env'][y,1],(ok&(last<=dn+.001)).sum(),(ok&sealed).sum(),ret[leaders].mean() if leaders.any() else 0.,
      ret[ok].std(),(ok&sealed).sum()/max(1,(ok&(high>=up-.001)).sum()),br-env[d,0,0] if u else 0.]
   def others(values):return np.bincount(g[ok],weights=values[ok],minlength=ng)[g]-np.asarray(values,float)
   peers=others(ok);nn=np.maximum(peers,1);delta=others(ret)/nn-avg
   wid=others(ret>.0001)/nn;strong=others(ret>=.02);boards=others(sealed)
   flow=bar[:,4];barcash=bar[:,5]/1.e6
   vw=mean_px(amt,vol,low,high)
   pvw=mean_px(amt-barcash,vol-flow,pl,ph) if k else op
   prev=b[:,k-1,3]/100. if k else op
   near=b[:,max(0,k-3):k]
   pastHigh=near[:,:,1].max(axis=1)/100. if k else op;pastLow=mn(near[:,:,2]) if k else op
   pulse=flow/np.maximum(b[:,max(0,k-5):k,4].mean(axis=1),100.) if k else rv
   speed=last/(b[:,k-3,3]/100. if k>=3 else op)-1;move=last/op-1;away=last/vw-1;bounce=last/low-1;fade=last/high-1
   validNow=valid&ok&(peers>=4)&(amt>=.12)&(flow>0)&(last>=2)&(last>dn+.005)&(last<up-.005)&(abs(speed)<.25)&(prev>0)&np.isfinite(low)&(vw>0)
   xbar=dict(common,k=int(k),breadth=br,market=avg,high=high,low=low,last=last,barOpen=o,barHigh=h,barLow=l,barCash=barcash,
     prev=prev,priorHigh=ph,priorLow=pl,high10=b[:,:min(k+1,2),1].max(axis=1)/100.,last3High=pastHigh,last3Low=pastLow,
     vwap=vw,prevVW=pvw,cash=amt,rv=rv,pulse=pulse,ret=ret,move=move,speed=speed,away=away,bounce=bounce,fade=fade,
     sectorR=delta,sectorN=peers,sectorBreadth=wid,strong=strong,boards=boards)
   masks=[];scores=[]
   for m,book in enumerate(books):
    mask,score=book.scan(xbar)
    assert score.shape==mask.shape==(4,N) and mask.dtype==np.bool_
    mask=mask&validNow
    if m>0:mask&=common['main']
    assert np.all(np.isfinite(score[mask])),(book.TITLES,d,k)
    masks.append(mask);scores.append(np.where(mask,score,np.nan))
   mask=np.concatenate(masks);count[d,u]=mask.sum(axis=1)
   ids=np.flatnonzero(mask.any(axis=0))
   if not len(ids):continue
   score=np.concatenate(scores)[:,ids].T
   flags=mask[:,ids].T@(1<<np.arange(12))
   # Observations are scaled within the stock, sector and market, before computing any future labels.
   features={z:xbar[z] for z in ['growth','gap','ret','move','away','bounce','fade','speed','sectorR','sectorN','sectorBreadth','strong','boards','r3','r5','r10','r20','lead','prior','turn','risk20','limit','hit','sealed5','hit5']}
   features.update(last=np.log(last),activity=np.log(rv),pulse=np.log(pulse),amt=np.log(amt),barShare=barcash/amt,avg5=np.log(common['adv5']),
    expansion=common['adv5']/common['adv20'],proximity=(up-last)/ref,range_=(high-low)/ref,reversal=last/prev-1,
    sectorAdj=ret-avg-delta,inBar=last/o-1,breakout=last/ph-1,barpos=(last-l)/np.maximum(.01,h-l),daypos=(last-low)/np.maximum(.01,high-low),
    rel5=last/common['ma5']-1,rel20=last/common['ma20']-1,prevDay=last/common['yHigh']-1,dist5=last/common['high5']-1,dist20=last/common['high20']-1,
    vel=move/np.maximum(.01,common['risk20']),gapZ=gap/np.maximum(.01,common['risk20']))
   frame=np.column_stack([*(a[ids] for a in features.values()),np.tile(np.r_[k,env[d,u]],(len(ids),1)),mask[:,ids].T]).astype('f')
   frame[~np.isfinite(frame)]=np.nan
   frame.tofile(rawf)
   score.astype('f').tofile(raws)
   np.column_stack([np.full(len(ids),d),np.full(len(ids),u),ids,flags]).astype(np.int32).tofile(rawr)
   size+=len(ids)
  if d%150==0:print(d,size,round(time.time()-t,1),flush=True)
 for a in (rawf,raws,rawr):a.close()
 cols=list(features)+['bar','breadth','market','change','index','down','up','premium','dispersion','seal','repair']+titles
 assert frame.shape[1]==len(cols)
 np.savez(out/'state',env=env,count=count)
 save(out/'names.json',dict(features=cols,rows=size))
 print(size,len(cols),count[start:].sum(axis=(0,1)),time.time()-t,flush=True)
def read():
 z=json.loads((out/'names.json').read_text(encoding='utf8'))
 def table(f,dtype,n):return np.memmap(out/f,dtype=dtype,mode='r',shape=(z['rows'],n))
 return table('ids.i32',np.int32,4),table('scores.f32',np.float32,12),table('input.f32',np.float32,len(z['features']))
if __name__=='__main__':
 with np.errstate(all='ignore'):build()
