"""Rebuild calendar-week returns from daily closing equity, then resample paths.

Run python audit/stability.py from round14. To test a previous release
without writing anything, add --check ../round13/release.
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
INITIAL, TARGET = 100_000.0, 0.018
BLOCK, DRAWS, SEED = 4, 20_000, 11011


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def calendar(days):
    dates = [date.fromisoformat(d) for d in days]
    if not dates or dates != sorted(set(dates)) or any(d.weekday() >= 5 for d in dates):
        raise ValueError("days must be unique, sorted trading dates")
    monday = dates[0] - timedelta(days=dates[0].weekday())
    slots = [(d - monday).days // 7 for d in dates]
    fridays = [monday + timedelta(days=7 * w + 4) for w in range(slots[-1] + 1)]
    if len(fridays) <= 5:
        raise ValueError("Need more than five weeks")
    return slots, fridays


def weekly(key, daily, slots, reported):
    """Carry the last close through an entire exchange holiday week."""
    if len(daily) != len(slots) or len(reported) != slots[-1] + 1:
        raise ValueError(f"{key}: inconsistent daily or weekly length")
    closes = np.array([row[0] for row in daily], dtype=np.float64)
    actual = np.array([row[0] for row in reported], dtype=np.float64)
    if not np.isfinite(closes).all() or (closes <= 0).any() or not np.isfinite(actual).all():
        raise ValueError(f"{key}: invalid closing equity or weekly reference")
    ends = np.full(len(actual) + 1, np.nan)
    ends[0] = INITIAL
    for w, equity in zip(slots, closes):
        ends[1 + w] = equity
    for w in range(1, len(ends)):
        if np.isnan(ends[w]):
            ends[w] = ends[w - 1]
    returns = ends[1:] / ends[:-1] - 1
    # Each reported closing equity has been rounded to five decimal places.
    error = np.abs(returns - actual)
    limit = 5.001e-6 * (1 + np.abs(1 + actual)) / ends[:-1] + 1e-13
    failures = np.flatnonzero(error > limit)
    if failures.size:
        i = int(failures[0])
        raise ValueError(f"{key}, week {i + 1}: rebuilt {returns[i]} vs reported {actual[i]}")
    return returns, float(error.max())


def block_indices(n):
    # Draw the same consecutive weeks for every account, including flat weeks.
    rng = np.random.default_rng(SEED)
    count = (n + BLOCK - 1) // BLOCK
    starts = rng.integers(n, size=(DRAWS, count), dtype=np.int32)
    idx = (starts[:, :, None] + np.arange(BLOCK, dtype=np.int32)) % n
    return idx.reshape(DRAWS, -1)[:, :n]


def interval(series):
    return np.quantile(series, [0.025, 0.975]).tolist()


def analyze(folder):
    report = read(folder / "report.json")
    days = report["days"]
    slots, fridays = calendar(days)
    years = np.array([d.year for d in fridays])
    idx = block_indices(len(years))
    result = {}
    for model, item in report["models"].items():
        paths = item["accounts"]
        if "prior" not in paths:
            raise ValueError(f"{model}: no prior account")
        prior = f"{model}-prior"
        for name in ["prior"] + sorted(set(paths) - {"prior"}):
            key = f"{model}-{name}"
            daily = read(folder / f"{key}.json")["daily"]
            wr, err = weekly(key, daily, slots, paths[name]["weekly"])
            draws = wr[idx].mean(axis=1)
            if name == "prior":
                base, paired = wr, draws
            result[key] = dict(
                weeks=len(wr), ret=float(wr.mean()), worst=float(wr.min()),
                worstFriday=fridays[int(wr.argmin())].isoformat(),
                minusFive=float(np.sort(wr)[:-5].mean()),
                annual={str(y): float(wr[years == y].mean()) for y in np.unique(years)},
                hitRate=float((draws >= TARGET).mean()), ci95=interval(draws),
                prior=prior, delta=float((wr - base).mean()), delta95=interval(draws - paired),
                maxWeeklyError=err)
    if not result:
        raise ValueError("No accounts")
    meta = dict(
        start=days[0], end=days[-1], days=len(days), initial=INITIAL, weeks=len(fridays),
        annualWeeks={str(y): int((years == y).sum()) for y in np.unique(years)},
        closedWeeks=len(fridays) - len(set(slots)), seed=SEED, draws=DRAWS,
        blockWeeks=BLOCK, target=TARGET,
        method="周一至周日按周五归年，整周休市收益为零。以日末权益独立复算，收益及差值均为小数。",
        returns="ret 和 annual 为周收益算术均值。worst 为最差单周收益。minusFive 剔除全期收益最高的五周后按剩余周数平均。",
        intervals="各账户共用首尾循环的四周区块，有放回抽取。ci95 为周均值的 95% 百分位区间，delta95 为与同系统 prior 同周配对均值差的 95% 百分位区间，未校正多重比较。",
        caution="hitRate 仅指重采样后周均收益达到 1.8% 的比例，未加回撤条件，不能解释为未来达标概率。重采样不重新训练或选参。")
    return dict(meta=meta, accounts=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, metavar="RELEASE",
                        help="Validate a release without saving any files")
    args = parser.parse_args()
    result = analyze(args.check or HERE.parent / "release")
    rows = result["accounts"]
    if args.check is None:
        (HERE / "stability.json").write_text(
            json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
            encoding="utf-8")
    print("accounts", len(rows), "weeks", result["meta"]["weeks"], "max weekly error",
          max(a["maxWeeklyError"] for a in rows.values()))


if __name__ == "__main__":
    main()
