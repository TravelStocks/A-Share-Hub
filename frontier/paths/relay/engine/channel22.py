"""Audit the annual limit-up pools against the clean R18 cache on the R21 axes.

Run python -B channel22.py with STOCKDATA set. All values are dated on the
source trading day, with no lag or imputation. Lag one session at point of use.
"""
from pathlib import Path
import json
import os
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
for key in ("NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(HERE.parent/"round21"))
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import base21 as base

ROOT = Path(os.environ["STOCKDATA"])
ARCHIVE = HERE/"build/channel.npz"
REPORT = HERE/"release/channel.json"
SHAPE = (base.T,base.N)
DATES,CODES = base.ds,base.codes
CHANGE = pd.Timestamp("2025-11-27")
YEARS = sorted(set(int(y) for y in DATES.year))
FIELDS = dict(
    valid="来源存在、代码日期唯一、命中 lmt 且不复权收盘价一致",
    channel="valid 中同花顺收盘池记录，其余有效记录来自历史自算",
    exact="渠道首末时间均通过时段、先后与五分钟高价检查",
    firstOK="渠道首次封板时间有效",lastOK="渠道最后封板时间有效",
    sealOK="收盘封单量、金额均为正且量价相符",floatOK="流通市值与换手率交叉验证通过",
    amountOK="渠道成交额与日线成交额交叉验证通过",
    first="同花顺首次封板，距午夜秒数",last="同花顺最后封板，距午夜秒数",
    touch="历史分钟线首次触板时标或渠道首次封板时标，距午夜秒数，二者不等价",
    seal="收盘封单金额，元",shares="收盘封单量，股",cap="渠道流通市值，元",
    ratio="收盘封单金额除以流通市值，以小数表示",amount="渠道当日成交额，元",
    turn="渠道换手率，已由百分数转为小数",reopen="渠道是否回封，1 是、0 否，保留源标记",
    shape="板型，1 一字板、2 T 字板、3 换手板")


def count(a):
    return int(np.count_nonzero(a))


def stamp(day):
    return str(pd.Timestamp(day).date())


def load():
    chunks=[]
    for year in YEARS:
        f=ROOT/f"limit_up_{year}_limit_up.parquet"
        p=pq.read_table(f,use_threads=False).to_pandas(use_threads=False)
        p["日期"]=pd.to_datetime(p["日期"])
        assert (p["日期"].dt.year==year).all() and p["代码"].str.fullmatch(r"\d{6}").all()
        chunks.append(p)
    return pd.concat(chunks,ignore_index=True)


def seconds(values):
    return pd.to_timedelta(values,errors="coerce").dt.total_seconds().to_numpy(dtype="f8",na_value=np.nan)


def session(s):
    return ((s>=33900)&(s<=33959)) | ((s>=34200)&(s<=41400)) | ((s>=46800)&(s<=54000))


def supported(s,hit):
    """A five-minute high supports a quoted second, not the queue itself."""
    row=np.arange(len(s))
    clean=np.nan_to_num(s,nan=0).astype("i4")
    mins=clean-34200-5400*(clean>=46800)
    k=np.clip((mins-1)//300,0,47)
    # 13:00 belongs only to the afternoon. At ordinary bar boundaries
    # the provider's second may map to either five-minute interval.
    k[clean==46800]=24
    edge=(mins%300==0)&(mins>0)&(mins!=7200)&(k<47)
    return session(s)&(hit[row,k]|(edge&hit[row,np.minimum(47,k+1)]))


def missing_ranges(mask):
    indices=np.flatnonzero(mask)
    if not len(indices):return []
    groups=np.split(indices,np.flatnonzero(np.diff(indices)>1)+1)
    return [dict(first=stamp(DATES[q[0]]),last=stamp(DATES[q[-1]]),days=len(q)) for q in groups]


def save_arrays(d,j,arrays):
    assert list(arrays)==list(FIELDS)
    pending=ARCHIVE.with_name("channel22.pending.npz")
    with zipfile.ZipFile(pending,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for key,vals in arrays.items():
            mask=vals.dtype==bool
            a=np.full(SHAPE,False if mask else np.nan,dtype=vals.dtype)
            a[d,j]=vals
            with z.open(key+".npy","w") as dst:
                np.save(dst,a,allow_pickle=False)
            del a
    with np.load(pending) as check:
        assert check.files==list(FIELDS)
        for key,expected in arrays.items():
            a=check[key]
            assert a.shape==SHAPE and np.array_equal(a[d,j],expected,equal_nan=True)
            if expected.dtype==bool:
                assert count(a)==count(expected)
            else:
                assert count(np.isfinite(a))==count(np.isfinite(expected))
            del a
    pending.replace(ARCHIVE)


def main():
    ARCHIVE.parent.mkdir(exist_ok=True)
    REPORT.parent.mkdir(exist_ok=True)
    frame=load()
    d=DATES.get_indexer(frame["日期"])
    j=CODES.get_indexer(frame["代码"])
    duplicate=frame.duplicated(["日期","代码"],keep=False).to_numpy()
    assert DATES.is_unique and CODES.is_unique
    # Fail closed on unknown keys. Never use an index of -1 as a date or stock.
    assert not duplicate.any() and min(d)>=0 and min(j)>=0
    assert np.array_equal(DATES[d],frame["日期"].to_numpy())
    assert np.array_equal(CODES[j],frame["代码"].to_numpy())
    def src(name):
        return frame[name].to_numpy(dtype="f8",na_value=np.nan)
    with np.load(base.cache/"features.npz") as f,np.load(base.cache/"daily.npz") as day:
        lmt=f["lmt"][base.offset:]
        up=f["up"][base.offset:]
        close=day["cl"][base.offset:]
        st=day["st"][base.offset:]
        vol=day["vol"][base.offset:][d,j].astype("f8")
        value=day["amt"][base.offset:][d,j].astype("f8")
    assert lmt.shape==SHAPE and np.array_equal(lmt,(st==0)&(close>=up-.001))
    pool=np.zeros(SHAPE,bool)
    pool[d,j]=True
    present=pool.any(1)
    covered=present[:,None]
    missing=lmt&~pool
    unmatched=~lmt[d,j]
    pr=src("收盘价")
    closeOK=np.isfinite(pr)&(pr>0)&(np.abs(close[d,j]-pr)<.005)
    valid=closeOK&~unmatched
    changed=frame["日期"].ge(CHANGE).to_numpy()
    channel=changed&valid
    # Check provenance against actual columns instead of assuming whole years.
    assert np.array_equal(changed,frame["最后封板时间"].str.len().eq(8).to_numpy())
    assert np.array_equal(changed,frame["是否回封"].notna().to_numpy())
    assert np.array_equal(changed,frame["流通市值"].notna().to_numpy())
    assert np.array_equal(~changed,frame["涨停价"].notna().to_numpy())
    first,last=map(seconds,(frame["首次封板时间"],frame["最后封板时间"]))
    assert np.all(first[~changed]%60==0)
    tape=base.tape19()
    hit=np.zeros((len(d),48),bool)
    for i in range(0,len(d),4096):
        q=slice(i,i+4096)
        bars=tape[d[q],j[q]]
        hit[q]=(bars[:,:,1]>=np.rint(pr[q]*100)[:,None])&(bars[:,:,4]>0)
    ordered=first<=last
    firstOK=channel&ordered&supported(first,hit)
    lastOK=channel&ordered&supported(last,hit)
    exact=firstOK&lastOK
    seal,shares=src("封单金额"),src("封单量")
    sealOK=valid&(seal>0)&(shares>0)&np.isclose(seal,shares*pr,atol=.01,rtol=1e-6)
    cap,turn,amount=src("流通市值"),src("换手率")/100,src("成交额")
    with np.errstate(divide="ignore",invalid="ignore"):
        amountOK=channel&(amount>0)&(value>0)&(np.abs(amount/value-1)<=.0001)
        floatOK=channel&(cap>0)&(turn>0)&(vol>0)&(np.abs(vol*pr/cap-turn)<=.00005)
        ratio=seal/cap
    reopen=src("是否回封")
    shape=frame["板型"].map({"一字板":1,"T字板":2,"换手板":3}).to_numpy(dtype="f8")
    assert np.isfinite(shape).all() and np.isin(reopen[changed],[0.,1.]).all()

    def keep(mask,values,dtype="f8"):
        return np.where(mask,values,np.nan).astype(dtype)
    arrays=dict(valid=valid,channel=channel,exact=exact,firstOK=firstOK,lastOK=lastOK,
        sealOK=sealOK,floatOK=floatOK,amountOK=amountOK,
        first=keep(firstOK,first,"f4"),last=keep(lastOK,last,"f4"),
        touch=keep(firstOK|(~changed&valid&session(first)),first,"f4"),
        seal=keep(sealOK,seal),shares=keep(sealOK,shares),cap=keep(floatOK,cap),
        ratio=keep(sealOK&floatOK,ratio),amount=keep(amountOK,amount),turn=keep(floatOK,turn),
        reopen=keep(channel,reopen,"f4"),shape=keep(valid,shape,"f4"))
    assert np.array_equal(exact,np.isfinite(arrays["first"])&np.isfinite(arrays["last"]))
    assert np.array_equal(np.isfinite(arrays["ratio"]),sealOK&floatOK)
    sealDays=np.bincount(d[sealOK],minlength=base.T)>0
    rows=[]
    for year in YEARS:
        y=DATES.year==year
        q=y[d]
        dates=DATES[y&present]
        rows.append(dict(year=year,days=count(y),poolDays=len(dates),start=stamp(dates[0]),end=stamp(dates[-1]),
            pool=count(q),lmt=count(lmt[y]),valid=count(valid&q),poolOnly=count(q&unmatched),
            lmtOnly=count(missing[y]),lmtOnlyWithSource=count(missing[y&present]),
            priceMismatch=count(q&~closeOK),sealDays=count(y&sealDays),seal=count(q&sealOK),
            channel=count(q&channel),exact=count(q&exact),floatOK=count(q&floatOK),
            ratio=count(q&floatOK&sealOK),amountOK=count(q&amountOK)))
    def examples(mask):
        return [dict(date=stamp(DATES[d[k]]),code=str(CODES[j[k]]),close=float(pr[k]),
                     computedUp=round(float(up[d[k],j[k]]),2)) for k in np.flatnonzero(mask)]
    notes=[
        "按原始交易日期和六位证券代码映射到第 21 轮交易日及股票轴。数据是收盘后记录，数组没有平移，盘中使用上一个交易日。首日无前值，禁止负索引回绕。缺失保留 NaN，布尔掩码缺失为假。",
        "按本地 limit_up_README.md，2025-11-26 及以前由日线计算，首次时间来自一分钟或五分钟首次触价，板型来自日线，封单取收盘前最后一笔仍在涨停价的买一。这些时间不是秒级封板。来自分钟线的 touch 保留原时标。",
        "2025-11-27 起为同花顺收盘池。首末封板保留原秒数，不减午休。检查 09:25 竞价、上午及下午时段，整五分钟交界允许相邻任一根最高价达到收盘价。五分钟高价只能交叉检查触价，无法独立证实秒级封单。回封沿用渠道标记，不用首末时间差代替。",
        "lmt 按非 ST 且收盘不低于缓存涨停价减 0.001 计算。池与缓存均可能因价格规则、上市初期或来源范围不同而有差异。仅保留交集并检查收盘价，不按缺席推断未涨停。",
        "封单金额与股数乘收盘价允许百万分之一相对误差及 0.01 元绝对误差。渠道成交额与日线偏差超过万分之一则该字段留空。由当日成交股数、收盘价及流通市值反推的换手率与渠道差超过 0.005 个百分点则流通市值、换手与相应比值留空。这些阈值是本次核验约定。",
        "各年池覆盖与封单覆盖分列。跨来源比较时需区分分钟触价与渠道封板、封单原值与流通市值比值。历史没有流通市值时不回填后来的市值。"
    ]
    summary=dict(start=stamp(DATES[0]),end=stamp(DATES[-1]),shape=list(SHAPE),lag=0,
        switchDate=stamp(CHANGE),sources=["limit_up_YYYY_limit_up.parquet","limit_up_README.md",
        "round18/clean/cache/features.npz","round18/clean/cache/daily.npz","round18/clean/cache/bars-all.i32"],
        years=rows,fields=FIELDS,notes=notes,
        coverage=dict(days=base.T,poolDays=count(present),sealDays=count(sealDays),
            channelDays=len(np.unique(d[channel])),pool=len(frame),valid=count(valid),lmt=count(lmt),
            sourceOnly=count(unmatched),lmtOnly=count(missing),lmtOnlyWithSource=count(missing&covered),
            lmtOnlyNoSource=count(missing&~covered),aboveComputedUpInLmtOnly=count(missing&covered&(close>up+.005)),
            affectedDaysWithSource=count((pool!=lmt).any(1)&present),duplicates=count(duplicate),
            unknownCode=count(j<0),unknownDate=count(d<0),closeMismatch=count(~closeOK)),
        gaps=dict(noPool=missing_ranges(~present),noSealDespitePool=missing_ranges(present&~sealDays)),
        audit=dict(poolOnly=examples(unmatched),aboveComputedUp=examples(valid&(pr>up[d,j]+.005)),
            invalidFirst=examples(channel&~firstOK),invalidLast=examples(channel&~lastOK),
            invalidCapital=examples(channel&~floatOK),invalidAmount=count(channel&~amountOK),
            invalidAmountDates=sorted({stamp(DATES[t]) for t in d[channel&~amountOK]}),
            sealMismatch=count(valid&np.isfinite(seal)&~sealOK),
            noFiveMinuteHit=count(valid&~hit.any(1)),
            reopenDisagreesWithDifferentTimes=count(channel&((reopen==1)!=(first!=last))),
            arrayCoverage={k:count(v) if v.dtype==bool else count(np.isfinite(v)) for k,v in arrays.items()}))
    save_arrays(d,j,arrays)
    REPORT.write_text(json.dumps(summary,ensure_ascii=False,allow_nan=False,indent=2),encoding="utf8")
    print(summary["coverage"],summary["audit"]["arrayCoverage"],flush=True)
    for row in rows:print(row,flush=True)


if __name__=="__main__":
    main()
