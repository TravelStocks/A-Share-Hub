"""Settlement-only check of R28 release accounts. Run python -B audit28.py [--smoke].

The nomination is an explicit input. No ranking, strategy engine, target or
future quote is used to choose or substitute a security here.
"""
from collections import Counter
from functools import lru_cache
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

ROOT = Path(__file__).resolve().parent
PUB = ROOT / "release"
sys.path.insert(0, str(ROOT.parent / "round26"))
import audit26 as ledger

MODELS = ("moon", "bibabu", "laiqu")
METRICS = ("ret", "dd", "mdd", "total", "count", "worst", "lastRet", "lastDD")
SUMS = ("signals", "entries", "orders", "reviews", "extensions", "actions", "splits",
        "noon", "open", "count", "blockedDays", "accountDays", "accountWeeks")


def matrix(values, days, width, field):
    a = np.asarray(values)
    assert a.shape == (days, width) and np.issubdtype(a.dtype, np.number), (field, a.shape)
    assert np.isfinite(a).all() and np.array_equal(a.astype(np.int64), a), field
    return a.astype(np.int64)


def instructions(account, s):
    """Map the supplied triples to the replay input and check the reported row keys."""
    length = s.end - s.first
    plan = matrix(account["plan"], length, 9, "plan")
    picks = matrix(account["selected"], length, 3, "selected")
    day = np.asarray(account["daily"], dtype=float).copy()
    assert day.shape == (length, 20) and np.isfinite(day).all()
    valid = picks[:, 0] >= 0
    assert (picks[~valid] == -1).all()
    keys = day[:, 6].astype(np.int64)
    assert np.array_equal(keys, day[:, 6])
    assert np.array_equal(keys >= 0, valid) and np.all(keys[~valid] == -1)
    assert np.all(keys[valid] < len(s.pool))
    # The position of a nomination in the model's table is just a foreign key.
    # Verify d,k,j independently of order status, even for unfilled nominations.
    assert np.array_equal(s.pool[keys[valid]], np.column_stack(
        (np.flatnonzero(valid) + s.first, picks[valid, :2]))), "selected vs. candidate row"
    assert np.array_equal(day[:, 7], np.where(valid, picks[:, 0]+1, -1))
    params = np.zeros((s.end, 9), dtype=np.int64)
    params[s.first:] = plan
    _, _, _, _, rule, horizon, budget, cap, pause = params.T
    assert ((0 <= budget) & (budget <= 100)).all()
    assert ((0 <= cap) & (cap <= 3)).all() and (pause >= 0).all()
    cfg = SimpleNamespace(rule=rule, horizon=horizon, budget=budget, cap=cap, pause=pause)
    selected = np.full((s.end, 4), -1, dtype=np.int64)
    for i in np.flatnonzero(valid):
        d = int(i) + s.first
        k, j, exit_id = map(int, picks[i])
        assert 0 <= k <= 44 and 0 <= j < len(s.lot) and 0 <= exit_id < len(ledger.DUE)
        assert rule[d] in (0, 1, 6) and 1 <= horizon[d] <= 5
        assert budget[d] > 0 and cap[d] > 0 and pause[d] > 0
        if plan[i, 3] in range(4):
            assert plan[i, 3] == exit_id, (s.dates[i], "committed sale")
        selected[d] = keys[i], k, j, ledger.DUE[exit_id]
    return cfg, selected, day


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
    assert np.all(sells[:, 0] > sells[:, 10])
    assert np.all(buys[:, 0] == buys[:, 10])
    assert np.all(reviews[:, 5] == reviews[:, 0]*48 + reviews[:, 1] + 1)
    assert np.all(reviews[:, 6] >= reviews[:, 5])
    assert np.array_equal(reviews[:, 6] > reviews[:, 5], reviews[:, 14] == 1)
    assert result["entries"] == len(buys) == (normalized[:, 5] == 1).sum()
    assert np.all(normalized[:, 1] >= -1e-7)
    assert result["signals"] == int((selected[:, 0] >= 0).sum())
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
    if "flags" in account:
        flags = account["flags"]
        for key, value in (("signals", result["signals"]), ("entries", len(buys)),
                           ("kept", result["extensions"])):
            if key in flags:
                assert flags[key] == value, key
    result["maxError"].update(check.errors)
    result.update(accountDays=result["days"], accountWeeks=result["weeks"], count=count,
                  open=opened, fees=float(orders[:, 7].sum()), endingCash=float(cash),
                  endingEquity=float(ending), blockedDays=int(normalized[:, 4].sum()))
    return result


def smoke_accounts(pack):
    """Translate the R27 signal proof to input triples; no output or copy is persisted."""
    examples = {}
    for key in ("f0", "drop3", "reduce4", "joint", "highest", "tight"):
        a = pack["accounts"][key]
        selected = [[r[3], r[8], r[11]] if len(r) > 8 else [-1, -1, -1] for r in a["signals"]]
        examples[key] = dict(a, selected=selected)
    return examples


def smoke_errors(a, s, codes, symbols):
    """Detect a forged fee, shifted order, later review, or one-cent statement error."""
    for key, col, delta in (("daily", 1, .01), ("orders", 7, .01), ("orders", 1, 1),
                            ("reviews", 6, 1), ("weekly", 0, .0001), ("scenario", 0, .0001)):
        row = a[key][0]
        actual = row[col]
        row[col] = actual + delta
        try:
            verify(a, s, codes, symbols)
        except AssertionError:
            pass
        else:
            raise AssertionError(("mutation passed", key, col))
        finally:
            row[col] = actual
    i = next(i for i, r in enumerate(a["selected"]) if r[0] >= 0)
    for key, col in (("daily", 6), ("selected", 1)):
        row = a[key][i]
        actual = row[col]
        row[col] += 1
        try:
            verify(a, s, codes, symbols)
        except AssertionError:
            pass
        else:
            raise AssertionError(("mutation passed", key, col))
        finally:
            row[col] = actual


def main(smoke):
    s = ledger.raw()
    from common18 import codes
    s.bars = lru_cache(maxsize=4096)(lambda d, j: s.tape[d, j].tolist())
    directory = ROOT.parent / "round27/release" if smoke else PUB
    report = dict(ok=True, first=s.dates[0], last=s.dates[-1], days=len(s.dates),
                  weeks=156, models={}, scenarioFields=METRICS, notes=[
                      "以每日计划和已给出的信号时点、股票、初选卖点为输入，核对候选行的日期、五分钟时点和证券。只复核常规成交情境，未重选股票或训练模型。",
                      "复用第26轮独立核算脚本，逐根复算资金、复权、分批、持仓、续持、周内停买与回撤。核对第一个情境的8项统计。",
                      "同一交易可能出现在多个对照账户，汇总统计表示核对工作量。"])
    total, largest = Counter(), Counter()
    rows = np.load(ledger.INPUT / "rows.npy", mmap_mode="r")
    for m, who in enumerate(MODELS):
        with np.load(ledger.INPUT / f"policy{m}.npz") as policy:
            s.pool = rows[policy["ix"], :3]
        pack = ledger.read(directory / f"{who}.json")
        assert pack["days"] == s.dates and pack["accounts"]
        accounts = smoke_accounts(pack) if smoke else pack["accounts"]
        summary, worst, checked = Counter(), Counter(), {}
        for name, a in accounts.items():
            try:
                result = verify(a, s, codes, pack["symbols"])
            except Exception as exc:
                raise AssertionError((who, name, str(exc))) from exc
            checked[name] = result
            summary["accounts"] += 1
            for key in SUMS:
                summary[key] += result[key]
            for key, error in result["maxError"].items():
                worst[key] = max(worst[key], error)
                largest[key] = max(largest[key], error)
        if smoke and who == "moon":
            smoke_errors(accounts["f0"], s, codes, pack["symbols"])
        total.update(summary)
        report["models"][who] = dict(totals=dict(summary), maxError=dict(worst), accounts=checked)
        print(who, dict(summary), dict(worst), flush=True)
        s.bars.cache_clear()
        del pack, accounts
    report.update(totals=dict(total), maxError=dict(largest))
    encoded = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if not smoke:
        (PUB / "audit.json").write_text(encoded, encoding="utf-8")
    print("Smoke test passed" if smoke else "R28 settlement audit passed", dict(total), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if sys.argv[1:] not in ([], ["--smoke"]):
        raise SystemExit("Usage: python -B audit28.py [--smoke]")
    main(bool(sys.argv[1:]))
