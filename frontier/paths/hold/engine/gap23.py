"""Ex-post overnight and same-day labels, never current-session inputs.

Run python -B gap23.py with STOCKDATA set as in base21. No network calls.
"""
from pathlib import Path
import os
import sys
import json

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(ROOT/"build/numba-gap23")
for key in ("NUMBA_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0,str(ROOT.parent/"round22"))
from observe22 import data
from base21 import cache, T, N, clock, ds, date, codes, offset, start
import numpy as np
import pandas as pd

WHY = ["有效","已到最后交易日","日线收盘缺失或无成交","当日复权因子无效",
       "次日复权因子无效","次日首根无成交且日线无量或缺失",
       "次日日线有量但首根无成交或缺失","首根开价无效","首根价格记录矛盾"]
CLASSES = ["全部","昨日首板","昨日连板","昨日触板未封","昨日未触板的同行"]
SEED = 230023


def cents(a):
    return np.rint(np.where(np.isfinite(a),a,0).astype(float)*100).astype(np.int32)


def describe(v):
    valid = v[np.isfinite(v)]
    if not len(valid):
        return dict(n=0,mean=None,q=None)
    return dict(n=len(valid),mean=float(valid.mean()),
                q=np.quantile(valid,[.05,.25,.5,.75,.95]).tolist())


def tally(reason):
    return np.bincount(reason,minlength=len(WHY)).tolist()


def summarize(table, lo, hi):
    # One observation per stock per signal date. Carry uses first alert only.
    day, cat, freq, g, carry, reason, adj = table
    out = {}
    for group, name in enumerate(CLASSES):
        mask = (day>=lo)&(day<hi)
        if group:
            mask &= cat==group
        v = g[mask]
        ok = np.isfinite(v)
        x = v[ok]
        valid = len(x)
        n3, n5 = (int(np.sum(x<=threshold)) for threshold in (-.03,-.05))
        counts = np.bincount(day[mask][ok],minlength=T)
        d3 = np.bincount(day[mask][ok][x<=-.03],minlength=T)
        d5 = np.bincount(day[mask][ok][x<=-.05],minlength=T)
        pos = counts>0
        assert int(d3.sum())==n3 and int(d5.sum())==n5 and (d5<=d3).all()
        out[str(group)] = dict(name=name, rows=int(freq[mask].sum()), stockDays=len(v),
             repeatDays=int((freq[mask]>1).sum()), extraRows=int(freq[mask].sum()-len(v)),
             valid=valid, missing=len(v)-valid, reasons=tally(reason[mask]),
             adjusted=int(adj[mask].sum()), gap=describe(x), firstCarry=describe(carry[mask]),
             drop3=n3,drop5=n5,rate3=n3/valid if valid else None,rate5=n5/valid if valid else None,
             days=int(pos.sum()),days3=int((d3>0).sum()),days5=int((d5>0).sum()),
             dayRate3=describe(d3[pos]/counts[pos]),dayRate5=describe(d5[pos]/counts[pos]))
    for k in ["stockDays","rows","repeatDays","extraRows","valid","missing","drop3","drop5"]:
        assert out["0"][k]==sum(out[str(j)][k] for j in range(1,5))
    return out


def compute():
    z = data()[0]
    assert z.shape==(1533750,4)
    d,u,j,cat = z.T
    assert np.all(np.diff((d*12+u)*N+j)>0)
    unique,idx,inv,freq = np.unique(d*N+j,return_index=True,return_inverse=True,return_counts=True)
    inv = inv.ravel()
    first = np.zeros(len(z),bool)
    first[idx] = True
    count = freq[inv].astype("u1")
    assert np.all(cat==cat[idx][inv]) and count.max()<=12
    day,ticker = divmod(unique,N)
    assert np.array_equal(day,d[idx]) and np.array_equal(ticker,j[idx])
    assert (u>=u[idx][inv]).all() and not (u[~first]==u[idx][inv][~first]).any()
    with np.load(cache/"daily.npz") as a:
        close = cents(a["cl"][offset:])
        factor = a["fac"][offset:]
        daily_open = cents(a["op"][offset:])
        traded = a["vol"][offset:]>0
    assert close.shape==factor.shape==daily_open.shape==traded.shape==(T,N)
    signal = np.zeros(len(z),"i4")
    opening = np.zeros((len(idx),6),"i4")
    last = np.zeros(len(idx),"i4")
    source = cache/"bars-all.i32"
    stride = N*48*6*4
    assert source.stat().st_size==stride*T
    # Only one day is mapped at a time. No later opening can replace bar zero.
    for t in range(T):
        a,b = np.searchsorted(d,[t,t+1])
        prev,l,r = np.searchsorted(day,[t-1,t,t+1])
        tape = np.memmap(source,"i4","r",offset=t*stride,shape=(N,48,6))
        signal[a:b] = tape[j[a:b],clock[u[a:b]],3]
        last[l:r] = tape[ticker[l:r],47,3]
        opening[prev:l] = tape[ticker[prev:l],0]
        del tape
    base = close[day,ticker]
    f0 = factor[day,ticker]
    f1 = np.full(len(idx),np.nan)
    has_next = day+1<T
    f1[has_next] = factor[day[has_next]+1,ticker[has_next]]
    next_traded = np.zeros(len(idx),bool)
    next_traded[has_next] = traded[day[has_next]+1,ticker[has_next]]
    cl_ok = (base>0)&traded[day,ticker]
    op,h,l,c,vol,amt = opening.T
    reason = np.select([~has_next,~cl_ok,~np.isfinite(f0)|(f0<=0),~np.isfinite(f1)|(f1<=0),
                        (vol<=0)&~next_traded,vol<=0,op<=0,
                        (l<=0)|(h<np.maximum(op,c))|(l>np.minimum(op,c))],
                       np.arange(1,len(WHY)),default=0).astype("u1")
    good = reason==0
    adjusted = good&(f0!=f1)
    unchanged = good&~adjusted
    gap = np.full(len(idx),np.nan)
    # Integer-cent differences avoid false up/down on flat prices. For equal
    # factors they also preserve the exact -3% and -5% threshold classifications.
    gap[unchanged] = (op[unchanged]-base[unchanged])/base[unchanged]
    gap[adjusted] = op[adjusted]*f1[adjusted]/(base[adjusted]*f0[adjusted])-1.
    valid_carry = cl_ok[inv]&(signal>0)
    carry = np.full(len(z),np.nan)
    carry[valid_carry] = (base[inv][valid_carry]-signal[valid_carry])/signal[valid_carry]
    g = gap[inv]
    assert np.array_equal(np.isfinite(g),good[inv])
    assert not np.isfinite(g[d==T-1]).any()
    assert np.isfinite(carry[valid_carry]).all() and (gap[good]>-1).all()
    assert np.unique(d[first]*N+j[first]).size==len(idx)
    np.testing.assert_allclose(gap[good],op[good]*f1[good]/(base[good]*f0[good])-1,
                               rtol=0,atol=1e-14)
    ok = valid_carry&good[inv]
    np.testing.assert_allclose((1+carry[ok])*(1+g[ok]),
         (op[inv[ok]]*f1[inv[ok]])/(signal[ok]*f0[inv[ok]]),rtol=0,atol=1e-14)
    # Sample raw records again without the day-to-symbol join, including
    # all exceptional stock-days and one sample for each year and group.
    rng = np.random.default_rng(SEED)
    sample = [idx[~good|adjusted]]
    years = ds.year.to_numpy()
    for y in np.unique(years):
        for k in range(1,5):
            rows = np.flatnonzero((years[d]==y)&(cat==k))
            sample.append(rng.choice(rows,min(len(rows),100),replace=False))
    checked = np.unique(np.concatenate(sample))
    for t in np.unique(d[checked]):
        rows = checked[d[checked]==t]
        raw = np.memmap(source,"i4","r",offset=int(t)*stride,shape=(N,48,6))
        np.testing.assert_array_equal(raw[j[rows],clock[u[rows]],3],signal[rows])
        del raw
        if t+1<T:
            nex = np.memmap(source,"i4","r",offset=(int(t)+1)*stride,shape=(N,48,6))
            np.testing.assert_array_equal(nex[j[rows],0],opening[inv[rows]])
            del nex
    out = dict(g=g,carry=carry,reason=reason[inv],first=first,count=count)
    dest = ROOT/"build/gap.npz"
    np.savez(dest,**out)
    with np.load(dest) as test:
        for k,x in out.items():
            assert test[k].shape==(len(z),) and np.array_equal(x,test[k],equal_nan=True)
    print("ready",len(z),int(good[inv].sum()),len(idx),int(good.sum()),flush=True)
    table = (day,cat[idx],freq,gap,carry[idx],reason,adjusted)
    rows = []
    for t in np.unique(day):
        a,b = np.searchsorted(day,[t,t+1])
        v = gap[a:b]
        kinds = cat[idx[a:b]]
        item = [date(t),date(t+1) if t+1<T else None]
        for k in range(5):
            sub = v if k==0 else v[kinds==k]
            item.append([len(sub),int(np.isfinite(sub).sum()),int((sub<=-.03).sum()),int((sub<=-.05).sum())])
        rows.append(item)
    ref = daily_open[day[good]+1,ticker[good]]
    # R18 inherits the last part of the R2 daily feed. Identify the portion
    # available only from the intraday roll-up, without altering the labels.
    tail = pd.read_parquet(ROOT.parent/"round2/raw/daily-extension.parquet",
                           columns=["date","stock_code","volume","close"],use_threads=False)
    tail = tail[(tail.volume>0)&(tail.close>0)]
    covered = np.unique(ds.get_indexer(tail.date)*N+codes.get_indexer(tail.stock_code))
    rollup = (day>=ds.searchsorted("2026-12-11"))&~np.isin(unique,covered)
    summary = dict(rows=len(z),valid=int(good[inv].sum()),validCarry=int(valid_carry.sum()),
        missingCarry=dict(close=int((~cl_ok[inv]).sum()),signal=int((cl_ok[inv]&(signal<=0)).sum())),
        reasonLabels=WHY,reasons=tally(reason[inv]),groups=CLASSES,
        all=summarize(table,0,T),since2024=summarize(table,start,T),
        years={str(y):summarize(table,int(np.flatnonzero(years==y)[0]),
                             int(np.flatnonzero(years==y)[-1])+1) for y in np.unique(years)},
        dailyFields=["信号日","次日",*CLASSES],dailyCounts=["股票日","可测","跌幅至少3%","跌幅至少5%"],daily=rows,
        checks=dict(seed=SEED,rawRows=len(checked),identityRows=int(ok.sum()),errors=0,
                    tailRollup=int(rollup.sum()),tailRollupValid=int((rollup&good).sum()),
                    dailySupplementLast=str(pd.Timestamp(tail.date.max()).date()),
                    closeDiffLastBar=int((cl_ok&(last>0)&(base!=last)).sum()),
                    openDiffDaily=int(((ref>0)&(op[good]!=ref)).sum()),
                    noDailyOpen=int((ref<=0).sum()),factorChange=int(adjusted.sum()),
                    missingAmount=int((good&(amt<=0)).sum())),
        notes=[
          "g 为次一交易日首根五分钟开价乘次日因子，除以信号日收价与当日因子的乘积，再减一。carry 为信号日收价相对当时五分钟收价的涨跌幅。均为小数毛回报，不含费用、成交约束或买卖指令。",
          "严格使用次一交易日第一根的开价，要求有成交量及有效价格，缺失不顺延。首根开价可能与日线开盘不同。收价取第十八轮修订日线，2026-12-11 以后无独立日线补档时沿用分时汇总，尾段单列数量。",
          "原数组按第二十二轮候选顺序。reason 为 g 原因编号，first 标记股票日最早信号，count 为同股票日信号次数。除第一条时点标记外，同日频次属于事后统计，禁止作为当日选股条件。",
          "全期及 2024 年起按信号日和股票去重，组别来自前一交易日。gap 统计全部可测隔夜，firstCarry 只取每个股票日最早信号，不要求次日可测。extraRows 为去重减少的行数，repeatDays 为出现多次的股票日。",
          "drop3 和 drop5 分别统计隔夜跌幅至少 3% 和 5% 的股票日，比例以可测数为分母。日度同时列出信号日和次日。dayRate3、dayRate5 对可测日期等权，q 为 5、25、50、75、95 百分位。",
          "两列收益只作历史训练与归因。隔夜目标最早于次一交易日首根结束后可用。训练截点必须晚于标签成熟时点。"
        ])
    assert sum(r[2][1] for r in rows)==summary["all"]["0"]["valid"]
    (ROOT/"release/gap.json").write_text(json.dumps(summary,ensure_ascii=False,allow_nan=False,
                                                 separators=(",",":"))+"\n",encoding="utf-8")
    print(summary["all"]["0"],summary["since2024"]["0"],summary["checks"],flush=True)


if __name__=="__main__":
    compute()
