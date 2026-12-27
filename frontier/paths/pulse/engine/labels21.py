"""Independent 45,000-yuan event labels on the cleaned R18 tape.

Run python -B labels21.py from round21 with STOCKDATA configured. The NPZ
is saved before the R16 replay audit. --audit-only rechecks the saved file.
"""
from pathlib import Path
import argparse
import os
import sys
import json

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
BUILD = HERE / "build"
CLEAN = WORK / "round18/clean"
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(BUILD/"numba-labels21")
os.environ["NUMBA_NUM_THREADS"] = "3"
for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
sys.path.insert(0, str(WORK/"round19"))
import numpy as np
from numba import njit, prange
from base19 import info19, rows19, clock, T, N, offset, ds, date


INITIAL = 100_000.
BUDGET = 45_000.
SPREAD = .01
KINDS = (0, 3, 15)
EXITS = (0, 42, 90, 186)
OUTPUT = BUILD / "labels.npz"
SEED = 210045


def stamp(slot):
    k = int(clock[slot])+1
    minute = 570 + k*5 + 90*(k>24)
    return f"{minute//60:02d}:{minute%60:02d}"


def inputs():
    ids = np.memmap(CLEAN/"build/ids.i32", "i4", "r").reshape(-1, 4)
    assert ids.shape == (2720838, 4) and not ids.flags.writeable
    d,u,j,_ = ids.T
    assert d.min() >= 0 and d.max() < T and j.min() >= 0 and j.max() < N
    assert np.array_equal(np.unique(u), np.arange(12)) and np.all(np.diff(d*12+u) >= 0)
    assert clock.tolist() == [0, 1, 2, 3, 5, 8, 11, 17, 22, 29, 38, 44]
    tape, fac, lot, cl, up, dn = info19()
    assert not tape.flags.writeable and tape.shape == (T, N, 48, 6)
    assert (fac > 0).all() and np.isfinite(fac).all()
    # The first ratio cannot affect a label (all accounts start in cash).
    ratio = np.ones_like(fac, dtype=np.float64)
    ratio[1:] = fac[1:] / fac[:-1]
    assert np.shape(up) == np.shape(dn) == np.shape(ratio) == (T, N)
    return ids, tape, ratio, lot, cl, up, dn


@njit(cache=True)
def price(b):
    return max(b[2]/100., min(b[1]/100., b[5]*100./max(1, b[4])))


@njit(cache=True)
def charge(value, sell, slip):
    return max(5., .0003*value) + value*(.00001+.0005*sell+slip)


@njit(cache=True)
def entry(d, j, k, late, slip, tape, lot, up, dn):
    """Use the original signal even when the order is delayed."""
    s = tape[d, j, k]
    b = tape[d, j, k+1+late]
    if s[3] <= 0 or s[4] <= 0 or b[4] <= 0:
        return 0, 0., 0., 4
    reference, opening = s[3]/100., b[0]/100.
    if opening <= dn[d,j]+.001 or opening >= up[d,j]-.001:
        return 0, 0., 0., 4
    if abs(opening/reference - 1.) > SPREAD + 1.e-8:
        return 0, 0., 0., 5
    reserve = reference*(1.+SPREAD)
    budget = max(0., min(BUDGET, INITIAL-6.))
    wanted = int(min(budget/(reserve*(1.00031+slip)), s[4]*.01)/100)*100
    take = min(wanted, int(b[4])//10000*100)
    if take < lot[j]:
        return 0, 0., 0., 6
    px = price(b)
    value = take*px
    fee = charge(value, 0, slip)
    if value+fee > INITIAL:
        return 0, 0., 0., 7
    return take, px, fee, 1


@njit(cache=True)
def sale(d, j, planned, amount, buy, expense, slip, tape, ratio, dn, trace):
    """Defer through zero volume, down-limit opens and partial sales until d+7."""
    remaining = float(amount)
    net = -(amount*buy + expense)
    fees = expense
    legs = 0
    for day in range(d+1, min(len(tape), d+8)):
        remaining *= ratio[day, j]
        first = max(0, planned - (day-d-1)*48)
        for k in range(first, 48):
            b = tape[day, j, k]
            if b[4] <= 0 or not b[0]/100. > dn[day, j]+.001:
                continue
            qty = remaining if remaining <= b[4]*.01 else min(int(remaining//100), int(b[4])//10000)*100.
            if qty <= 0:
                continue
            px = price(b)
            value = qty*px
            fee = charge(value, 1, slip)
            if len(trace):
                trace[legs, 0] = day
                trace[legs, 1] = k
                trace[legs, 2] = qty
                trace[legs, 3] = px
                trace[legs, 4] = fee
            legs += 1
            fees += fee
            net += value-fee
            remaining -= qty
            if remaining == 0.:
                return net/BUDGET, fees/BUDGET, legs
    return np.nan, np.nan, legs


@njit(cache=True, parallel=True)
def generate(ids, tape, ratio, lot, up, dn, times):
    y = np.zeros((len(ids), 3, 4), dtype=np.float64)
    fees = np.zeros_like(y)
    filled = np.zeros((len(ids), 3), dtype=np.float64)
    empty = np.empty((0, 5), dtype=np.float64)
    for i in prange(len(ids)):
        d, u, j, _ = ids[i]
        for q in range(3):
            late = int(q != 0)
            slip = .002 if q == 2 else .001
            qty, px, cost, state = entry(d, j, times[u], late, slip, tape, lot, up, dn)
            if state != 1:
                continue
            filled[i, q] = qty*px/BUDGET
            for h in range(4):
                y[i, q, h], fees[i, q, h], _legs = sale(
                    d, j, EXITS[h]+late, qty, px, cost, slip, tape, ratio, dn, empty)
    return y, fees, filled


def create(data):
    ids, tape, ratio, lot, cl, up, dn = data
    y, fees, filled = generate(ids, tape, ratio, lot, up, dn, clock)
    assert np.isfinite(filled).all() and (filled >= 0).all()
    assert not np.isinf(y).any() and not np.isinf(fees).any()
    assert np.array_equal(np.isnan(y), np.isnan(fees))
    assert (y[filled == 0] == 0).all() and (fees[filled == 0] == 0).all()
    assert (fees[np.isfinite(fees)] >= 0).all()
    pending = BUILD / "labels.pending.npz"
    np.savez(pending, ids=ids, y=y, fees=fees, filled=filled)
    pending.replace(OUTPUT)
    print("saved", OUTPUT.name, y.shape, "entries", (filled > 0).sum(0).tolist(),
          "unclosed", np.isnan(y).sum((0, 2)).tolist(), flush=True)


def sample(ids, ratio, y, filled):
    rng = np.random.default_rng(SEED)
    d, u, j = ids[:, :3].T
    chosen = []
    def draw(mask, n):
        rows = np.flatnonzero(mask)
        chosen.extend(rng.choice(rows, min(n, len(rows)), replace=False).tolist())
    for slot in range(12):
        draw((u == slot) & (d+7 < T), 60)
    draw(d+7 >= T, 7)
    draw((d+7 < T) & np.isnan(y).any((1, 2)), 7)
    draw((filled == 0).any(1), 7)
    adjusted = np.zeros(len(ids), dtype=bool)
    for shift in range(1, 5):
        adjusted |= (d+shift < T) & (ratio[np.minimum(T-1, d+shift), j] != 1.)
    draw(adjusted & (filled[:, 0] > 0), 7)
    chosen += [int(np.unravel_index(pos, y.shape)[0]) for pos in (np.nanargmin(y), np.nanargmax(y))]
    chosen.append(int(np.unravel_index(filled.argmax(), filled.shape)[0]))
    return sorted(set(chosen))


def audit(data, y, fees, filled):
    """Use the production engine on one isolated event, with exact fill logs."""
    sys.path.insert(0, str(WORK/"round16"))
    from engine16 import run
    ids, tape, ratio, lot, cl, up, dn = data
    week = (((ds-ds[0]).days.to_numpy()+ds[0].day_of_week)//7).astype(np.int64)
    cfg = np.array([[0, 1, -1, -1, 0, 45, 100000]], "i")
    protect = np.array([[0, 0, 0, 0, 0, 1, 0, 0]], "i")
    src = np.zeros((1, T, 5), "i")
    picks = np.full((1, T), -1, "i")
    policies = np.array([[1, t, t, 0] for t in EXITS], "i")
    aux = (week, np.array([1.]), np.zeros(len(ids), "i1"), policies,
           np.arange(len(ids), dtype="i4"), clock[ids[:, 1], None].astype("i1"),
           np.array([SPREAD]), np.zeros((T, N), "i2"), np.zeros(T))
    samples = sample(ids, ratio, y, filled)
    trace = np.empty((7*48, 5))
    peak = dict(netYuan=0., feesYuan=0., filledYuan=0., leg=0.)
    counts = dict(noBuy=0, closed=0, censored=0, split=0, adjusted=0, deferred=0, exits=0)
    def check(name, x, z):
        diff = float(np.max(np.abs(np.asarray(x) - z), initial=0.))
        if not diff <= 1.e-7:
            raise ValueError(f"{i} {kind} {horizon}: {name} max difference {diff}")
        peak[name] = max(peak[name], diff)
    for i in samples:
        day, slot, stock, _ = ids[i]
        d, j = int(day), int(stock)
        picks[0, d] = i
        for q, kind in enumerate(KINDS):
            lag = int(kind != 0)
            slip = .002 if kind == 15 else .001
            size, px, cost, state = entry(d, j, int(clock[slot]), lag, slip, tape, lot, up, dn)
            for h, horizon in enumerate(EXITS):
                src[0, d, 3] = h
                stats, _, _, daily, orders = run(d, min(d+8, T), cfg, protect, kind, True,
                                              src, picks, *data, *aux)
                assert daily[0, 5] == state and daily[0, 6] == i
                if not len(orders):
                    assert state != 1 and stats[18] == 0 and stats[5] == 0
                    assert filled[i, q] == y[i, q, h] == fees[i, q, h] == 0.
                    counts["noBuy"] += 1
                    continue
                buy, sales = orders[0], orders[1:]
                assert state == 1 and buy[3] == 0 and (sales[:, 3] == 1).all()
                assert buy[2] == j and (sales[:, 2] == j).all() and (sales[:, 0] > d).all()
                check("leg", buy[[0, 1, 5, 6, 7]], [d, clock[slot]+1+lag, size, px, cost])
                check("filledYuan", filled[i, q]*BUDGET, buy[5]*buy[6])
                _, _, n = sale(d, j, horizon+lag, size, px, cost, slip, tape, ratio, dn, trace)
                assert len(sales) == n
                check("leg", trace[:n], sales[:, [0, 1, 5, 6, 7]])
                counts["exits"] += n
                counts["split"] += int(n > 1)
                if n:
                    first = (sales[0, 0]-d-1)*48+sales[0, 1]
                    assert first >= horizon+lag
                    counts["deferred"] += int(first > horizon+lag)
                    counts["adjusted"] += int((ratio[d+1:int(sales[-1, 0])+1, j] != 1.).any())
                if stats[11] > 0:
                    assert np.isnan(y[i, q, h]) and np.isnan(fees[i, q, h])
                    counts["censored"] += 1
                else:
                    assert stats[6] == 1 and n > 0 and sales[-1, 9] == 2
                    check("netYuan", y[i, q, h]*BUDGET, daily[-1, 0]-INITIAL)
                    check("netYuan", y[i, q, h]*BUDGET, stats[5]*INITIAL)
                    check("feesYuan", fees[i, q, h]*BUDGET, stats[18])
                    counts["closed"] += 1
        picks[0, d] = -1
    cases = len(samples)*12
    assert counts["noBuy"]+counts["closed"]+counts["censored"] == cases
    assert min(counts.values()) > 0
    samples_by_time = {stamp(k):int(np.count_nonzero(ids[samples, 1]==k)) for k in range(12)}
    assert min(samples_by_time.values()) >= 60
    return dict(seed=SEED, rows=len(samples), cases=cases, sampledIndices=samples,
                samplesBySlot=samples_by_time, **counts,
                maxError=peak, passed=True)


def compare20(ids, y, fees, filled):
    """Check each stored scalar (including the NaN mask) in R20 row order."""
    selected = np.flatnonzero(np.isin(ids[:, 1], (0, 10, 11)))
    assert len(selected) == 738134
    checks = {}
    with np.load(WORK/"round20/build/labels.npz") as old:
        for name, values in (("ids", ids), ("y", y), ("fees", fees), ("filled", filled)):
            ref = old[name]
            assert ref.shape == (len(selected), *values.shape[1:]) and values.dtype == ref.dtype
            missing = 0
            for i in range(0, len(ref), 16_384):
                take = slice(i, i+16_384)
                actual, expected = values[selected[take]], ref[take]
                if not np.array_equal(actual, expected, equal_nan=True):
                    np.testing.assert_array_equal(actual, expected, err_msg=f"{name} after {i} R20 rows")
                missing += int(np.isnan(actual).sum())
            checks[name] = dict(count=int(ref.size), missing=missing, mismatches=0)
    return dict(rows=len(selected), fields=checks,
                bySlot={stamp(k):int(np.sum(ids[:, 1]==k)) for k in (0, 10, 11)}, passed=True)


def report(data):
    with np.load(OUTPUT) as z:
        ids, y, fees, filled = (z[k] for k in ("ids", "y", "fees", "filled"))
    np.testing.assert_array_equal(data[0], ids)
    assert y.shape == fees.shape == (len(ids), 3, 4) and filled.shape == (len(ids), 3)
    overlap = compare20(ids, y, fees, filled)
    print("R20 overlap", overlap, flush=True)
    test = audit(data, y, fees, filled)
    mature = ids[:, 0]+7 < T
    ready = np.isfinite(y).all((1, 2))
    result = dict(
        rows=len(ids), start=date(ids[0, 0]), end=date(ids[-1, 0]), kinds=list(KINDS),
        horizons=["T+1 09:30", "T+1 14:30", "T+2 14:30", "T+4 14:30"],
        initial=INITIAL, budget=BUDGET, spread=SPREAD, mature=int(mature.sum()),
        matureComplete=int((mature & ready).sum()), matureIncomplete=int((mature & ~ready).sum()),
        bySlot={stamp(u):int((ids[:, 1] == u).sum()) for u in range(12)},
        bought=(filled > 0).sum(0).tolist(), noBuy=(filled == 0).sum(0).tolist(),
        beyondBudget=(filled > 1).sum(0).tolist(), maxFilled=filled.max(0).tolist(),
        censored=np.isnan(y).sum(0).tolist(), matureCensored=np.isnan(y[mature]).sum(0).tolist(),
        lastSevenKnown=np.isfinite(y[~mature]).sum(0).tolist(),
        minNet=np.nanmin(y, axis=0).tolist(), maxNet=np.nanmax(y, axis=0).tolist(),
        audit=test, overlapR20=overlap,
        schema={k:dict(dtype=str(v.dtype), shape=list(v.shape)) for k,v in
                (("ids",ids),("y",y),("fees",fees),("filled",filled))},
        index="保留第十八轮清洗版全部原始行号及十二个收线时点。与第二十轮重叠的三个时点逐行核对四个数组，含未平仓空值位置。",
        basis="逐条按初始现金10万元、45%预算独立模拟，不叠加持仓或周内限制。各列为净损益、双边费用含滑点、实际买入金额分别除以45000元。净损益已扣费，不能重复扣减。成交金额以模拟成交均价计，可能超过名义预算。未买到三项均为零。",
        clock="依次为常规、买卖各延迟一根、买卖各延迟一根且单边滑点由千一升至千二。信号收线后下一根起买，延迟不更新参照。开价相对信号收线限正负1%，成交均价按量额计算并限制在当根高低价内。佣金万三且每笔至少5元，另收十万一过户，卖出印花万五。",
        execution="买单按信号与成交两根各1%容量约束。自目标时刻开始按每根1%容量卖出，执行第十六轮复权、整手与触限顺延规则。最晚至信号日后第七个交易日，未卖完的收益与费用均为空，保留买入金额。尾七日已知部分保留。未截尾，训练须另限 d+7 早于训练截止边界。",
        verification="抽样含各时段、未成交、未能平完、复权、样本尾端及极值。每一条在全部三种执行方式与四个期限分别调用第十六轮账户引擎，核对买卖逐笔时刻、股数、价格、费用、平仓后净损益。差额以元或该字段原单位计。")
    (HERE/"release/labels.json").write_text(json.dumps(result, ensure_ascii=False,
        allow_nan=False, separators=(",", ":")), encoding="utf-8")
    print({k:v for k,v in test.items() if k != "sampledIndices"}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    (HERE/"release").mkdir(exist_ok=True)
    loaded = inputs()
    if not args.audit_only:
        create(loaded)
    report(loaded)
