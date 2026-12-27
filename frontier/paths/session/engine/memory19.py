"""Daily close-to-open and open-to-open histories, with d-1 as the hard cutoff.

Run from round19 with the original STOCKDATA. No intraday price, trade outcome,
prediction or future universe membership enters the calculation.
"""
import os
import sys
from pathlib import Path
import json

for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[var] = "1"
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "round18/clean"
TIMES = {0: "09:35", 10: "14:15", 11: "14:45"}
WINDOW, BACK = 60, 21
KEYS = ("op", "cl", "vol", "fac", "st", "groups")
LABELS = {
    "memGapLast": "最近一次收盘到下一开盘收益",
    "memGap5": "近5日隔夜收益均值",
    "memGap20": "近20日隔夜收益均值",
    "memGap60": "近60日隔夜收益均值",
    "memGapSD20": "近20日隔夜收益标准差",
    "memGapUp20": "近20日正隔夜收益占比",
    "memGapTail20": "近20日隔夜下跌至少2%的占比",
    "memGapDrift": "近5日隔夜均值减此前15日均值",
    "memOO5": "近5日开盘到下一开盘收益均值",
    "memOO20": "近20日开盘到下一开盘收益均值",
    "memOO60": "近60日开盘到下一开盘收益均值",
    "memOOSD20": "近20日开盘到下一开盘收益标准差",
    "memOOUp20": "近20日开盘到下一开盘收益为正的占比",
    "memDay20": "近20日开盘至收盘收益均值",
    "memGapFollow60": "近60日前日涨跌与本次隔夜收益的相关系数",
    "memGapDay60": "近60日隔夜与随后开盘至收盘收益的相关系数",
    "memVolumeN60": "近60日可观察的前日放量事件数",
    "memVolumeGap60": "近60日放量后的隔夜收益均值",
    "memVolumeOO60": "近60日放量日开盘到下一开盘的收益均值",
    "memVolumeUp60": "近60日放量后的正隔夜收益占比",
    "memStrongN60": "近60日可观察的前日强势事件数",
    "memStrongGap60": "近60日强势后的隔夜收益均值",
    "memStrongOO60": "近60日强势日开盘到下一开盘的收益均值",
    "memStrongUp60": "近60日强势后的正隔夜收益占比",
    "memStrongGapSD60": "近60日强势后的隔夜收益标准差",
    "memPeerGap5": "近5日同行隔夜收益均值",
    "memGapEdge20": "近20日个股隔夜收益减同行的均值",
    "memOOEdge20": "近20日个股开盘到下一开盘收益减同行的均值",
    "memEdge5": "近5日个股收盘收益减同行的均值",
    "memEdge20": "近20日个股收盘收益减同行的均值",
    "memEdgeWin20": "近20日收盘收益跑赢同行的占比",
    "memPeerWidth5": "近5日同行上涨占比的均值",
    "memPeerMarket5": "近5日同行收盘收益减市场的均值",
    "memPeerMarket20": "近20日同行收盘收益减市场的均值",
}


def divide(a, b, valid):
    return np.divide(a, b, out=np.full_like(a, np.nan, dtype=float), where=valid)


def observe(data):
    """Exactly 22 sessions ending on historical day t, never today's session."""
    op, cl, vol, fac, st, groups = data
    assert len(op) == BACK + 1
    ok = (op > 0) & (cl > 0) & (vol > 0) & (st == 0) & (fac > 0)
    o = np.rint(op[-3:].astype(float) * 100.)
    c = np.rint(cl[-3:].astype(float) * 100.)
    ratio = fac[-1] / fac[-2]
    gap = o[-1] * ratio / c[-2] - 1.
    oo = o[-1] * ratio / o[-2] - 1.
    intraday = c[-1] / o[-1] - 1.
    change = c[-1] * ratio / c[-2] - 1.
    prior = c[-2] * (fac[-2] / fac[-3]) / c[-3] - 1.
    valid = ok[-2] & ok[-1] & (np.abs(change) <= .21) & (np.abs(gap) <= .21)
    prior_ok = valid & ok[-3] & (np.abs(prior) <= .21)
    strong = (prior >= .03 - 1.e-12) & (c[-2] > o[-2])
    # The volume baseline precedes the event day, which itself precedes the
    # opening endpoint. Avoid mixing share quantities across corporate actions.
    good_vol = ok[:-2] & (fac[:-2] == fac[-2])
    n = good_vol.sum(0)
    avg_vol = divide(np.where(good_vol, vol[:-2], 0.).sum(0, dtype=float), n, n >= 15)
    high_volume = vol[-2] >= 1.5 * avg_vol

    # Use historical group membership as of the preceding close. The market
    # and group references both exclude the target security.
    group = groups[-2]
    eligible = valid & (group > 0)
    size = np.bincount(group, weights=eligible)[group] - eligible.astype(int)
    def other(values):
        x = np.where(eligible, values, 0.)
        return divide(np.bincount(group, weights=x)[group]-x, size, eligible & (size >= 4))
    market = (change[eligible].sum()-change) / max(1, int(eligible.sum())-1)
    sector = other(change)
    return np.array([
        np.where(valid, gap, np.nan), np.where(valid, oo, np.nan),
        np.where(valid, intraday, np.nan), np.where(prior_ok, prior, np.nan),
        np.where(valid & (n >= 15), high_volume, np.nan), np.where(prior_ok, strong, np.nan),
        other(gap), other(oo), change-sector, other(change > 0), sector-market], dtype="f4")


def average(a, minimum):
    n = np.isfinite(a).sum(0)
    return divide(np.nansum(a, axis=0, dtype=float), n, n >= minimum)


def deviation(a, minimum):
    return np.sqrt(np.maximum(0., average(a*a, minimum) - average(a, minimum)**2))


def fraction(a, condition, minimum):
    return average(np.where(np.isfinite(a), condition, np.nan), minimum)


def corr(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    x, y = np.where(ok, a, np.nan), np.where(ok, b, np.nan)
    x = x - average(x, 45)
    y = y - average(y, 45)
    denominator = np.sqrt(np.nansum(x*x, axis=0) * np.nansum(y*y, axis=0))
    return divide(np.nansum(x*y, axis=0), denominator, denominator > 1.e-15)


def transform(history):
    """Endpoint t=d-1 first. No features depend on the signal's time or mask."""
    gap, oo, day, prior, volume, strong, peer_gap, peer_oo, edge, breadth, market = history.astype(float)
    def stats(flag):
        good = flag == 1
        count = good.sum(0)
        enough = np.isfinite(flag).sum(0) >= 45
        filter_ = good & enough
        g = np.where(filter_, gap, np.nan)
        return [np.where(enough, count, np.nan), average(g, 3),
                average(np.where(filter_, oo, np.nan), 3), fraction(g, g > 0, 3), deviation(g, 3)]
    g5 = average(gap[:5], 4)
    features = [
        gap[0], g5, average(gap[:20], 15), average(gap, 45), deviation(gap[:20], 15),
        fraction(gap[:20], gap[:20] > 0, 15), fraction(gap[:20], gap[:20] <= np.float32(-.02), 15),
        g5-average(gap[5:20], 12), average(oo[:5], 4), average(oo[:20], 15),
        average(oo, 45), deviation(oo[:20], 15), fraction(oo[:20], oo[:20] > 0, 15),
        average(day[:20], 15), corr(prior, gap), corr(gap, day),
        *stats(volume)[:4], *stats(strong),
        average(peer_gap[:5], 4), average((gap-peer_gap)[:20], 15), average((oo-peer_oo)[:20], 15),
        average(edge[:5], 4), average(edge[:20], 15), fraction(edge[:20], edge[:20] > 0, 15),
        average(breadth[:5], 4), average(market[:5], 4), average(market[:20], 15)]
    assert len(features) == len(LABELS)
    return np.column_stack(features).astype("f4")


def audit(raw, js, memory, result):
    """Recompute literally truncated panels, then check selected formulas directly."""
    assert all(len(v) == WINDOW+BACK for v in raw)
    replay = np.stack([observe([v[t-BACK:t+1] for v in raw])[:, js]
                       for t in range(WINDOW+BACK-1, BACK-1, -1)], axis=1)
    np.testing.assert_array_equal(memory, replay)
    np.testing.assert_allclose(result, transform(replay), rtol=0, atol=1.e-7, equal_nan=True)
    op, cl, vol, fac, st, groups = raw
    for a, j in enumerate(js):
        price = np.round(cl[:, j].astype(float), 2)*fac[:, j]
        opening = np.round(op[:, j].astype(float), 2)*fac[:, j]
        known = (vol[:, j] > 0) & (st[:, j] == 0) & (price > 0) & (opening > 0)
        gaps = opening[1:] / price[:-1] - 1.
        valid = (known[:-1] & known[1:] & (np.abs(gaps) <= .21)
                 & (np.abs(price[1:]/price[:-1]-1.) <= .21))
        gap = np.where(valid, gaps, np.nan)[-WINDOW:]
        oo = np.where(valid, opening[1:]/opening[:-1]-1., np.nan)[-WINDOW:]
        np.testing.assert_allclose(memory[0, :, a], gap[::-1], rtol=1.e-6, atol=1.e-7, equal_nan=True)
        np.testing.assert_allclose(memory[1, :, a], oo[::-1], rtol=1.e-6, atol=1.e-7, equal_nan=True)
        for col, values in ((2, gap), (9, oo)):
            if np.isfinite(values[-20:]).sum() >= 15:
                np.testing.assert_allclose(result[a, col], np.nanmean(values[-20:]), atol=1.e-7)
        peers = (groups[-2] == groups[-2, j]) & (groups[-2] > 0)
        peers[j] = False
        if np.isfinite(memory[6, 0, a]):
            gaps_today = observe([v[-22:] for v in raw])[0]
            assert np.isfinite(gaps_today[peers]).sum() >= 4
            np.testing.assert_allclose(memory[6, 0, a], np.nanmean(gaps_today[peers]), atol=1.e-7)


def main():
    calendar = pd.read_parquet(Path(os.environ["STOCKDATA"])/"trade_calendar.parquet",
                               columns=["date", "is_trading_day"])
    dates = pd.DatetimeIndex(calendar.date[calendar.is_trading_day &
                             calendar.date.between("2021-09-01", "2026-12-25")])
    assert dates.is_unique and dates.is_monotonic_increasing
    offset = dates.searchsorted("2022-01-01")
    ids = np.memmap(SOURCE/"build/ids.i32", mode="r", dtype="i4").reshape(-1, 4)
    rows = np.flatnonzero(np.isin(ids[:, 1], list(TIMES)))
    days, slots, stocks = ids[rows, :3].T
    assert (np.diff(days) >= 0).all() and (np.diff(rows) > 0).all()
    with np.load(SOURCE/"cache/daily.npz") as data:
        raw = [data[k] for k in KEYS]
    n = raw[0].shape[1]
    assert all(v.shape == (len(dates), n) for v in raw)
    assert stocks.min() >= 0 and stocks.max() < n
    ends = days + offset
    assert ends[0] >= WINDOW + BACK and ends[-1] < len(dates)
    bounds = np.searchsorted(ends, np.arange(len(dates)+1))
    out = np.full((len(rows), len(LABELS)), np.nan, dtype="f4")
    ring = np.full((11, WINDOW, n), np.nan, dtype="f4")
    same, tested = 0, 0
    checks = []
    # Do not even compute the current day's observations until the next session.
    for t in range(int(ends[0])-WINDOW, int(ends[-1])):
        ring[:, t % WINDOW] = observe([v[t-BACK:t+1] for v in raw])
        a, b = bounds[t+1:t+3]
        if a == b:
            continue
        js, inverse = np.unique(stocks[a:b], return_inverse=True)
        ix = (t-np.arange(WINDOW)) % WINDOW
        hist = ring[:, ix[:, None], js[None, :]]
        vals = transform(hist)
        out[a:b] = vals[inverse]
        same += (b-a)-len(js)
        if t % 61 == 0 or t+1 in (ends[0], ends[-1]):
            sample = np.unique(np.linspace(0, len(js)-1, min(6, len(js)), dtype=int))
            observed = [v[t-WINDOW-BACK+1:t+1].copy() for v in raw]
            audit(observed, js[sample], hist[:, :, sample], vals[sample])
            tested += len(sample)
            checks.append(dict(day=str(dates[t+1].date()), cutoff=str(dates[t].date()), n=len(sample)))
    assert not np.isinf(out).any() and np.isfinite(out).any(0).all()
    assert len(checks) >= 10 and tested > 0
    for col in (5, 6, 12, 19, 23, 30, 31):
        assert np.nanmin(out[:, col]) >= 0 and np.nanmax(out[:, col]) <= 1
    assert np.nanmax(np.abs(out[:, 14:16])) <= 1.000001
    name = list(LABELS)
    meta = dict(
        rows=len(rows), names=name, columns=len(name), labels=LABELS,
        slots={v: int((slots == k).sum()) for k, v in TIMES.items()},
        start=str(dates[ends[0]].date()), end=str(dates[ends[-1]].date()),
        lastObservation=str(dates[ends[-1]-1].date()), observations=len(np.unique(days)),
        repeatedRows=int(same), checks=checks, samples=tested,
        finite={k:int(np.isfinite(out[:, i]).sum()) for i, k in enumerate(name)},
        timing="只使用第十八轮清洗版的历史日线。候选日 d 的最新观察终点是 d−1，同日同股各时段共用结果。隔夜为终点日开盘相对前收，开盘到开盘为终点日开盘相对前一开盘。均使用两日复权因子之比，数值为小数。",
        coverage="每对历史交易日要求两日均非 ST、开收价及成交量有效、终点日隔夜和收盘涨跌绝对值不超过21%。近5、15、20、60日最少需4、12、15、45个有效值。相关系数为成对有效样本的皮尔逊相关，标准差用总体口径，信息不足留空。",
        event="以隔夜结束日的前一日为事件日。事件日涨幅至少3%且收盘高于开盘记强势。事件日成交股数至少为此前20日均量1.5倍记放量，要求至少15天有量、非ST且与事件日复权因子相同。事件统计要求60日内至少45次能判断，条件均值、占比和波动还须至少3次命中。事件日开盘到下一开盘的指标包含事件日内变化，不能视为跟随信号后的可交易收益。",
        peers="逐日采用观察终点的前一交易日行业，同行及市场均为有行业记录的有效股票等权计算，并剔除本股。同行至少4只，先算单日差值后取时序均值。沿用清洗版行业历史覆盖限制。",
        verification="按固定间隔和样本首尾截取截至上一交易日的81日原始窗口，逐日回放60次，核对全部列。另直接计算隔夜及开盘到开盘序列、20日均值和末次同行隔夜均值。")
    np.savez(HERE/"build/memory.npz", rows=rows, x=out, names=np.array(name))
    (HERE/"release/memory.json").write_text(
        json.dumps(meta, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    print(out.shape, meta["start"], meta["end"], meta["slots"], "checks", len(checks), tested)
    print(meta["finite"])


if __name__ == "__main__":
    with np.errstate(invalid="ignore", divide="ignore"):
        main()
