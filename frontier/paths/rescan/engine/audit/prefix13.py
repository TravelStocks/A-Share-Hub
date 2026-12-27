"""Independent check of R13 books. No use of books13, account trades or outcome labels.

Every test day is checked at all 12 clocks. The original R7 shape predicates
are also rerun on physically truncated market prefixes at quarter boundaries.
The two entries of events and days refer to 09:35 and 10:30 respectively.
The due counts combine these two control books, before execution.
Run in round13 with STOCKDATA and PYTHONPATH=../round3.
"""
import json
import os
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
R7 = ROOT.parent / "round7"
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(BUILD / "prefix-numba")
sys.path.insert(0, str(R7))
import market as M
import moon, bibabu, laiqu

NAMES = ("moon", "bibabu", "laiqu")
TIMES = ("09:35 09:40 09:45 09:50 10:00 10:15 10:30 11:00 11:25 13:30 14:15 14:45").split()
def bar(label):
    h, m = map(int, label.split(":"))
    return (h * 60 + m - 570 - 90 * (h >= 13)) // 5 - 1

CLOCK = np.array([bar(t) for t in TIMES])
WINDOWS = (range(1, 5), range(2, 9), range(5, 11), range(9, 12), range(5, 9), range(0, 12, 2))
SHAPE = (5, 3, 6, 6, 18)  # pattern, liquidity, market, rank, time window
NBOOKS = int(np.prod(SHAPE))
DAYS = M.dates[M.offset:]
START = int(DAYS.searchsorted("2024-01-01"))
T = len(DAYS)


def prior_inputs(x, i):
    """No market values dated i or later, except pre-open ST/factor/reference."""
    y = i - 1
    adj = (x["cl"][i-21:i] * x["fac"][i-21:i]).astype("f")
    r = {f"r{n}": adj[-1] / adj[-1-n] - 1 for n in (5, 10, 20)}
    g = x["groups"][y]
    base = (g > 0) & (x["st"][y] == 0)
    ok = base & np.isfinite(r["r5"])
    count = np.bincount(g[ok], minlength=g.max()+1)
    mean = np.bincount(g[ok], r["r5"][ok], minlength=len(count)) / np.maximum(1, count)
    cash = x["amt"][i-5:i] / 1.e8
    adv = cash.mean(0, dtype="d").astype("f")
    live = (base & (x["cl"][y] >= 2) & (x["st"][i] == 0) & (x["fac"][i] == x["fac"][y])
            & (cash[-1] >= .4) & (adv >= .5) & np.isfinite(r["r20"])
            & (x["vol"][i-21:i] > 0).all(axis=0))
    r.update(lead=(r["r5"] - mean[g]).astype("f"), adv5=adv, main=~x["growth"],
             high5=x["high5"][y], ma5=x["ma5"][y], ma20=adj[-20:].mean(0, dtype="d").astype("f")/x["fac"][y],
             limit=x["lmt"][y], first=x["lmt"][y] & ~x["lmt"][y-1], prior=x["change"][y],
             hit5=x["hit"][i-5:i].sum(0), sealed5=x["lmt"][i-5:i].sum(0),
             ref=x["ref"][i], up=x["up"][i], down=x["down"][i])
    return r, live


def replay(prefix, baseline, common, live, g, ok, ret, avg):
    """Recompute inputs on bars 0..k only, using no cached intraday indicators."""
    k = prefix.shape[1] - 1
    o, h, l, c = (prefix[:, :, j] / 100. for j in range(4))
    v = prefix[:, :, 4].astype(float)
    money = prefix[:, :, 5].astype(float)
    op, last, flow = o[:, 0], c[:, -1], v[:, -1]
    prev = c[:, -2] if k else op
    low = np.where(l > 0, l, np.inf)
    prior_low = np.minimum(op, low[:, :-1].min(1)) if k else op
    prior_high = np.maximum(op, h[:, :-1].max(1)) if k else op
    hi, lo = np.maximum(prior_high, h[:, -1]), np.minimum(prior_low, low[:, -1])
    def others(a):
        return np.bincount(g[ok], a[ok], minlength=g.max()+1)[g] - a.astype(float)
    count = others(ok)
    peer_count = np.maximum(count, 1)
    rv = v.sum(1) / np.maximum(baseline, 100)
    # Match the R7 floating-point accumulation order at exact VWAP ties.
    cash = np.zeros(M.N)
    first = 0
    for end in CLOCK[CLOCK <= k]:
        cash += money[:, first:end+1].sum(1) / 1.e6
        first = end+1
    bar_cash = money[:, -1] / 1.e6
    vw = np.clip(cash*1.e8 / np.maximum(1, v.sum(1)), lo, hi)
    prev_vw = (np.clip((cash-bar_cash)*1.e8 / np.maximum(1, v[:, :-1].sum(1)),
                       prior_low, prior_high) if k else op)
    speed = last / (c[:, -4] if k >= 3 else op) - 1
    up, dn = common["up"], common["down"]
    eligible = (live & ok & (op > 0) & (op >= dn-.001) & (op <= up+.001) & (count >= 4)
                & (cash >= .12) & (flow > 0) & (last >= 2) & (last > dn+.005) & (last < up-.005)
                & (abs(speed) < .25) & (prev > 0) & np.isfinite(lo) & (vw > 0))
    fields = dict(common, op=op, gap=op/common["ref"]-1, k=k, high=hi, low=lo, last=last,
                  market=avg, barOpen=o[:, -1], barHigh=h[:, -1], barLow=l[:, -1], barCash=bar_cash,
                  prev=prev, priorHigh=prior_high, priorLow=prior_low, high10=h[:, :2].max(1),
                  last3High=h[:, -4:-1].max(1) if k else op, vwap=vw, prevVW=prev_vw,
                  cash=cash, rv=rv, pulse=flow/np.maximum(100., v[:, -6:-1].mean(1)) if k else rv,
                  ret=ret, move=last/op-1, speed=speed, away=last/vw-1, bounce=last/lo-1,
                  fade=last/hi-1, sectorR=others(ret)/peer_count-avg, sectorN=count,
                  sectorBreadth=others(ret>.0001)/peer_count, strong=others(ret>=.02),
                  boards=others(last>=up-.001))
    masks = []
    for m, book in enumerate((moon, bibabu, laiqu)):
        hit, _ = book.scan(fields)
        masks.extend(hit & eligible & (common["main"] if m else True))
    return np.asarray(masks, dtype="i").T @ (1 << np.arange(12))


def rank_at(bitmask, marks, forecasts, first_cash, current_cash):
    """Vectorized rowwise tie-breaking. np.argmax keeps the first security."""
    n = len(bitmask)
    result = np.full((3, 5, 3, 6), -1, dtype="i")
    if not n:
        return result
    membership = (bitmask[:, None] & (1 << np.arange(12))) != 0
    if not np.array_equal(membership, np.isfinite(marks)):
        raise AssertionError("score and shape mask disagree")
    liquid = np.stack((np.ones(n, bool), first_cash >= 120000, current_cash >= 120000))
    terms = forecasts[:, :4] / np.array([1., 1.35, 2., 3.5])
    plain = np.stack([terms.max(1), forecasts[:, 0], forecasts[:, 3], forecasts[:, 4],
                      forecasts[:, :4].mean(1)])
    for m in range(3):
        sl = slice(4*m, 4*m+4)
        member = membership[:, sl].T
        eligible = np.vstack([member, member.any(0)])[..., None, :] & liquid
        rules = np.where(member, marks[:, sl].T, -np.inf)
        direct = np.vstack([rules, rules.max(0)])
        # Distinct scoring functions share the same 5x3 membership screen.
        for r in range(6):
            values = plain[r] if r < 5 else direct[:, None, :]
            result[m, :, :, r] = np.where(eligible.any(2),
                                           np.where(eligible, values, -np.inf).argmax(2), -1)
    return result


def check():
    raw = R7 / "build"
    ids = np.memmap(raw/"ids.i32", mode="r", dtype="i4").reshape(-1, 4)
    marks = np.memmap(raw/"scores.f32", mode="r", dtype="f4").reshape(-1, 12)
    score = np.load(BUILD/"scores13.npy", mmap_mode="r")
    due = np.load(BUILD/"due13.npy", mmap_mode="r")
    if not (len(ids) == len(score) == len(due) == len(marks)):
        raise ValueError("inconsistent event file lengths")
    books = [np.load(BUILD/f"{name}-picks13.npy", mmap_mode="r") for name in NAMES]
    assert all(a.shape == (NBOOKS+2, T) for a in books)
    state = np.load(raw/"state.npz")
    counts, env = state["count"], state["env"]
    with np.load(M.path/"daily.npz") as source:
        x = {key: source[key] for key in ("cl", "amt", "vol", "fac", "st", "groups", "idx")}
    with np.load(M.path/"features.npz") as source:
        x.update({key: source[key] for key in ("growth", "ref", "up", "down", "lmt", "ma5", "high5", "change", "hit")})
    quarter = DAYS.to_period("Q")
    sample = {i for i in range(START, T) if i == START or i == T-1
              or quarter[i] != quarter[i-1] or quarter[i] != quarter[i+1]}
    summary = {s: dict(events=[0, 0], days=[0, 0], common=0, different=0,
                       newAt1030=0, due=[0]*4) for s in NAMES}
    checked = raw_checked = 0
    for d in range(START, T):
        i = M.offset + d
        g = x["groups"][i-1]
        base = x["ref"][i]
        universe = (g > 0) & (x["st"][i-1] == 0) & (base > 0)
        index = x["idx"][i-1, 0] / np.float32(x["idx"][i-20:i, 0].mean()) - 1
        bounds = np.searchsorted(ids[:, 0], [d, d+1])
        edges = bounds[0] + np.searchsorted(ids[bounds[0]:bounds[1], 1], np.arange(13))
        # Map only the session in use, plus 20 preceding sessions on sampled days.
        tape = M.loadbars("r")
        session = tape[d].copy()
        if d in sample:
            common, live = prior_inputs(x, i)
            # Sum before the prefix scan to avoid a 20-day temporary and
            # int32 overflow when total session volume exceeds 2**31 shares.
            avg_vol = tape[d-20:d, :, :, 4].sum(0, dtype=np.int64).cumsum(1) / 20.
        del tape
        fixed = np.full((3, *SHAPE[:-1], 12), -1, dtype="i")
        for u, k in enumerate(CLOCK):
            lo, hi = edges[u:u+2]
            rows = ids[lo:hi]
            j, mask = rows[:, 2], rows[:, 3]
            assert (np.diff(j) > 0).all() and ((rows[:, 0] == d) & (rows[:, 1] == u)).all()
            assert ((mask > 0) & (mask < 4096)).all()
            np.testing.assert_array_equal(((mask[:, None] >> np.arange(12)) & 1).sum(0), counts[d, u])
            close = session[:, k, 3]/100.
            ret = close/base - 1.
            ok = universe & (close > 0) & (abs(ret) <= .21)
            movers = np.count_nonzero(ok & (abs(ret) > .0001))
            assert movers >= 1500
            br = np.count_nonzero(ok & (ret > .0001)) / movers
            if not u:
                first_br = br
            avg = ret[ok].mean()
            recent = ok & x["lmt"][i-1]
            premium = ret[recent].mean() if recent.any() else 0.
            np.testing.assert_allclose([br, avg, index, premium, br-first_br],
                                       env[d, u, [0, 1, 3, 6, 9]], rtol=0, atol=1e-10)
            allow = np.array([br >= .55 and avg < .0125, br >= .55 and avg < .02,
                              br >= .45 and index > 0, br >= .45 and br-first_br >= .05,
                              br >= .50 and premium > 0, br >= .60 and avg < .0125])
            if d in sample:
                flags = replay(session[:, :k+1].copy(), avg_vol[:, k], common, live, g, ok, ret, avg)
                np.testing.assert_array_equal(np.flatnonzero(flags), j, err_msg=f"{DAYS[d]} {TIMES[u]}")
                np.testing.assert_array_equal(flags[j], mask, err_msg=f"{DAYS[d]} {TIMES[u]}")
                raw_checked += len(j)
            assert (session[j, :k+1, 5].sum(1) >= 120000).all()
            pred = score[lo:hi]
            assert np.isfinite(pred).all()
            expected_due = (pred[:, :4] / [1., 1.35, 2., 3.5]).argmax(1)
            np.testing.assert_array_equal(due[lo:hi], expected_due)
            best = rank_at(mask, marks[lo:hi], pred, session[j, 0, 5], session[j, k, 5])
            best[best >= 0] += lo
            fixed[..., u] = np.where(allow[:, None], best[:, :, :, None, :], -1)
            checked += len(j)
            if u not in (0, 6):
                continue
            if u == 0:
                opening = []
            for m, name in enumerate(NAMES):
                # Separate reconstruction of the pooled first choice, before any execution gate.
                group = np.flatnonzero(mask & (15 << (4*m)))
                if u == 0:
                    opening.append(j[group])
                else:
                    summary[name]["newAt1030"] += int((~np.isin(j[group], opening[m])).sum())
                summary[name]["events"][u//6] += len(group)
                if allow[0] and len(group):
                    val = pred[group, :4] / [1., 1.35, 2., 3.5]
                    pick = int(group[val.max(1).argmax()] + lo)
                    summary[name]["days"][u//6] += 1
                    summary[name]["due"][int(due[pick])] += 1
                else:
                    pick = -1
                assert fixed[m, 4, 0, 0, 0, u] == pick
        # A multi-clock rule must equal its first nonempty single-clock rule.
        combined = []
        for slots in WINDOWS:
            batch = fixed[..., list(slots)]
            first = np.argmax(batch >= 0, axis=-1)
            combined.append(np.take_along_axis(batch, first[..., None], axis=-1))
        expected = np.concatenate([fixed, *combined], axis=-1).reshape(3, NBOOKS)
        for m, name in enumerate(NAMES):
            np.testing.assert_array_equal(books[m][:-2, d], expected[m], err_msg=f"{name} {DAYS[d]}")
            a, b = fixed[m, 4, 0, 0, 0, [0, 6]]
            pair = [a, b] if min(a, b) >= 0 else [-1, -1]
            np.testing.assert_array_equal(books[m][-2:, d], pair)
            if pair[0] >= 0:
                summary[name]["common"] += 1
                summary[name]["different"] += int(ids[a, 2] != ids[b, 2])
    assert checked == np.count_nonzero(ids[:, 0] >= START)
    return dict(days=T-START, clocks=len(CLOCK), events=checked, dueChecked=checked,
                shapeDays=len(sample), shapeEvents=raw_checked, marketChecks=(T-START)*len(CLOCK),
                fixedCells=(T-START)*3*540*12, firstCells=(T-START)*3*540*len(WINDOWS),
                pairCells=(T-START)*3*2, models=summary, mismatches=0)


if __name__ == "__main__":
    with np.errstate(divide="ignore", invalid="ignore"):
        result = check()
    contents = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (ROOT/"release"/"prefix.json").write_text(contents+"\n", encoding="utf-8")
    print(contents)
