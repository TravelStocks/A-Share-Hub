"""Independent local inventory. No network, no original data writes, no published quotes."""
import os,sys
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
from pathlib import Path
from io import BytesIO
from collections import Counter
from zipfile import ZipFile
from datetime import date as ymd
import gzip,json
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.compute as pc
pa.set_cpu_count(1)
pa.set_io_thread_count(1)
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
BASE=Path(os.environ['STOCKDATA'])
CACHE=WORK/'round18/clean/cache'
RAW=WORK/'round2/raw'
sys.path.insert(0,str(WORK/'round18'))
from common18 import codes,offset,ds,T,start,N,date
import pandas as pd
flags=('op','hi','lo','cl','vol','amt')
with np.load(CACHE/'daily.npz') as z:
    daily={k:z[k] for k in flags}
sessions={ds[d].strftime('%Y%m%d'):d for d in range(start,T)}
clock=np.r_[570,575+np.arange(24)*5,785+np.arange(24)*5]
def tape(d):
    return np.memmap(CACHE/'bars-all.i32',mode='r',dtype='i4',offset=int(d)*N*48*24,shape=(N,48,6))
def active(x):
    return (x[...,3]>0)&(x[...,4]>0)
def valid(x):
    return np.isfinite(x).all(-1)&(x.min(-1)>0)&(x[...,1]>=np.maximum(x[...,0],x[...,3]))&(x[...,2]<=np.minimum(x[...,0],x[...,3]))
def unit(x):
    return np.column_stack([x[k].to_numpy(zero_copy_only=False) for k in x.column_names[-6:]]).astype(np.float64)
def daystat(d,x,j):
    # x is in cents, shares and yuan. Daily OHLC snap to cents. Daily volume and amount are float32.
    i=d+offset
    q=[daily[k][i,j].astype(float) for k in flags]
    good=active(x)
    n=good.sum(-1)
    r=np.arange(len(x))
    ok0=(np.rint(q[0]*100)==x[r,good.argmax(-1),0])
    ok1=(np.rint(q[1]*100)==np.where(good,x[:,:,1],0).max(-1))
    ok2=(np.rint(q[2]*100)==np.where(good,x[:,:,2],np.inf).min(-1))
    ok3=(np.rint(q[3]*100)==x[r,47-good[:,::-1].argmax(-1),3])
    volume=(good*x[:,:,4]).sum(-1)
    amount=(good*x[:,:,5]).sum(-1)
    ok4=volume.astype('f4')==q[4]
    ok5=abs(amount-q[5])<=n*50+.5*np.spacing(np.nan_to_num(q[5].astype('f4')))
    return (q[4]>0)&(n>0)&ok0&ok1&ok2&ok3,ok4,ok5
def scan_dec():
    path=BASE.parent/'december_data/5min_clean_year=2026_part-0.parquet'
    f=pq.ParquetFile(path)
    final=max(f.metadata.row_group(g).column(1).statistics.max for g in range(f.num_row_groups))
    d0=ds.get_loc('2026-12-11')
    d1=ds.searchsorted(str(final),side='right')
    arr=np.zeros((d1-d0,N,48,6),float)
    seen=np.zeros(arr.shape[:-1],np.int16)
    meta=Counter()
    for piece in f.iter_batches(batch_size=131072,use_threads=False):
        t=piece.filter(pc.greater_equal(piece['date'],pa.scalar(ymd(2026,12,11))))
        if not len(t): continue
        d=ds[d0:d1].get_indexer(t['date'].to_numpy(zero_copy_only=False))
        j=codes.get_indexer(t['stock_code'].to_numpy(zero_copy_only=False))
        m=t['datetime'].to_numpy(zero_copy_only=False).astype('datetime64[m]')
        minute=m.astype(int)%1440
        k=clock.searchsorted(minute)-1
        legal=(d>=0)&(j>=0)&(k>=0)&(k<48)&np.isin(minute,clock[1:])&(t['date'].to_numpy(zero_copy_only=False)==m.astype('datetime64[D]'))
        x=unit(t)
        keep=legal&valid(x)
        meta.update(rows=len(t),badIndex=int((~legal).sum()),outOfUniverse=int((j<0).sum()),invalid=int((~valid(x)).sum()))
        ix=(d[keep],j[keep],k[keep])
        x[:,:4]=np.rint(100*x[:,:4])
        arr[ix]=x[keep]
        np.add.at(seen,ix,1)
    meta.update(duplicates=int((seen>1).sum()))
    report={}
    total=Counter()
    for d in range(d0,d1):
        day=date(d)
        old=tape(d).astype(float)
        old[:,:,5]*=100
        new=arr[d-d0]
        known=active(old)
        offered=seen[d-d0]==1
        shared=known&offered
        equal=(old[:,:,:4]==new[:,:,:4]).all(2)
        close=old[:,:,3]==new[:,:,3]
        vol=old[:,:,4]==new[:,:,4]
        amt=abs(old[:,:,5]-new[:,:,5])<=50.01
        fill=offered&~known
        base=daystat(d,old,np.arange(N))
        test=daystat(d,new,np.arange(N))
        joined=daystat(d,np.where(fill[:,:,None],new,old),np.arange(N))
        cand=fill.any(1)
        same=((~shared)|(equal&vol&amt)).all(1)
        strict=cand&same&np.logical_and.reduce(joined)&(known|offered).all(1)&shared.any(1)
        cur=Counter(tape=int(known.sum()),alt=int(offered.sum()),shared=int(shared.sum()),sameOHLC=int((shared&equal).sum()),
                    sameClose=int((shared&close).sum()),sameShares=int((shared&vol).sum()),sameAmount=int((shared&amt).sum()),
                    exact=int((shared&equal&vol&amt).sum()),extraBars=int(fill.sum()),extraDays=int(cand.sum()),
                    activeDays=int((daily['vol'][d+offset]>0).sum()),tapeOHLC=int(base[0].sum()),tapeAll=int(np.logical_and.reduce(base).sum()),
                    altOHLC=int(test[0].sum()),altAll=int(np.logical_and.reduce(test).sum()),
                    candidateOHLC=int((cand&joined[0]).sum()),candidateAll=int((cand&np.logical_and.reduce(joined)).sum()),
                    strictDays=int(strict.sum()),strictBars=int(fill[strict].sum()))
        total.update(cur)
        report[day]=cur
    print('Dec6',str(final),meta,total,flush=True)
    return dict(lastDate=str(final),days=d1-d0,metadata=meta,totals=total,daily=report)


def intervals(index):
    groups=[]
    for d in sorted(index):
        if not groups or groups[-1][-1]!=d-1: groups.append([d])
        else: groups[-1].append(d)
    return [dict(start=date(x[0]),end=date(x[-1]),sessions=len(x)) for x in groups]
def parse(tab,d):
    stamps=pa.array([f'{date(d)} {t//60:02d}:{t%60:02d}:00' for t in clock])
    k=pc.fill_null(pc.index_in(tab['trade_time'],value_set=stamps),-1).to_numpy()
    return k,unit(tab)
def shsz(tab,d,j,raw):
    wanted=[]
    for c in codes[j]:
        if c=='302132' and date(d)<'2025-02-17':c='300114'
        wanted.append(c+('.SH' if c[0]=='6' else '.SZ'))
    index=pa.array(wanted)
    sub=tab.filter(pc.is_in(tab['code'],value_set=index))
    ids=pc.index_in(sub['code'],value_set=index).to_numpy()
    k,x=parse(sub,d)
    x[:,:4]=np.rint(x[:,:4]*100)
    seen=np.zeros((len(j),49),np.int32)
    r=k>=0
    np.add.at(seen,(ids[r],k[r]),1)
    src=np.zeros((len(j),49,6))
    src[ids[r],k[r]]=x[r]
    keep=(seen==1)&valid(src)
    zero=(seen[:,1:]==1)&(src[:,1:,4]==0)
    src[~keep]=0
    old=raw[j].astype(float)
    old[:,:,5]*=100
    known=active(old)
    gaps=~known
    prices,volume,amount=daystat(d,old,j)
    match=prices&volume&amount
    noTrade=(~gaps|zero).all(1)
    out=Counter(gapDays=len(j),gaps=int(gaps.sum()),explicitZeroBars=int((gaps&zero).sum()),
                explicitZeroDays=int(noTrade.sum()),sameOHLC=int(prices.sum()),sameShares=int(volume.sum()),
                sameAmount=int(amount.sum()),sameAll=int(match.sum()),sameQuantityAndZero=int((volume&noTrade).sum()),
                sameAllAndZero=int((match&noTrade).sum()),sameAllAndZeroBars=int(gaps[match&noTrade].sum()))
    for join in (False,True):
        alt=src[:,1:].copy()
        if join:
            auction=src[:,0,:]
            use=keep[:,0]&keep[:,1]
            alt[use,0,0]=auction[use,0]
            alt[use,0,1]=np.maximum(auction[use,1],alt[use,0,1])
            alt[use,0,2]=np.minimum(auction[use,2],alt[use,0,2])
            alt[use,0,4:]+=auction[use,4:]
        offered=active(alt)
        both=offered&known
        fill=offered&gaps
        cand=fill.any(1)
        all_prices=(alt[:,:,:4]==old[:,:,:4]).all(2)
        same=all_prices&(old[:,:,4]==alt[:,:,4])&(abs(old[:,:,5]-alt[:,:,5])<=50.01)
        joined=np.where(fill[:,:,None],alt,old)
        p,v,a=daystat(d,joined,j)
        full=cand&offered.all(1)&known.any(1)
        agree=full&(~both|same).all(1)
        final=agree&p&v&a
        prefix='merge' if join else 'separate'
        for label,value in dict(Bars=fill.sum(),Days=cand.sum(),Full=full.sum(),
                    MatchPrice=(full&(~both|all_prices).all(1)).sum(),MatchAll=agree.sum(),
                    JoinedPrice=(full&p).sum(),JoinedShares=(full&v).sum(),JoinedAll=(full&p&v&a).sum(),
                    AcceptedDays=final.sum(),AcceptedBars=fill[final].sum()).items():
            out[prefix+label]=int(value)
        if final.any():collect(d,j,known,alt,fill,final)
    return out
def archive():
    bj,cn,focus={}, {}, {}
    present,activeBj,fullBj,allcodes=set(),set(),set(),set()
    for year in (2024,2025,2026):
        b,c=Counter(),Counter()
        syms=set()
        with ZipFile(RAW/f'{year}.zip') as z:
            files=sorted(k for k in z.namelist() if k[:8] in sessions)
            for pos,key in enumerate(files):
                d=sessions[key[:8]]
                assert d not in present
                present.add(d)
                tab=pq.read_table(BytesIO(z.read(key)),use_threads=False,columns='code trade_time open high low close vol amount'.split())
                north=tab.filter(pc.ends_with(tab['code'],'.BJ'))
                if len(north):
                    k,x=parse(north,d)
                    ids=pc.dictionary_encode(north['code'].combine_chunks())
                    rows=ids.indices.to_numpy()
                    labels=ids.dictionary.to_pylist()
                    signs=(k>0)&valid(x)
                    hits=np.zeros((len(labels),49),np.int32)
                    counts=hits.copy()
                    np.add.at(hits,(rows[signs],k[signs]),1)
                    np.add.at(counts,(rows[k>0],k[k>0]),1)
                    good=(hits==1)&(counts==1)
                    n=good.sum(1)
                    syms.update(labels[i] for i in np.flatnonzero(n))
                    full=int((n==48).sum())
                    b.update(daysWithRows=1,rows=len(north),outsideClock=int((k<0).sum()),auctionRows=int((k==0).sum()),
                             duplicateSlots=int((counts>1).sum()),listedDays=len(labels),activeBars=int(n.sum()),
                             validStockDays=int((n>0).sum()),completeStockDays=full,daysWithActive=int(n.any()),daysWithComplete=int(full>0))
                    if n.any():activeBj.add(d)
                    if full:fullBj.add(d)
                raw=tape(d)
                j=np.flatnonzero((daily['vol'][d+offset]>0)&~active(raw).all(1))
                if len(j):
                    cur=shsz(tab,d,j,raw)
                    if date(d)=='2024-09-27':
                        focus=dict(all=cur,sh=shsz(tab,d,j[codes[j].str.startswith('6')],raw))
                        print('Sep27',cur,flush=True)
                    c.update(cur)
                if pos%75==0: print('scan',date(d),flush=True)
        allcodes.update(syms)
        bj[str(year)]=dict(**b,symbols=len(syms),archives=len(files))
        cn[str(year)]=dict(c)
        print(year,b,c['mergeAcceptedBars'],c['separateAcceptedBars'],flush=True)
    allDays=set(range(start,T))
    totals=sum([Counter(row) for row in cn.values()],Counter())
    print('totals',totals,flush=True)
    return dict(years=cn,totals=totals,focus=focus,bj=dict(years=bj,distinctCodes=len(allcodes),
        first=date(min(activeBj)),last=date(max(activeBj)),activeDays=len(activeBj),fullDays=len(fullBj),
        absentInArchive=intervals(present-activeBj),missingFiles=intervals(allDays-present),missingDays=len(allDays-activeBj)))


pending=[]
def collect(d,j,known,alt,fill,final):
    for b in np.flatnonzero(final):
        pending.append((d,int(j[b]),alt[b].copy(),fill[b].copy()))
def verify():
    report=Counter()
    checks=[]
    rows=[]
    with np.load(CACHE/'daily.npz') as z:
        st=z['st']
    plans=[np.load(HERE/'build'/f'orders{i}.npy',mmap_mode='r') for i in range(3)]
    want=set(codes[idx] for d,idx,p,fill in pending)
    rec={}
    f=pq.ParquetFile(BASE/'daily.parquet')
    for batch in f.iter_batches(batch_size=131072,use_threads=False):
        part=batch.filter(pc.is_in(batch['stock_code'],value_set=pa.array(sorted(want),type=batch['stock_code'].type)))
        for r in part.to_pylist():
            key=(r['stock_code'],str(r['date'].date()))
            assert key not in rec
            rec[key]=np.array([r[k] for k in ['open','high','low','close','volume','amount']],float)
    extras=pd.read_csv(WORK/'round2/bibabu/extra/daily.csv',dtype={'stock_code':str})
    for r in extras[extras.stock_code.isin(want)&(extras.tradestatus==1)&(extras.volume>0)].itertuples():
        key=(r.stock_code,str(r.date)[:10])
        if key not in rec:rec[key]=np.array([r.open,r.high,r.low,r.close,r.volume,r.amount],float)
    for d,idx,p,fill in pending:
        key=(codes[idx],date(d))
        full=rec.get(key,np.full(6,np.nan))
        bounds=(p[:,5]>=p[:,2]*p[:,4]/100-1-np.spacing(p[:,5].astype('f4')))&(p[:,5]<=p[:,1]*p[:,4]/100+1+np.spacing(p[:,5].astype('f4')))
        precise=(np.rint(p[:,4])==p[:,4])&(p[:,4]<2**24)
        amounts=abs(p[:,5].sum()-full[5])<=1+np.sum(np.spacing(p[:,5].astype('f4')),dtype=float)
        ohlc=np.array([p[0,0],p[:,1].max(),p[:,2].min(),p[-1,3]])
        price=np.array_equal(ohlc,np.rint(full[:4]*100))
        shares=p[:,4].sum()==full[4]
        empty=not tape(d)[idx,fill].any()
        verified=bool(bounds.all() and precise.all() and amounts and shares and price and empty)
        n=int(fill.sum())
        st_flag=bool(st[d+offset,idx])
        selected=sum(int((a[:,d,1]==idx).sum()) for a in plans)
        trailing=sum(int((a[:,d+1:d+6,1]==idx).sum()) for a in plans)
        prior=sum(int((a[:,max(d-5,start):d,1]==idx).sum()) for a in plans)
        checks.append(dict(day=date(d),raw=bool(key in rec),bars=n,rangeOK=bool(bounds.all()),precisionOK=bool(precise.all()),amountOK=bool(amounts),
            priceOK=bool(price),sharesOK=bool(shares),empty=empty,st=st_flag,passAll=verified,selected=selected,past5=prior,next5=trailing))
        report.update(checkDays=1,checkBars=n,stDays=int(st_flag),selected=selected,past5=prior,next5=trailing)
        if not verified:continue
        report.update(passDays=1,passBars=n,passSTDays=int(st_flag),passSTBars=n*int(st_flag),passSelected=selected,passNext5=trailing,passPast5=prior)
        for k in np.flatnonzero(fill):
            rows.append([int(ds[d].strftime('%Y%m%d')),int(codes[idx]),int(clock[k+1]),*p[k]])
    assert len(rows)==report['passBars']
    if rows:
        folder=HERE/'build'/'coverage33'
        folder.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(folder/'verified.npz',fields=['date','code','minute_end','open_cents','high_cents','low_cents','close_cents','shares','yuan'],
                            observations=np.array(rows,dtype='f8'))
    print('Verification',dict(report),flush=True)
    print('Rejected',*[r for r in checks if not r['passAll']],flush=True)
    return dict(totals=report,checks=checks)


def extension():
    counts=Counter()
    datesByDay={}
    for d in range(ds.get_loc('2026-12-11'),T):
        known=active(tape(d))
        had=daily['vol'][d+offset]>0
        datesByDay[date(d)]=Counter(dailyDays=int(had.sum()),fullDays=int(known.all(1).sum()),positiveDays=int(known.any(1).sum()),
            closingDays=int(known[:,-1].sum()),activeBars=int(known.sum()),gaps=int((~known[had]).sum()))
    sources=Counter()
    closeBySource=Counter()
    for file in (RAW/'dec').glob('*.gz'):
        if file.stem in ('sh000300','sh000001'):continue
        with gzip.open(file) as f:src,rows=json.load(f)
        sources[src]+=1
        j=codes.get_loc(file.stem[2:])
        stamps=[r[0][:16] for r in rows if r[0][:10] in datesByDay]
        if not stamps:continue
        arr=np.array([r[1:] for r in rows if r[0][:10] in datesByDay],float)
        ticks=np.asarray(stamps,dtype='datetime64[m]')
        idx=ds.get_indexer(ticks.astype('datetime64[D]'))
        mins=ticks.astype(int)%1440
        legal=np.isin(mins,clock[1:])&(arr[:,4]>0)&np.isfinite(arr).all(1)&(arr[:,:4].min(1)>0)
        counts.update(read=len(stamps),nonClock=int((~np.isin(mins,clock[1:])).sum()),dupes=len(stamps)-len(set(stamps)))
        for d in np.unique(idx[legal]):
            x=legal&(idx==d)
            r=datesByDay[date(d)]
            r[src+'Bars']+=int(x.sum())
            r['inputBars']+=int(x.sum())
            r['estimatedAmountBars']+=int((arr[x,5]<=0).sum())
            if d==T-1 and (mins[x]==900).any():closeBySource[src]+=1
    summaries={}
    for k,group in [('first6',list(datesByDay.values())[:6]),('last5',list(datesByDay.values())[6:])]:
        summaries[k]=sum(group,Counter())
    print('Extension',summaries,sources,closeBySource,counts,flush=True)
    return dict(files=sources,input=counts,lastClosingFiles=closeBySource,groups=summaries,daily=datesByDay)
def coverage():
    stats=Counter()
    for d in range(start,T):
        alive=daily['vol'][d+offset]>0
        validbars=active(tape(d))[alive]
        stats.update(sessions=1,stockDays=int(alive.sum()),noBars=int((~validbars.any(1)).sum()),gapDays=int((~validbars.all(1)).sum()),gaps=int((~validbars).sum()))
    return dict(first=date(start),last=date(T-1),symbols=N,**stats)
if __name__=='__main__':
    sample=coverage()
    hist=archive()
    check=verify()
    assert hist['totals']['mergeAcceptedBars']==check['totals']['checkBars']
    extra=scan_dec()
    end=extension()
    result=dict(sample=sample,archive=hist,verified=check,decemberOverlap=extra,extension=end,appliedBars=0)
    pub=HERE/'release'
    pub.mkdir(exist_ok=True)
    (pub/'coverage.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2,default=lambda v:v.item()),encoding='utf8')
    print('Done',sample,flush=True)
