"""Check R15 weekly paths and paired circular block bootstrap estimates.

Run python audit/stability.py to write audit/stability.json.
Use --check14 ../round14/release for a read-only test pairing R14 accounts
with the matching R14 solo run. No strategy, optimization or market imports.
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
INITIAL, TARGET, LIMIT = 100_000., .018, -.04
BLOCK, DRAWS, SEED = 4, 20_000, 11011


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def calendar(days):
    dates = [date.fromisoformat(d) for d in days]
    if not dates or dates != sorted(set(dates)) or any(d.weekday() >= 5 for d in dates):
        raise ValueError("Expected unique ordered trading dates")
    monday = dates[0] - timedelta(days=dates[0].weekday())
    slots = [(d - monday).days // 7 for d in dates]
    fridays = [monday + timedelta(days=7 * w + 4) for w in range(slots[-1] + 1)]
    if len(fridays) <= 5:
        raise ValueError("Need more than five weeks")
    return slots, fridays


def checked(key, account, slots):
    """Check both weekly tables against summaries, including compound return."""
    table = np.asarray(account["weekly"], dtype=np.float64)
    if table.shape != (slots[-1] + 1, 2) or not np.isfinite(table).all():
        raise ValueError(f"{key}: invalid [return, drawdown] table")
    wr, dd = table.T
    if (wr <= -1).any() or (dd > 1e-12).any() or (dd < -1).any():
        raise ValueError(f"{key}: out-of-range weekly record")
    holiday = np.bincount(slots) == 0
    if np.any(table[holiday] != 0):
        raise ValueError(f"{key}: nonzero week without trading dates")
    summary = dict(weeks=len(wr), ret=wr.mean(), dd=dd.mean(), worst=dd.min(),
                   total=np.prod(1. + wr) - 1., hits=(wr >= TARGET).sum(),
                   breaches=(dd < LIMIT).sum())
    for field, value in summary.items():
        if field in account["stats"] or field in ("ret", "dd", "total"):
            expected = account["stats"][field]
            if not np.isclose(expected, value, rtol=1e-10, atol=1e-10):
                raise ValueError(f"{key}: {field} rebuilt {value} vs {expected}")
    return wr, dd


def reconcile(key, daily, slots, wr, dd):
    """Use closing equity and running weekly drawdown in the daily archive."""
    if len(daily) != len(slots):
        raise ValueError(f"{key}: inconsistent daily calendar")
    ends = np.full(len(wr) + 1, np.nan)
    ends[0] = INITIAL
    risk = np.zeros_like(dd)
    for week, row in zip(slots, daily, strict=True):
        equity, running = float(row[0]), float(row[2])
        if not 0 < equity < np.inf or not -1 <= running <= risk[week] + 1e-12:
            raise ValueError(f"{key}, week {week + 1}: invalid equity or running drawdown")
        ends[week + 1] = equity
        risk[week] = min(risk[week], running)
    for i in range(1, len(ends)):
        if np.isnan(ends[i]):
            ends[i] = ends[i - 1]
    rebuilt = ends[1:] / ends[:-1] - 1.
    err, riskerr = np.abs(rebuilt - wr), np.abs(risk - dd)
    # Daily equities are archived to five decimals. Allow both rounded endpoints.
    limit = 5.001e-6 * (1 + np.abs(1 + wr)) / ends[:-1] + 1e-13
    failures = np.flatnonzero((err > limit) | (riskerr > 1e-12))
    if failures.size:
        i = int(failures[0])
        raise ValueError(f"{key}, week {i+1}: rebuilt {(rebuilt[i],risk[i])} vs {(wr[i],dd[i])}")
    return float(err.max()), float(riskerr.max())


def block_indices(n):
    rng = np.random.default_rng(SEED)
    count = (n + BLOCK - 1) // BLOCK
    starts = rng.integers(n, size=(DRAWS, count), dtype=np.int32)
    idx = (starts[:, :, None] + np.arange(BLOCK, dtype=np.int32)) % n
    return idx.reshape(DRAWS, -1)[:, :n]


def interval(draws):
    return np.quantile(draws, [.025, .975]).tolist()


def annual(series, years):
    return {str(y): float(series[years == y].mean()) for y in np.unique(years)}


def describe(wr, dd, idx, years, fridays):
    ret_draws = wr[idx].mean(axis=1)
    risk_draws = dd[idx].mean(axis=1)
    hit, safe = ret_draws >= TARGET, risk_draws >= LIMIT
    return dict(weeks=len(wr), ret=float(wr.mean()), dd=float(dd.mean()),
                worst=float(wr.min()), worstFriday=fridays[int(wr.argmin())].isoformat(),
                worstDD=float(dd.min()), minusFive=float(np.sort(wr)[:-5].mean()),
                annual=annual(wr, years), annualDD=annual(dd, years),
                hits=int((wr >= TARGET).sum()), breaches=int((dd < LIMIT).sum()),
                met=bool(wr.mean() >= TARGET and dd.mean() >= LIMIT),
                hitRate=float(hit.mean()), ddRate=float(safe.mean()),
                jointRate=float((hit & safe).mean()), ci95=interval(ret_draws),
                dd95=interval(risk_draws))


def analyze(folder, check14=False):
    report = read(folder / "report.json")
    days = report["days"]
    slots, fridays = calendar(days)
    years = np.array([d.year for d in fridays])
    idx = block_indices(len(years))
    result = {}
    for model, item in report["models"].items():
        for name, account in item["accounts"].items():
            key = f"{model}-{name}"
            base = account["solo" if check14 else "base"]
            wr, dd = checked(key, account, slots)
            ref, refdd = checked(key + "/base", base, slots)
            daily = read(folder / f"{key}.json")["daily"]
            err, riskerr = reconcile(key, daily, slots, wr, dd)
            # Pair full precision returns after validating the rounded daily archive.
            # Subtract each week first so identical paths give exactly zero.
            diff, riskdiff = wr - ref, dd - refdd
            paired = diff[idx].mean(axis=1)
            result[key] = dict(
                **describe(wr, dd, idx, years, fridays),
                base=describe(ref, refdd, idx, years, fridays),
                delta=float(diff.mean()), delta95=interval(paired),
                positiveRate=float((paired > 0).mean()), annualDelta=annual(diff, years),
                deltaDD=float(riskdiff.mean()), deltaDD95=interval(riskdiff[idx].mean(axis=1)),
                maxWeeklyError=err, maxDDError=riskerr)
    if not result:
        raise ValueError("No accounts")
    meta = dict(
        start=days[0], end=days[-1], days=len(days), initial=INITIAL, weeks=len(fridays),
        annualWeeks={str(y): int((years == y).sum()) for y in np.unique(years)},
        closedWeeks=len(fridays) - len(set(slots)), seed=SEED, draws=DRAWS,
        blockWeeks=BLOCK, target=TARGET, ddLimit=LIMIT,
        method="按自然周的周五归年，整周休市的收益和回撤均为零。收益、回撤、差值及比例均用小数。先用日末权益复算收益，按每日记录的周内累计最大回撤核对周表，未独立重算盘中风险。对照仅核对周表与汇总。",
        returns="ret 和 annual 为周收益算术均值，dd 和 annualDD 为周内最大回撤均值。worst 为最低单周收益，worstDD 为最深单周回撤。minusFive 剔除全期收益最高的五周后平均。hits 统计单周收益至少1.8%的周数，breaches 统计周内回撤低于−4%的周数。met 要求全期两个均值同时达标。",
        pairing="base 为同一买入规则关闭提前减仓和退出后的账户，实际开仓可能随持仓和资金变化。delta 与 deltaDD 用本账户逐周减去对照后平均，正差表示改善。positiveRate 为抽样周均收益差严格大于零的比例。",
        intervals="各账户共用同一组完整精度周表索引，每次有放回抽取首尾循环的连续四周区块至原周数。ci95、dd95 分别为收益和回撤均值的95%百分位区间，delta95、deltaDD95 为配对均值差的区间。",
        caution="hitRate、ddRate、jointRate 分别为抽样周均收益至少1.8%、周均回撤不低于−4%、两者同时符合的比例。抽样比例不能解释为未来概率。未重新训练选参或校正多重比较。")
    return dict(meta=meta, accounts=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check14", type=Path, metavar="RELEASE",
                        help="Read-only R14 test using each solo variant as a stand-in")
    args = parser.parse_args()
    result = analyze(args.check14 or HERE.parent / "release", check14=args.check14 is not None)
    encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    rows = result["accounts"]
    if args.check14 is None:
        (HERE / "stability.json").write_text(encoded, encoding="utf-8")
    print("accounts", len(rows), "weeks", result["meta"]["weeks"], "max weekly error",
          max(row["maxWeeklyError"] for row in rows.values()), "max DD error",
          max(row["maxDDError"] for row in rows.values()))


if __name__ == "__main__":
    main()
