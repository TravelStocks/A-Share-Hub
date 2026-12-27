"""Independent audit of the first daily signal, day close and next opening.
Run with STOCKDATA pointing to the historical parquet directory (Python -B).
Read-only inputs: the R25 positions, R18 tape, daily archive and source quotes.
"""
from pathlib import Path
import hashlib
import io
import json
import os
import zipfile
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pyarrow.compute as pc

HOME = Path(__file__).resolve().parent
OLD = HOME.parent
CACHE = OLD / 'round18/clean/cache'
BASE = OLD / 'round2'
RAW = BASE / 'raw'
DATA = Path(os.environ['STOCKDATA'])
OUT = HOME / 'release/gapcheck.json'
ARRAYS = HOME / 'build/gapcheck.npz'


def calendar():
    cal = pd.read_parquet(DATA/'trade_calendar.parquet', columns=['date','is_trading_day'])
    dates = pd.DatetimeIndex(cal.date[cal.is_trading_day & cal.date.between('2021-09-01','2026-12-25')])
    basic = pd.read_parquet(DATA/'stock_basic.parquet', columns=['stock_code'])
    codes = basic.stock_code.sort_values().tolist() + pd.read_csv(RAW/'new.csv', dtype=str).stock_code.tolist()
    assert dates.is_monotonic_increasing and dates.is_unique and len(codes) == len(set(codes))
    offset = dates.searchsorted('2022-01-01')
    return dates[offset:], offset, pd.Index(codes)


def first_daily_signal(n):
    rows = np.load(OLD/'round25/build/rows.npy', mmap_mode='r')
    d, k, j, _ = rows.T
    assert np.all(np.diff((d.astype('i8')*45+k)*n+j) > 0)
    key = d.astype('i8')*n + j
    first = np.sort(np.unique(key, return_index=True)[1]).astype('<i4')
    assert len(rows) == 689866 and len(first) == 97554
    d, k, j, _ = rows[first].T
    return first, d, k, j


def bars(d, j, slot, days, n):
    # Read one bounded set of requests at a time. Discard its map after copying.
    out = np.empty((len(d), 6), dtype='<i4')
    for first in range(0, len(d), 2000):
        s = slice(first, first+2000)
        tape = np.memmap(CACHE/'bars-all.i32', mode='r', dtype='<i4', shape=(days,n,48,6))
        out[s] = tape[d[s], j[s], slot]
        del tape
    return out


def check_factors(q, close, ratio, known):
    # Source factors already include prior events. Take a ratio to the previous
    # listing of this code. Supplement the final month with the distribution log.
    factors = pd.read_parquet(DATA/'adj_factor.parquet').sort_values('ex_date', kind='stable')
    prev = factors.groupby('stock_code').back_factor.shift(fill_value=1)
    factor = factors.set_index(['ex_date','stock_code'])
    factor['change'] = factor.back_factor.to_numpy()/prev.to_numpy()
    original = factor.change.reindex(q, fill_value=1.).to_numpy()
    ex = pd.read_csv(RAW/'dividends/ex.csv', dtype={'stock_code':str}, parse_dates=['date'])
    other = ex.set_index(['date','stock_code']).reindex(q, fill_value=0)
    topup = (1+other.bonus.to_numpy())/(1-other.cash.to_numpy()/np.round(close,2))
    expected = original*topup
    m = known & (ratio != 1)
    assert np.array_equal((expected != 1) & known, m)
    diff = np.abs(expected-ratio)
    assert diff[known].max() < 1e-6
    return dict(actions=int(m.sum()), history=int(((original!=1.) & known).sum()),
                supplements=int(((topup!=1.) & known).sum()), maxError=float(diff[known].max()))


def overview(a, pick):
    valid = pick & a['valid']
    observed = valid & (a['barClose']>0)
    gap, daily, alt = a['gapCent'], a['gapDaily'], a['gapBar']
    risk = lambda v: v <= -.02 + 1e-10
    up = lambda v: v >= .02 - 1e-10
    def summary(x):
        return dict(n=int(np.isfinite(x).sum()), below2=int(risk(x).sum()), above2=int(up(x).sum()),
                    avg=float(np.nanmean(x)), p01=float(np.nanquantile(x,.01)),
                    p99=float(np.nanquantile(x,.99)))
    def changes(x):
        common = valid & np.isfinite(x)
        return dict(n=int(common.sum()), below2Changed=int(((risk(x)!=risk(gap)) & common).sum()),
                    above2Changed=int(((up(x)!=up(gap)) & common).sum()),
                    meanAbs=float(np.mean(np.abs(x[common]-gap[common]))))
    opened = a['openDiff'] & valid
    closed = a['closeDiff'] & observed
    return dict(input=int(pick.sum()), usable=int(valid.sum()),
                terminal=int((pick & a['terminal']).sum()),
                missingNext=int((pick & ~a['terminal'] & ~a['valid']).sum()),
                noNextVolume=int((pick & ~a['terminal'] & ~np.isfinite(a['volNext'])).sum()),
                zeroNextVolume=int((pick & ~a['terminal'] & (a['volNext']==0)).sum()),
                adjusted=int((valid & (a['ratio']!=1)).sum()),
                closeMissing=int((valid & ~observed).sum()), closeDiff=int(closed.sum()),
                openDiff=int(opened.sum()), openCloseOverlap=int((opened & closed).sum()),
                closeBeyond1=int((np.abs(np.round(a['close'][closed],2)/a['barClose'][closed]-1)>.01).sum()),
                openBeyond1=int((np.abs(a['dailyOpen'][opened]/a['open'][opened]-1)>.01).sum()),
                main=summary(gap[valid]), daily=summary(daily[valid]), bar=summary(alt[valid]),
                dailySensitivity=changes(daily), barSensitivity=changes(alt),
                noAdjustmentSensitivity=changes(a['gapRaw']), unroundedSensitivity=changes(a['gap']))


def collect(ds, offset, codes):
    src, d, k, j = first_daily_signal(len(codes))
    terminal = d == len(ds)-1
    t = np.minimum(d+1, len(ds)-1)
    with np.load(CACHE/'daily.npz') as daily:
        close = daily['cl'][d+offset,j].astype('f8')
        nxt = daily['op'][t+offset,j].astype('f8')
        vol = daily['vol'][t+offset,j].astype('f8')
        fac = daily['fac']
        ratio = fac[t+offset,j]/fac[d+offset,j]
        del fac
    c = bars(d,j,47,len(ds),len(codes))
    o = bars(t,j,0,len(ds),len(codes))
    assert np.all((c[:,2]<=c[:,3]) & (c[:,3]<=c[:,1]))
    assert np.all((o[:,2]<=o[:,0]) & (o[:,0]<=o[:,1]))
    valid = ((~terminal) & (o[:,0]>0) & (o[:,4]>0) & (o[:,5]>0) &
             (close>0) & np.isfinite(close) & np.isfinite(ratio) & (ratio>0))
    assert np.array_equal(valid, (~terminal) & (vol>0))
    stats = check_factors(pd.MultiIndex.from_arrays([ds[t],codes[j]]),close,ratio,~terminal)
    op = o[:,0].astype('f8')/100
    op[~valid] = np.nan
    nxt = np.round(nxt,2)
    nxt[~valid] = np.nan
    vol[terminal] = np.nan
    ratio[terminal] = np.nan
    bar = c[:,3].astype('f8')/100
    bar[bar<=0] = np.nan
    day = np.round(close,2)
    closeDiff = np.isnan(bar) | (day!=bar)
    openDiff = valid & (nxt!=op)
    # gap is the unrounded execution convention. gapCent is the classification
    # convention. gapBar and gapDaily each change a single price input.
    a = dict(src=src, d=d, k=k, j=j, close=close, open=op, ratio=ratio, valid=valid,
             terminal=terminal, barClose=bar, dailyOpen=nxt, volNext=vol,
             closeDiff=closeDiff, openDiff=openDiff, gap=op*ratio/close-1,
             gapCent=op*ratio/day-1, gapBar=op*ratio/bar-1, gapDaily=nxt*ratio/day-1,
             gapRaw=op/day-1)
    for v in ['gap','gapCent','gapDaily','gapRaw']:
        assert np.array_equal(np.isfinite(a[v]), valid)
    assert valid.sum()==97465 and valid[d>=ds.searchsorted('2024-01-01')].sum()==69423
    # Integer-cent formulation independently recovers the rounded classification label.
    alt = o[valid,0]*ratio[valid]/np.rint(close[valid]*100)-1
    err = np.abs(alt-a['gapCent'][valid]).max()
    assert err < 1e-12
    for sign in (1,-1):
        assert np.array_equal(sign*alt >= .02-1e-10, sign*a['gapCent'][valid] >= .02-1e-10)
    stats['centFormulaError'] = float(err)
    return a, stats

def raw_quotes(ds,codes,a):
    """Re-read original parquet in batches instead of trusting the derived cache."""
    import gzip
    n=len(codes)
    row = np.full((len(ds),n), -1, dtype=np.int32)
    d,j=a['d'],a['j']
    row[d,j]=np.arange(len(d))
    lookup=np.full(1000000,-1,dtype=np.int32)
    lookup[codes.astype(int)]=np.arange(n)
    daynum=ds.to_numpy(dtype='datetime64[D]').astype(int)
    dates=np.full(daynum[-1]+200,-1,dtype=np.int32)
    dates[daynum]=np.arange(len(ds))
    source=np.zeros((4,len(d)),dtype=np.int32)
    used=np.zeros((4,len(d)),dtype=np.int8)
    switch=ds.searchsorted('2025-02-17')
    start=ds.searchsorted('2026-12-11')
    def insert(pos,h,jj,v,tag):
        # pos 0,1,2,3 = daily close, next daily open, bar close, next bar open.
        i=row[h-pos%2,jj]
        ok=(i>=0)&(jj>=0)&(h>=pos%2)&(v>0)&np.isfinite(v)
        i=i[ok]
        source[pos,i]=np.rint(v[ok]*100).astype(np.int32)
        used[pos,i]=tag
    def scan(file, bars, tag):
        columns=['stock_code','datetime' if bars else 'date','close','open','volume']
        for b in pq.ParquetFile(file).iter_batches(batch_size=240000,columns=columns,use_threads=False):
            tm=b.column(1).to_numpy().astype('datetime64[m]').astype('i8')
            picks=((tm%1440==900)|(tm%1440==575)) if bars else (tm>=daynum[0]*1440)
            if not picks.any():continue
            ts=tm[picks]
            h=dates[ts//1440]
            jj=lookup[pc.cast(b.column(0),'int32').to_numpy()[picks]]
            v=pc.cast(b.column(4),'float64').to_numpy(zero_copy_only=False)[picks]
            keep=(h>=0)&(jj>=0)&(v>0)
            if bars:
                if tag==1:keep &= (h<start)
                old=(h<switch)&(jj==codes.get_loc('300114'))
                jj[old]=codes.get_loc('302132')
            for sub in [0,1]:
                price=pc.cast(b.column(2+sub),'float64').to_numpy(zero_copy_only=False)[picks]
                ok=keep&(ts%1440==(575 if sub else 900)) if bars else keep
                insert(int(bars)*2+sub,h[ok],jj[ok],price[ok],tag)
    scan(DATA/'daily.parquet',False,1)
    scan(RAW/'daily-extension.parquet',False,2)
    extra=pd.read_csv(BASE/'bibabu/extra/daily.csv',dtype={'stock_code':str},parse_dates=['date'])
    ex=extra[(extra.tradestatus==1)&(extra.volume>0)]
    for sub,key in enumerate(['close','open']):
        insert(sub,ds.get_indexer(ex.date),codes.get_indexer(ex.stock_code),ex[key].to_numpy(),3)
    for year in range(2022,2027):
        scan(DATA/f'5min_clean_year={year}_part-0.parquet',True,1)
        print('source checked',year,flush=True)
    for file in [RAW/'additional.parquet',RAW/'ipo.parquet',*sorted((BASE/'laiqu/extra').glob('minutes*.parquet'))]:
        scan(file,True,2)
    for stock in np.unique(j[d>=start-1]):
        symbol=codes[stock]
        file=RAW/'dec'/(('sh' if symbol[0]=='6' else 'sz')+symbol+'.gz')
        if not file.exists():continue
        with gzip.open(file) as handler:
            _,items=json.load(handler)
        for item in items:
            if item[0][-5:] not in ('09:35','15:00') or float(item[5])<=0:continue
            pos=3 if item[0][-5:]=='09:35' else 2
            date=int(np.datetime64(item[0][:10],'D').astype('i8'))
            h=dates[date]
            if h<start:continue
            i=row[h-pos%2,stock]
            if i<0:continue
            used[pos,i]=3
            source[pos,i]=round(float(item[1 if pos==3 else 4])*100)
    # For sessions missing under both codes, prior work rebuilt the first and last
    # five-minute intervals of 302132 from the old 300114 one-minute archive.
    old=codes.get_loc('302132')
    for year in (2022,2023,2024):
        f=OLD/'round3'/f'{year}-300114.parquet'
        df=pd.read_parquet(f,columns=['trade_date','minute','symbol','open','close'])
        assert set(df.symbol)=={'SZ.300114'}
        for pos,hm,key in [(2,'1500','close'),(3,'0931','open')]:
            sample=df.loc[df.minute==hm]
            day=ds.get_indexer(pd.to_datetime(sample.trade_date))
            for h,value in zip(day,sample[key]):
                if h<pos%2:continue
                i=row[h-pos%2,old]
                if i>=0 and not used[pos,i]:
                    used[pos,i]=4
                    source[pos,i]=round(float(value)*100)
    checks={}
    for pos,key in enumerate(['close','dailyOpen','barClose','open']):
        cent=np.rint(np.nan_to_num(a[key])*100).astype(int)
        want=cent>0
        have=used[pos]>0
        pair=want&have
        diff=pair & (source[pos]!=cent)
        checks[key]=dict(compared=int(pair.sum()),different=int(diff.sum()),unmatched=int((want&~have).sum()),
                         primary=int((pair&(used[pos]==1)).sum()),supplements=int((pair&(used[pos]>1)).sum()))
        late=ds.searchsorted('2026-12-21')
        checks[key]['aggregated']=int((want&~have&(d+pos%2>=late)).sum()) if pos<2 else 0
        assert diff.sum()==0
        print(key,checks[key],flush=True)
        assert checks[key]['unmatched']==checks[key]['aggregated']
    return checks

def second_archive(ds,codes,a):
    """Use the dated local zip members to distinguish 09:30 and 09:35 records.
    They are a cross-check only and do not alter any returns or training inputs.
    """
    import pyarrow as pa
    d,j = a['d'],a['j']
    after=ds.searchsorted('2024-01-01')
    # Survey only conflicting source prices in the evaluation span.
    cases={}
    for col in ['closeDiff','openDiff']:
        for i in np.flatnonzero((d>=after)&a[col]):
            h=int(d[i]) + int(col=='openDiff')
            cases.setdefault(ds[h].strftime('%Y%m%d'),[]).append((i,col))
    matched={k:[] for k in ['close1500','open0930','open0935']}
    for year in range(2024,2027):
        with zipfile.ZipFile(RAW/(str(year)+'.zip')) as z:
            for f in z.namelist():
                day=f[:8]
                if day not in cases:continue
                targets=cases[day]
                names=[codes[j[i]] for i,_ in targets]
                symbols=list(set(code+('.SH' if code.startswith('6') else '.SZ') for code in names))
                data=pq.read_table(io.BytesIO(z.read(f)), columns=['code','trade_time','close','open','vol'],use_threads=False)
                rows=data.filter(pc.is_in(data.column('code'),value_set=pa.array(symbols,type=data.schema.field('code').type))).to_pandas()
                for (i,kind),symbol in zip(targets,names):
                    x=rows[(rows.code.str[:6]==symbol)&(rows.vol>0)]
                    for hm in (['15:00'] if kind=='closeDiff' else ['09:30','09:35']):
                        z1=x[x.trade_time.str[11:16]==hm]
                        if len(z1)!=1:continue
                        if kind=='closeDiff':
                            key='close1500'
                            price=z1.close.iloc[0]
                            daily=a['close'][i]
                            intraday=a['barClose'][i]
                        else:
                            key='open'+hm.replace(':','')
                            price=z1.open.iloc[0]
                            daily=a['dailyOpen'][i]
                            intraday=a['open'][i]
                        if not price>0:continue
                        matched[key].append([round(price*100)==round(daily*100),np.isfinite(intraday) and round(price*100)==round(intraday*100)])
        print('archive checked',year,flush=True)
    result={}
    for tag,v in matched.items():
        count=int(a['closeDiff' if tag=='close1500' else 'openDiff'][d>=after].sum())
        daily,tape=np.array(v,dtype=bool).sum(axis=0)
        result[tag]=dict(n=count,matched=len(v),daily=int(daily),tape=int(tape),other=int(len(v)-daily-tape),unavailable=count-len(v))
    return result

def confirm(a):
    # Run only after independently constructing all labels and validity masks.
    with np.load(OLD/'round29/build/input.npz') as ref:
        np.testing.assert_array_equal(ref['src'],a['src'])
    with np.load(HOME/'build/observed.npz') as ref:
        valid = a['valid']
        expect = a['gapCent']
        np.testing.assert_array_equal(ref['idx'][:,:3],np.stack([a[c] for c in ['d','k','j']],axis=1))
        np.testing.assert_array_equal(ref['ok'],valid)
        np.testing.assert_array_equal(ref['agree'],~a['closeDiff'])
        np.testing.assert_array_equal(ref['y'][:,0],expect)
        np.testing.assert_array_equal(ref['y'][:,1],np.where(valid,expect<=-.02+1e-10,np.nan))
        np.testing.assert_array_equal(ref['y'][:,2],np.where(valid,expect>=.02-1e-10,np.nan))
    return dict(rows=int(len(valid)),sourceOrder=True,labels=True,agreement=True,validity=True)


def main():
    ds,offset,codes=calendar()
    a,factors=collect(ds,offset,codes)
    check=confirm(a)
    if ARRAYS.exists():
        with np.load(ARRAYS) as old:
            for key,value in a.items():
                np.testing.assert_array_equal(old[key],value)
    else:
        np.savez_compressed(ARRAYS,**a)
    d=a['d']
    report=dict(ok=True, first=ds[d[0]].strftime('%Y-%m-%d'),last=ds[d[-1]].strftime('%Y-%m-%d'),
                sourceHash=hashlib.sha256(a['src'].tobytes()).hexdigest(),
                gapCentHash=hashlib.sha256(a['gapCent'].tobytes()).hexdigest(),
                compared=check, factors=factors, all=overview(a,d>=0),
                test=overview(a,d>=ds.searchsorted('2024-01-01')),
                yearly={str(y):overview(a,ds.year[d]==y) for y in range(2022,2027)},
                raw=raw_quotes(ds,codes,a), secondary=second_archive(ds,codes,a),
                notes=[
                  '按股票日重建首次入池事件，日收盘取到分，次日五分钟区间开盘价乘相邻复权因子倍率。高低开阈值含 2% 边界，容差为 1e-10。',
                  '末日与次日无有效首根报价的样本不填零。缺报价伴随日线量缺失或为零，资料不足以逐条断定停牌原因。',
                  '日线、五分钟线敏感性各只改一个价格。closeDiff 为两个均有收盘报价却不一致的数量，closeMissing 另计。',
                  '未复权口径只用于核查。复权倍率核验来自历史后复权因子与后续分派记录，未独立核验实际股息税和差异化分红。',
                  '原始日线及分时文件分批重读。未匹配数含由分时合成且没有独立来源的日线。补充压缩包仅核查 2024 年起出现报价差异的股票日，按 09:30 开、09:35 开和 15:00 收比较。',
                  '首个五分钟区间的开盘报价不一定等于集合竞价成交价。核查结果不参与训练、择股和成交。'])
    OUT.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print('verified',check,report['secondary'],flush=True)


if __name__=='__main__':
    main()
