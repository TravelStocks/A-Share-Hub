"""Independent R25 census. Read only the tape prefix, lagged quotes and opening metadata.

Run from round25 with STOCKDATA and ../round2/env/Scripts/python.exe -B verify25.py.
No imports of the candidate builder, draw routine, downstream models or labels.
"""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "round18/clean/cache"
BUILD = HERE / "build"
OUT = HERE / "release"
sys.path.insert(0, str(HERE.parent / "round18"))
from common18 import T, N, codes, offset, date, start

sys.path.insert(0, str(HERE.parent / "round24"))
# Only the separate auditor's price reconstruction and pre-open screens are shared.
# This module does not call draw(), trajectory(), or use the model's outcomes.
from verify24 import preload, preopen, NAMES, CLOCK as OLD_CLOCK

OLD = HERE.parent / "round24/build"
CLOCK = tuple(range(45))
MARKET = """breadth mean above touchPremium sealPremium trendMove broken upRate downRate
breakoutRate count cash trendBreadth""".split()
TRACE = """firstAbove streakAbove nAbove falls failedWicks reclaims retrace barsSince lastEdge
highBefore firstEdge holdLow fromFirst sameBar sameTotal prior5Range wick outsize nCross""".split()


def close_time(k):
    h, m = divmod(575 + 5 * k + 90 * (k >= 24), 60)
    return f"{h:02d}:{m:02d}"


TIMES = [close_time(k) for k in CLOCK]
assert [TIMES[k] for k in (0, 23, 24, 44)] == ["09:35", "11:30", "13:05", "14:45"]


def overlap(d, r, data, old_rows, old_edges):
    """Take the three new conditions from the previous round's exported columns."""
    lo, hi = old_edges[d:d+2]
    old_data = np.load(OLD / "feats.npy", mmap_mode="r")[lo:hi].copy()
    pick = ((old_data[:, NAMES.index("change")] > 0) & (old_data[:, NAMES.index("vwap")] >= 0)
            & (old_data[:, NAMES.index("distHigh")] > 0))
    expected_keys = old_rows[lo:hi][pick].copy()
    expected_keys[:, 1] = np.take(OLD_CLOCK, expected_keys[:, 1])
    actual = np.isin(r[:, 1], OLD_CLOCK)
    assert np.array_equal(r[actual], expected_keys), (date(d), "legacy keys")
    expected = old_data[pick]
    expected[:, NAMES.index("slot")] = expected_keys[:, 1]
    assert np.array_equal(expected, data[actual, :len(NAMES)], equal_nan=True), (date(d), "legacy features")
    return int(actual.sum())


def measure(mask, values):
    return values[mask].sum() / max(1, np.count_nonzero(mask))


def paths(d, r, yesterday_high):
    """Only retain observations through k for each candidate. Use no filled volumes."""
    if not len(r):
        return np.empty((0, len(TRACE)), np.float32)
    k, j = r[:, 1], r[:, 2]
    day = np.memmap(CACHE / "bars-all.i32", "i4", "r", offset=(d-5)*N*48*6*4,
                    shape=(6, N, 48, 6))
    t = np.arange(len(CLOCK))
    active = t[None, :] <= k[:, None]
    tick = np.minimum(t[None, :], k[:, None])
    # Advanced indexing physically stops at each candidate's last completed bar.
    now = day[5, j[:, None], tick]
    o, hi, lo, close, vol, amount = np.moveaxis(now, -1, 0)
    ix = np.arange(len(r))
    level = np.rint(yesterday_high[j].astype(float) * 100)
    above = active & (close > level[:, None])
    assert above[ix, k].all()
    first = np.argmax(above, axis=1)
    post = active & (t > first[:, None])
    streak = k - np.where(active & ~above, t, -1).max(1)
    # There is no open gap between bars 23 and 24 in the sequence of observations.
    changes = np.diff(above.astype(np.int8), axis=1, prepend=np.int8(0))
    crossings = (changes == 1).sum(1)
    falls = ((changes == -1) & active).sum(1)
    assert np.array_equal(crossings, falls + 1)
    wicks = (active & ~above & (hi > level[:, None])).sum(1)
    retests = (post & (lo <= level[:, None])).sum(1)
    latest = close[ix, k]
    initial = close[ix, first]
    last = np.where(k == 0, o[:, 0], close[ix, np.maximum(k - 1, 0)])
    past_high = np.where(t < k[:, None], hi, 0).max(1)
    post_low = np.where(post, lo, np.inf).min(1)
    last5 = active & (t >= k[:, None] - 4)
    spread = np.where(last5, hi, 0).max(1) / np.where(last5, lo, np.inf).min(1) - 1
    valid = (~active | ((vol > 0) & (amount > 0))).all(1)
    same = np.zeros(len(r), np.float64)
    total = np.zeros_like(same)
    for lag in range(5):
        hist = day[lag, j[:, None], tick, 4:6]
        valid &= (~active | (hist > 0).all(2)).all(1)
        same += hist[ix, k, 0]
        total += np.where(active, hist[:, :, 0], 0).sum(1, dtype=np.int64)
    volume = np.where(active, vol, 0).sum(1, dtype=np.int64)
    return np.column_stack((
        first, streak, above.sum(1), falls, wicks, crossings - 1, retests, k - first,
        last / level - 1, np.where(k > 0, latest / past_high - 1, 0), initial / level - 1,
        np.where(k > first, post_low / level - 1, 0), latest / initial - 1,
        np.where(valid, 5. * vol[ix, k] / same, np.nan),
        np.where(valid, 5. * volume / total, np.nan), spread, hi[ix, k] / latest - 1,
        lo[ix, k] / level - 1, crossings)).astype(np.float32)


def trace_audit(rows, edges, highs):
    """Independent second pass over all 19 trajectory fields with exact float32 comparisons."""
    missing = total = 0
    for d in range(21, T):
        r = rows[edges[d]:edges[d+1]]
        actual = np.load(BUILD / "feats.npy", mmap_mode="r")[edges[d]:edges[d+1], len(NAMES):].copy()
        expected = paths(d, r, highs[d + offset - 1])
        if not np.array_equal(expected, actual, equal_nan=True):
            diff = (expected != actual) & ~(np.isnan(expected) & np.isnan(actual))
            i, n = np.argwhere(diff)[0]
            raise AssertionError((date(d), TIMES[r[i, 1]], str(codes[r[i, 2]]), TRACE[n],
                                  expected[i, n], actual[i, n]))
        total += len(actual)
        missing += int(np.isnan(actual[:, TRACE.index("sameBar")]).sum())
    assert total == len(rows)
    return {"rows": total, "columns": len(TRACE), "errors": 0, "maxAbs": 0,
            "volumeMissing": missing, "volumeValid": total - missing}


def scan(p, tape, strong, market):
    """Only advance by one bar. Every candidate and every peer uses the same cutoff."""
    ok = p.active.copy()
    high, low = np.zeros(N), np.full(N, np.inf)
    vol, cash, deep, held = (np.zeros(N) for _ in range(4))
    past = []
    opening = tape[0, 0]
    previous_high = np.rint(p.hi.astype(float) * 100)
    for k in range(CLOCK[-1] + 1):
        o, h, l, c, v, a = tape[k]
        ok &= ((l > 0) & (o >= l) & (o <= h) & (c >= l) & (c <= h) & (v > 0) & (a > 0)
               & (h <= p.upper) & (l >= p.lower))
        high = np.maximum(h, high)
        low = np.minimum(l, low)
        vol += v
        cash += a
        avg = np.clip(10000 * cash / vol, low, high)
        held += c >= avg
        deep = np.minimum(deep, c / high - 1)
        # The market and industry continue to include all active valid securities.
        r = c / p.ref - 1
        touched = ok & (high >= p.upper)
        market[k] = (
            measure(ok, r > .0001), measure(ok, r), measure(ok, c >= avg),
            measure(ok & p.touch, r), measure(ok & p.lock, r), measure(ok & strong, c / opening - 1),
            measure(touched, c < p.upper), measure(ok, c >= p.upper), measure(ok, c <= p.lower),
            measure(ok, c > previous_high), ok.sum(), cash[ok].sum() / 1.e6, measure(ok & strong, r > 0))
        eligible = ok & p.pool & (c > o) & (c >= avg) & (c > previous_high)
        if eligible.any():
            u = k
            g = p.g[ok]
            size = int(p.g.max()) + 1
            peers = np.bincount(g, minlength=size)[p.g] - 1
            j = np.flatnonzero(eligible & (peers >= 4) & (a >= 30000) & (cash >= 120000)
                               & (c < p.upper) & (c > p.lower) & (c >= 200))
            if len(j):
                def others(x):
                    return np.bincount(g, x[ok], minlength=size)[p.g[j]] - x[j]

                t, m = others(p.touch), others(p.lock)
                premium = others(p.lock * r) / np.maximum(1, m)
                premium[np.abs(premium) < 1e-10] = 0
                n, last, first = peers[j], c[j], opening[j]
                slow = past[-3][3, j] if k >= 3 else first
                break3 = np.maximum.reduce([q[1, j] for q in past[-3:]]) if k else first
                basevol = (np.mean([q[4, j] for q in past[-5:]], axis=0) if k
                           else p.v[j].astype(float) / 48)
                vals = [
                    r[j], first / p.ref[j] - 1, last / first - 1, last / avg[j] - 1,
                    last / high[j] - 1, last / low[j] - 1, last / slow - 1, last / o[j] - 1,
                    (last - l[j]) / np.maximum(1, h[j] - l[j]), v[j] / np.maximum(1, basevol),
                    cash[j] / 1e6, a[j] / 1e6, vol[j] / p.v[j], deep[j], held[j] / (k + 1),
                    low[j] <= p.ref[j], high[j] >= p.upper[j], last / break3 - 1,
                    others(r) / n, others(10000. * c > 10001 * p.ref) / n,
                    others(100. * c >= 102 * p.ref), others(c >= avg) / n, t,
                    others(p.touch * r) / np.maximum(1, t), m, premium, others(c >= p.upper),
                    last / np.rint(100. * p.hi[j].astype(float)) - 1, n, low[j] / p.ref[j] - 1]
                features = np.column_stack([*vals, p.hist[j]]).astype(np.float32)
                features[:, NAMES.index("slot")] = u
                yield u, j, features
        past.append(tape[k])


def main():
    catalogue = json.loads((OUT / "universe.json").read_text(encoding="utf-8-sig"))
    assert catalogue["names"] == NAMES + TRACE
    rows = np.load(BUILD / "rows.npy", mmap_mode="r")
    fx = np.load(BUILD / "feats.npy", mmap_mode="r")
    assert rows.shape[1] == 4 and rows.dtype == np.int32
    assert fx.shape == (len(rows), len(NAMES) + len(TRACE)) and fx.dtype == np.float32 and fx.flags.c_contiguous
    assert np.min(rows[:, 0]) >= 21 and np.max(rows[:, 0]) < T and np.all(np.diff(rows[:, 0]) >= 0)
    edges = np.searchsorted(rows[:, 0], np.arange(T + 1))
    assert len(rows) - edges[start] == catalogue["rows"]
    old_rows = np.load(OLD / "rows.npy", mmap_mode="r")
    old_edges = np.searchsorted(old_rows[:, 0], np.arange(T + 1))
    old_total = old_test = 0
    market_data = np.load(BUILD / "market.npy", mmap_mode="r")
    assert market_data.shape == (T, len(CLOCK), len(MARKET)) and not market_data[:21].any()
    market_diff = np.zeros(len(MARKET))
    a = preload()
    slots = np.zeros(len(CLOCK), dtype=np.int64)
    ages = np.zeros(11, dtype=np.int64)
    errors = np.zeros(len(NAMES), dtype=np.int64)
    maximum = np.zeros(len(NAMES), dtype=float)
    missing = np.zeros(fx.shape[1], dtype=np.int64)
    checked, stock_days, mismatch, queued = 0, 0, 0, []
    first = []
    for d in range(21, T):
        i = d + offset
        p = preopen(a, i)
        startrow, endrow = map(int, edges[d:d + 2])
        raw = np.memmap(CACHE / "bars-all.i32", "i4", "r", offset=d * N * 48 * 6 * 4,
                        shape=(N, 48, 6))
        # Deliberately exclude the last three bars. Release the file view daily.
        bars = raw[:, :CLOCK[-1] + 1].transpose(1, 2, 0).copy()
        del raw
        data = np.load(BUILD / "feats.npy", mmap_mode="r")[startrow:endrow].copy()
        r = rows[startrow:endrow]
        same = overlap(d, r, data, old_rows, old_edges)
        old_total += same
        if d >= start:
            old_test += same
        market = np.zeros_like(market_data[d])
        strong = ((a.cl[i - 1] * a.fac[i - 1]) / (a.cl[i - 6] * a.fac[i - 6]) - 1 >= .10)
        pos = 0
        seen = np.zeros(N, dtype=bool)
        for u, j, expected in scan(p, bars, strong, market):
            s = slice(pos, pos + len(j))
            actual = r[s]
            assert len(actual) == len(j), (date(d), TIMES[u], "missing")
            assert np.all(actual[:, 1] == u) and np.array_equal(j, actual[:, 2]), (date(d), TIMES[u], "keys")
            assert np.array_equal(p.age[j], actual[:, 3]), (date(d), TIMES[u], "age")
            seen[j] = True
            slots[u] += len(j)
            if d >= start:
                ages += np.bincount(actual[:, 3], minlength=11)
                missing += np.isnan(data[s]).sum(0)
            pos += len(j)
            checked += len(j)
            delta = np.abs(data[s, :len(NAMES)].astype(float) - expected)
            fail = ~np.isclose(data[s, :len(NAMES)], expected, rtol=1e-6, atol=2e-7, equal_nan=True)
            errors += fail.sum(0)
            maximum = np.maximum(maximum, np.where(np.isfinite(delta), delta, 0).max(0))
            mismatch += int(fail.any(1).sum())
            if fail.any() and len(first) < 5:
                q, col = np.argwhere(fail)[0]
                first.append([date(d), TIMES[u], str(codes[j[q]]), NAMES[col],
                              str(data[s][q, col]), str(expected[q, col])])
        assert pos == len(r), (date(d), "excess rows", len(r) - pos)
        stock_days += int(seen.sum())
        market_diff = np.maximum(market_diff, np.max(abs(market_data[d] - market), axis=0))
        assert np.allclose(market_data[d], market, rtol=1e-10, atol=1e-11), (date(d), "market", market_diff)
        queued.append([d, int(p.match.sum()), int(p.pool.sum()), int(seen.sum()), pos])
        if d % 200 == 0:
            print(date(d), checked, "rows", mismatch, "different", first[:1], flush=True)
    assert queued == catalogue["days"] and ages.tolist() == catalogue["counts"]
    assert missing.tolist() == catalogue["nonfinite"] and checked == len(rows)
    assert slots.sum() == len(rows)
    checks = {
        "ok": not mismatch, "first": date(21), "last": date(T - 1), "days": T - 21,
        "rows": checked, "stockDays": stock_days, "testRows": catalogue["rows"],
        "testStart": date(start), "columns": len(NAMES), "byTime": dict(zip(TIMES, slots.tolist())),
        "ageTest": ages[2:].tolist(), "keyErrors": 0, "featureRowErrors": mismatch,
        "featureErrors": {name: int(e) for name, e in zip(NAMES, errors) if e},
        "examples": first, "maxAbs": float(maximum.max()),
        "maxAbsSelected": {n: float(maximum[NAMES.index(n)]) for n in
                           "cash bar ret vwap age afterHigh afterLow since".split()},
        "legacy": {"times": [TIMES[k] for k in OLD_CLOCK], "rows": old_total, "testRows": old_test,
                   "newRows": checked - old_total, "newTestRows": catalogue["rows"] - old_test,
                   "keyErrors": 0, "columnErrors": 0, "columns": len(NAMES)},
        "totalColumns": len(NAMES) + len(TRACE),
        "trajectory": trace_audit(rows, edges, a.hi),
        "market": {"rows": (T - 21) * len(CLOCK), "columns": len(MARKET),
                   "maxAbs": float(market_diff.max()), "errors": 0},
        "notes": [
            "共45个五分钟收线时点，午前末根为11:30，午后首根为13:05。只保留本根收阳、收盘不低于日内均价且高于昨高的基础候选。",
            "原12时点按同条件重筛并换算时点索引，逐行比对原85列。市场13列以全部有效股票重算。",
            "另核对19个突破过程特征。前五个交易日及今日至当前时刻若有一根量额非正，同刻及累计量比均留空。",
            "按日重建全市场候选并逐行核对键、顺序和全部特征。含训练起始段，另列2024年以来的行数和距板2至10日分布。",
            "逐日用前收与当时复权重建涨停、触板。前10日最近收板距今2至10日，昨日未触板，前21交易日均有量，覆盖20日收益两端。",
            "行业取昨日，交易日仅用当日已生效ST和复权信息。逐根更新有效性、同行及成交均价，不读当日终盘价格、收益标签或后续成交。",
            "单根和累计最低成交额分别为300万和1200万元。均价为截至该根的累计额除累计量，限于同期最低和最高之间。",
            "板后高低取涨停日后至昨收，按复权价相对涨停日收盘。比较容差为绝对2e-7加相对1e-6。仅核对快照内的时间边界，不验证上游发布时间。"
        ]}
    (OUT / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, allow_nan=False,
                                                 separators=(",", ":")), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False), flush=True)
    if mismatch:
        raise SystemExit("feature differences detected")


if __name__ == "__main__":
    with np.errstate(divide="ignore", invalid="ignore"):
        main()
