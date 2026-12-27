"""Local inventory and gap exposure. All input arrays are opened read-only."""
from pathlib import Path
from collections import Counter
from zipfile import ZipFile
from io import BytesIO
import sys,os,json
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
sys.path.insert(0,str(WORK/'round18'))
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.compute as pc
from common18 import codes,offset,ds,T,start,N,date,basic
pa.set_cpu_count(1)
pa.set_io_thread_count(1)
BASE=Path(os.environ['STOCKDATA'])
RAW=WORK/'round2/raw'
CLEAN=WORK/'round18/clean'
CAT=CLEAN/'cache'
POOL=WORK/'round25'
SPECIAL='2024-09-27'
SH=np.array(codes.str.startswith('6'))
D=ds.get_loc(SPECIAL)
CLOCK=np.array([0,1,2,3,5,8,11,17,22,29,38,44])
def get(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,q):
    p.write_text(json.dumps(q,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
def stamp(k):
    n=575+k*5+90*(k>=24)
    return f'{n//60:02d}:{n%60:02d}'
def tape(d):
    return np.memmap(CAT/'bars-all.i32',mode='r',dtype='i4',offset=int(d)*N*48*24,shape=(N,48,6))
def mask(a,f,d):
    i=d+offset
    p=i-1
    ref=f['ref'][i]
    base=(a['st'][p]==0)&(a['st'][i]==0)&(a['fac'][p]==a['fac'][i])&(ref>0)&np.isfinite(f['up'][i])&np.isfinite(f['down'][i])&(abs(ref-a['cl'][p])<.004)
    liquid=(a['amt'][p]/1e8>=.6)&(a['amt'][p-4:p+1].mean(0)/1e8>=1.2)&(ref>=2)&(a['vol'][p-20:p+1].min(0)>0)
    cohort=f['lmt'][i-10:p].any(0)&~f['lmt'][p]&~f['hit'][p]&(a['st'][i-10:i]==0).all(0)
    sector=a['groups'][p]>0
    return base&sector,base&liquid&cohort&sector,base&liquid&cohort&~sector,cohort
def inputs():
    with np.load(CAT/'daily.npz') as z:
        a={k:z[k] for k in ['vol','amt','st','fac','op','hi','lo','cl','groups']}
    with np.load(CAT/'features.npz') as z:
        f={k:z[k] for k in ('ref','up','down','lmt','hit')}
    return a,f

def backup(a,f):
    """Repeat the R21 screen, strengthen the overlap test, and count BJ records separately."""
    out={}
    sessions={ds[d].strftime('%Y%m%d'):d for d in range(start,T)}
    examples=[]
    for year in (2024,2025,2026):
        stats=Counter()
        bj=set()
        with ZipFile(RAW/f'{year}.zip') as z:
            files=sorted(k for k in z.namelist() if k[:8] in sessions)
            for key in files:
                d=sessions[key[:8]]
                i=d+offset
                raw=tape(d)
                valid=(raw[:,:,3]>0)&(raw[:,:,4]>0)
                j=np.flatnonzero((a['vol'][i]>0)&~valid.all(1))
                tab=pq.read_table(BytesIO(z.read(key)),use_threads=False,columns='code trade_time open high low close vol amount'.split())
                symbols=tab['code'].unique().to_pylist()
                listing={v for v in symbols if v.endswith('.BJ')}
                bj.update(listing)
                stats['days']+=1
                stats['bjStockDays']+=len(listing)
                stats['daysWithBJ']+=bool(listing)
                if not len(j):
                    continue
                wanted=[]
                for code in codes[j]:
                    if code=='302132' and key[:8]<'20250217':code='300114'
                    wanted.append(code+('.SH' if code[0]=='6' else '.SZ'))
                index=pa.array(wanted,type=tab['code'].type)
                tab=tab.filter(pc.is_in(tab['code'],value_set=index))
                ids=pc.index_in(tab['code'],value_set=index).to_numpy()
                minutes=tab['trade_time'].to_numpy().astype('datetime64[m]').astype(int)
                assert (minutes//1440==np.datetime64(date(d),'D').astype(int)).all()
                mins=minutes%1440
                k=(mins-570-(mins>720)*90)//5-1
                arr=np.column_stack([tab[col].to_numpy() for col in ('open','high','low','close','vol','amount')]).astype(float)
                good=(arr.min(1)>0)&np.isfinite(arr).all(1)&(mins%5==0)&(arr[:,1]>=np.maximum(arr[:,0],arr[:,3]))&(arr[:,2]<=np.minimum(arr[:,0],arr[:,3]))
                slot=(k>=0)&(k<48)
                usable=slot&good
                grid=np.zeros((len(j),48,6))
                grid[ids[usable],k[usable]]=arr[usable]
                zeros=np.zeros((len(j),48),bool)
                zeros[ids[slot],k[slot]]=arr[slot,4]==0
                auction=(mins==570)&good
                extra=np.bincount(ids[auction],weights=arr[auction,4],minlength=len(j))
                known=valid[j]
                offered=grid[:,:,4]>0
                fill=offered&~known
                ok=mask(a,f,d)[1][j]
                cur=Counter(gapSessions=len(j),gaps=int((~known).sum()),zeroRecorded=int((zeros&~known).sum()),
                            extraBars=int(fill.sum()),extraPoolBars=int(fill[ok,:45].sum()))
                if fill.any():
                    match=known&offered
                    old=raw[j].astype(float)
                    daily=a['vol'][i,j].astype(float)
                    gross=grid[:,:,4].sum(1)
                    tol=np.maximum(100.,daily*.0001)
                    volok=np.minimum(abs(daily-gross),abs(daily-gross-extra))<=tol
                    dailyok=(abs(grid[:,0,0]-a['op'][i,j])<.0051)&(abs(grid[:,-1,3]-a['cl'][i,j])<.0051)&(abs(grid[:,:,1].max(1)-a['hi'][i,j])<.0051)&(abs(grid[:,:,2].min(1)-a['lo'][i,j])<.0051)
                    consistent=((~match)|(abs(old[:,:,3]/100.-grid[:,:,3])<.0051)).all(1)
                    passed=offered.all(1)&consistent&dailyok&volok
                    # Compare all shared OHLC, shares and rounded turnover. Never write a patched tape.
                    aligned=((abs(grid[:,:,:4]-old[:,:,:4]/100.)<.0051).all(2)&
                             (abs(grid[:,:,4]-old[:,:,4])<.01)&(abs(grid[:,:,5]-100*old[:,:,5])<=50.01))
                    merged=old[:,:,4].sum(1)+(fill*grid[:,:,4]).sum(1)
                    strict=passed&((~match)|aligned).all(1)&(abs(merged-daily)<=tol)
                    cur.update(passedDays=int(passed.sum()),passedBars=int(fill[passed].sum()),
                               passedPoolBars=int(fill[passed&ok,:45].sum()),strictDays=int(strict.sum()),
                               strictBars=int(fill[strict].sum()),strictPoolBars=int(fill[strict&ok,:45].sum()))
                    for b in np.flatnonzero(strict):
                        examples.append([date(d),str(codes[j[b]]),int(fill[b].sum()),bool(ok[b])])
                if d==D:
                    out['special']=dict(bjSymbols=len(listing),**cur)
                stats.update(cur)
            out[str(year)]=dict(start=files[0][:8],end=files[-1][:8],bjSymbols=len(bj),**stats)
            print(year,out[str(year)],flush=True)
    out['strictExamples']=examples
    return out


def archive():
    # Clocks in R18-24 are ordinal positions in the earlier twelve-clock schedule.
    old=np.memmap(CLEAN/'build/ids.i32',mode='r',dtype='i4').reshape(-1,4)
    first=np.memmap(WORK/'round22/build/id.i32',mode='r',dtype='i4').reshape(-1,4)
    previous=np.load(WORK/'round24/build/rows.npy',mmap_mode='r')
    now=np.load(POOL/'build/rows.npy',mmap_mode='r')
    items=[old,first,previous,now]
    cuts=[np.searchsorted(z[:,0],np.arange(T+1)) for z in items]
    return list(zip(items,cuts))


def check_factors(a):
    dividends=pd.read_csv(RAW/'dividends/ex.csv',dtype={'stock_code':str})
    events=pd.read_parquet(BASE/'adj_factor.parquet')
    extension=pd.read_parquet(RAW/'daily-extension.parquet')
    basic0=pd.read_parquet(BASE/'stock_basic.parquet')
    sector=pd.read_csv(RAW/'all-industry.csv',dtype=str)
    groups=pd.read_parquet(BASE/'stock_industry.parquet',columns=['scheme','as_of'])
    assert set(basic.exchange)=={'sh','sz'}
    values=a['fac']
    changed=values[offset+start:]!=values[offset+start-1:-1]
    ratios=[]
    for x in dividends.itertuples():
        i=ds.get_loc(x.date)+offset
        j=codes.get_loc(x.stock_code)
        prev=a['cl'][:i,j]
        last=float(prev[np.isfinite(prev)][-1])
        ratios.append(abs(values[i,j]/values[i-1,j]-last*(1+x.bonus)/(last-x.cash)))
    late=ds.searchsorted('2026-11-30')
    assert np.isfinite(values[offset+start-1:]).all() and np.all(values[offset+start-1:]>0)
    return dict(snapshot=dict(lastDay=get(BASE/'metadata.json')['watermarks']['daily'],
                lastBars=get(BASE/'metadata.json')['watermarks']['5min'],stocks=len(basic0),codes=N,
                venues={k:int(v) for k,v in basic.exchange.value_counts().items()},
                incrementStart=str(extension.date.min().date()),incrementEnd=str(extension.date.max().date()),
                lastAggregateDays=int((ds>extension.date.max()).sum()),join=get(RAW.parent/'cache/join.json')),
                industry=dict(lastChange=str(sector.date.max()),schemes=sorted(groups.scheme.unique().tolist()),
                snapshotDates=sorted(groups.as_of.astype(str).unique().tolist()),
                carriedDays=int((ds>sector.date.max()).sum())),
                factors=dict(baseEnd=str(events.ex_date.max().date()),baseCodes=int(events.stock_code.nunique()),
                changed=int(changed.sum()),afterBase=int(changed[late-start:].sum()),supplementRows=len(ratios),
                supplementStart=dividends.date.min(),supplementEnd=dividends.date.max(),maxFormulaGap=max(ratios)))


def quality(a,f):
    idx=archive()
    old=get(WORK/'round21/release/replaycheck.json')
    days25=get(POOL/'release/universe.json')['days']
    m=np.load(POOL/'build/market.npy',mmap_mode='r')
    state=np.load(HERE/'build/state.npy',mmap_mode='r')
    counts=np.zeros((5,4),dtype='i8')
    thin=np.zeros(5,dtype='i8')
    names=['all','sealed','first','continued','broken']
    gates=np.array([1,5,5,2,5])[:,None]
    yearly={};total=Counter();gaps=[];case={};missingCodes=set()
    cohorts={k:Counter() for k in ['early3','early12','relay','return','break']}
    damaged=np.empty((T,N),dtype=np.uint8)
    for d in range(start-5,start):
        b=tape(d)
        miss=(b[:,:,3]<=0)|(b[:,:,4]<=0)
        damaged[d]=np.where(miss.any(1),miss.argmax(1),48)
    issues={}
    for d in range(start,T):
        i=offset+d
        v=a['vol'][i]
        traded=v>0
        raw=tape(d)
        seen=(raw[:,:,3]>0)&(raw[:,:,4]>0)
        n=seen.sum(1)
        bad=traded&(n<48)
        ticks=~seen[:,:45]
        first=np.where(ticks.any(1),ticks.argmax(1),45)
        damaged[d]=np.where((~seen).any(1),(~seen).argmax(1),48)
        dayslot=np.arange(45)
        active,pool,noSector,cohort=mask(a,f,d)
        active&=traded
        reg=days25[d-21]
        assert reg[:2]==[d,int(cohort.sum())]
        # Keep the R25 pool and market prefix test separate from the daily activity denominator.
        realPool=pool&traded
        assert pool.sum()==reg[2]
        o,h,l,c,vol,amt=np.moveaxis(raw[:,:45],2,0)
        valid=(l>0)&(np.minimum(o,c)>=l)&(np.maximum(o,c)<=h)&(vol>0)&(amt>0)&(h<=100*f['up'][i,:,None]+.1)&(l>=100*f['down'][i,:,None]-.1)
        prefix=np.logical_and.accumulate(valid,axis=1)
        broad=prefix&active[:,None]
        np.testing.assert_array_equal(broad.sum(0),m[d,:,10])
        sealed=f['lmt'][i-1]
        before=f['lmt'][i-2]
        profiles=[traded,sealed,sealed&~before,sealed&before,f['hit'][i-1]&~sealed]
        sections=np.stack([broad[a0].sum(0) for a0 in profiles])
        np.testing.assert_array_equal(sections,state[d,:,:,0].T)
        missing=np.stack([((first[active&a0,None]<=dayslot).sum(0)) for a0 in profiles])
        sizes=np.array([(active&a0).sum() for a0 in profiles])[:,None]
        counts[:,0]+=sizes[:,0]*45
        counts[:,1]+=sections.sum(1)
        counts[:,2]+=missing.sum(1)
        counts[:,3]+=(sections<gates).sum(1)
        thin+=((sections<gates)&(sections+missing>=gates)).sum(1)
        eligible=prefix&realPool[:,None]
        oldOnly=(first<45)&realPool
        priorNo=(a['groups'][i-1]==0)&traded
        missingCodes.update(codes[priorNo])
        match=abs(v.astype(float)-raw[:,:,4].sum(1))<=np.maximum(100.,v*.0001)
        checks=Counter(days=1,traded=int(traded.sum()),full=int((traded&(n==48)).sum()),
            partial=int(bad.sum()),zeroBars=int((traded&(n==0)).sum()),allBars=int(n.sum()),
            emptySlots=int((48-n[traded]).sum()),emptyFirst45=int(ticks[traded].sum()),
            dailySharesMatch=int((match&bad).sum()),noST=int((traded&~np.isfinite(a['st'][i])).sum()),
            unknownSector=int(priorNo.sum()),unknownSectorEligible=int((noSector&traded).sum()),
            active=int(active.sum()),valid45=int(broad.sum()),completePrefixDays=int(broad[:,-1].sum()),
            eligible=int(pool.sum()),eligibleTraded=int(realPool.sum()),poolOk=int(eligible.sum()),
            poolWithGap=int(oldOnly.sum()),poolEmpty=int(ticks[realPool].sum()),
            poolLost=int((45-first[realPool]).sum()),poolAfter=int((seen[:,:45]&realPool[:,None]&(first[:,None]<dayslot)).sum()),
            poolNoValid=int((realPool&~prefix[:,0]).sum()),poolNoFirst=int((realPool&~seen[:,0]).sum()),
            marketLost=int((45-first[active]).sum()),marketEmpty=int(ticks[active].sum()),
            stocks=int(reg[3]),signals=int(reg[4]),nextEmpty=0,signalsPriorGap=0)
        assert checks['poolLost']==checks['poolAfter']+checks['poolEmpty']
        for h0,(rows,bounds) in enumerate(idx):
            z=rows[bounds[d]:bounds[d+1]]
            kk=z[:,1] if h0==3 else CLOCK[z[:,1]]
            jj=z[:,2]
            if h0==3:
                assert len(z)==reg[4] and len(np.unique(jj))==reg[3]
                assert eligible[jj,kk].all()
                checks['nextEmpty']=int((~seen[jj,kk+1]).sum())
                checks['signalsPriorGap']=int((damaged[d-5:d,jj].min(0)<=kk).sum())
            for tag,keep in ([('early12',np.ones(len(z),bool)),('early3',np.isin(z[:,1],[0,10,11]))] if h0==0 else
                [(['','relay','return','break'][h0],np.ones(len(z),bool))]):
                j,k=jj[keep],kk[keep]
                out=Counter(rows=len(k),prefixGaps=int((first[j]<=k).sum()),nextEmpty=int((~seen[j,k+1]).sum()),days=int(len(k)>0))
                cohorts[tag].update(out)
                if d==D:
                    case.setdefault('cohorts',{})[tag]=dict(out)
        expected=old['daily'][d-start]
        assert expected==[date(d),checks['allBars'],checks['traded'],checks['full'],checks['partial'],checks['zeroBars'],checks['emptySlots']]
        if d==D:
            case['date']=date(d)
            case['totals']=dict(checks)
            case['exchanges']={}
            for code,which in [('SH',SH),('SZ',~SH)]:
                section=traded&which
                case['exchanges'][code]=dict(traded=int(section.sum()),partial=int((bad&which).sum()),
                    missing=int((48-n[section]).sum()),volumeMatched=int((bad&which&match).sum()),
                    pool=int((realPool&which).sum()),affected=int((oldOnly&which).sum()))
            case['fields']='time shPrinted szPrinted shMarket szMarket poolValid poolPrinted candidates broad sealed first continued broken'.split()
            case['nextEmptyRows']=[[stamp(int(k)),str(codes[j])] for k,j in zip(kk,jj) if not seen[j,k+1]]
            case['clocks']=[[stamp(k),int((seen[:,k]&SH).sum()),int((seen[:,k]&~SH).sum()),
                int((broad[:,k]&SH).sum()),int((broad[:,k]&~SH).sum()),int(eligible[:,k].sum()),
                int((seen[:,k]&realPool).sum()),int((kk==k).sum()),round(float(m[d,k,0]),6),
                *sections[1:,k].tolist()] for k in range(45)]
        gaps.append([date(d),checks['emptySlots'],checks['poolWithGap'],checks['poolLost'],checks['signals']])
        total.update(checks)
        yearly.setdefault(date(d)[:4],Counter()).update(checks)
    issues['unknownSectorCodes']=len(missingCodes)
    issues['worstDays']=sorted(gaps,key=lambda v:-v[1])[:8]
    issues['worstFields']='date emptySlots poolWithGap poolLost signals'.split()
    groups={key:dict(possible=int(ar[0]),observed=int(ar[1]),missing=int(ar[2]),minNames=int(gates[z,0]),
                     thinClocks=int(ar[3]),possiblyCritical=int(thin[z])) for z,(key,ar) in enumerate(zip(names,counts))}
    return dict(totals=total,years=yearly,cohorts=cohorts,special=case,issues=issues,markets=groups),damaged


def funded(damaged):
    q=WORK/'round26/release'
    daily=pd.read_csv(q/'daily.csv',dtype=str,keep_default_na=False)
    fills=pd.read_csv(q/'fills.csv',dtype=str,keep_default_na=False)
    checks=pd.read_csv(q/'reviews.csv',dtype=str,keep_default_na=False)
    bars=[stamp(k) for k in range(48)]
    starts=['09:30']+bars[:23]+['13:00']+bars[24:47]
    stats={}
    for label in ('原计划卖出','逐季联合选参','全部方案'):
        def part(y):
            return y[y['方案']==label] if label!='全部方案' else y
        x,b,r=map(part,(daily,fills,checks))
        sig=x['首选代码']!=''
        dates=ds.get_indexer(x.loc[sig,'日期'])
        ids=codes.get_indexer(x.loc[sig,'首选代码'])
        k=np.array([bars.index(t) for t in x.loc[sig,'观察时点']])
        assert (dates>=start).all() and (ids>=0).all() and (damaged[dates,ids]>k).all()
        ft=ds.get_indexer(b['成交时间'].str[:10])
        fj=codes.get_indexer(b['证券代码'])
        fk=np.array([starts.index(t[11:]) for t in b['成交时间']])
        before=damaged[ft,fj]<fk
        rt=ds.get_indexer(r['本次观察截止时间'].str[:10])
        rj=codes.get_indexer(r['股票代码'])
        rk=np.array([bars.index(t[11:]) for t in r['本次观察截止时间']])
        assert min(ft.min(),rt.min())>=start and min(fj.min(),rj.min())>=0
        ir=rt
        check=damaged[ir,rj]<=rk
        stats[label]=dict(accounts=len(x)//(T-start),signals=int(sig.sum()),trades=len(b),buys=int((b['方向']=='买入').sum()),
                        tradesEarlierGap=int(before.sum()),reviews=len(r),reviewsWithGap=int(check.sum()),
                        reviewsOnSpecial=int((ir==D).sum()),reviewsSpecialGap=int((check&(ir==D)).sum()),
                        signalsOnSpecial=int((dates==D).sum()),specialLate=int(((dates==D)&(k>=11)).sum()),
                        tradesOnSpecial=int((ft==D).sum()),tradesSpecialGap=int((before&(ft==D)).sum()))
    return stats

def main():
    a,f=inputs()
    if '--backup' in sys.argv:
        save(HERE/'build'/'coverage-backup.json',backup(a,f))
        return
    result=dict(start=date(start),end=date(T-1),source=check_factors(a))
    current,damaged=quality(a,f)
    result.update(current)
    result['funded']=funded(damaged)
    result['backup']=get(HERE/'build'/'coverage-backup.json') if '--reuse' in sys.argv else backup(a,f)
    result['notes']=[
        "日线正量作为股票日分母，分时收价、成交量均为正计有记录。缺段包括可能无成交的时段。",
        "池内损失以交易日内第一处空缺至14:45为上界，包含之后有记录的时段，不代表新增机会或利润。",
        "markets 按交易且满足盘前条件的股票计算。possiblyCritical 表示样本低于门槛、但若补回全部有缺口的入组股票，则只数有可能达到门槛。",
        "备份初筛复用第21轮核验标准，严格筛查再要求同根开高低收、成交股数与按百元取整的金额相符，及拼接总量核对。未做插补。"]
    save(HERE/'release'/'coverage.json',result)
    print(result['totals'],result['funded'],flush=True)

if __name__=='__main__':
    main()
