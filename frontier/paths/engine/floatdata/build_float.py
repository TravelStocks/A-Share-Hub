"""Local-only, close-of-session float-cap and share-turnover panel."""
from pathlib import Path
import os,sys,json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(WORK/"round3"))
from market import b, path, dates, codes, D, N, offset, cut

RAW=WORK/"round2"/"raw"
CAP_SOURCES={0:"缺失",1:"当日直接流通市值",2:"当日成交股数与原报换手率反推",
             3:"沿用历史直接流通股本",4:"沿用历史换手反推股本"}
PRICE_SOURCES={0:"未成交或缺失",1:"基础日线",2:"日线增量",3:"既有市场缓存里的其他活跃日线"}


def valid(cond,message):
    if not cond:
        raise ValueError(message)


def parquet_bounds(fp):
    f=pq.ParquetFile(fp)
    group=f.schema_arrow.names.index("date")
    s=[f.metadata.row_group(k).column(group).statistics for k in range(f.num_row_groups)]
    return dict(rows=f.metadata.num_rows,fields=f.schema_arrow.names,
                first=str(min(x.min for x in s))[:10],last=str(max(x.max for x in s))[:10])


def sources():
    with np.load(path/"daily.npz") as q:
        # The engine uses float32 close. Restore A-share ticks in currency.
        close=np.round(q["cl"].astype(np.float64),2)
        volume=q["vol"].astype(np.float64)
    shape=(D,N)
    valid(close.shape==shape==volume.shape,"market index")
    cap=np.full(shape,np.nan)
    turn=np.full(shape,np.nan)
    source=np.zeros(shape,np.uint8)
    active=(close>0)&(volume>0)
    source[active]=3
    stats={}
    for origin,folder,suffix in [(1,b,""),(2,RAW,"-extension")]:
        df=folder/f"daily{suffix}.parquet"
        vf=folder/f"valuation{suffix}.parquet"
        for fp in (df,vf):
            stats[fp.name]=parquet_bounds(fp)
        prices=pq.ParquetFile(df).iter_batches(batch_size=350000,columns=["stock_code","date","close","volume"])
        cols=["stock_code","date"]+(["circ_mv","turn"] if origin==1 else ["is_st"])
        values=pq.ParquetFile(vf).iter_batches(batch_size=350000,columns=cols)
        used=invalid=skipped=0
        for data,est in zip(prices,values,strict=True):
            valid(data[0].equals(est[0]) and data[1].equals(est[1]),f"Unmatched keys in {df.name}")
            ii=dates.get_indexer(pd.DatetimeIndex(data[1].to_numpy()))
            jj=codes.get_indexer(data[0].to_pandas())
            ok=(ii>=0)&(jj>=0)
            skipped+=np.count_nonzero(~ok)
            i,j=ii[ok],jj[ok]
            c=np.round(data[2].to_numpy(zero_copy_only=False)[ok],2)
            v=data[3].to_numpy(zero_copy_only=False)[ok]
            match=active[i,j]&(v>0)&(c>0)&(close[i,j]==c)&(volume[i,j]==v.astype(np.float32))
            invalid+=np.count_nonzero(~match)
            used+=np.count_nonzero(match)
            i,j=i[match],j[match]
            valid(np.all(source[i,j]==3),"duplicate active quote key")
            source[i,j]=origin
            volume[i,j]=v[match]
            if origin==1:
                cap[i,j]=est[2].to_numpy(zero_copy_only=False)[ok][match]
                turn[i,j]=est[3].to_numpy(zero_copy_only=False)[ok][match]/100.
        stats[df.name].update(matchedActive=used,notActiveOrMismatch=invalid,offGrid=skipped)
    valid(np.all(np.isfinite(volume[active])),"volume unit")
    return cap,turn,volume,close,source,stats


def estimate(caps,turn,volume,close,source,bonus):
    """Forward recurrence. There is no carry into an earlier session, ever."""
    shape=caps.shape
    shares=np.full(shape,np.nan)
    origin=np.zeros(shape,np.uint8)
    index=np.full(shape,-1,np.int16)
    last=np.full(N,np.nan)
    last_day=np.full(N,-1,np.int16)
    method=np.zeros(N,np.uint8)
    for d in range(len(caps)):
        active=source[d]>0
        # If future local builds encounter stock distributions, do not
        # assume the old quantity is still valid after a structural change.
        invalid=bonus[d]
        last[invalid]=np.nan
        last_day[invalid]=-1
        method[invalid]=0
        direct=active&np.isfinite(caps[d])&(caps[d]>0)
        inferred=active&~direct&np.isfinite(turn[d])&(turn[d]>0)&(turn[d]<=1)
        last[direct]=caps[d,direct]/close[d,direct]
        last[inferred]=volume[d,inferred]/turn[d,inferred]
        last_day[direct|inferred]=d
        method[direct]=1
        method[inferred]=2
        have=active&(last_day>=0)
        origin[d,have]=method[have]+2*(last_day[have]<d)
        shares[d,have]=last[have]
        index[d,have]=last_day[have]
    known=index>=0
    age=np.where(known,np.arange(len(caps),dtype=np.int16)[:,None]-index,np.nan).astype(np.float32)
    implied=shares*close
    direct=origin==1
    implied[direct]=caps[direct]
    normalized=volume/shares
    # Two providers may differ on when newly tradable shares enter the base.
    # This is a disclosure flag, not an ex-post adjustment or signal filter.
    compare=direct&(turn>0)
    warning=compare&(np.abs(normalized-turn)>.05*turn)
    valid(np.all((age[known]>=0)&(age[known]<=np.arange(len(caps))[:,None].repeat(N,axis=1)[known])),"age")
    valid(np.all((normalized[known]>0)&(normalized[known]<=1)),"turnover range")
    return dict(float_cap=implied,turnover=normalized.astype(np.float32),cap_age=age,
                float_shares=shares,cap_source=origin,source_day=index,price_source=source,
                reported_turnover=turn.astype(np.float32),turn_conflict=warning)


def date_span(mask):
    indices=np.flatnonzero(mask.any(axis=1))
    return [str(dates[x].date()) for x in indices[[0,-1]]] if len(indices) else []


def quality(panel,stats):
    s=panel["cap_source"]
    active=panel["price_source"]>0
    age=panel["cap_age"]
    row=pd.DataFrame(dict(date=dates.strftime("%Y-%m-%d"),active=active.sum(axis=1),
         direct=(s==1).sum(axis=1),fromTurn=(s==2).sum(axis=1),
         carried=(s>=3).sum(axis=1),missing=(active&(s==0)).sum(axis=1),
         conflict=panel["turn_conflict"].sum(axis=1),
         maxAge=np.nanmax(age,axis=1)))
    row.to_csv(HERE/"coverage.csv",index=False)
    def sample(begin,end):
        v=row[(row.date>=begin)&(row.date<=end)]
        total=v.drop(columns=["date","maxAge"]).sum().to_dict()
        total["maxAge"]=int(v.maxAge.max())
        total["coveragePct"]=round(100*(1-total["missing"]/total["active"]),6)
        return total
    origin=panel["source_day"]
    d,j=np.nonzero(s>=3)
    ref=origin[d,j]
    valid(np.all(ref<d) and np.all((s[ref,j]+2)==s[d,j]) and
          np.array_equal(panel["float_shares"][d,j],panel["float_shares"][ref,j]),"forward source")
    overlapping=(s==1)&(panel["reported_turnover"]>0)
    deviation=np.abs(panel["turnover"][overlapping]/panel["reported_turnover"][overlapping]-1)
    unknown=(active&(s==0)).sum(axis=0)
    missing=[dict(code=codes[j],sessions=int(unknown[j]),
                  first=str(dates[np.flatnonzero(active[:,j]&(s[:,j]==0))[0]].date()))
             for j in np.flatnonzero(unknown>0)]
    pd.DataFrame(missing).to_csv(HERE/"missing.csv",index=False)
    return dict(shape=list(s.shape),first=str(dates[0].date()),last=str(dates[-1].date()),offset=offset,
         activeDefinition="收盘价与成交股数均为正。无成交量的行留空，不以停牌零换手替代。",
         sources=stats,capSource=CAP_SOURCES,priceSource=PRICE_SOURCES,
         sourcePeriods={str(k):date_span(s==k) for k in CAP_SOURCES if k},
         reportedPeriod=date_span(panel["reported_turnover"]>0),
         panelYears={str(year):sample(str(year),str(year)+"-12-31") for year in sorted(set(dates.year))},
         whole=sample("2021","2027"),backtest=sample("2024","2027"),tail=sample("2026-12-11","2027"),
         missingSymbols=len(missing),observedStockDays=int(overlapping.sum()),
         disagreement=dict(over1Percent=int((deviation>.01).sum()),over5Percent=int(panel["turn_conflict"].sum()),
           over25Percent=int((deviation>.25).sum()),medianAbsRelativeError=float(np.median(deviation))),
         sourceCheckRows=len(d),ageIsTradingDays=True)


def main():
    cap,turn,vol,cl,src,stats=sources()
    bonus=np.zeros((D,N),bool)
    events=pd.read_csv(RAW/"dividends/ex.csv",dtype={"stock_code":str})
    for event in events[events.bonus>0].itertuples():
        if event.stock_code in codes and pd.Timestamp(event.date) in dates:
            bonus[dates.get_loc(event.date),codes.get_loc(event.stock_code)]=True
    panel=estimate(cap,turn,vol,cl,src,bonus)
    # Rerunning an earlier prefix cannot depend on any later value.
    stop=cut+4
    subset=estimate(*(a[:stop] for a in (cap,turn,vol,cl,src,bonus)))
    for name in panel:
        valid(np.array_equal(subset[name],panel[name][:stop],equal_nan=True),"prefix "+name)
    del subset
    summary=quality(panel,stats)
    summary["prefixEnd"]=str(dates[stop-1].date())
    summary["bonusEvents"]=int(bonus.sum())
    print(summary["whole"],summary["backtest"],summary["tail"],flush=True)
    np.savez(HERE/"float.npz",**panel)
    (HERE/"quality.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2,
       default=lambda value:value.item(),allow_nan=False)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
