"""Independent settlement and overnight P&L attribution for R30.

python -B audit30.py reads release/{moon,bibabu,laiqu}.json.
python -B audit30.py --smoke reads R29 and writes only build/audit30-smoke.json.
Both modes need the same STOCKDATA and local R18/R25 archive as audit29.
No ranking model, label set, strategy engine or future price selects an order here.
"""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent / "round29"
sys.path.insert(0, str(PREV))
from audit29 import MODELS, METRICS, SUMS, ledger, np, verify, smoke_errors


REFERENCE = ("plan", "selected", "stats", "scenario", "weekly", "daily", "orders", "reviews")


def fingerprint(a):
    """Exclude display-only details such as new explanatory fields."""
    raw = {field: a[field] for field in REFERENCE}
    return sha256(json.dumps(raw, sort_keys=True, allow_nan=False,
                             separators=(",", ":")).encode()).hexdigest()


def match_reference(a, prior):
    for field in REFERENCE:
        assert a[field] == prior[field], ("reference changed since R29", field)
    return fingerprint(a)


def timing(s, a):
    """Prove nomination belongs to the specified closed-bar time window."""
    dates = np.array(a["selected"], dtype=int)
    plan = np.array(a["plan"], dtype=int)
    active = dates[:, 0] >= 0
    for i in np.flatnonzero(active):
        tm, _, _, sale = plan[i, :4]
        assert 0 <= tm < len(ledger.SEARCH) and 0 <= sale <= 4, s.dates[i]
        assert dates[i, 0] in ledger.SEARCH[tm], (s.dates[i], tm, dates[i, 0])
    return np.array(a["daily"], dtype=float)[:, 6]


def scenario_checks(a, signal_count):
    """Check ranges and drawdown consistency, not a second fill simulation."""
    scenario = np.array(a["scenario"], dtype=float)
    assert scenario.shape == (15, len(METRICS)) and np.isfinite(scenario).all()
    avg, dd, mdd, total, count, worst, recent, last_dd = scenario.T
    assert np.all((count >= 0) & (count == np.floor(count)) & (count <= signal_count))
    assert np.all((avg >= -1) & (recent >= -1) & (total >= -1))
    assert np.all((-1 <= mdd) & (mdd <= worst + 1e-12))
    assert np.all((worst <= np.minimum(dd, last_dd) + 1e-12) & (np.maximum(dd, last_dd) <= 0))


def cross_foot(a, s, ref_rows, result):
    """Bridge closing holdings to the next session's open, then through all fills.

    Nothing here uses a forecast. The daily statement has already been replayed
    independently against each bar with the R26 ledger via audit29.verify.
    Opening marks are proxies, not assumed trade fills. The P&L split is based on
    the previous statement's shares times the new day's share adjustment.
    """
    check = ledger.Compare()
    selected = timing(s, a)
    active, old = selected >= 0, ref_rows >= 0
    scenario_checks(a, int(active.sum()))
    for field, mask in (("skipped", ~active & old), ("added", active & ~old),
                        ("swaps", active & old & (selected != ref_rows))):
        if field in a.get("flags", {}):
            assert a["flags"][field] == int(mask.sum()), field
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


def main(smoke=False):
    src = PREV / "release" if smoke else ROOT / "release"
    dst = ROOT / ("build/audit30-smoke.json" if smoke else "release/audit.json")
    s = ledger.raw()
    from common18 import codes
    s.bars = lru_cache(maxsize=4096)(lambda d, j: s.tape[d, j].tolist())
    rows = np.load(ledger.INPUT / "rows.npy", mmap_mode="r")
    report = dict(ok=True, smoke=smoke, first=s.dates[0], last=s.dates[-1],
                  days=len(s.dates), weeks=156, models={}, scenarioFields=METRICS,
                  referenceFields=REFERENCE, notes=[
                      "以给定的信号、预算和卖出计划为输入，核对候选行、时段、成交与持仓。未重选股票或训练预测模型。",
                      "沿用第 26、29 轮独立复核程序，按五分钟行情核对常规成交情境的费用、净值、续持、分批和回撤。另核对全部 15 种情境的汇总范围和回撤关系，原账户与上轮逐字段比对。",
                      "隔夜贡献按前收持仓、复权后股数和次日开盘价计算。缺少有效开盘报价时，分界市值沿用上日收盘估值，相关损益归入日内。",
                      "每周以周初净值为分母，隔夜、日内与负费用三项相加等于周净收益。最近 52 周的三项贡献以相同顺序列出。",
                      "汇总数量代表多个平行账户的核对工作量，同笔交易可能重复计数。"])
    total, largest = Counter(), Counter()
    for m, who in enumerate(MODELS):
        with np.load(ledger.INPUT / f"policy{m}.npz") as policy:
            s.pool = rows[policy["ix"], :3]
        pack = ledger.read(src / f"{who}.json")
        assert pack["days"] == s.dates
        accounts = pack["accounts"]
        ref = accounts["reference"]
        prior = ledger.read(PREV / "release" / f"{who}.json")["accounts"]["reference"]
        signature = match_reference(ref, prior)
        ref_rows = np.asarray(ref["daily"])[:, 6]
        summary, worst, checked = Counter(), Counter(), {}
        for name, a in accounts.items():
            try:
                result = verify(a, s, codes, pack["symbols"])
                gap = cross_foot(a, s, ref_rows, result)
            except Exception as exc:
                raise AssertionError((who, name, str(exc))) from exc
            checked[name] = result
            summary["accounts"] += 1
            for key in SUMS:
                summary[key] += result[key]
            for key in ("nights", "unpriced"):
                summary[key] += gap[key]
            for key, error in result["maxError"].items():
                worst[key] = max(worst[key], error)
                largest[key] = max(largest[key], error)
        if smoke:
            smoke_errors(ref, s, codes, pack["symbols"])
            prior["plan"][0][6] += 1
            try:
                match_reference(ref, prior)
            except AssertionError:
                pass
            else:
                raise AssertionError("budget mutation not detected")
        total.update(summary)
        report["models"][who] = dict(totals=dict(summary), maxError=dict(worst),
                                     referenceSHA256=signature, accounts=checked)
        print(who, dict(summary), checked["reference"]["gapLedger"], flush=True)
        s.bars.cache_clear()
        del pack, accounts
    report.update(totals=dict(total), maxError=dict(largest))
    encoded = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    dst.write_text(encoded, encoding="utf-8")
    print("R29 fixture passed" if smoke else "R30 ledger passed", dict(total), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if sys.argv[1:] not in ([], ["--smoke"]):
        raise SystemExit("Usage: python -B audit30.py [--smoke]")
    main(bool(sys.argv[1:]))
