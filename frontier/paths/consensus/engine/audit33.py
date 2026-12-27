"""Replay R33 selected signals, check settlement, and attribute weekly P/L by code.

Use python -B audit33.py after all three releases have been generated.
--smoke takes only the first two R31 accounts per person and writes to tmpaudit.
Input plans and nominations are not inferred from their eventual fills. No strategy
engine or fitted model is loaded. Only normal execution is independently replayed.
"""
from collections import Counter
from functools import lru_cache
from types import SimpleNamespace
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "round31"
sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(PRIOR))
from audit31 import MODELS, METRICS, SUMS, ledger, np, attribution
from audit30 import scenario_checks
from audit29 import matrix


def instructions(account, s):
    """Use only the nomination and the six execution columns of each plan."""
    n = s.end - s.first
    picks = matrix(account["selected"], n, 3, "selected")
    assert len(account["plan"]) == n
    plan = matrix([p[3:9] for p in account["plan"]], n, 6, "execution plan")
    daily = np.asarray(account["daily"], dtype=float)
    assert daily.shape == (n, 20) and np.isfinite(daily).all()
    valid = picks[:, 0] >= 0
    assert (picks[~valid, :2] == -1).all()
    keys = daily[:, 6].astype(np.int64)
    assert np.array_equal(keys, daily[:, 6])
    assert np.array_equal(keys >= 0, valid) and np.all(keys[~valid] == -1)
    assert np.array_equal(daily[:, 7], np.where(valid, picks[:, 0]+1, -1))
    wanted = np.column_stack((np.flatnonzero(valid)+s.first, picks[valid, :2]))
    key = keys[valid]
    assert np.all(key < len(s.pool))
    rows = s.pool[key]
    assert np.array_equal(rows[:, :3], wanted), "candidate date, time or ticker"
    if not s.smoke:
        assert all(len(p) == 12 for p in account["plan"])
        clocks = matrix([[p[9]] for p in account["plan"]], n, 1, "earliest bar")[:, 0]
        assert np.all((clocks[valid] >= 0) & (clocks[valid] <= picks[valid, 0])), "early nomination"
    params = np.zeros((s.end, 6), dtype=np.int64)
    params[s.first:] = plan
    due, rule, horizon, budget, cap, pause = params.T
    assert ((0 <= budget) & (budget <= 100)).all()
    assert ((0 <= cap) & (cap <= 3)).all() and (pause >= 0).all()
    cfg = SimpleNamespace(rule=rule, horizon=horizon, budget=budget, cap=cap, pause=pause)
    selected = np.full((s.end, 4), -1, dtype=np.int64)
    for i in np.flatnonzero(valid):
        d = int(i) + s.first
        k, j, exit_id = map(int, picks[i])
        assert 0 <= k <= 44 and 0 <= j < len(s.lot) and 0 <= exit_id < len(ledger.DUE)
        assert 0 <= rule[d] <= 16 and horizon[d] == 5
        assert budget[d] > 0 and cap[d] > 0 and pause[d] > 0
        assert due[d] == exit_id or (s.smoke and due[d] == 4), (s.dates[i], "committed sale")
        selected[d] = keys[i], k, j, ledger.DUE[exit_id]
    return cfg, selected, daily


def verify(account, s, codes, symbols):
    cfg, selected, normalized = instructions(account, s)
    for j in np.unique(selected[:, 2]):
        if j >= 0:
            rec = symbols[str(j)]
            assert str(rec[0]) == str(codes[j]), (j, rec)
    # The R26 audit replays every bar, including selling-day exposure and
    # deferred decisions. Input schedules are not inferred from order timestamps.
    result = ledger.replay({**account, "daily": normalized}, s, cfg, selected)
    weekly = np.asarray(account["weekly"], dtype=float)
    assert weekly.shape == (156, 2) and np.isfinite(weekly).all()
    orders = np.asarray(account["orders"], dtype=float).reshape(-1, 21)
    reviews = np.asarray(account["reviews"], dtype=float).reshape(-1, 15)
    buys = orders[orders[:, 3] == 0]
    sells = orders[orders[:, 3] == 1]
    assert np.all((buys[:, 1] >= 1) & (buys[:, 1] <= 45))
    assert np.all(sells[:, 0] > sells[:, 10])
    assert np.all(buys[:, 0] == buys[:, 10])
    assert np.all(reviews[:, 5] == reviews[:, 0]*48 + reviews[:, 1] + 1)
    assert np.all(reviews[:, 6] >= reviews[:, 5])
    assert np.array_equal(reviews[:, 6] > reviews[:, 5], reviews[:, 14] == 1)
    assert result["entries"] == len(buys) == (normalized[:, 5] == 1).sum()
    assert np.all(normalized[:, 1] >= -1e-7)
    assert result["signals"] == int((selected[:, 0] >= 0).sum())
    # A target budget sizes the order at the signal price. Report execution-price
    # overshoots separately: the subsequent bar may trade above that reservation.
    d, k, j = buys[:, :3].astype(int).T
    i = d - s.first
    assert np.all(normalized[i, 8] < cfg.cap[d])
    prev = np.maximum(0, i - 1)
    same_week = (i > 0) & (s.weeks[d] == s.weeks[d - 1])
    assert not np.any(same_week & (normalized[prev, 4] == 1)), "purchase during weekly block"
    fraction = np.minimum(.95, cfg.budget[d] / 100.)
    assert np.allclose(buys[:, 15], fraction, atol=1e-12, rtol=0)
    reserve = np.maximum(0., np.minimum(buys[:, 14] * fraction, normalized[i, 10] - 6.))
    ref = s.tape[d, j, k-1]
    ceiling = ref[:, 3] / 100. * 1.01 * (1.00031 + .001)
    lots = np.minimum(reserve / ceiling, ref[:, 4] * .01) // 100
    assert np.array_equal(lots * 100, buys[:, 4]), "requested quantity"
    assert np.all((buys[:, 5] <= buys[:, 4]) & (buys[:, 5] % 100 == 0))
    weight = buys[:, 5] * buys[:, 6] / buys[:, 14]
    excess = weight - fraction
    result["sizing"] = dict(overTarget=int((excess > 1e-10).sum()),
                            maxOver=float(excess.max(initial=0.)),
                            stoppedSignals=int((normalized[:, 5] == 3).sum()))
    # Cross-foot cash and ending equity using only the independently matched fills.
    check = ledger.Compare()
    cash = 100000. + np.sum(sells[:, 5]*sells[:, 6]) - np.sum(buys[:, 5]*buys[:, 6]) - orders[:, 7].sum()
    ending = cash + normalized[-1, 13::3].sum()
    check.check("cash", cash, normalized[-1, 1], 1e-6)
    check.check("equity", ending, normalized[-1, 0], 1e-6)
    check.check("dailyEquity", normalized[:, 1] + normalized[:, 13::3].sum(axis=1), normalized[:, 0], 1e-7)
    check.check("compounding", (1 + weekly[:, 0]).prod()-1., result["total"], 1e-9)
    check.check("fees", orders[:, 7].sum(), account["stats"]["fees"], 1e-7)
    count = int((sells[:, 9] == 2).sum())
    opened = len(buys) - count
    assert opened == int(normalized[-1, 3]) == account["stats"]["open"]
    scenario = [result["ret"], result["dd"], result["mdd"], result["total"], count,
                weekly[:, 1].min(), weekly[-52:, 0].mean(), weekly[-52:, 1].mean()]
    check.check("baseline", scenario, account["scenario"][0], 1e-10)
    scenario_checks(account, result["signals"])
    result["maxError"].update(check.errors)
    result.update(accountDays=result["days"], accountWeeks=result["weeks"], count=count,
                  open=opened, fees=float(orders[:, 7].sum()), endingCash=float(cash),
                  endingEquity=float(ending), blockedDays=int(normalized[:, 4].sum()))
    return result


def cross_foot(a, s, result):
    """Reconcile overnight, session, and negative trading costs independently."""
    check = ledger.Compare()
    n = len(s.dates)
    y = np.asarray(a["daily"], dtype=float)
    prev_nav = np.r_[100000., y[:-1, 0]]
    end_mv = y[:, 13::3].sum(1)
    prior_mv = np.r_[0., end_mv[:-1]]
    overnight = np.zeros(n)
    # Every carried position, even if sold on the first bar or after a halt.
    held = y[:-1, 11::3] >= 0
    assert np.array_equal(held.sum(1), y[:-1, 3])
    di, slot = np.nonzero(held)
    d = di + s.first + 1
    j = y[di, 11 + 3*slot].astype(int)
    shares = y[di, 12 + 3*slot] * s.ratio[d, j]
    basis = y[di, 13 + 3*slot]
    assert np.all(np.isfinite(shares) & (shares > 0) & (basis > 0))
    op, hi, lo, cl, vol, amt = s.tape[d, j, 0].T
    usable = ((lo > 0) & (hi >= np.maximum(op, cl)) & (lo <= np.minimum(op, cl)) &
              (vol > 0) & (amt > 0) & (hi <= 100*s.up[d, j] + .1) &
              (lo >= 100*s.down[d, j] - .1))
    marks = np.where(usable, shares * (op / 100.), basis)
    np.add.at(overnight, di+1, marks - basis)
    open_mv = np.bincount(di+1, weights=marks, minlength=n)
    check.check("gapMarks", prior_mv + overnight, open_mv, 1e-7)
    fills = np.asarray(a["orders"], dtype=float).reshape(-1, 21)
    idx = fills[:, 0].astype(int) - s.first
    side = fills[:, 3]
    assert np.isin(side, (0, 1)).all() and np.all((idx >= 0) & (idx < n))
    trade_cash = np.bincount(idx, weights=(2*side - 1)*fills[:, 5]*fills[:, 6], minlength=n)
    cost = -np.bincount(idx, weights=fills[:, 7], minlength=n)
    session = end_mv - open_mv + trade_cash
    check.check("cashPath", 1e5 + np.cumsum(trade_cash + cost), y[:, 1], 1e-6)
    check.check("dailyAttribution", overnight + session + cost, y[:, 0] - prev_nav, 1e-7)
    # Dividing every daily contribution by the SAME Monday starting capital
    # gives additive contributions to that week's net return, even across a holiday.
    w = s.weeks[s.first:s.end]
    starts = np.r_[True, np.diff(w) != 0]
    base = np.ones(156)
    base[w[starts]] = prev_nav[starts]
    assert (base > 0).all()
    buckets = np.zeros((156, 3))
    np.add.at(buckets, w, np.column_stack((overnight, session, cost)))
    buckets /= base[:, None]
    nav_ret = np.asarray(a["weekly"])[:, 0]
    check.check("weeklyAttribution", buckets.sum(1), nav_ret, 1e-11)
    check.check("meanAttribution", buckets.mean(0).sum(), result["ret"], 1e-11)
    check.check("tailAttribution", buckets[-52:].mean(0).sum(), a["stats"]["lastRet"], 1e-11)
    check.check("settlement", y[-1, 0] - 1e5, (overnight + session + cost).sum(), 1e-6)
    result["maxError"].update(check.errors)
    gap = dict(zip(("overnight", "session", "cost"), map(float, buckets.mean(0))))
    gap.update(nights=len(d), unpriced=int((~usable).sum()),
               adjusted=int((s.ratio[d, j] != 1).sum()),
               recent52=list(map(float, buckets[-52:].mean(0))))
    assert gap["adjusted"] == result["actions"]
    result["gapLedger"] = gap
    return gap


def smoke_errors(a, s, codes, symbols):
    """Exercise independent failure paths on local, in-memory R31 samples only."""
    i = next(i for i, v in enumerate(a["selected"]) if v[0] >= 0)
    changes = [("daily", 0, 1, .01), ("weekly", 0, 0, .0001),
               ("orders", 0, 7, .01), ("orders", 0, 1, 1),
               ("selected", i, 1, 1), ("daily", i, 6, 1),
               ("scenario", 0, 0, .0001), ("plan", i, 6, 1)]
    if a["reviews"]:
        changes.append(("reviews", 0, 6, 1))
    for field, idx, col, delta in changes:
        row = a[field][idx]
        saved = row[col]
        row[col] = saved + delta
        try:
            verify(a, s, codes, symbols)
        except AssertionError:
            pass
        else:
            raise AssertionError(("mutation passed", field, idx, col))
        finally:
            row[col] = saved


def main(smoke=False):
    src = PRIOR / "release" if smoke else ROOT / "release"
    dst = ROOT / ("tmpaudit/audit33-smoke.json" if smoke else "release/audit.json")
    s = ledger.raw()
    from common18 import codes
    s.bars = lru_cache(maxsize=4096)(lambda d, j: s.tape[d, j].tolist())
    s.smoke = smoke
    assert (s.dates[0], s.dates[-1], len(s.dates)) == ("2024-01-02", "2026-12-25", 723)
    if smoke:
        rows = np.load(ledger.INPUT / "rows.npy", mmap_mode="r")
    report = dict(ok=True, smoke=smoke, first=s.dates[0], last=s.dates[-1],
                  days=len(s.dates), weeks=156, models={}, scenarioFields=METRICS,
                  notes=[
                      "核对指定信号的候选归属、时间、股票、预算与卖出计划，逐根重算基准成交、持仓和回撤。其余情境仅检查指标范围与回撤关系，未重跑选股或训练模型。",
                      "sizing 按信号价、资金与成交量重核报单。overTarget 为实际买入市值超过目标权重的笔数，maxOver 为超出比例的最大值，stoppedSignals 为因周内停买而未执行的信号数。",
                      "每周用期初权益作分母，含休市周。每股每天的净贡献等于持仓市值变动加卖出所得、减买入支出和费用，再除以周初权益。跨段持仓按发生日期拆分。",
                      "隔夜按前一日收盘持仓到下一个交易日首根开盘的复权市值变化计算。无有效开盘报价时暂估隔夜变动为零，实际变动归入日内。",
                      "连续三个 52 周区间不重置资金。区间首末日期为首末实际交易日。净贡献为周均数，同一股票先合并区间内所有损益，再按正贡献降序取前三。",
                      "topThreeShare 以区间所有净贡献为正的股票贡献之和为分母。topCodes 每项为股票代码和周均净贡献。没有正值时占比留空。",
                      "codes 统计有收盘持仓或成交的不同代码。HHI 先将各股票每日收盘持仓占权益比相加，再除以所有股票权重总和，最后加总权重的平方。全期空仓时留空。",
                      "多个模拟账户可能重复持有同一笔交易，汇总计数表示复核工作量。"])
    total, largest = Counter(), Counter()
    for m, who in enumerate(MODELS):
        s.model = m
        if smoke:
            with np.load(ledger.INPUT / f"policy{m}.npz") as policy:
                s.pool = rows[policy["ix"], :3]
        else:
            s.pool = np.load(ROOT / f"build/events{m}.npy", mmap_mode="r", allow_pickle=False)
            assert s.pool.ndim == 2 and s.pool.shape[1] >= 3 and s.pool.dtype.kind in "iu"
            day, bar, stock = s.pool[:, :3].T
            assert np.all((day >= s.first) & (day < s.end))
            assert np.all((bar >= 0) & (bar <= 44))
            assert np.all((stock >= 0) & (stock < len(s.lot)))
            assert len(np.unique(s.pool[:, :3], axis=0)) == len(day), "duplicate events"
        pack = ledger.read(src / f"{who}.json")
        assert pack["days"] == s.dates
        accounts = pack["accounts"]
        assert accounts
        if smoke:
            accounts = dict(list(accounts.items())[:2])
        summary, worst, checked = Counter(), Counter(), {}
        for name, a in accounts.items():
            try:
                result = verify(a, s, codes, pack["symbols"])
                gap = cross_foot(a, s, result)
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
            smoke_errors(next(iter(accounts.values())), s, codes, pack["symbols"])
        total.update(summary)
        report["models"][who] = dict(totals=dict(summary), maxError=dict(worst),
                                     candidateKeys="legacy" if smoke else "global", accounts=checked)
        print(who, dict(summary), "max code week error", worst["codeWeekNet"], flush=True)
        s.bars.cache_clear()
        del pack, accounts
    report.update(totals=dict(total), maxError=dict(largest))
    encoded = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    dst.parent.mkdir(exist_ok=True)
    tmp = dst.with_suffix(".pending")
    tmp.write_text(encoded, encoding="utf-8")
    tmp.replace(dst)
    print("R31 fixture passed" if smoke else "R33 ledger passed", dict(total), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if sys.argv[1:] not in ([], ["--smoke"]):
        raise SystemExit("Usage: python -B audit33.py [--smoke]")
    main(bool(sys.argv[1:]))
