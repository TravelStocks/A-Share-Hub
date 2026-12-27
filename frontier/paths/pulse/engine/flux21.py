"""Rebuild 12 market snapshots per day from the R18 clean tape.

Set STOCKDATA to the local calendar directory and run python -B flux21.py.
Only breadth20's stateless grouping and aggregation helpers are reused.
Previous calculations and published observations are comparison targets only.
"""
from pathlib import Path
import os, sys, json

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
OLD = WORK / "round20"
EDGE = WORK.parent / "outputs/A-Share-Hub/frontier/paths/edge"
CACHE = WORK / "round18/clean/cache"
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(ROOT / "build/numba-flux")
for key in ("NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "OMP_NUM_THREADS", "ARROW_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(OLD))
import breadth20 as b
import numpy as np
import pandas as pd
from numba import njit

# base19.clock, indexed by completed bars. Slot 24 is the 13:05 close.
BARS = np.array([0, 1, 2, 3, 5, 8, 11, 17, 22, 29, 38, 44], np.int32)
def clock(k):
    minute = 570 + (k+1)*5 + 90*(k>=24)
    return f"{minute//60:02d}:{minute%60:02d}"

TIMES = list(map(clock, BARS.tolist()))
NAMES = b.NAMES


@njit(cache=True)
def snapshots(bars, ends):
    """One forward pass per symbol. Any invalid observation breaks its prefix."""
    values = np.zeros((len(ends), len(bars), 8), np.float64)
    for j in range(len(bars)):
        high, low, dd, cash, qty = 0., 1e12, 0., 0., 0.
        s = 0
        for k in range(ends[-1]+1):
            o, h, l, c, v, a = bars[j, k]
            if l <= 0 or min(o, c) < l or max(o, c) > h or a <= 0 or v <= 0:
                break
            high, low = max(high, h), min(low, l)
            dd = min(dd, c/high - 1.)
            cash += a
            qty += v
            if k == ends[s]:
                q = values[s, j]
                q[0], q[1], q[2], q[3] = bars[j, 0, 0], c, high, low
                q[4], q[5] = dd, cash
                q[6], q[7] = min(high, max(low, cash*10000./qty)), qty
                s += 1
    return values


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def overlap(x, dates):
    # Compare every R20 field, including the same missing-value mask.
    summary = read_json(EDGE / "breadth.json")
    assert summary["labels"] == b.LABELS and summary["names"] == NAMES
    assert summary["bars"] == list(b.K) and summary["times"] == list(b.CLOCK)
    slots = [TIMES.index(t) for t in summary["times"]]
    assert BARS[slots].tolist() == list(b.K)
    sub = x[:, slots]
    with np.load(OLD / "build/breadth.npz") as ref:
        assert ref["names"].tolist() == NAMES
        assert np.array_equal(sub, ref["x"], equal_nan=True)
    market = read_json(EDGE / "market.json")
    assert market["terms"] == NAMES
    days = read_json(EDGE / "report.json")["days"]
    start = int(dates.searchsorted("2024-01-01"))
    assert days == dates[start:].strftime("%Y-%m-%d").tolist()
    obs = np.array(market["observations"], dtype=float)[:, :, 10:]
    assert np.array_equal(sub[start:], obs, equal_nan=True)
    return summary, dict(times=summary["times"], slots=slots, localFields=int(sub.size),
                         publishedFields=int(obs.size), publishedDays=len(days),
                         missingMatched=True, differences=0)


def main():
    cal = pd.read_parquet(Path(os.environ["STOCKDATA"])/"trade_calendar.parquet",
                          columns=["date","is_trading_day"], use_threads=False)
    dates = pd.DatetimeIndex(cal.date[cal.is_trading_day & cal.date.between("2021-09-01","2026-12-25")])
    offset = int(dates.searchsorted("2022-01-01"))
    ds = dates[offset:]
    t = len(ds)
    with np.load(CACHE/"daily.npz") as daily, np.load(CACHE/"features.npz") as feats:
        panels = [daily[k] for k in ("cl","vol","amt","fac","st","groups")]
        panels += [feats["lmt"], feats["hit"]]
        growth = feats["growth"]
    n = len(growth)
    tape = CACHE/"bars-all.i32"
    stride = n*48*6*4
    assert t == 1207 and offset >= 20 and tape.stat().st_size == stride*t
    assert all(mat.shape == (len(dates), n) for mat in panels)
    shape = (t, len(BARS))
    x = np.full((*shape, 30), np.nan, "f4")
    history = np.full((*shape, 5), np.nan)
    counts = np.zeros(shape, int)
    sample = {0, 19, 20, t-1, *range(49,t,83), *(np.flatnonzero(ds.year[1:]!=ds.year[:-1])+1)}
    tested = []
    for d in range(t):
        i = offset + d
        prior_days = [p[i-20:i] for p in panels]
        ex = panels[3][i] != panels[3][i-1]
        y = b.yesterday(prior_days, ex, growth)
        tape_day = np.memmap(tape, dtype="i4", mode="r", offset=d*stride, shape=(n,48,6))
        q = snapshots(tape_day[:, :BARS[-1]+1], BARS)
        if d in sample:
            frozen = b.yesterday([p.copy() for p in prior_days], ex.copy(), growth.copy())
            tested.append(str(ds[d].date()))
        for s,k in enumerate(BARS):
            prev = history[max(0,d-20):d,s]
            v, raw, used = b.market(q[s], y, d, prev, d in sample)
            if d in sample:
                # Detach physically truncated inputs and compare every ticker,
                # then rerun market aggregation with no later bar in memory.
                prefix = tape_day[:, :k+1].copy()
                check = b.intraday(prefix)
                assert np.array_equal(q[s], check)
                b.prefix_check(prefix, check)
                vv, rr, uu = b.market(check, frozen, d, prev.copy(), False)
                assert uu == used and np.array_equal(vv, v, equal_nan=True)
                assert np.array_equal(rr, raw, equal_nan=True)
            x[d,s], history[d,s], counts[d,s] = v, raw, used
        del tape_day
        if d % 300 == 0:
            print(str(ds[d].date()), counts[d].tolist(), flush=True)
    assert x.shape == (1207,12,30) and not np.isinf(x).any()
    assert np.isfinite(x).any(0).all() and np.isnan(x[:20,:,25:]).all()
    assert np.nanmax(x[:,:,14:16]) <= 0
    ratios = x[:,:, [4,5,7,8,9,10,11,12,18,19,20,21,22,23,24]]
    assert np.nanmin(ratios) >= 0 and np.nanmax(ratios) <= 1
    summary, matched = overlap(x, ds)
    def missing(a):
        return dict(zip(NAMES, np.isnan(a).mean(0).T.tolist()))
    fields = len(sample)*len(BARS)*len(NAMES)
    meta = dict(start=str(ds[0].date()), end=str(ds[-1].date()), days=t,
                times=TIMES, bars=BARS.tolist(), shape=list(x.shape), names=NAMES,
                labels=b.LABELS, missing=missing(x), missing2024=missing(x[ds.year>=2024]),
                minStocks=counts.min(0).tolist(), medianStocks=np.median(counts, axis=0).tolist(),
                maxStocks=counts.max(0).tolist(),
                checks=dict(dates=tested, snapshots=fields//30, fields=fields,
                            symbolSnapshots=fields//30*n, failures=0, overlap=matched),
                notes=summary["notes"][:6]+[
                    "每个时刻均为五分钟收线时间。日内逐股顺序更新，历史同刻只读取此前二十个交易日。没有向后填补，也未读取交易结果或预测标签。",
                    "按年界、预热窗边界和固定间隔抽样，独立截断至每个时点，以逐股重算、向量化和原行业算法复核。重合的三个时点逐值核对第二十轮原数组和已发布市场表，缺失位置也须一致。",
                    "涨跌停和炸板是按已观察价格重建的代理，无法还原委托队列和封单变化。分类变动、风险警示当日、无成交或非常规限价可能造成偏差。"
                ])
    np.savez(ROOT/"build/flux.npz", x=x, names=np.array(NAMES))
    with np.load(ROOT/"build/flux.npz") as z:
        assert np.array_equal(x,z["x"],equal_nan=True) and z["names"].tolist() == NAMES
    (ROOT/"release/flux.json").write_text(json.dumps(meta, ensure_ascii=False, allow_nan=False, indent=2)+"\n", encoding="utf-8")
    print(x.shape, meta["checks"], meta["minStocks"], flush=True)


if __name__ == "__main__":
    with np.errstate(invalid="ignore", divide="ignore"):
        main()
