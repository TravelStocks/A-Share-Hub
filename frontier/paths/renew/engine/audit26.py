"""R26 independent ledger and prefix replay. Run python -B audit26.py [--selftest].
Only the optional in-memory fixture calls original simulators. Real audits read raw
prices and historical scores and never call an engine or consume future labels.
"""
import ast
import json
import os
from pathlib import Path
import sys
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from types import SimpleNamespace

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

ROOT = Path(__file__).resolve().parent
PUB = ROOT / "release"
PREV = ROOT.parent / "round25"
INPUT = PREV / "build"
DUE = (0, 6, 42, 90)
FIELDS = """weeks ret dd worst mdd total count win vol exposure breaches open denied split gap
maxWeight maxBuy maxSell fees hits overlap peakNames extra duplicate filtered busy maxClose
carryEntries carryWins halves accelerated stops capped trails""".split()


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def raw():
    sys.path.insert(0, str(ROOT.parent / "round19"))
    from base19 import info19, date, cache, start, T, ds, offset
    tape, fac, lots, close, up, down = info19()
    ratio = np.ones_like(fac)
    ratio[1:] = fac[1:] / fac[:-1]
    with np.load(cache / "daily.npz") as z:
        highs = z["hi"][offset:]
    weeks = ((ds - ds[start]).days.to_numpy() + ds[start].day_of_week) // 7
    market = np.load(INPUT / "market.npy", mmap_mode="r")
    assert len(ds) == T and weeks[-1] == 155 and T - start == 723
    return SimpleNamespace(first=start, end=T, dates=[date(d) for d in range(start, T)],
                           tape=tape, ratio=ratio, lot=lots, close=close, hi=highs,
                           up=up, down=down, weeks=weeks, market=market)


@dataclass
class Holding:
    sid: int
    owner: int
    shares: float
    mark: float
    cost: float
    level: float
    due: int
    pnl: float
    carry: int
    high: float = 0.
    sales: int = 0


def pricing(bar):
    # Price is in cents, volume in shares, amount in units of 100 yuan.
    _, h, l, _, v, a = bar
    return max(l / 100., min(h / 100., 100. * a / max(1, v)))


def costs(value, side):
    return max(5., value * .0003) + value * (.00001 + .0005 * side + .001)


def extend(p, d, k, raw_day, s, rule, horizon):
    """A decision can only move the next bar to a later tradable checkpoint."""
    assert p.due == d * 48 + k + 1 and p.due % 48 in (0, 6, 42)
    assert 0 <= rule <= 16 and 1 <= horizon <= 5
    bar = raw_day[k]
    cash = sum(q[5] for q in raw_day[:k+1])
    shares = sum(q[4] for q in raw_day[:k+1])
    avg = 100. * cash / max(1, shares)
    breadth = float(s.market[d, min(k, 44), 0])
    limit = float(s.up[d, p.sid])
    price = p.mark
    pnl = price / p.cost - 1.
    fade = price / p.high - 1.
    locked = price >= limit - .001
    above = price >= avg > 0
    support = price >= p.level - .0001
    tests = (False, locked, pnl > 0., pnl > 0. and above, pnl >= .03 and fade >= -.015,
             support and above, pnl > 0. and fade >= -.025, support and breadth >= .50,
             support, locked or (pnl >= .05 and above), above and breadth >= .45,
             pnl > -.03, True, above and fade >= -.015 and pnl > -.01,
             pnl < 0 and support, -.04 <= pnl < 0, not locked and -.02 <= pnl <= .03)
    latest = (p.owner + horizon) * 48 + 42
    valid = min(bar[3:]) > 0 and avg > 0
    reason = (0 if rule == 0 else 3 if p.due >= latest else 4 if not valid
              else 1 if tests[rule] else 2)
    next_at = p.due
    if reason == 1:
        next_at = min(latest, p.due + {0: 6, 6: 36, 42: 6}[p.due % 48])
        assert p.due < next_at <= latest
    return [d, k, p.sid, p.owner, rule, p.due, next_at, price, p.cost, p.level,
            avg, p.high, limit, breadth, reason]


class Compare:
    def __init__(self):
        self.errors = Counter()

    def check(self, name, got, expected, tol=1e-8):
        x = np.asarray(got, dtype=float)
        y = np.asarray(expected, dtype=float)
        assert x.shape == y.shape, (name, x.shape, y.shape)
        error = np.abs(x - y)
        worst = float(error.max(initial=0))
        self.errors[name] = max(self.errors[name], worst)
        if not worst <= tol:
            i = np.unravel_index(int(error.argmax()), error.shape)
            raise AssertionError((name, i, x[i], y[i], worst))


def replay(a, s, cfg, selected, legacy=False):
    """Generate the entire daily book before checking output fields or summary stats."""
    cmp = Compare()
    n = int(s.weeks[s.end-1]) + 1
    weekly = np.zeros((n, 2))
    ledger = np.zeros((s.end - s.first, 20))
    ledger[:, 11::3] = -1
    pos, orders, checks = {}, [], []
    cnt = Counter()
    cash = value = peak = week_peak = monday = 100000.
    fees = max_weight = max_buy = max_sell = mdd = 0.
    exposure = []
    for d in range(s.first, s.end):
        week = s.weeks[d]
        if d == s.first or week != s.weeks[d - 1]:
            monday = week_peak = value
            blocked = False
        for p in pos.values():
            factor = float(s.ratio[d, p.sid])
            assert factor > 0
            p.shares *= factor
            p.mark /= factor
            p.cost /= factor
            p.level /= factor
            p.high /= factor
            cnt["adjustments"] += int(factor != 1)
        ix, u, symbol, sale = map(int, selected[d])
        exists = ix >= 0
        at = u + 1 if exists else -1
        status = 11 if cfg.budget[d] == 0 else 0
        before = proposed = -1
        available = 0.
        for k in range(48):
            if not pos and k > at:
                break
            t = d*48 + k
            if k == at:
                cnt["signals"] += 1
                before, available = len(pos), cash
                proposed = min(.95, cfg.budget[d] / 100.)
                if before >= cfg.cap[d]:
                    status = 2
                elif blocked:
                    status = 3
                elif any(p.sid == symbol for p in pos.values()):
                    status = 9
                else:
                    assert 0 <= u <= 44 and sale in DUE
                    raw_day = s.bars(d, symbol)
                    bar, ref = raw_day[k], raw_day[u]
                    assert ref[3] > 0 and ref[4] > 0
                    px = pricing(bar)
                    base = ref[3] / 100.
                    ceiling = base * 1.01 * (1.00031 + .001)
                    budget = max(0., min(value*proposed, cash - 6.))
                    want = int(min(budget / ceiling, ref[4] * .01) / 100) * 100
                    take = min(want, bar[4] // 10000 * 100)
                    cost = costs(px * take, 0)
                    op = bar[0] / 100.
                    if bar[4] <= 0 or not s.down[d, symbol] + .001 < op < s.up[d, symbol] - .001:
                        status = 4
                    elif abs(op / base - 1) > .01000001:
                        status = 5
                    elif take < s.lot[symbol]:
                        status = 6
                    elif px * take + cost > cash:
                        status = 7
                    else:
                        status = 1
                        slot = next(z for z in range(3) if z not in pos)
                        sell = (d+1)*48 + sale
                        debit = px * take + cost
                        cash -= debit
                        assert cash >= 0 and take % 100 == 0 and take <= min(ref[4], bar[4]) * .01
                        fees += cost
                        max_weight = max(max_weight, px * take / value)
                        max_buy = max(max_buy, take / bar[4])
                        extra = int(before > 0)
                        pos[slot] = Holding(symbol, d, take, px, px, float(s.hi[d-1, symbol]),
                                            sell, -debit, extra)
                        cnt["extra"] += extra
                        cnt["peakNames"] = max(cnt["peakNames"], len(pos))
                        cnt["gap"] += int(abs(px / base - 1) > .01000001)
                        cnt["entries"] += 1
                        cnt["noon"] += int(k == 24)
                        orders.append([d, k, symbol, 0, want, take, px, cost, cash, 0, d, sell,
                                       slot, extra, value, proposed, 0, -1, sell, 0, 0])
                cnt["busy"] += int(status == 2)
                cnt["duplicate"] += int(status == 9)
                cnt["denied"] += int(4 <= status <= 7)
            if not pos:
                continue
            # All shares are exposed over the bar, including today's purchase and
            # any shares sold. Same-bar sale proceeds cannot fund that purchase.
            reserve = cash
            top = bottom = assets = 0.
            for z in sorted(pos):
                p = pos[z]
                j = p.sid
                raw_day = s.bars(d, j)
                bar = raw_day[k]
                op, high, low, close, volume, _ = bar
                top += p.shares * (high / 100. if close else p.mark)
                bottom += p.shares * (low / 100. if close else p.mark)
                if t >= p.due and op / 100. > s.down[d, j] + .001 and volume:
                    assert d > p.owner
                    want = p.shares
                    take = want if want <= .01 * volume else min(int(want // 100), volume // 10000)*100
                    if take:
                        px = pricing(bar)
                        fee = costs(px*take, 1)
                        reserve -= fee
                        cash += px*take - fee
                        assert cash >= -1e-7 and take <= volume*.01
                        p.pnl += px*take - fee
                        p.sales += 1
                        p.shares -= take
                        fees += fee
                        max_sell = max(max_sell, take / volume)
                        orders.append([d, k, j, 1, want, take, px, fee, cash, 1 if p.shares else 2,
                                       p.owner, p.due, z, p.carry, value, 0., 0, -1, p.due, 0, 0])
                        if not p.shares:
                            cnt["count"] += 1
                            cnt["wins"] += int(p.pnl > 0)
                            cnt["split"] += int(p.sales > 1)
                            cnt["carryEntries"] += p.carry
                            cnt["carryWins"] += p.carry * int(p.pnl > 0)
                            del pos[z]
                            continue
                if close > 0:
                    p.mark = close / 100.
                if k == 47 and s.close[d, j] > 0:
                    p.mark = float(s.close[d, j])
                if d > p.owner or k == 47:
                    p.high = max(p.high, p.mark)
                if t + 1 == p.due and not legacy:
                    decision = extend(p, d, k, raw_day, s, int(cfg.rule[p.owner]), int(cfg.horizon[p.owner]))
                    p.due = decision[6]
                    checks.append(decision)
                assets += p.shares * p.mark
            value = cash + assets
            for best, worst in ((reserve+top, reserve+bottom), (value, value)):
                week_peak = max(week_peak, best)
                peak = max(peak, best)
                weekly[week, 1] = min(weekly[week, 1], worst / week_peak - 1.)
                mdd = min(mdd, worst / peak - 1.)
            if weekly[week, 1] <= -cfg.pause[d] / 10000.:
                blocked = True
        row = ledger[d - s.first]
        row[:11] = (value, cash, weekly[week, 1], len(pos), int(blocked), status, ix, at, before,
                    proposed, available)
        for slot, p in pos.items():
            row[11+3*slot:14+3*slot] = (p.sid, p.shares, p.shares*p.mark)
        assert abs(cash + sum(row[13::3]) - value) < 1e-6
        weekly[week, 0] = value / monday - 1.
        exposure.append(1 - cash / value)
        cnt["overlap"] += int(len(pos) > 1)

    ret, dd = weekly.T
    stats = dict(weeks=n, ret=ret.mean(), dd=dd.mean(), worst=dd.min(), mdd=mdd,
                 total=value/1e5-1, count=cnt["count"], win=cnt["wins"]/max(1, cnt["count"]),
                 vol=ret.std(), exposure=np.mean(exposure), breaches=int((dd < -.03).sum()),
                 open=len(pos), denied=cnt["denied"], split=cnt["split"], gap=cnt["gap"],
                 maxWeight=max_weight, maxBuy=max_buy, maxSell=max_sell, fees=fees,
                 hits=int((ret >= .018).sum()), overlap=cnt["overlap"], peakNames=cnt["peakNames"],
                 extra=cnt["extra"], duplicate=cnt["duplicate"], filtered=0, busy=cnt["busy"],
                 maxClose=max(exposure), carryEntries=cnt["carryEntries"], carryWins=cnt["carryWins"],
                 halves=0, accelerated=0, stops=0, capped=0, trails=0,
                 lastRet=ret[-52:].mean(), lastDD=dd[-52:].mean())
    assert cnt["entries"] == stats["count"] + len(pos)
    cmp.check("orders", np.asarray(orders).reshape(-1, 21), np.asarray(a["orders"]).reshape(-1, 21))
    cmp.check("reviews", np.asarray(checks).reshape(-1, 15), np.asarray(a.get("reviews", [])).reshape(-1, 15))
    cmp.check("daily", ledger, a["daily"])
    cmp.check("weekly", weekly, a["weekly"], 1e-11)
    assert not set(FIELDS).difference(a["stats"])
    fields = [k for k in stats if k in a["stats"]]
    cmp.check("stats", [stats[k] for k in fields], [a["stats"][k] for k in fields], 1e-9)
    return dict(days=len(ledger), weeks=n, orders=len(orders), entries=cnt["entries"],
                reviews=len(checks), extensions=sum(int(c[14] == 1) for c in checks),
                actions=cnt["adjustments"], signals=cnt["signals"], noon=cnt["noon"],
                ret=float(stats["ret"]), dd=float(stats["dd"]), mdd=float(mdd), total=value/1e5-1,
                splits=cnt["split"], maxError=dict(cmp.errors))


# Each value is a bar CLOSE. The 23rd index is 11:30, followed by a 13:00 open.
LEGACY = (0, 1, 2, 3, 5, 8, 11, 17, 22, 29, 38, 44)
SEARCH = (range(45), LEGACY, (0, 38, 44), range(6), range(1, 6), range(6, 12),
          range(12, 24), range(24, 33), range(33, 45), range(1, 24), range(24, 45),
          range(0, 45, 3), range(1, 45, 3), range(2, 45, 3), *((x,) for x in LEGACY))
PENALTY = (0., .125, .25, .375, .5, .625, .75, 1., 1.25, 1.5)


class Selector:
    """Re-rank from the two R25 predictions, without reading its retained winners."""
    def __init__(self, m, s):
        self.s = s
        with np.load(INPUT / f"policy{m}.npz") as v:
            rows = v["ix"]
        raw_ids = np.load(INPUT / "rows.npy", mmap_mode="r")
        self.ids = raw_ids[rows]
        self.first = int(np.searchsorted(self.ids[:, 0], s.first))
        idx = rows[self.first:]
        d, u = self.ids[self.first:, :2].T
        self.window = d * 45 + u
        assert np.all(np.diff(self.window) >= 0)
        with np.load(INPUT / "alpha.npz") as alpha:
            linear, tree = alpha["pred"][idx, :2].transpose(1, 0, 2)
            self.prior = alpha["prior"][self.window]
        self.blend = .36 * linear + .64 * tree
        self.spread = np.abs(linear - tree)
        assert all(np.isfinite(x).all() for x in (self.prior, self.blend, self.spread))
        br, avg, vw, hit, seal, trend, broken, up, dn, breakout, n, _, leaders = s.market.transpose(2, 0, 1)
        hot = (trend > 0) & (broken <= .5)
        special = ((seal > 0) & hot, (hit > 0) & (up > dn) & (br >= .4),
                   (vw >= .5) & (breakout >= .15) & (leaders > .5))[m]
        self.environ = (n > 0, br >= .45, (br >= .55) & (avg < .0125), special,
                        (up > dn) & (vw >= .30), (vw >= .6) & (breakout >= .15), hot)
        self.cache = {}

    def table(self, rank, sale):
        if (rank, sale) in self.cache:
            return self.cache[rank, sale]
        score = self.blend - np.float32(PENALTY[rank]) * self.spread + self.prior
        if sale == 4:
            score[:, 3] /= np.float32(np.sqrt(2.))
            chosen = np.argmax(score, axis=1)
            values = score[np.arange(len(score)), chosen]
        else:
            chosen = np.full(len(score), sale)
            values = score[:, sale]
        # First tied row in a time bucket wins. A non-positive maximum fails gate 2.
        start = np.flatnonzero(np.r_[True, np.diff(self.window) != 0])
        lengths = np.diff(np.r_[start, len(values)])
        peaks = np.maximum.reduceat(values, start)
        winner = np.minimum.reduceat(np.where(values == np.repeat(peaks, lengths),
                                              np.arange(len(values)), len(values)), start)
        winners = winner[peaks > 0]
        table = np.full((self.s.end * 45, 2), -1, dtype=np.int32)
        table[self.window[winners], 0] = winners + self.first
        table[self.window[winners], 1] = np.take(DUE, chosen[winners])
        self.cache[rank, sale] = table.reshape(self.s.end, 45, 2)
        return self.cache[rank, sale]

    def prepare(self, a):
        plan = np.asarray(a["plan"])
        assert plan.shape == (self.s.end - self.s.first, 9)
        assert np.isfinite(plan).all() and np.array_equal(plan, plan.astype(int))
        params = np.zeros((self.s.end, 9), int)
        params[self.s.first:] = plan
        _, _, _, _, rule, horizon, budget, cap, pause = params.T
        cfg = SimpleNamespace(rule=rule, horizon=horizon, budget=budget, cap=cap, pause=pause)
        selected = np.full((self.s.end, 4), -1, dtype=int)
        for d in range(self.s.first, self.s.end):
            tm, rank, env, sale, r, h, weight, slots, lock = params[d]
            assert 0 <= weight <= 100
            if not weight:
                continue
            assert 1 <= slots <= 3 and lock > 0 and 1 <= h <= 5 and 0 <= r <= 16
            assert 0 <= tm < len(SEARCH) and 0 <= rank < len(PENALTY) and 0 <= env < 7 and 0 <= sale <= 4
            winners = self.table(rank, sale)[d]
            for u in SEARCH[tm]:
                if self.environ[env][d, u] and winners[u, 0] >= 0:
                    ix, due = winners[u]
                    assert tuple(self.ids[ix, :2]) == (d, u)
                    selected[d] = ix, u, self.ids[ix, 2], due
                    break
        return cfg, selected


def run():
    s = raw()
    s.bars = lru_cache(maxsize=4096)(lambda d, j: s.tape[d, j].tolist())
    report = dict(ok=True, first=s.dates[0], last=s.dates[-1], days=len(s.dates), weeks=156,
                  models={}, notes=[
                      "根据原有候选顺序和两套预测重新排名，按每日计划选出首个合格时点。未重新训练预测模型。",
                      "逐根重算前收信号、次根买入、持仓复权、延期决策、分批退出、现金、净值与回撤。",
                      "账户合计是平行历史实验的核对工作量，同一市场交易可能重复出现。"])
    totals = Counter()
    maxima = Counter()
    for m, who in enumerate(("moon", "bibabu", "laiqu")):
        pack = read(PUB / f"{who}.json")
        assert pack["days"] == s.dates and pack["accounts"]
        chooser = Selector(m, s)
        summary, worst, accounts = Counter(), Counter(), {}
        for name, account in pack["accounts"].items():
            try:
                cfg, picked = chooser.prepare(account)
                result = replay(account, s, cfg, picked)
            except Exception as exc:
                raise AssertionError((who, name, str(exc))) from exc
            accounts[name] = result
            summary["accounts"] += 1
            for key in ("orders", "entries", "reviews", "extensions", "actions", "signals", "noon", "splits"):
                summary[key] += result[key]
            for key, v in result["maxError"].items():
                worst[key] = max(worst[key], v)
                maxima[key] = max(maxima[key], v)
        summary["accountDays"] = summary["accounts"] * len(s.dates)
        summary["accountWeeks"] = summary["accounts"] * 156
        totals.update(summary)
        report["models"][who] = dict(totals=dict(summary), maxError=dict(worst), accounts=accounts)
        print(who, dict(summary), dict(worst), flush=True)
        del chooser, pack
        s.bars.cache_clear()
    report["totals"] = dict(totals)
    report["maxError"] = dict(maxima)
    (PUB / "audit.json").write_text(json.dumps(report, ensure_ascii=False, allow_nan=False,
                                               separators=(",", ":")), encoding="utf-8")
    print("Audit passed", dict(totals), flush=True)


def fixture():
    """Synthesize a T+1 book with noon entries, capacity splits and a corporate action."""
    fixtures = {"np": np}

    def read_only_def(file, name):
        tree = ast.parse(file.read_text(encoding="utf-8-sig"))
        node, = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == name]
        node.decorator_list = []
        exec(compile(ast.Module(body=[node], type_ignores=[]), file.name, "exec"), fixtures)
        return fixtures[name]

    for key in ("fee", "px"):
        read_only_def(ROOT.parent / "round8/sim8.py", key)
    old = read_only_def(ROOT.parent / "round16/engine16.py", "run")
    new = read_only_def(ROOT / "engine26.py", "run26")
    days = 13
    tape = np.empty((days, 3, 48, 6), dtype=np.int64)
    tape[:] = [1000, 1005, 995, 1000, 1000000, 100000]
    tape[2, 0, :, 4:] = [20000, 2000]
    tape[3, 0, :, 4:] = [30000, 3000]
    tape[3, 0, 42, 0] = 900
    tape[7, 1, 1, 0] = 1050
    tape[8, 2, 1, 4] = 5000
    tape[9, 0, 10:12, 2] = 900
    ratio = np.ones((days, 3))
    ratio[2, 0] = 1.025
    weeks = np.arange(days) // 5
    names = [0, 0, 1, 2, 0, 1, 2, 1, 2, 0, 1, 2, 0]
    ids = np.asarray([[d, 23 if d == 1 else 0, j, 5] for d, j in enumerate(names)])
    cfg = np.tile([0, 2, -1, -1, 0, 40, 300], (days, 1))
    src = np.zeros((1, days, 5), dtype=int)
    src[0, 1, 3] = 3
    src[0, 2, 3] = 2
    selected = np.column_stack((np.arange(days), ids[:, 1:3], np.take(DUE, src[0, :, 3])))
    s = SimpleNamespace(first=1, end=days, tape=tape, ratio=ratio, weeks=weeks, lot=np.array([100, 100, 200]),
                        close=np.full_like(ratio, 10.), up=np.full_like(ratio, 11.),
                        down=np.full_like(ratio, 9.), hi=np.full_like(ratio, 9.99),
                        market=np.full((days, 45, 1), .65), bars=lambda d, j: tape[d, j].tolist())
    args = (np.array([[0, 0, 0, 0, 0, 1, 0, 0]]), 0, True, src, np.arange(days)[None, :],
            ids, tape, ratio, s.lot, s.close, s.up, s.down, weeks, np.array([1.]), np.zeros(days),
            np.asarray([[1, q, 0, 0] for q in DUE]), np.arange(days), ids[:, 1:2],
            np.array([.01]), np.zeros_like(ratio), np.zeros(days))
    for style in [-1, 0, 5, 12, 14]:
        policy = np.tile([max(0, style), 5], (days, 1))
        setting = SimpleNamespace(budget=cfg[:, 5], cap=cfg[:, 1], pause=cfg[:, 6],
                                  rule=policy[:, 0], horizon=policy[:, 1])
        test = old(1, days, cfg, *args) if style < 0 else new(
            1, days, cfg, policy, s.hi, s.market[:, :, 0], *args)
        account = dict(stats=dict(zip(FIELDS, test[0], strict=True)), daily=test[3].tolist(),
                       orders=test[4].tolist(), weekly=np.column_stack(test[1:3]).tolist(),
                       reviews=[] if style < 0 else test[5].tolist())
        result = replay(account, s, setting, selected, legacy=style < 0)
        assert result["entries"] and result["noon"] == 1 and result["actions"] > 0
        if style < 0:
            assert result["splits"] > 0
        if style == 12:
            assert result["extensions"] > 0
        # Demonstrate that a one-cent cash discrepancy cannot pass silently.
        account["daily"][0][1] += .01
        try:
            replay(account, s, setting, selected, legacy=style < 0)
        except AssertionError as error:
            assert error.args[0][0] == "daily"
        else:
            raise AssertionError("mutated cash not detected")
        print("Fixture passed", style, result, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Please enable Python assertions")
    if sys.argv[1:] == ["--selftest"]:
        fixture()
    elif len(sys.argv) == 1:
        run()
    else:
        raise SystemExit("Usage: python -B audit26.py [--selftest]")
