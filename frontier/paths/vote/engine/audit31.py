"""Independent funding, security-level attribution and concentration checks.

python -B audit31.py          reads R31 release and writes release/audit.json
python -B audit31.py --smoke  reads R30 release and writes build/audit31-smoke.json

Needs the local R18/R25 archive and STOCKDATA used for R30.  Only the supplied
orders and plans are audited.  No selection or training code is imported.
"""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "round30"
sys.path.insert(0, str(PRIOR))
from audit30 import (MODELS, METRICS, SUMS, REFERENCE, ledger, np, verify, fingerprint,
                     cross_foot, smoke_errors)


def original(now, before):
    for key in REFERENCE:
        assert now[key] == before[key], ("R30 reference changed", key)
    return fingerprint(now)


def attribution(a, s, codes, result):
    """Account for every mark and fill in the week when its cash or value changed.

    Each per-code P/L is the change in market value plus signed trade cash, net
    of fees. Never assign an entire position's result to its disposal week.
    Weekly normalization includes full-closure weeks with zero P/L.
    """
    check = ledger.Compare()
    daily = np.asarray(a["daily"], dtype=float)
    weekly = np.asarray(a["weekly"], dtype=float)
    fills = np.asarray(a["orders"], dtype=float).reshape(-1, 21)
    n = len(daily)
    w = s.weeks[s.first:s.end]
    assert len(w) == n and w[0] == 0 and w[-1] == 155
    day = fills[:, 0].astype(int) - s.first
    equity = daily[:, 0]
    assert np.all(equity > 0)
    start_value = np.r_[100000., equity[:-1]]
    new_week = np.r_[True, np.diff(w) != 0]
    base = np.ones(156)
    base[w[new_week]] = start_value[new_week]
    code_ids = np.unique(fills[:, 2].astype(int))
    size = len(code_ids)
    tickers = [str(codes[int(code)]) for code in code_ids]
    assert len(set(tickers)) == size
    fill_j = np.searchsorted(code_ids, fills[:, 2].astype(int))
    market_value = np.zeros((n, size))
    held_day, slot = np.nonzero(daily[:, 11::3] >= 0)
    j = daily[held_day, 11 + 3*slot].astype(int)
    jc = np.searchsorted(code_ids, j)
    assert np.array_equal(code_ids[jc], j)
    assert np.all(daily[held_day, 13 + 3*slot] > 0)
    market_value[held_day, jc] = daily[held_day, 13 + 3*slot]
    check.check("closingNames", (market_value > 0).sum(1), daily[:, 3], 0)
    check.check("closingMV", market_value.sum(1), equity - daily[:, 1], 1.e-7)
    weights = market_value / equity[:, None]
    assert np.all((weights >= 0) & (weights <= 1 + 1.e-11))
    # First split gross mark-to-market and fees by stock. Cumulative net flows
    # must also equal all signed trade cash plus the terminal open inventory.
    net_flow = (2*fills[:, 3]-1)*fills[:, 5]*fills[:, 6]-fills[:, 7]
    pnl = market_value.copy()
    pnl[1:] -= market_value[:-1]
    np.add.at(pnl, (day, fill_j), net_flow)
    check.check("codeDayNet", pnl.sum(1), equity - start_value, 1.e-7)
    check.check("codeTerminal", pnl.sum(0),
                market_value[-1] + np.bincount(fill_j, weights=net_flow, minlength=size),
                1.e-7)
    weekly_code = np.zeros((156, size))
    np.add.at(weekly_code, w, pnl)
    weekly_code /= base[:, None]
    check.check("codeWeekNet", weekly_code.sum(1), weekly[:, 0], 1.e-11)
    # Reconstruct overnight contributions by carried position at the next open.
    # Missing open marks imply zero overnight *allocation*, not zero daily P/L.
    carried = held_day < n - 1
    i = held_day[carried]
    sec = j[carried]
    d = s.first + i + 1
    raw = s.tape[d, sec, 0]
    op, hi, lo, cl, vol, cash = raw.T
    valid = ((vol > 0) & (cash > 0) & (lo > 0) & (lo <= op) & (lo <= cl) &
             (hi >= op) & (hi >= cl) & (hi <= s.up[d, sec]*100+.1) &
             (lo >= s.down[d, sec]*100-.1))
    adjusted = daily[i, 12 + 3*slot[carried]] * s.ratio[d, sec]
    bridge = np.where(valid, adjusted*op/100 - market_value[i, jc[carried]], 0.)
    overnight = np.bincount(w[i+1], weights=bridge, minlength=156) / base
    fees = np.bincount(w[day], weights=-fills[:, 7], minlength=156) / base
    session = weekly_code.sum(1) - fees - overnight
    split = np.column_stack((overnight, session, fees))
    existing = result["gapLedger"]
    check.check("allComponents", split.mean(0),
                [existing[k] for k in ("overnight", "session", "cost")], 1.e-11)
    check.check("lastComponents", split[-52:].mean(0), existing["recent52"], 1.e-11)
    assert len(i) == existing["nights"]
    assert int((~valid).sum()) == existing["unpriced"]
    bought = fills[:, 3] == 0
    buys = np.zeros((156, size), dtype=np.int64)
    np.add.at(buys, (w[day[bought]], fill_j[bought]), 1)
    mark_counts = np.zeros((156, size), dtype=np.int64)
    np.add.at(mark_counts, w, market_value > 0)
    turn = np.zeros_like(mark_counts)
    np.add.at(turn, (w[day], fill_j), 1)

    def period(lo_week, hi_week):
        span = slice(lo_week, hi_week)
        lo, hi = np.searchsorted(w, [lo_week, hi_week])
        assert lo < hi
        ret, dd = weekly[span].mean(0)
        total = equity[hi-1]/start_value[lo] - 1
        check.check("periodCompounding", total, np.prod(1+weekly[span, 0])-1, 1.e-9)
        parts = weekly_code[span].mean(0)
        check.check("periodCodes", parts.sum(), ret, 1.e-11)
        check.check("periodComponents", split[span].mean(0).sum(), ret, 1.e-11)
        active = (mark_counts[span] + turn[span]) > 0
        any_days = active.any(axis=0)
        assert (parts[~any_days] == 0).all()
        # Positive contributions are per *code* after netting its gains and
        # losses in this window, not a selection of the best closed trades.
        profitable = np.flatnonzero(parts > 0)
        ordered = sorted(profitable, key=lambda x: (-parts[x], tickers[x]))
        top = [[tickers[x], float(parts[x])] for x in ordered[:3]]
        top_three = sum((item[1] for item in top), 0.)
        positive = float(parts[profitable].sum())
        negative = float(parts[parts < 0].sum())
        check.check("signedCodes", positive+negative, ret, 1.e-11)
        top_share = min(1., top_three/positive) if positive else None
        exposure = weights[lo:hi].sum(axis=0)
        daily_weight = weights[lo:hi].sum(1)
        hhi = None
        if exposure.sum() > 0:
            normalized = exposure/exposure.sum()
            hhi = float(normalized @ normalized)
            assert 1/np.count_nonzero(exposure) - 1.e-12 <= hhi <= 1 + 1.e-12
        count = buys[span].sum(0)
        assert int(count.sum()) == int((daily[lo:hi, 5] == 1).sum())
        return dict(weekStart=lo_week+1, weekEnd=hi_week, first=s.dates[lo],
                    last=s.dates[hi-1], startEquity=float(start_value[lo]),
                    endEquity=float(equity[hi-1]), ret=float(ret), dd=float(dd),
                    worst=float(weekly[span, 1].min()), total=float(total),
                    overnight=float(overnight[span].mean()), session=float(session[span].mean()),
                    cost=float(fees[span].mean()), entries=int(count.sum()),
                    codes=int(any_days.sum()), boughtCodes=int((count>0).sum()),
                    activeWeeks=int(active.any(axis=1).sum()),
                    peakClose=float(daily_weight.max()), peakSingle=float(weights[lo:hi].max(initial=0.)),
                    meanExposure=float(daily_weight.mean()), hhi=hhi,
                    positive=positive, negative=negative, topThree=top_three,
                    topThreeShare=top_share, topCodes=top)

    segments = [period(i, i+52) for i in (0, 52, 104)]
    overall = period(0, 156)
    for key in ("ret", "dd", "overnight", "session", "cost"):
        check.check("stitchedMeans", np.mean([p[key] for p in segments]), overall[key], 1.e-11)
    check.check("stitchedTotal", np.prod([1 + p["total"] for p in segments])-1,
                result["total"], 1.e-9)
    check.check("peakClose", overall["peakClose"], a["stats"]["maxClose"], 1.e-10)
    check.check("averageExposure", overall["meanExposure"], a["stats"]["exposure"], 1.e-10)
    assert overall["entries"] == result["entries"] == sum(p["entries"] for p in segments)
    assert overall["codes"] == size
    result.update(allWeeks=overall, segments=segments)
    result["maxError"].update(check.errors)


def main(smoke=False):
    src = PRIOR / "release" if smoke else ROOT / "release"
    dst = ROOT / ("build/audit31-smoke.json" if smoke else "release/audit.json")
    s = ledger.raw()
    from common18 import codes
    s.bars = lru_cache(maxsize=4096)(lambda d,j: s.tape[d,j].tolist())
    rows = np.load(ledger.INPUT / "rows.npy", mmap_mode="r")
    report = dict(ok=True, smoke=smoke, first=s.dates[0], last=s.dates[-1],
                  days=len(s.dates), weeks=156, models={}, scenarioFields=METRICS,
                  referenceFields=REFERENCE, notes=[
                      "给定已选信号、预算与原定卖点，用第 26、29、30 轮独立账本重放常规成交情境。其余情境检查指标范围和回撤关系。未重新训练、选股。",
                      "每周用期初权益作分母，含休市周。每股每天的净贡献等于持仓市值变动加卖出所得、减买入支出和费用，再除以周初权益。跨段持仓按发生日期拆分。",
                      "隔夜按前一日收盘持仓到下一个交易日首根开盘的复权市值变化计算。无有效开盘报价时暂估隔夜变动为零，实际变动归入日内。",
                      "连续三个 52 周区间不重置资金。区间首末日期为首末实际交易日。净贡献为周均数，同一股票先合并区间内所有损益，再按正贡献降序取前三。",
                      "topThreeShare 以区间所有净贡献为正的股票贡献之和为分母。topCodes 每项为股票代码和周均净贡献。没有正值时占比留空。",
                      "codes 统计有收盘持仓或成交的不同代码。HHI 先将各股票每日收盘持仓占权益比相加，再除以所有股票权重总和，最后加总权重的平方。全期空仓时留空。",
                      "多个模拟账户可能重复持有同一笔交易，汇总计数表示复核工作量。"])
    total, largest = Counter(), Counter()
    for m, who in enumerate(MODELS):
        with np.load(ledger.INPUT / f"policy{m}.npz") as policy:
            s.pool = rows[policy["ix"], :3]
        pack = ledger.read(src / f"{who}.json")
        assert pack["days"] == s.dates
        accounts = pack["accounts"]
        ref = accounts["reference"]
        prev = ledger.read(PRIOR / "release" / f"{who}.json")["accounts"]["reference"]
        signature = original(ref, prev)
        ref_rows = np.asarray(ref["daily"])[:, 6]
        summary, worst, checked = Counter(), Counter(), {}
        for name, a in accounts.items():
            try:
                result = verify(a, s, codes, pack["symbols"])
                gap = cross_foot(a, s, ref_rows, result)
                attribution(a, s, codes, result)
            except Exception as exc:
                raise AssertionError((who, name, str(exc))) from exc
            checked[name] = result
            summary["accounts"] += 1
            for key in SUMS:
                summary[key] += result[key]
            for key in ("nights", "unpriced"):
                summary[key] += gap[key]
            for key, value in result["maxError"].items():
                worst[key] = max(worst[key], value)
                largest[key] = max(largest[key], value)
        if smoke:
            smoke_errors(ref, s, codes, pack["symbols"])
            prev["plan"][0][6] += 1
            try:
                original(ref, prev)
            except AssertionError:
                pass
            else:
                raise AssertionError("reference budget mutation passed")
            for key, col in (("weekly", 0), ("daily", 0), ("orders", 6)):
                old = ref[key][0][col]
                ref[key][0][col] += .01
                try:
                    attribution(ref, s, codes, checked["reference"].copy())
                except AssertionError:
                    pass
                else:
                    raise AssertionError(("attribution mutation passed", key, col))
                finally:
                    ref[key][0][col] = old
        total.update(summary)
        report["models"][who] = dict(totals=dict(summary), maxError=dict(worst),
                                     referenceSHA256=signature, accounts=checked)
        print(who, dict(summary), "max code week error", worst["codeWeekNet"], flush=True)
        s.bars.cache_clear()
        del pack, accounts
    report.update(totals=dict(total), maxError=dict(largest))
    encoded = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    dst.write_text(encoded, encoding="utf-8")
    print("R30 fixture passed" if smoke else "R31 ledger passed", dict(total), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if sys.argv[1:] not in ([], ["--smoke"]):
        raise SystemExit("Usage: python -B audit31.py [--smoke]")
    main(bool(sys.argv[1:]))
