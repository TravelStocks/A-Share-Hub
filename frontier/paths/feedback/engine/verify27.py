"""Independent R27 market census. No dependency on the capture or trading engine."""
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
INPUT = HERE.parent / "round18/clean/cache"
RELEASE = HERE / "release"
sys.path.insert(0, str(HERE.parent / "round18"))
from common18 import T, N, date, start, offset, codes

FIRST = 21
GROUPS = ["当日有效股", "昨日封板", "昨日首板", "昨日连板", "昨日炸板"]
COLUMNS = """count ret overnight intraday advancing aboveOpen loss5 gain5 touched sealed limitDown cash""".split()
TIMES = [f"{t//60:02d}:{t%60:02d}" for t in (*range(575, 691, 5), *range(785, 886, 5))]
assert len(TIMES) == 45 and TIMES[23:25] == ["11:30", "13:05"]


def opening():
    """Forward-only reference prices. Round the daily limits to one-cent ticks."""
    with np.load(INPUT / "daily.npz") as z:
        close, high, fac, st, industry = [z[k] for k in ("cl", "hi", "fac", "st", "groups")]
    growth = np.asarray(codes.str.startswith(("30", "68")))
    prev = np.full(N, np.nan, dtype=np.float32)
    ref = np.empty_like(fac)
    lock = np.empty_like(st, dtype=bool)
    hit = np.empty_like(lock)
    for i in range(len(fac)):
        ref[i] = np.floor(prev / fac[i] * 100 + .50001)
        top = (ref[i] * (11 + growth) + 5) // 10
        lock[i] = (st[i] == 0) & (np.rint(close[i].astype(float)*100) >= top)
        hit[i] = (st[i] == 0) & (np.rint(high[i].astype(float)*100) >= top)
        valid = np.isfinite(close[i])
        prev[valid] = close[i, valid] * fac[i, valid]
    with np.load(INPUT / "features.npz") as z:
        assert np.array_equal(ref, np.rint(z["ref"]*100), equal_nan=True)
        assert np.array_equal(lock, z["lmt"]) and np.array_equal(hit, z["hit"])
    del high, prev
    for d in range(FIRST, T):
        i = d + offset
        p = i - 1
        active = ((st[p] == 0) & (st[i] == 0) & (fac[p] == fac[i]) & (industry[p] > 0)
                  & np.isfinite(ref[i]) & (ref[i] > 0) & (abs(ref[i]/100 - close[p]) < .004))
        j = np.flatnonzero(active)
        base = ref[i, j].astype(np.int64)
        up = (base * (11 + growth[j]) + 5) // 10
        dn = (base * (9 - growth[j]) + 5) // 10
        sealed = lock[p, j]
        yesterday = (sealed, sealed & ~lock[p-1, j], sealed & lock[p-1, j], hit[p, j] & ~sealed)
        yield d, j, base[:, None], up[:, None], dn[:, None], yesterday


def calculate(tape, ref, up, dn, yesterday):
    """All current-session dependencies run from left to right along axis one."""
    o, h, l, c, v, a = np.moveaxis(tape, -1, 0)
    op = o[:, :1]
    bar_ok = ((l > 0) & (l <= c) & (l <= o) & (c <= h) & (o <= h)
              & (v > 0) & (a > 0) & (h <= up) & (l >= dn))
    alive = np.logical_and.accumulate(bar_ok, axis=1)
    peak = np.maximum.accumulate(h, axis=1)
    cash = np.cumsum(a, axis=1, dtype=np.int64)
    move = c / ref - 1
    gain = (c > ref)
    cols = [move, np.broadcast_to(op / ref - 1, c.shape), c / np.maximum(1, op) - 1, gain,
            c > op, 100 * c.astype(np.int64) <= 95 * ref, 100 * c.astype(np.int64) >= 105 * ref,
            peak >= up, c >= up, c <= dn]
    out = np.zeros((c.shape[1], 5, 12), dtype=np.float64)
    for g, rows in enumerate((slice(None), *yesterday)):
        keep = alive[rows]
        n = keep.sum(axis=0)
        out[:, g, 0] = n
        divisor = np.maximum(n, 1)
        for k, values in enumerate(cols, 1):
            out[:, g, k] = np.where(keep, values[rows], 0).sum(axis=0, dtype=np.float64) / divisor
        out[:, g, 11] = np.where(keep, cash[rows], 0).sum(axis=0, dtype=np.int64) / 1e6
    # R25 used a stricter numerical test (return > 1bp). Recompute it separately.
    old_up = (alive & (move > .0001)).sum(axis=0)
    marginal = (alive & gain & (move <= .0001)).sum(axis=0)
    exact5 = np.count_nonzero(alive & (100 * c.astype(np.int64) == 105 * ref))
    exact_loss5 = np.count_nonzero(alive & (100 * c.astype(np.int64) == 95 * ref))
    return out, old_up, marginal, exact5, exact_loss5


def main():
    state = np.load(HERE / "build/state.npy", mmap_mode="r")
    old = np.load(HERE.parent / "round25/build/market.npy", mmap_mode="r")
    assert state.dtype == np.float64 and state.shape == (T, 45, 5, 12)
    assert not state[:FIRST].any() and np.isfinite(state).all()
    meta = json.loads((RELEASE / "calendar.json").read_text(encoding="utf-8-sig"))
    assert meta["groups"] == GROUPS and meta["times"] == TIMES
    assert meta["days"] == [date(d) for d in range(start, T)]
    assert meta["slots"] == (T-start)*45
    global_max = np.zeros((5, 12))
    # Only cash is affected by summing in different currency units.
    atol = np.array([0., 1e-12, 1e-12, 1e-12, 0., 0., 0., 0., 0., 0., 0., 1e-8])
    errors = np.zeros((5, 12), dtype=np.int64)
    differences, sample, examples = [], [], []
    checks = np.linspace(FIRST, T-1, 45, dtype=int)
    cuts = {int(day): int(i) for i, day in enumerate(checks)}
    old_max = np.zeros(7)
    for d, j, ref, up, dn, yesterday in opening():
        raw = np.memmap(INPUT / "bars-all.i32", "i4", "r", offset=d * N * 48 * 6 * 4,
                        shape=(N, 48, 6))
        tape = raw[j, :45]
        del raw
        calc, previous, tiny, exact, decline = calculate(tape, ref, up, dn, yesterday)
        s = state[d]
        dif = np.abs(calc - s)
        global_max = np.maximum(global_max, dif.max(0))
        errors += (dif > atol).sum(0)
        if (dif > atol).any() and len(examples) < 4:
            u, g, k = np.argwhere(dif > atol)[0]
            examples.append([date(d), TIMES[u], GROUPS[g], COLUMNS[k], float(calc[u,g,k]), float(s[u,g,k])])
        if d in cuts:
            stop = cuts[d] + 1
            shorter = calculate(tape[:, :stop].copy(), ref, up, dn, yesterday)[0]
            assert np.all(np.abs(shorter - calc[:stop]) <= atol)
            sample.append((date(d), TIMES[stop-1]))
        n = s[:, 0, 0]
        assert (n > 0).all()
        assert (np.diff(s[:, :, 0], axis=0) <= 0).all()
        assert (s[s[:, :, 0] == 0] == 0).all()
        assert (s[:, :, 9] <= s[:, :, 8]).all()
        # First boards and consecutive boards partition yesterday's closing limits.
        assert np.array_equal(s[:, 1, 0], s[:, 2:4, 0].sum(1))
        weighted = s[:, 1:4, 1:11] * s[:, 1:4, 0:1]
        assert np.allclose(weighted[:, 0], weighted[:, 1:].sum(1), rtol=0, atol=1e-10)
        assert np.allclose(s[:, 1, 11], s[:, 2:4, 11].sum(1), rtol=0, atol=1e-8)
        direct = np.column_stack((previous/n, s[:,0,1], s[:,1,1], s[:,0,9], s[:,0,10], n, s[:,0,11]))
        previous_data = old[d][:, [0, 1, 4, 7, 8, 10, 11]]
        old_max = np.maximum(old_max, np.abs(direct - previous_data).max(0))
        assert np.all(old_max <= np.array([0., 1e-12, 1e-12, 0., 0., 0., 1e-8]))
        delta = s[:, 0, 4] - previous_data[:, 0]
        assert np.allclose(delta, tiny / n, rtol=0, atol=2e-16)
        crossings = [int(((s[:,0,4] >= threshold) & (previous_data[:,0] < threshold)).sum())
                     for threshold in (.40,.45,.50,.55)]
        differences.append([np.count_nonzero(tiny), tiny.sum(), delta.max(), exact, decline, *crossings])
        if d % 200 == 0:
            print(date(d), "bad cells", errors.sum(), "max abs", global_max.max(), flush=True)

    def summary(first):
        diff = np.asarray(differences)[first-FIRST:]
        s = state[first:]
        n = s[:, :, :, 0]
        return dict(first=date(first), last=date(T-1), days=T-first, slots=(T-first)*45,
                    cells=int(s.size), stockObservations=n.sum((0,1)).astype(int).tolist(),
                    empty=(n == 0).sum((0,1)).tolist(), exactPlus5=int(diff[:,3].sum()),
                    exactMinus5=int(diff[:,4].sum()), breadthChanged=int(diff[:,0].sum()),
                    tinyGains=int(diff[:,1].sum()), maxBreadthGap=float(diff[:,2].max()),
                    crossed=dict(zip(("40","45","50","55"), diff[:,5:].sum(0).astype(int).tolist())))

    result = dict(ok=not bool(errors.any()), groups=GROUPS, columns=COLUMNS,
                  full=summary(FIRST), test=summary(start), mismatches=int(errors.sum()), examples=examples,
                  maxAbsByColumn=global_max.max(0).tolist(), maxAbs=float(global_max.max()),
                  prefixes=len(sample), cuts=[sample[i] for i in (0, 23, 24, 44)],
                  legacyMaxAbs=float(old_max.max()), notes=[
                      "从复权和日线逐日还原昨封、前日封板、昨触板和当日参考价。五分钟从首根起逐根失效，期间无效的股票不再计入。",
                      "成交额取当前仍有效个股的日内累计额，空组全为零。昨首板和昨连板按当前有效数加权后核对昨封各项均值。",
                      "前缀截断覆盖45种长度。所有比例以小数计，成交额以亿元计。计数与比例逐项完全核对，均值容差1e-12，成交额容差1e-8亿元。",
                      "R25上涨标准是收益大于0.01%，本轮为现价高于昨收。逐时点复算旧值，核对差额来自涨幅在(0,0.01%]的有效股。crossed为只看广度门槛新增达标时点。",
                      "只核对行情快照与五分钟截面，不检验发布时戳、选股或账户。"])
    (RELEASE / "verify.json").write_text(json.dumps(result, ensure_ascii=False, allow_nan=False,
                                                    separators=(",", ":")), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False), flush=True)
    assert result["ok"]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Python assertions must be enabled")
    main()
