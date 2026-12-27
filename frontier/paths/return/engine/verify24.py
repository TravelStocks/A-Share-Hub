"""Independent R24 census. Read only the tape prefix, lagged quotes and opening metadata.

Run from round24 with STOCKDATA and ../round2/env/Scripts/python.exe -B verify24.py.
No imports of the candidate builder, draw routine, downstream models or labels.
"""
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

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

CLOCK = (0, 1, 2, 3, 5, 8, 11, 17, 22, 29, 38, 44)
TIMES = ("09:35", "09:40", "09:45", "09:50", "10:00", "10:15",
         "10:30", "11:00", "11:25", "13:30", "14:15", "14:45")
NAMES = """ret gap move vwap fade bounce speed change pos pulse cash bar vol dd hold low
openBoard break3 industry broad strong vwPeers touches premium limits lockedPremium peersUp distHigh peers trough
yRet yGap yBody yVwap yAmount adv expansion r3 r5 r10 r20 risk lead yTurn yHit yLock count5 count10
streak failed5 yPeers groupSize growth slot age eventR eventGap eventBody eventCash eventTurn
eventBoards eventLow eventHigh eventVol eventLift afterHigh afterLow since minClose worstAfter meanAfter
cashRel ageMax ageMin prevHit previousClose top20 under5 under10 under20 recentHigh sectorAge
sectorHot prePeak resetQty""".split()


def preload():
    """Roll forward the last adjusted close and round the daily limits in cents."""
    with np.load(CACHE / "daily.npz") as z:
        a = SimpleNamespace(**{k: z[k] for k in "op hi lo cl amt vol st fac groups".split()})
    with np.load(HERE.parent / "round5/floatdata/float.npz") as z:
        a.turn, a.origin = z["turnover"], z["source_day"]
    assert a.cl.shape == a.turn.shape == (T + offset, N)
    assert not np.any((a.origin > np.arange(len(a.cl))[:, None]) & np.isfinite(a.turn))
    a.growth = np.asarray(codes.str.startswith(("30", "68")))
    a.ref = np.full_like(a.fac, np.nan)
    a.lock = np.zeros_like(a.st, dtype=bool)
    a.touch = np.zeros_like(a.lock)
    prev = np.full(N, np.nan, dtype=np.float32)
    for i in range(len(a.cl)):
        cents = np.floor(prev / a.fac[i] * 100 + .50001)
        a.ref[i] = cents / 100
        limit = (cents * (11 + a.growth) + 5) // 10
        a.lock[i] = (np.rint(a.cl[i] * 100) >= limit) & (a.st[i] == 0)
        a.touch[i] = (np.rint(a.hi[i] * 100) >= limit) & (a.st[i] == 0)
        price = a.cl[i] * a.fac[i]
        good = np.isfinite(price)
        prev[good] = price[good]
    with np.load(CACHE / "features.npz") as z:
        for key, arr in (("lmt", a.lock), ("hit", a.touch), ("ref", a.ref)):
            assert np.array_equal(arr, z[key], equal_nan=True), key
    return a


def preopen(a, i):
    """Make the historical vector once per security using only the 21 preceding sessions."""
    w = slice(i - 21, i)
    st, v, amt, fac, op, hi, lo, cl, ref, touch, lock, turn = (
        getattr(a, k)[w] for k in "st vol amt fac op hi lo cl ref touch lock turn".split())
    g = a.groups[i - 1]
    base = np.rint(a.ref[i] * 100)
    upper = (base * (11 + a.growth) + 5) // 10
    lower = (base * (9 - a.growth) + 5) // 10
    active = ((st[-1] == 0) & (a.st[i] == 0) & (fac[-1] == a.fac[i]) & (g > 0)
              & (base > 0) & np.isfinite(base) & (abs(base / 100 - cl[-1]) < .004))
    # Walking forward overwrites the age only on a more recent closing limit.
    age = np.zeros(N, dtype=np.int32)
    for dt in range(10, 0, -1):
        age[lock[-dt]] = dt
    match = (age >= 2) & ~touch[-1] & (st[-10:] == 0).all(0)
    ycash = amt[-1] / 1e8
    mean = amt[-5:].mean(0) / 1e8
    liquid = ((v > 0) & np.isfinite(v)).all(0)
    pool = active & match & liquid & (ycash >= .6) & (mean >= 1.2) & (base >= 200)
    j = np.flatnonzero(pool)
    p = SimpleNamespace(pool=pool, match=match, age=age, g=g, upper=upper, lower=lower,
                        ref=base, active=active, hi=hi[-1], v=v[-1], touch=touch[-1],
                        lock=lock[-1], hist=np.full((N, 55), np.nan, dtype=np.float32))
    if not len(j):
        return p
    adjusted = cl * fac
    r5 = adjusted[-1] / adjusted[-6] - 1
    ok = np.isfinite(r5) & (st[-1] == 0) & (g > 0)

    def group(weights):
        return np.bincount(g, weights=weights, minlength=int(g.max()) + 1)[g[j]]

    n = group(ok)
    relative = r5[j] - group(np.where(ok, r5, 0)) / np.maximum(1, n)
    change = cl[:, j] / ref[:, j] - 1
    yesterday = np.clip(amt[-1, j] / v[-1, j], lo[-1, j], hi[-1, j])
    count5 = lock[-5:, j].sum(0)
    hist = [change[-1], op[-1, j] / ref[-1, j] - 1, cl[-1, j] / op[-1, j] - 1,
            cl[-1, j] / yesterday - 1, ycash[j], mean[j], ycash[j] / mean[j],
            *[adjusted[-1, j] / adjusted[-1-h, j] - 1 for h in (3, 5, 10, 20)],
            change[-20:].std(0), relative, turn[-1, j], touch[-1, j], lock[-1, j],
            count5, lock[-10:, j].sum(0), np.zeros(len(j)), touch[-5:, j].sum(0) - count5,
            group(lock[-1]) - lock[-1, j], n, a.growth[j], np.zeros(len(j))]
    # Chronological windows for the event and subsequent sessions, excluding both
    # the limit day and the signal day for the post-event extrema.
    agej = age[j]
    event = 21 - agej
    cols = np.arange(len(j))
    current = adjusted[-1, j]
    event_close = adjusted[event, j]
    event_amt = amt[event, j]
    event_vol = v[event, j]
    event_open = op[event, j]
    ah = hi[:, j] * fac[:, j]
    al = lo[:, j] * fac[:, j]
    prev = np.arange(21)[:, None] - event
    preceding = (prev < 0) & (prev >= -10)
    before = np.where(preceding, ah, -np.inf).max(0)
    after = prev > 0
    top = np.where(after, ah, -np.inf).max(0)
    bottom = np.where(after, al, np.inf).min(0)
    days = np.arange(21, 0, -1)[:, None]
    top_age = np.where(after & (ah == top), days, 21).min(0)
    bottom_age = np.where(after & (al == bottom), days, 21).min(0)
    streak = np.where((prev <= 0) & ~lock[:, j], -prev, 10).min(0)
    volume = np.where((prev >= -5) & (prev < 0), v[:, j], 0).sum(0) / 5
    post_close = adjusted[:, j]
    event_hist = [
        agej, change[event, cols], event_open / ref[event, j] - 1, cl[event, j] / event_open - 1,
        event_amt / 1e8, turn[event, j], streak, al[event, cols] / event_close - 1,
        event_close / before - 1, event_vol / volume, event_close / adjusted[event - 5, j] - 1,
        top / event_close - 1, bottom / event_close - 1, current / event_close - 1,
        np.where(after, post_close, np.inf).min(0) / event_close - 1,
        np.where(after, change, np.inf).min(0),
        np.where(after, post_close, 0).sum(0) / (agej - 1) / event_close - 1,
        amt[-1, j] / event_amt, top_age, bottom_age, (after & touch[:, j]).sum(0),
        current / top - 1, current / ah[-20:].max(0) - 1,
        *[current / post_close[-h:].mean(0) - 1 for h in (5, 10, 20)],
        current / ah[-1] - 1, group(pool) - 1, group(pool & (age <= 4)) - (agej <= 4),
        current / before - 1, v[-1, j] / event_vol]
    p.hist[j] = np.column_stack(hist + event_hist)
    p.hist[~np.isfinite(p.hist)] = np.nan
    return p


def scan(p, tape):
    """Only advance by one bar. Every candidate and every peer uses the same cutoff."""
    ok = p.active.copy()
    high, low = np.zeros(N), np.full(N, np.inf)
    vol, cash, deep, held = (np.zeros(N) for _ in range(4))
    past = []
    opening = tape[0, 0]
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
        if k in CLOCK:
            u = CLOCK.index(k)
            g = p.g[ok]
            size = int(p.g.max()) + 1
            peers = np.bincount(g, minlength=size)[p.g] - 1
            j = np.flatnonzero(ok & p.pool & (peers >= 4) & (a >= 30000) & (cash >= 120000)
                               & (c < p.upper) & (c > p.lower) & (c >= 200))
            if len(j):
                def others(x):
                    return np.bincount(g, x[ok], minlength=size)[p.g[j]] - x[j]

                r = c / p.ref - 1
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
    assert catalogue["names"] == NAMES
    rows = np.load(BUILD / "rows.npy", mmap_mode="r")
    fx = np.load(BUILD / "feats.npy", mmap_mode="r")
    assert rows.shape[1] == 4 and rows.dtype == np.int32
    assert fx.shape == (len(rows), len(NAMES)) and fx.dtype == np.float32 and fx.flags.c_contiguous
    assert np.min(rows[:, 0]) >= 21 and np.max(rows[:, 0]) < T and np.all(np.diff(rows[:, 0]) >= 0)
    edges = np.searchsorted(rows[:, 0], np.arange(T + 1))
    assert len(rows) - edges[start] == catalogue["rows"]
    a = preload()
    slots = np.zeros(len(CLOCK), dtype=np.int64)
    ages = np.zeros(11, dtype=np.int64)
    errors = np.zeros(len(NAMES), dtype=np.int64)
    maximum = np.zeros(len(NAMES), dtype=float)
    missing = np.zeros(len(NAMES), dtype=np.int64)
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
        pos = 0
        seen = np.zeros(N, dtype=bool)
        for u, j, expected in scan(p, bars):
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
            delta = np.abs(data[s].astype(float) - expected)
            fail = ~np.isclose(data[s], expected, rtol=1e-6, atol=2e-7, equal_nan=True)
            errors += fail.sum(0)
            maximum = np.maximum(maximum, np.where(np.isfinite(delta), delta, 0).max(0))
            mismatch += int(fail.any(1).sum())
            if fail.any() and len(first) < 5:
                q, col = np.argwhere(fail)[0]
                first.append([date(d), TIMES[u], str(codes[j[q]]), NAMES[col],
                              str(data[s][q, col]), str(expected[q, col])])
        assert pos == len(r), (date(d), "excess rows", len(r) - pos)
        stock_days += int(seen.sum())
        if p.pool.any():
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
        "notes": [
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
