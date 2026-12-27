"""Independent R32 signal selection and fit-window audit.

Run python -B verify32.py after publishing the three account JSON files.
--smoke skips account checks and writes only tmpaudit32/verify32-smoke.json.
The audit starts from event rows, their float32 features and saved forecasts.
It does not import the prediction, event generation, screening or execution code.
"""
import os
from pathlib import Path
import sys
import json
from collections import Counter

for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "ARROW_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np
import pyarrow.parquet as pq

root = Path(__file__).resolve().parent
build = root / "build"
pub = root / "release"
models = ("moon", "bibabu", "laiqu")
starts = (1, 2, 5, 8, 11, 17, 23, 24, 29, 35, 38, 41, 43, 44)
shape = (7, len(starts), 10, 12)
keys = int(np.prod(shape))


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def calendar():
    calendar_file = Path(os.environ["STOCKDATA"]) / "trade_calendar.parquet"
    table = pq.read_table(calendar_file, columns=["date", "is_trading_day"], use_threads=False)
    dates = table.column(0).to_numpy().astype("datetime64[D]")
    dates = dates[table.column(1).to_numpy().astype(bool)]
    dates = dates[(dates >= np.datetime64("2022-01-01")) & (dates <= np.datetime64("2026-12-25"))]
    assert np.all(dates[1:] > dates[:-1])
    q = np.arange("2023-01", "2027-02", 3, dtype="datetime64[M]")
    cuts = np.searchsorted(dates, q.astype("datetime64[D]"))
    assert len(cuts) == 17 and cuts[-1] == len(dates) and len(dates)-cuts[4] == 723
    assert str(dates[cuts[4]]) == "2024-01-02" and str(dates[-1]) == "2026-12-25"
    return dates, cuts


def folds(dates, cuts, days, predictions, columns):
    """Rebuild all row indices including the deterministic subsample and label embargo."""
    fit = read(pub / "fit.json")
    excluded = {"ref", "vwap", "open", "low", "high", "sector", "yesterdayHigh", "mode"}
    assert fit["fields"] == [c for c in columns if c not in excluded]
    y = np.load(build / "labels.npy", mmap_mode="r")
    assert y.shape == (len(days), 5) and predictions.shape == (len(days), 4)
    assert len(fit["rounds"]) == len(cuts)-1
    early = int(np.searchsorted(days, cuts[0]))
    tail = int(np.searchsorted(days, len(dates)-3))
    assert np.isnan(predictions[:early]).all() and np.isfinite(predictions[early:]).all()
    assert np.isfinite(y[:tail]).all() and np.isnan(y[tail:]).all()
    assert np.isin(y[:tail, 2], [0, 1]).all() and np.isin(y[:tail, 4], [0, 1]).all()
    assert ((predictions[early:, 2] >= 0) & (predictions[early:, 2] <= 1)).all()
    audits = []
    cursor = early
    for i, (lo, hi) in enumerate(zip(cuts[:-1], cuts[1:])):
        first, end, test_lo, test_hi = map(int, np.searchsorted(
            days, [max(60, lo-324), lo-5, lo, hi]))
        train = np.arange(first, end)
        if len(train) > 210000:
            rng = np.random.default_rng(3200 + int(lo))
            train = np.sort(rng.choice(train, size=210000, replace=False))
        last_label = int(days[train[-1]]+3)
        assert len(train) and first <= train[0] <= train[-1] < end <= test_lo
        assert last_label < lo and lo-last_label >= 3 and np.isfinite(y[train]).all()
        assert cursor == test_lo and days[test_lo] == lo and days[test_hi-1] < hi
        cursor = test_hi
        expected = dict(train=str(dates[days[train[0]]]), last=str(dates[days[train[-1]]]),
                        labelThrough=str(dates[last_label]), begin=str(dates[lo]),
                        end=str(dates[hi-1]), rows=len(train), test=test_hi-test_lo)
        log = fit["rounds"][i]
        assert all(log[k] == v for k, v in expected.items()), (i, expected, log)
        audits.append(dict(**expected, unusedSessions=int(lo-last_label-1)))
    assert cursor == len(days)
    return dict(quarters=audits, minUnused=min(x["unusedSessions"] for x in audits),
                predictions=cursor-early, pendingLabels=len(days)-tail, trainRows=sum(q["rows"] for q in audits))


def raw_events(z, x, cuts, modes, m):
    """Quarter-stratified, prefix-only price path checks for all seven event types."""
    file = root.parent / "round18/clean/cache/bars-all.i32"
    counts = np.zeros((len(cuts)-1, 7), int)
    cols = np.arange(7)
    rng = np.random.default_rng(32007+m)
    tape = np.memmap(file, dtype="i4", mode="r").reshape(int(cuts[-1]), -1, 48, 6)
    bounds = np.searchsorted(z[:, 0], cuts)
    for q, (lo, hi) in enumerate(zip(bounds[:-1], bounds[1:])):
        for b in cols:
            available = np.flatnonzero((modes[lo:hi] & (1 << int(b))) != 0)
            if not len(available):
                continue
            sample = lo + rng.choice(available, size=min(6, len(available)), replace=False)
            for ix in sample:
                d, k, j = map(int, z[ix, :3])
                o, h, l, c, v, a = tape[d, j, :k+1].astype(np.float64).T
                assert np.all((v > 0) & (a > 0) & (l > 0) & (l <= o) & (l <= c)
                              & (h >= o) & (h >= c))
                assert k >= 1 and h[-1] > l[-1] and a[-1] >= 20000 and a.sum() >= 150000
                ref = round(float(x[ix, 1])*100)
                vw = np.cumsum(a)*10000. / np.cumsum(v)
                low = l.min()
                np.testing.assert_allclose(x[ix, [0, 2, 3, 4, 5]], [c[-1]/100, vw[-1]/100,
                                           o[0]/100, low/100, h.max()/100], rtol=1.e-6)
                cur = c[-1]
                assert (cur < o[-1] and cur < c[-2]) if b == 6 else (cur > o[-1] and cur > c[-2])
                if b < 3:
                    gaps = c / [vw, o[0], ref][b] - 1.
                    assert gaps[-1] > 0 >= gaps[-2] and gaps[:-1].min() <= -.002
                elif b == 3:
                    low_at = np.flatnonzero(l == low)[-1]
                    assert cur > vw[-1] and 1 <= low_at < k and cur / low >= 1.018
                elif b == 4:
                    assert k >= 2 and low/ref <= .97 and cur/low >= 1.015
                    assert cur > vw[-1] and cur/ref-1 < .01
                elif b == 6:
                    gaps = c/vw-1.
                    # A dip, then a recovery at an earlier close, then a fresh loss.
                    assert gaps[-2] > 0 > gaps[-1]
                    assert np.any((np.minimum.accumulate(gaps[:-2]) <= -.002) &
                                  (gaps[:-2] <= 0) & (gaps[1:-1] > 0)), (d, k, j)
                counts[q, b] += 1
    assert (counts[:, 6] > 0).all()
    return dict(total=int(counts.sum()), byMode=counts.sum(0).tolist(), byQuarter=counts.tolist())


def allowed(m, state):
    out = np.empty((len(state), 45, 10), bool)
    for k in range(45):
        v = state[:, k]
        fraction = v[:, 0, 4]
        improving = fraction-state[:, max(0, k-3), 0, 4]
        gate = out[:, k]
        gate[:, 0] = v[:, 0, 0] > 0
        gate[:, 1] = fraction >= .45
        gate[:, 2] = improving >= .03
        gate[:, 3] = (v[:, 1, 1] > 0) & (v[:, 1, 3] > 0)
        gate[:, 4] = (v[:, 2, 1] > 0) & (v[:, 3, 1] >= -.01)
        gate[:, 5] = (v[:, 4, 3] > 0) & (v[:, 0, 5] >= .5)
        gate[:, 6] = gate[:, 3+m] & (fraction >= (.4, .35, .4)[m])
        gate[:, 7] = (fraction >= .25) & (fraction <= .5) & (improving > 0)
        gate[:, 8] = (fraction >= .35) & (fraction <= .65)
        gate[:, 9] = (fraction >= .55) & (v[:, 1, 1] > 0)
    return out


def scores(x, pred, rows):
    """Yield one float32 ordering at a time to preserve ties at storage precision."""
    u, v, loss, today = pred[rows].T
    mean = (u+v)/2
    yield mean
    yield mean-np.maximum(loss-.2, 0.)*.04
    yield mean-.005
    yield v
    yield today
    yield np.where(mean > -.003, 1.-loss, -1.)
    yield x[rows, 28]
    yield 1+x[rows, 47]
    yield 3+(x[rows, 25]+.5*x[rows, 26])
    yield 2.-x[rows, 4]/x[rows, 1]
    yield np.where(x[rows, 6] < .03, mean-loss*.02, -1.)
    yield mean+1


def pool(m, z, x, pred, state, cuts, sel, coverage):
    """Find group maxima, break ties by row number, then take suffix minima over time."""
    t, start23, start = map(int, (cuts[-1], cuts[0], cuts[4]))
    assert sel.shape == (keys, t) and (sel[:, :start23] == -1).all()
    assert np.issubdtype(sel.dtype, np.signedinteger)
    encoded = z[:, 3]
    modes = ((encoded >> (9+6*m)) & 63) + (((encoded >> (27+m)) & 1)*64)
    assert np.array_equal(modes > 0, (encoded & (64 << m)) > 0)
    active = (modes > 0) & (z[:, 0] >= start)
    assert int(active.sum()) == coverage["counts"][m]
    assert len(np.unique(z[active, 0])) == coverage["dates"][m]
    assert np.all((modes < 64) | (modes == 64))
    assert np.all(x[modes == 64, 76] == 64)
    samples = raw_events(z, x, cuts, modes, m)
    allowed_now = allowed(m, state)[start23:]
    result = dict(keys=keys, days=t-start23, cells=keys*(t-start23), rawChecks=samples,
                  periods=[], events=int(active.sum()), ties=0, signals=0, evaluationSignals=0)
    tape = sel.reshape(*shape, t)
    sentinel = len(z)
    for mode in range(7):
        rows = np.flatnonzero((modes & (1 << mode) > 0) & (z[:, 0] >= start23)).astype(np.int32)
        d, k, j = z[rows, :3].T
        # Every event type can be recorded at most once per stock/day/model.
        u = d.astype(np.int64)*10000 + j
        assert np.unique(u).size == len(u)
        slots = (d-start23)*45 + k
        length = (t-start23)*45
        leaders = np.full((length, shape[-1]), sentinel, dtype="i4")
        tie_count = 0
        for r, values in enumerate(scores(x, pred, rows)):
            assert values.dtype == np.float32 and np.isfinite(values).all()
            maxima = np.zeros(length, np.float32)
            np.maximum.at(maxima, slots, values)
            best = (values > 0) & (values == maxima[slots])
            np.minimum.at(leaders[:, r], slots[best], rows[best])
            tie_count += int(best.sum()-np.count_nonzero(maxima))
        # Stored candidate IDs increase with day, bar, then symbol. A suffix
        # minimum over permitted bars therefore takes the first eligible bar.
        possible = leaders.reshape(t-start23, 45, 1, 12)
        suffix = np.full((t-start23, 10, 12), sentinel, "i4")
        signals = period_signals = checked = 0
        for k0 in range(44, 0, -1):
            np.minimum(suffix, possible[:, k0], where=allowed_now[:, k0, :, None], out=suffix)
            if k0 not in starts:
                continue
            begin = starts.index(k0)
            saved = tape[mode, begin, :, :, start23:].transpose(2, 0, 1)
            actual = np.where(suffix == sentinel, -1, suffix)
            if not np.array_equal(actual, saved):
                day, gate, rank = np.argwhere(actual != saved)[0]
                loc = (day, gate, rank)
                raise AssertionError((models[m], mode, begin, int(gate), int(rank),
                                      int(day+start23), saved[loc], actual[loc]))
            checked += actual.size
            signals += int((actual != -1).sum())
            period_signals += int((actual[start-start23:] != -1).sum())
        result["periods"].append(dict(mode=mode, rows=len(rows), equalTop=tie_count, cells=checked,
                                      signals=signals, evaluationSignals=period_signals))
        result["signals"] += signals
        result["evaluationSignals"] += period_signals
        result["ties"] += tie_count
    assert sum(p["cells"] for p in result["periods"]) == result["cells"]
    return result


def check_key(plan):
    assert len(plan) == 11
    if plan[6] == 0:
        return -1
    kind, begin, gate, sale, rule, horizon, size, slots, stop, order, key = plan
    assert all(int(n) == n for n in plan)
    assert 0 <= kind < 7 and 0 <= begin < 14 and 0 <= gate < 10 and 0 <= order < 12
    assert ((kind*14+begin)*10+gate)*12+order == key
    assert 0 <= sale < 4 and 0 <= rule <= 16 and horizon == 5
    assert 0 < size <= 100 and slots == 2 and stop == 300
    return int(key)


def check_walk(m, dates, cuts, accounts):
    path = build / f"walk{m}.json"
    if not path.exists():
        return dict(quarters=0, matchedDays=0)
    windows = read(path)
    assert len(windows) == len(cuts)-5
    matched = 0
    for q, (lo, hi) in zip(windows, zip(cuts[4:-1], cuts[5:])):
        pre = max(cuts[0], lo-360)
        assert q["first"] == str(dates[pre]) and q["last"] == str(dates[lo-1])
        assert q["start"] == str(dates[lo]) and q["end"] == str(dates[hi-1])
        assert q["begin"] == lo-cuts[4] and q["stop"] == hi-cuts[4]
        assert q["last"] < q["start"]
        for tag, decision in q["results"].items():
            if decision is not None:
                check_key(decision["plan"])
            if tag in accounts:
                chunk = accounts[tag]["plan"][q["begin"]:q["stop"]]
                if decision is None:
                    assert all(p[6] == 0 for p in chunk), (tag, q["start"])
                else:
                    assert all(p == decision["plan"] for p in chunk), (tag, q["start"])
                matched += len(chunk)
    return dict(quarters=len(windows), matchedDays=matched)


def accounts(m, z, dates, cuts, sel, pack):
    before = int(cuts[4])
    assert pack["days"] == list(map(str, dates[before:]))
    n = len(pack["days"])
    checked = {}
    assert pack["accounts"]
    for tag, a in pack["accounts"].items():
        assert len(a["plan"]) == len(a["selected"]) == len(a["daily"]) == n
        counts = Counter(days=n, signals=0, paused=0, lost=0, entries=0)
        for i, plan in enumerate(a["plan"]):
            key = check_key(plan)
            d = before+i
            row = -1 if key < 0 else int(sel[key, d])
            triple = a["selected"][i]
            assert len(triple) == 3
            status, stored, fill_bar = a["daily"][i][5:8]
            assert stored == row, (tag, d, key, stored, row)
            if row == -1:
                assert triple[:2] == [-1, -1] and fill_bar == -1 and status != 1, (tag, d)
                counts["paused"] += int(key < 0)
                continue
            day, k, j, mask = map(int, z[row])
            assert day == d and triple == [k, j, plan[3]] and fill_bar == k+1, (tag, d, row)
            assert k >= starts[plan[1]] and mask & (64 << m)
            assert mask & (1 << ((27+m) if plan[0] == 6 else 9+6*m+plan[0]))
            counts["signals"] += 1
            counts["lost"] += int(plan[0] == 6)
            counts["entries"] += int(status == 1)
        checked[tag] = dict(counts)
    return checked


def main(smoke):
    dates, cuts = calendar()
    coverage = read(pub / "coverage.json")
    cols = coverage["columns"]
    n = coverage["rows"]
    assert len(cols) == 77 and coverage["days"] == len(dates)-cuts[4]
    assert coverage["start"] == str(dates[cuts[4]]) and coverage["last"] == str(dates[-1])
    z = np.memmap(build / "rows.bin", dtype="i4", mode="r").reshape(n, 4)
    x = np.memmap(build / "feats.bin", dtype="f4", mode="r").reshape(n, len(cols))
    days, bars, tickers, bits = z.T
    assert days[0] == 60 and days[-1] == len(dates)-1
    assert (bars >= 1).all() and (bars < 45).all()
    assert (tickers >= 0).all() and (tickers < 10000).all()
    timestamps = (days.astype(np.int64)*45+bars)*10000 + tickers
    assert (np.diff(timestamps) > 0).all(), "row order must be day, bar, symbol"
    assert np.array_equal(bars, x[:, 75])
    union = np.zeros(n, np.int32)
    for m in range(3):
        union |= ((bits >> (9+6*m)) & 63) + (((bits >> (27+m)) & 1)*64)
    assert np.array_equal(union, x[:, 76])
    assert np.array_equal(union & 63, bits & 63)
    for i in range(0, n, 25000):
        assert np.isfinite(x[i:i+25000]).all()
    del timestamps, union
    pred = np.load(build / "pred.npy", mmap_mode="r")
    state = np.load(root.parent / "round27/build/state.npy", mmap_mode="r")
    assert state.shape == (len(dates), 45, 5, 12)
    report = dict(ok=True, smoke=smoke, first=coverage["start"], last=coverage["last"],
                  days=coverage["days"], rows=n, fit=folds(dates, cuts, days, pred, cols),
                  notes=[
                      "从存量预测分、特征和市场观测重新计算每组条件的首个合格时点与同刻第一名，完全同分时取同一时点排在前面的代码序号。",
                      "每季度按人、按模式抽取原始五分钟线，只读信号及更早时段，核对价格路径。七种模式均按各自的第一次事件核对。",
                      "按交易日历推算训练抽样、标签最晚日和测试区间，未重新拟合模型。股票池与行业分类仍使用原有历史资料。",
                      "全段事后筛选用过评价期收益，预测时点检查通过也不能视为未来表现保证。"],
                  models={})
    totals = Counter()
    for m, who in enumerate(models):
        sel = np.load(build / f"sel{m}.npy", mmap_mode="r")
        audit = pool(m, z, x, pred, state, cuts, sel, coverage)
        report["models"][who] = audit
        pack = {} if smoke else read(pub / (who+".json"))
        checked = {} if smoke else accounts(m, z, dates, cuts, sel, pack)
        audit["accounts"] = checked
        audit["walk"] = check_walk(m, dates, cuts, pack.get("accounts", {}))
        del pack
        totals.update(cells=audit["cells"], signals=audit["signals"], rawChecks=audit["rawChecks"]["total"],
                      accounts=len(checked), accountDays=sum(a["days"] for a in checked.values()),
                      nominations=sum(a["signals"] for a in checked.values()),
                      entries=sum(a["entries"] for a in checked.values()),
                      lost=sum(a["lost"] for a in checked.values()))
        print(who, audit["cells"], audit["signals"], audit["rawChecks"]["byMode"],
              len(checked), flush=True)
        del sel
    report["totals"] = dict(totals)
    dst = root / "tmpaudit32/verify32-smoke.json" if smoke else pub / "verify.json"
    dst.parent.mkdir(exist_ok=True)
    temp = dst.with_suffix(".pending")
    temp.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
                    encoding="utf-8")
    temp.replace(dst)
    print("R32 signals passed", dict(totals), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if sys.argv[1:] not in ([], ["--smoke"]):
        raise SystemExit("Usage: python -B verify32.py [--smoke]")
    main(bool(sys.argv[1:]))
