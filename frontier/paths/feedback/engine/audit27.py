"""R27 independent gate, nomination and ledger replay. Run python -B audit27.py [--smoke]."""
import ast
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
import audit26 as prior

MODELS = ("moon", "bibabu", "laiqu")
ACTIONS = ("scan", "drop", "reduce")


def threshold(source, first, min_samples):
    """Sort prior days at the same time. No value from the target day enters either median."""
    destination = np.full(source.shape, np.nan)
    slots = np.arange(source.shape[1])
    for d in range(first, len(source)):
        values = np.sort(source[d-20:d], axis=0)
        count = np.isfinite(values).sum(axis=0)
        median = (values[(count-1)//2, slots] + values[count//2, slots]) / 2.
        destination[d] = np.where(count >= min_samples, median, np.nan)
    return destination


def rebuild(state, original, first, model):
    """33 flags per day and completed bar. Cohort columns were independently rebuilt in verify27."""
    universe, sealed, debut, repeat, broken = np.moveaxis(state, 2, 0)
    n = universe[:, :, 0]
    positive = universe[:, :, 4]
    up_from_open = universe[:, :, 5]
    normal = original >= .45
    accepted = np.empty((*normal.shape, 33), bool)
    accepted[:] = normal[:, :, None]
    enough = sealed[:, :, 0] >= 5
    many = debut[:, :, 0] >= 5
    chain = repeat[:, :, 0] >= 2
    fail = broken[:, :, 0] >= 5
    premium = sealed[:, :, 1]
    rising = sealed[:, :, 3] > 0
    style = (enough & (premium > 0) & rising,
             many & (debut[:, :, 1] > 0) & chain & (repeat[:, :, 6] <= .2),
             fail & (broken[:, :, 3] > 0) & (up_from_open >= .5))[model]
    # IDs 1, 2 and 27 replace the original breadth hurdle. Others intersect it.
    accepted[:, :, 1] = positive >= .45
    accepted[:, :, 2] = n > 0
    accepted[:, 1:6, 3] &= style[:, 1:6]
    accepted[:, :, 4] &= style
    accepted[:, 1:, 5] &= style[:, 1:]
    accepted[:, 1:6, 6] = False
    accepted[:, :, 7] &= enough & (premium > 0)
    patterns = []
    for gate, group, valid in ((8, debut, many), (9, repeat, chain), (10, broken, fail)):
        indicator = valid & (group[:, :, 1] > 0) & (group[:, :, 3] > 0)
        accepted[:, :, gate] &= indicator
        patterns.append(indicator)
    accepted[:, :, 11] &= enough & (sealed[:, :, 6] <= .10)
    accepted[:, :, 12] &= many & fail & (debut[:, :, 3] > 0) & (broken[:, :, 3] > 0)
    accepted[:, :, 13] &= enough & rising
    accepted[:, :, 14] &= enough & (premium > 0) & (up_from_open > .5)
    accepted[:, :, 15] &= enough & (positive > positive[:, :1]) & (premium > premium[:, :1])
    accepted[:, :, 16] &= enough & (sealed[:, :, 7] > sealed[:, :, 6])
    # Avoid rounding the 60% boundary in 12-of-20, 24-of-40 etc.
    hits = np.rint(n * universe[:, :, 8]).astype(int)
    closed = np.rint(n * universe[:, :, 9]).astype(int)
    accepted[:, :, 17] &= (hits >= 10) & (closed*5 >= hits*3)
    cash = universe[:, :, 11]
    median_cash = threshold(cash, first, 20)
    median_premium = threshold(np.where(enough, premium, np.nan), first, 15)
    accepted[:, :, 18] &= (cash >= median_cash) & (median_cash > 0)
    accepted[:, :, 19] &= enough & (premium > median_premium)
    accepted[:, :, 20] &= many & (debut[:, :, 1] > universe[:, :, 1]) & (debut[:, :, 3] > 0)
    accepted[:, :3, 21] = False
    accepted[:, 3:, 21] &= enough[:, 3:] & (premium[:, 3:] > premium[:, :-3]) & (
        positive[:, 3:] >= positive[:, :-3])
    accepted[:, :, 22] &= np.count_nonzero(patterns, axis=0) >= 2
    accepted[:, :, 23] &= many & chain & (debut[:, :, 3] > 0) & (repeat[:, :, 3] < 0)
    accepted[:, :, 24] &= many & (debut[:, :, 2] < 0) & (debut[:, :, 1] > 0)
    accepted[:, :, 25] &= enough & ((sealed[:, :, 2] <= 0) | (sealed[:, :, 3] >= 0))
    accepted[:, :, 26] &= enough & (premium > universe[:, :, 1]) & (positive < .65)
    accepted[:, :, 27] = (positive >= .25) & (positive < .45) & enough & rising
    accepted[:, :, 28] &= universe[:, :, 9] > universe[:, :, 10]
    accepted[:, :, 29] &= many & fail & (debut[:, :, 1] > 0) & (broken[:, :, 1] > 0) & (up_from_open >= .5)
    accepted[:, :, 30] &= many & (debut[:, :, 2] > 0) & (debut[:, :, 3] > 0)
    accepted[:, :, 31] &= enough & (sealed[:, :, 5] > .5)
    accepted[:, :, 32] &= ~style
    assert np.array_equal(accepted[:, :, 4] | accepted[:, :, 32], normal)
    assert not (accepted[:, :, 4] & accepted[:, :, 32]).any()
    return accepted


class Selector(prior.Selector):
    def __init__(self, m, s, state):
        super().__init__(m, s)
        self.flags = rebuild(state, s.market[:, :, 0], s.first, m)
        assert np.array_equal(self.flags[:, :, 0], self.environ[1])

    def prepare(self, account):
        action = account["action"]
        assert action in ACTIONS
        plan = np.asarray(account["plan"])
        assert plan.shape == (self.s.end - self.s.first, 9)
        assert np.all(np.isfinite(plan)) and np.array_equal(plan, plan.astype(int))
        full = np.zeros((self.s.end, 9), dtype=int)
        full[self.s.first:] = plan
        _, _, _, _, rule, horizon, budget, cap, pause = full.T
        cfg = SimpleNamespace(rule=rule, horizon=horizon, budget=budget, cap=cap, pause=pause)
        selected = np.full((self.s.end, 4), -1, dtype=int)
        affected = 0
        for d in range(self.s.first, self.s.end):
            tm, rank, gate, sale, r, h, weight, slots, lock = full[d]
            assert 0 <= weight <= 100 and 0 <= gate < 33
            if not weight:
                continue
            assert 1 <= slots <= 3 and lock > 0 and 1 <= h <= 5 and 0 <= r <= 16
            assert 0 <= tm < len(prior.SEARCH) and 0 <= rank < len(prior.PENALTY) and 0 <= sale <= 4
            winners = self.table(rank, sale)[d]
            # A drop/reduce decision may examine only the first original nominee.
            # No liquidity, execution or later price can change this nomination.
            search_gate = gate if action == "scan" else 0
            for u in prior.SEARCH[tm]:
                if not self.flags[d, u, search_gate] or winners[u, 0] < 0:
                    continue
                if not self.flags[d, u, gate]:
                    affected += 1
                    if action == "drop":
                        break
                    assert action == "reduce"  # plan already contains the reduced percentage
                ix, due = winners[u]
                assert tuple(self.ids[ix, :2]) == (d, u)
                selected[d] = ix, u, self.ids[ix, 2], due
                break
        return cfg, selected, affected


def data():
    s = prior.raw()
    s.bars = lru_cache(maxsize=4096)(lambda d, j: s.tape[d, j].tolist())
    state = np.load(ROOT / "build/state.npy", mmap_mode="r")
    assert state.shape == (s.end, 45, 5, 12) and np.isfinite(state).all()
    return s, state


def run():
    s, state = data()
    report = dict(ok=True, first=s.dates[0], last=s.dates[-1], days=len(s.dates), weeks=156,
                  gates=33, models={}, notes=[
                      "独立重建33项环境判断。门槛0沿用涨幅超过1个基点的市场广度，门槛1按高于昨收计。",
                      "根据两套预测重新排名。scan按新条件选择，drop和reduce在原首选上判断，reduce使用计划中已调整的当日预算。",
                      "按五分钟原始量价复算续持、复权、分批成交、日账及周收益。未重新训练预测模型，未重新选择计划。",
                      "合计为多套平行试验的核对工作量，可能重复包含同一交易。"])
    totals, maxima = Counter(), Counter()
    for m, who in enumerate(MODELS):
        pack = prior.read(PUB / f"{who}.json")
        assert pack["days"] == s.dates and pack["accounts"]
        chooser = Selector(m, s, state)
        summary, worst, accounts = Counter(), Counter(), {}
        for name, account in pack["accounts"].items():
            try:
                cfg, picked, affected = chooser.prepare(account)
                result = prior.replay(account, s, cfg, picked)
            except Exception as exc:
                raise AssertionError((who, name, str(exc))) from exc
            result.update(action=account["action"], affected=affected)
            accounts[name] = result
            summary["accounts"] += 1
            summary[account["action"]] += 1
            for key in ("orders", "entries", "reviews", "extensions", "actions", "signals", "noon", "splits"):
                summary[key] += result[key]
            for key, v in result["maxError"].items():
                worst[key] = max(worst[key], v)
                maxima[key] = max(maxima[key], v)
        summary["accountDays"] = summary["accounts"] * len(s.dates)
        summary["accountWeeks"] = summary["accounts"] * 156
        totals.update(summary)
        counts = chooser.flags[s.first:].sum((0, 1)).tolist()
        report["models"][who] = dict(totals=dict(summary), maxError=dict(worst), accounts=accounts,
                                      approvedSlots=counts)
        print(who, dict(summary), dict(worst), flush=True)
        del chooser, pack
        s.bars.cache_clear()
    report.update(totals=dict(totals), maxError=dict(maxima))
    (PUB / "audit.json").write_text(json.dumps(report, ensure_ascii=False, allow_nan=False,
                                               separators=(",", ":")), encoding="utf-8")
    print("Audit passed", dict(totals), flush=True)


def smoke():
    """In-memory cross-check only. The release audit never imports the production rules."""
    s, state = data()
    refs = {"np": np}
    src = ROOT / "flow27.py"
    tree = ast.parse(src.read_text(encoding="utf-8-sig"))
    nodes = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in ("rolling", "flags")]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), src.name, "exec"), refs)
    for m, who in enumerate(MODELS):
        selector = Selector(m, s, state)
        flags, _ = refs["flags"](m, state, s.market[:, :, 0])
        np.testing.assert_array_equal(flags[s.first:], selector.flags[s.first:])
        old = prior.read(prior.PUB / f"{who}.json")["accounts"]["r1"]
        plan = np.asarray(old["plan"], dtype=int)
        assert np.all(plan[:, :4] == [0, 9, 1, 4])
        plan[:, 2] = 0
        cfg, orig, count = selector.prepare(dict(plan=plan, action="scan"))
        assert count == 0
        result = prior.replay(old, s, cfg, orig)
        # Independently locate the earliest winner from a vectorized ready mask.
        table = selector.table(9, 4)[s.first:]
        ready = table[:, :, 0] >= 0
        idx = np.arange(len(plan))
        base = orig[s.first:]
        for gate in range(33):
            allowed = flags[s.first:, :, gate]
            yes = ready & allowed
            slot = np.argmax(yes, axis=1)
            earliest = np.where(yes.any(1), table[idx, slot, 0], -1)
            blocked = (base[:, 0] >= 0) & ~allowed[idx, base[:, 1]]
            plan[:, 2] = gate
            for action in ACTIONS:
                z = plan.copy()
                if action == "reduce":
                    z[blocked, 6] = np.maximum(5, z[blocked, 6] // 10 * 5)
                config, selected, affected = selector.prepare(dict(plan=z, action=action))
                expected = earliest if action == "scan" else np.where(
                    blocked & (action == "drop"), -1, base[:, 0])
                np.testing.assert_array_equal(selected[s.first:, 0], expected)
                np.testing.assert_array_equal(config.budget[s.first:], z[:, 6])
                assert affected == (0 if action == "scan" else int(blocked.sum()))
        print(who, "passed", flags[s.first:].size, "gate cells,", 33*3, "routes", result, flush=True)
        del selector
        s.bars.cache_clear()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Please enable assertions")
    if sys.argv[1:] == ["--smoke"]:
        smoke()
    elif len(sys.argv) == 1:
        run()
    else:
        raise SystemExit("Usage: python -B audit27.py [--smoke]")
