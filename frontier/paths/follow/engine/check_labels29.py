"""Read-only R25 first-event audit. No predictions, derived feature columns or labels as inputs."""
from pathlib import Path
import hashlib
import json
import os
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "round18/clean/cache"
SOURCE = HERE.parent / "round25/build/rows.npy"
OUTPUT = HERE / "release/labels_audit.json"
FIELDS = ["row", "firstAbove", "held", "rose", "weak", "repeat"]
LABELS = FIELDS[2:]


def inputs():
    # Independent, minimal equivalents of info19() and extra(), with the same calendar offset.
    cal = pd.read_parquet(Path(os.environ["STOCKDATA"]) / "trade_calendar.parquet",
                          columns=["date", "is_trading_day"], use_threads=False)
    dates = pd.DatetimeIndex(cal.date[cal.is_trading_day & cal.date.between("2021-09-01", "2026-12-25")])
    offset = dates.searchsorted("2022-01-01")
    with np.load(CACHE / "daily.npz") as d, np.load(CACHE / "features.npz") as f:
        high, up, down = d["hi"], f["up"], f["down"]
    assert high.shape == up.shape == down.shape and len(high) == len(dates)
    sessions = dates[offset:]
    stride = high.shape[1] * 48 * 6 * 4
    assert (CACHE / "bars-all.i32").stat().st_size == stride * len(sessions)
    return sessions, high[offset-1:-1], up[offset:], down[offset:], stride


def scalar(bars, k, resistance, ceiling, floor, count):
    """Second path for boundary cases. Accumulate strictly from the first observation."""
    first = next(t for t in range(k+1) if bars[t, 3] > resistance)
    above = 0
    current = int(bars[k, 3])
    for t in range(k+1, 48):
        o, h, l, c, v, a = map(int, bars[t])
        if not (0 < l <= o <= h and l <= c <= h and v > 0 and a > 0 and
                h <= ceiling+.1 and l >= floor-.1):
            return [first, -1, -1, -1, -1]
        above += c > resistance
    return [first, int(c > resistance and above >= (2*(47-k)+2)//3),
            int(1000*c >= 1015*current or (c >= ceiling-.1 and c > current)),
            int(1000*c <= 985*current or c <= resistance), int(count >= 9) if k <= 36 else -1]


def summary(matrix, clock):
    delay = clock - matrix[:, 1]
    stats = dict(count=len(delay), simultaneous=int((delay == 0).sum()), later=int((delay > 0).sum()),
                 delayHistogram=np.bincount(delay, minlength=45).tolist(),
                 badFuture=int((matrix[:, 2] == -1).sum()),
                 tooLateForRepeat=int(((matrix[:, 2] >= 0) & (clock > 36)).sum()),
                 overlapHeldWeak=int(((matrix[:, 2] == 1) & (matrix[:, 4] == 1)).sum()),
                 overlapHeldRise=int(((matrix[:, 2] == 1) & (matrix[:, 3] == 1)).sum()))
    for i, key in enumerate(LABELS, 2):
        col = matrix[:, i]
        stats[key] = dict(positive=int((col == 1).sum()), negative=int((col == 0).sum()),
                          unknown=int((col < 0).sum()))
    return stats


def main():
    ds, yesterday, limit, floor, stride = inputs()
    rows = np.load(SOURCE, mmap_mode="r")
    d, k, j, _ = rows.T
    n = yesterday.shape[1]
    assert d.min() >= 1 and d.max() < len(ds) and k.min() == 0 and k.max() == 44
    assert j.min() >= 0 and j.max() < n
    assert np.all(np.diff((d.astype("i8")*45+k)*n+j) > 0)
    keys = d.astype("i8")*n + j
    _, first, counts = np.unique(keys, return_index=True, return_counts=True)
    order = np.argsort(first)
    first, counts = first[order], counts[order]
    assert len(first) == 97554 and counts.sum() == len(rows)
    ids, slots, tickers = d[first], k[first], j[first]
    assert np.all(counts <= 45-slots)
    out = np.full((len(first), 6), -1, dtype="<i4", order="C")
    out[:, 0] = first
    cuts = np.searchsorted(ids, np.arange(len(ds)+1))
    checked = 0
    for day in np.flatnonzero(np.diff(cuts)):
        left, right = cuts[day:day+2]
        ix = slice(left, right)
        stocks = tickers[ix]
        clock = slots[ix]
        # Map a single read-only session at a time. Never save raw bars.
        tape = np.memmap(CACHE / "bars-all.i32", mode="r", dtype="<i4", shape=(n, 48, 6),
                         offset=int(day)*stride)
        o, h, l, c, vol, amount = (tape[stocks, :, q] for q in range(6))
        hi = limit[day, stocks]*100.
        lo = floor[day, stocks]*100.
        level = np.rint(yesterday[day, stocks].astype("f8")*100.)
        assert np.all(np.isfinite(level) & (level > 0))
        valid = ((l > 0) & (l <= np.minimum(o, c)) & (h >= np.maximum(o, c)) &
                 (vol > 0) & (amount > 0) & (h <= hi[:, None]+.1) & (l >= lo[:, None]-.1))
        future = np.arange(48)[None, :] > clock[:, None]
        over = c > level[:, None]
        row = np.arange(len(stocks))
        assert np.all(valid | future) and over[row, clock].all()
        assert np.all(c[row, clock] > o[row, clock])
        assert np.all((47-clock) == future.sum(1))
        original = c[row, clock].astype("i8")
        last = c[:, -1].astype("i8")
        labels = out[ix]
        labels[:, 1] = (over & ~future).argmax(1)
        assert (labels[:, 1] <= clock).all()
        labels[:, 2] = ((3*(over & future).sum(1) >= 2*(47-clock)) & (last > level))
        labels[:, 3] = (last*1000 >= original*1015) | ((last >= hi-.1) & (last > original))
        labels[:, 4] = (last*1000 <= original*985) | (last <= level)
        labels[:, 5] = np.where(clock <= 36, counts[ix] >= 9, -1)
        incomplete = (future & ~valid).any(1)
        labels[incomplete, 2:] = -1
        sample = (row == 0) | incomplete | np.isin(clock, [36, 37, 44]) | (last == level)
        sample |= (3*(over & future).sum(1) == 2*(47-clock)) | (last*1000 == original*1015)
        sample |= (last*1000 == original*985) | ((last >= hi-.1) & (last*1000 < original*1015))
        for t in np.flatnonzero(sample):
            test = scalar(tape[stocks[t]], int(clock[t]), int(level[t]), hi[t], lo[t], int(counts[left+t]))
            assert labels[t, 1:].tolist() == test
            checked += 1
        del tape
    assert out.flags.c_contiguous and out.dtype.str == "<i4"
    assert not ((out[:, 3] == 1) & (out[:, 4] == 1)).any()
    digest = hashlib.sha256(out.tobytes()).hexdigest()
    def part(mask):
        return summary(out[mask], slots[mask])
    years = ds.year.to_numpy()[ids]
    result = dict(sha256=digest, dtype=out.dtype.str, shape=list(out.shape), order="C", fields=FIELDS,
                  inputRows=len(rows), scalarChecks=checked, firstDate=ds[ids[0]].date().isoformat(),
                  lastDate=ds[ids[-1]].date().isoformat(), all=summary(out, slots),
                  test=part(years >= 2024), yearly={str(y): part(years == y) for y in np.unique(years)},
                  notes=["按原始行号升序，每股每日仅保留首次入池记录。firstAbove 是当日首次五分钟收盘严格高于昨高的下标，从零起算。",
                         "延迟分布第 0 项为首次突破即入池，第 i 项为再过 i 根才首次入池。午休不计根数。",
                         "后续无效时四个标签均未知。复现统计当日含首行共至少九行，首行晚于下标 36 时不评估。站稳与转弱可能同时成立。",
                         "标签只用于事后核验。未保存原始行情、标签矩阵或个股明细。"])
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf8")
    print(digest, checked, result["all"]["count"], result["all"]["later"], flush=True)


if __name__ == "__main__":
    main()
