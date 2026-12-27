"""Deterministic cross-sectional rank ridge, fitted separately on two vintages.

From round18 run python -B ridge18.py with STOCKDATA pointing at the original
market data directory. Add --clean to score only a new local clean/ snapshot
and append its training summary to the existing base/fix report.
The only feature selection is the fixed list below.
Dates and row identities locate observations but never enter the regression.
"""
import argparse
import os
import sys
from pathlib import Path
import json

for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[var] = "1"
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
WORK = HERE.parent
NAMES = ["open", "pm", "carry"]
CLIP = np.array([.08, .10, .15])
ALPHA = .20
WINDOW, EMBARGO, FLOOR = 500, 7, 25
# Do not rank identical opening measures multiple times. Exclude identifiers,
# coverage-age variables, explicit shortlist positions and market-wide columns.
USE = {
    "bar": """gap ret move away bounce fade r3 r5 r10 r20 prior risk20 limit hit
        sealed5 hit5 last activity amt avg5 expansion proximity range_ barpos
        rel5 rel20 prevDay dist5 dist20 vel""".split(),
    "memory": """gap_prev gap_mean5 gap_mean20 gap_positive20 gap_std20
        open_close_mean5 open_close_mean20 gap_signed_day20 open_0935_mean20
        open_0945_mean20 0945_close_mean20 1430_close_mean20 cash_share_0945_mean20
        cash_share_last30_mean20 open_vwap5_mean20 gap_after_strong60
        open_0945_after_strong60 open_0945_if_gap_up60 gap_after_tail_rally60
        gap_after_limit60 signed_run10""".split(),
    "capital": """floatLog floatChange20 openTurn openTurn5x openTurn20x
        openTurnPct20 openShare5 openCashPrev turnPrev turnAvg5 turnAvg20
        turnBurst5 turnAccel turnCV20 signedTurn5 cashUp20 hotCash5 firstAge20
        firstTouch20 firstOpen20 firstOne20 firstSeal20 firstTurn20
        yesterdayStreak maxStreak20 keepSeal20 hitClosure20""".split(),
    "peer": """industry_ret_pct industry_open_move_pct industry_cash_pct
        industry_cash_lift_pct industry_cash_share industry_cash_share_shift
        other_weighted_ret other_ret_std other_strong_cash_frac other_cash_hhi
        recent_leader_move recent_leader_hold fresh_leader_cash_frac
        linked_similarity linked_ret_gap linked_open_move linked_strong_frac
        linked_vwap_support linked_cash_ret linked_outside_move linked_ret_std
        linked_cash_pct linked_cash_lift""".split(),
    "sector": """secN secBreadth secRet secStrong secCash20 secBreadthPrev
        secRet5 secMove secVWAP secBreadthDelta secUpOpen""".split(),
    "core": """sector3 breadth amount avg_amount stock_edge vs_low vs_vwap
        leader3 core_amount leader_ret core_ret leader_vwap core_vwap
        leader_hold core_hold both_broken""".split(),
}


def calendar():
    data = pd.read_parquet(Path(os.environ["STOCKDATA"]) / "trade_calendar.parquet",
                           columns=["date", "is_trading_day"])
    ds = pd.DatetimeIndex(data.date[data.is_trading_day & data.date.between("2022-01-01", "2026-12-25")])
    assert ds.is_unique and ds.is_monotonic_increasing
    bounds = ds.searchsorted(pd.date_range("2023-01-01", "2027-01-01", freq="QS"))
    assert len(bounds) == 17 and ds[bounds[0]].strftime("%Y-%m-%d") == "2023-01-03"
    assert ds[-1].strftime("%Y-%m-%d") == "2026-12-25" and bounds[-1] == len(ds)
    return ds.strftime("%Y-%m-%d").tolist(), bounds


def load(snap):
    root = {"base": WORK, "fix": WORK / "round17", "clean": HERE / "clean"}[snap]
    raw = root / ("round7/build" if snap == "base" else "build")
    meta = json.loads((raw / "names.json").read_text(encoding="utf-8-sig"))
    ids = np.memmap(raw / "ids.i32", mode="r", dtype="i4").reshape(-1, 4)
    assert len(ids) == meta["rows"]
    rows = np.flatnonzero(ids[:, 1] == 0)
    days, _, stock, _ = ids[rows].T
    assert (np.diff(days) >= 0).all() and (stock >= 0).all()
    keys = (days.astype(np.int64) << 32) + stock
    assert (np.diff(keys) > 0).all()
    del ids
    out = np.empty((len(rows), sum(map(len, USE.values()))), dtype=np.float32)
    offset = 0
    for group, selected in USE.items():
        index = rows
        if group == "bar":
            columns = meta["features"]
            data = np.memmap(raw / "input.f32", mode="r", dtype="f4").reshape(-1, len(columns))
            assert len(data) == meta["rows"]
        else:
            version = {"memory": 8, "capital": 9, "peer": 9, "sector": 16, "core": 16}[group]
            with np.load(root / f"round{version}/build/{group}.npz") as z:
                columns, data, ix = z["names"].tolist(), z["x"], z["rows"]
            assert data.shape == (len(ix), len(columns))
            if group == "memory":
                assert (np.diff(ix) > 0).all()
                index = np.searchsorted(ix, rows)
                np.testing.assert_array_equal(ix[index], rows)
                archive = np.load(root / "round8/build/outcomes.npy", mmap_mode="r")
                assert archive.shape == (len(ix), 2, 4)
                labels = archive[index].copy()
                del archive
            else:
                np.testing.assert_array_equal(ix, rows)
                index = np.arange(len(rows))
        assert all(columns.count(name) == 1 for name in selected)
        col = [columns.index(name) for name in selected]
        out[:, offset:offset+len(col)] = data[np.ix_(index, col)]
        offset += len(col)
        del data
    assert not np.isinf(out).any() and not np.isinf(labels).any()
    assert np.nanmax(np.abs(labels)) <= .25
    return rows, days, keys, out, labels


def ranks(x):
    """Midpoint of each empirical rank interval. Missing = zero after centering."""
    n = np.isfinite(x).sum(axis=0)
    r = pd.DataFrame(x).rank(method="average").to_numpy()
    z = ((r-.5) / np.maximum(n, 1) - .5) * np.sqrt(12.)
    z[np.isnan(z)] = 0.
    return z


def transform(x, days, length):
    bounds = np.searchsorted(days, np.arange(length+1))
    for t, (a, b) in enumerate(zip(bounds[:-1], bounds[1:])):
        if a == b:
            continue
        values = x[a:b]
        z = ranks(values)
        assert np.abs(z.mean(0)).max() < 1e-10
        if t % 97 == 0:
            # Permuting the rows cannot affect ties or create ticker preferences.
            np.testing.assert_array_equal(ranks(values[::-1])[::-1], z)
        values[:] = z
    assert np.isfinite(x).all()


def fit(x, days, labels):
    """Input is physically restricted to matured training dates."""
    valid = np.isfinite(labels).all((1, 2))
    d = days[valid]
    y = labels[valid].mean(1, dtype=np.float64)
    y = np.column_stack((y[:, 0], y[:, 1], y[:, 2:].mean(1)))
    y = np.clip(y, -CLIP, CLIP)
    count = np.bincount(d)
    for i in range(y.shape[1]):
        y[:, i] -= np.bincount(d, weights=y[:, i])[d] / count[d]
    weights = 1. / np.maximum(FLOOR, count[d])
    weights /= weights.sum()
    # All columns use the same fixed, normalized penalty. No intercept is needed
    # for within-session ranking. Accumulate in blocks to bound the working set.
    gram = ALPHA * np.eye(x.shape[1])
    rhs = np.zeros((x.shape[1], 3))
    indices = np.flatnonzero(valid)
    for first in range(0, len(d), 8192):
        s = slice(first, first+8192)
        w = np.sqrt(weights[s, None])
        a = x[indices[s]] * w
        gram += a.T @ a
        rhs += a.T @ (y[s] * w)
    coef = np.linalg.solve(gram, rhs)
    assert np.max(np.abs(gram @ coef - rhs)) < 1e-10
    return coef, d


def train(snap, dates, qs):
    rows, d, keys, x, labels = load(snap)
    assert d.min() >= 0 and d.max() == len(dates)-1
    assert not np.isfinite(labels[d+EMBARGO >= len(dates)]).any()
    transform(x, d, len(dates))
    pred = np.full((len(rows), 3), np.nan, dtype="f4")
    training = []
    for first, end in zip(qs[:-1], qs[1:]):
        left, cutoff, a, b = np.searchsorted(d, [max(0, first-WINDOW), first-EMBARGO, first, end])
        tr = slice(left, cutoff)
        coef, used = fit(x[tr], d[tr], labels[tr])
        assert used[0] >= first-WINDOW and used[-1]+EMBARGO < first
        pred[a:b] = x[a:b].astype(float) @ coef
        training.append(dict(first=dates[used[0]], last=dates[used[-1]], lastOutcome=dates[used[-1]+EMBARGO],
            start=dates[first], end=dates[end-1], samples=len(used), trainDays=len(np.unique(used)),
            omitted=int(cutoff-left-len(used)), test=int(b-a)))
        print(snap, dates[first], len(used), b-a, flush=True)
    scored = d >= qs[0]
    assert np.isfinite(pred[scored]).all() and np.isnan(pred[~scored]).all()
    assert sum(t["test"] for t in training) == int(scored.sum())
    np.savez(HERE / f"build/ridge-{snap}.npz", rows=rows, x=pred)
    summary = dict(rows=len(rows), complete=int(np.isfinite(labels).all((1, 2)).sum()),
                   scored=int(scored.sum()), training=training)
    return keys, labels, pred, summary


def compare(base, fix, qs):
    # All diagnostics are computed after both streams have been scored.
    keys, i, j = np.intersect1d(base[0], fix[0], assume_unique=True, return_indices=True)
    np.testing.assert_array_equal(base[1][i], fix[1][j])
    days = keys >> 32
    summary = dict(common=len(keys), onlyBase=len(base[0])-len(keys), onlyFix=len(fix[0])-len(keys),
                   identicalLabels=True)
    for year, start in (("since2023", qs[0]), ("since2024", qs[4])):
        mask = days >= start
        a, b = base[2][i[mask]], fix[2][j[mask]]
        where = np.searchsorted(days[mask], np.arange(start, qs[-1]+1))
        changes, corr = [], []
        for s, e in zip(where[:-1], where[1:]):
            if e-s < 2:
                continue
            u, v = ranks(a[s:e]), ranks(b[s:e])
            denom = np.linalg.norm(u, axis=0)*np.linalg.norm(v, axis=0)
            corr.append(np.divide((u*v).sum(0), denom, out=np.full(3, np.nan), where=denom > 0))
            # A tie for first in either sample is not a unique first-place change.
            top = a[s:e] == a[s:e].max(0)
            other = b[s:e] == b[s:e].max(0)
            changes.append(~(top & other).any(0))
        summary[year] = dict(common=int(mask.sum()), days=len(changes),
            noSharedTop=np.sum(changes, axis=0).tolist(),
            rankCorr=np.nanmean(corr, axis=0).tolist(),
            meanAbsChange=np.abs(a.astype(float)-b).mean(axis=0).tolist())
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--clean", action="store_true", help="Only train on clean/ using its own features and labels")
    args = cli.parse_args()
    dates, qs = calendar()
    output = HERE / "release/ridge.json"
    if args.clean:
        report = json.loads(output.read_text(encoding="utf-8-sig"))
        assert report["names"] == NAMES and report["features"] == USE
        assert report["clip"] == CLIP.tolist() and report["alpha"] == ALPHA
        assert (report["window"], report["floor"], report["embargo"]) == (WINDOW, FLOOR, EMBARGO)
        report["clean"] = train("clean", dates, qs)[3]
        output.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False,
            separators=(",", ":")), encoding="utf-8")
        return
    base = train("base", dates, qs)
    fix = train("fix", dates, qs)
    sensitivity = compare(base, fix, qs)
    report = dict(names=NAMES, columns=sum(map(len, USE.values())), features=USE,
        alpha=ALPHA, floor=FLOOR, window=WINDOW, embargo=EMBARGO, clip=CLIP.tolist(),
        base=base[3], fix=fix[3], sensitivity=sensitivity,
        score="仅比较同日 09:35 候选，越高越好。预测值为相对同日均值的净表现分数，以小数表示。不能直接解释为可实现收益。2022 年仅预热，输出为空。",
        labels="沿用第八轮七万元名义本金的净损益标签，正常与买卖均晚一根各半。open 和 pm 分别从次日 09:30、14:30 开始卖出，carry 等权平均 T+2 和 T+4 的 14:30。未买到为零，八项任一未完成则不训练。原始标签已限在正负25%，组合后三列分别缩尾至正负8%、10%、15%，再减同日可用样本均值。",
        method="各版历史分别滚动拟合。按当日全部首根候选逐列取秩，相同值取平均名次。名次减去0.5后除以有效数，再减0.5并乘根号12。缺失记中位分数零。不用代码、股票名称、上市状态或行业编号。最小化归一化加权平方误差加0.20倍系数平方和，无截距、无抽样。训练行权重为一除以当日成熟样本数与25的较大值。季度首日 t 只用 t−500 至 t−8 的观测，标签最晚至 t−1。",
        comparison="按交易日与股票索引对齐，核对八项标签含缺失完全一致。只比较双方均出现的股票。days 为至少两只共同股票的日期数，rankCorr 为日内秩相关的等权均值，忽略常量列。noSharedTop 为最高分集合没有交集的天数，meanAbsChange 为共同候选得分绝对差的逐行平均。未计入独有候选和后续交易约束。")
    output.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False,
        separators=(",", ":")), encoding="utf-8")
    print(sensitivity)


if __name__ == "__main__":
    main()
