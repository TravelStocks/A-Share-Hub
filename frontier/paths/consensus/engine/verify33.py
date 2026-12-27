"""Verify R33 candidate construction and released daily plans without the simulator.

python -B verify33.py --smoke checks all source tables and policy calendars only.
python -B verify33.py also checks every published account and writes release/verify.json.
"""
from collections import Counter
from itertools import product
from pathlib import Path
import json
import sys

import numpy as np


ROOT = Path(__file__).resolve().parent
BUILD, PUB = ROOT / "build", ROOT / "release"
MODELS = ("moon", "bibabu", "laiqu")
SIZES = [62, 60, 58, 65, 52]
GATES = (0, 1, 2, 3, 4, 6, 8, 9, 12, 14, 17, 19, 27)
CLOCKS = (0, 2, 5, 11, 24, 38)
SPECS = np.array([(i, g, -1, 0) for i, g in product(range(297), range(32))]
                 + list(product(range(297, 305), GATES, range(8), CLOCKS)))


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return json.load(f)


def load(name, m):
    return np.load(BUILD / f"{name}{m}.npy", mmap_mode="r", allow_pickle=False)


def integers(values, shape):
    a = np.asarray(values)
    assert a.shape == shape and a.dtype.kind in "iuf" and np.isfinite(a).all(), (a.shape, shape)
    b = a.astype(np.int64)
    assert np.array_equal(a, b), "fractional index"
    return b


def catalog():
    src = read(PUB / "sources.json")
    expected = []
    for n in range(28, 33):
        db = read(ROOT.parent / f"round{n}/release/summary.json")
        for tag, label in db["modes"].items():
            if "事后" in label or (n > 28 and tag == "reference"):
                continue
            if n in (29, 30) and tag.startswith(("cut", "trim")):
                continue
            assert tag not in db.get("post", {}) and tag not in db.get("rolling", {})
            expected.append(dict(n=n, tag=tag, label=label))
    assert src["catalog"] == expected and src["sizes"] == SIZES
    assert list(Counter(row["n"] for row in expected).values()) == SIZES
    days = src["dates"]
    assert len(days) == 723 and days == sorted(set(days))
    assert days[0] == "2024-01-02" and days[-1] == "2026-12-25"
    return src


def event_tables(src):
    """Encode day, five-minute slot and stock to allow exact backward joins."""
    tables = [load("events", m) for m in range(3)]
    stride = 1 + max(int(x[:, 2].max()) for x in tables)
    codes = []
    for m, x in enumerate(tables):
        assert x.dtype.kind in "iu" and x.shape == (src["unique"][m], 24)
        d, k, j = x[:, :3].astype(np.int64).T
        assert np.all((d >= src["first"]) & (d < src["first"] + len(src["dates"])))
        assert np.all((k >= 0) & (k <= 44)) and np.all(j >= 0)
        keys = (d*48 + k)*stride + j
        assert np.all(np.diff(keys) > 0), "duplicate or unordered events"
        codes.append(keys)
    for m, x in enumerate(tables):
        votes = np.zeros((len(x), 5), dtype=np.int64)
        peers = np.zeros((len(x), 3), dtype=bool)
        for lag in range(7):
            keys = np.where(x[:, 1] >= lag, codes[m] - lag*stride, -1)
            for other, y in enumerate(codes):
                index = np.searchsorted(y, keys).clip(0, len(y)-1)
                found = y[index] == keys
                peers[:, other] |= found
                if other == m:
                    votes[found] += x[index[found], 3:8]
            if lag in (0, 6):
                assert np.array_equal(peers, x[:, 18:21] if not lag else x[:, 21:24])
            if lag in (3, 6):
                assert np.array_equal(votes, x[:, 8:13] if lag == 3 else x[:, 13:18])
        assert np.all(votes <= SIZES) and np.all(x[:, 3:8].sum(1) > 0)
    return tables


def prior_signals(src, m, e):
    """Check every source against R28–R32 releases, including days without a pick."""
    first = src["first"]
    n = len(src["dates"])
    a = load("source", m)
    z = load("orders", m)
    assert a.shape == (297, first+n) and z.shape == (*a.shape, 4)
    assert a.dtype.kind == z.dtype.kind == "i"
    assert np.all(a[:, :first] == -1) and np.all(z[:, :first] == -1)
    assert np.array_equal(a >= 0, z[:, :, 0] >= 0) and np.all(a >= -1)
    row, day = np.nonzero(a >= 0)
    ix = a[row, day]
    assert np.array_equal(e[ix, :3], np.column_stack((day, z[row, day, :2])))
    reference = None
    for level in range(5):
        folder = ROOT.parent / f"round{level+28}/release"
        pack = read(folder / f"{MODELS[m]}.json")
        assert pack["days"] == src["dates"]
        lo = sum(SIZES[:level])
        hi = lo + SIZES[level]
        for i in range(lo, hi):
            old = pack["accounts"][src["catalog"][i]["tag"]]
            picks = integers(old["selected"], (n, 3))
            assert np.array_equal(z[i, first:, :3], picks)
            assert np.array_equal(z[i, first:, 3], np.asarray(old["plan"])[:, 4])
            used = picks[:, 0] >= 0
            assert np.all(picks[~used] == -1)
            assert np.all((picks[used, 2] >= 0) & (picks[used, 2] <= 3))
            assert np.array_equal(np.asarray(old["daily"])[:, 7], np.where(used, picks[:, 0]+1, -1))
            if i == 0:
                reference = np.asarray(old["plan"], dtype=np.int64)[:, 3:9].copy()
                reference[:, 0] = np.maximum(picks[:, 2], 0)
        group = a[lo:hi]
        votes = np.bincount(group[group >= 0], minlength=len(e))
        assert np.array_equal(votes, e[:, 3+level])
        assert int(votes.sum()) == src["tally"][m][level]
        del pack
    return a, reference


def filters(m, e, f):
    """Reconstruct 32 base predicates and nine vetoes from the recorded features."""
    assert f.shape == (len(e), 30) and np.isfinite(f).all()
    assert np.all(f[:, :3] > 0)
    np.testing.assert_allclose(f[:, 0]/f[:, 2]-1, f[:, 3], rtol=0, atol=1e-12)
    np.testing.assert_allclose(f[:, 0]/f[:, 1]-1, f[:, 4], rtol=0, atol=1e-12)
    np.testing.assert_allclose(f[:, 0]/f[:, 23]-1, f[:, 5], rtol=0, atol=1e-12)
    count = np.count_nonzero(e[:, 3:8], axis=1)
    recent4 = np.count_nonzero(e[:, 8:13], axis=1)
    recent7 = np.count_nonzero(e[:, 13:18], axis=1)
    styles = e[:, 18:21].sum(1)
    ballots = e[:, 3:8].sum(1)
    k = e[:, 1]
    clean = f[:, 7] == 0
    breadth = f[:, 11]
    strong = (f[:, 15] > 0) & (f[:, 16] > 0)
    local = (strong & (breadth >= .4),
             (f[:, 17] > 0) & (f[:, 18] >= -.01) & (breadth >= .35),
             (f[:, 19] > 0) & (f[:, 13] >= .5) & (breadth >= .4))[m]
    two = count >= 2
    multi = styles >= 2
    masks = np.column_stack((
        count > 0, clean, two, count >= 3, count == 1, count == 2, recent4 >= 2, recent7 >= 3,
        multi, styles == 1, styles == 3, e[:, 21:24].sum(1) >= 2,
        two & clean, (count == 1) & clean, ballots >= 5, ballots >= 10, ballots < 5,
        (f[:, 12] > 0) & clean, strong & clean, local, ~local, f[:, 3] <= .02+1e-11,
        f[:, 3] > .02+1e-11, f[:, 5] < .03-1e-10, k < 5, k >= 5, k >= 24,
        (breadth >= .35) & (breadth <= .65), clean & (breadth <= .65),
        two & multi, two & (styles == 1), (f[:, 5] > f[:, 4]) & (f[:, 4] > 0)))
    assert np.array_equal(masks, load("gate", m)), "gate predicates"
    grouped = np.column_stack((e[:, 3:6].any(1), e[:, 6] > 0, e[:, 7] > 0)).sum(1)
    veto = np.column_stack((count > 0, clean, two, grouped >= 2,
                            e[:, 3:7].any(1) & (e[:, 7] > 0), multi, styles == 1,
                            e[:, 7] == 0, clean & multi))
    return masks, veto


def calendars(m, e, a):
    """Resolve by earliest legal time, then highest score and lowest ticker index."""
    f = load("features", m)
    gate, veto = filters(m, e, f)
    p = load("policy", m)
    assert p.shape == (len(SPECS), a.shape[1]) and p.dtype.kind == "i"
    solo = np.where((a[:, :, None] >= 0) & gate[a], a[:, :, None], -1)
    start = 297 * 32
    assert np.array_equal(solo.transpose(0, 2, 1).reshape(start, -1), p[:start])
    count = e[:, 3:8]
    first_four = count[:, :4].any(1)
    family = [first_four, *list(count.T > 0), first_four & (e[:, 17] > 0), count.any(1)]
    support = (count / SIZES).sum(1)
    scores = [np.count_nonzero(count, axis=1) + support/10, support,
              count.sum(1), -count.sum(1), e[:, 18:21].sum(1) + support/10,
              np.count_nonzero(e[:, 13:18], axis=1) + support/10, f[:, 20], f[:, 28]]
    r = start
    for eligible, g, score in product(family, GATES, scores):
        x = np.flatnonzero(eligible & gate[:, g])
        x = x[np.lexsort((e[x, 2], -score[x], e[x, 1], e[x, 0]))]
        for k in CLOCKS:
            legal = x[e[x, 1] >= k]
            wanted = np.full(p.shape[1], -1, dtype=np.int64)
            dates, earliest = np.unique(e[legal, 0], return_index=True)
            wanted[dates] = legal[earliest]
            assert np.array_equal(p[r], wanted), (m, "mixed ranking", r)
            r += 1
    assert r == len(p)
    return p, veto


def validate_plans(plans):
    """The policy key fixes source, gate, score and earliest signal slot only."""
    p = np.atleast_2d(plans)
    key = p[:, 10]
    active = p[:, 6] > 0
    assert np.all((key >= -1) & (key < len(SPECS))) and np.all(key[active] >= 0)
    assert np.array_equal(p[key >= 0][:, [0, 1, 2, 9]], SPECS[key[key >= 0]]), "plan key"
    assert np.all((p[:, 6] >= 0) & (p[:, 6] <= 95)), "budget"
    assert np.all((p[active, 3] >= 0) & (p[active, 3] < 4)), "exit"
    assert np.isin(p[active, 4], [0, 1, 3, 6]).all()
    assert np.all(p[active, 5] == 5) and np.all(p[active, 7] == 2)
    assert np.all(p[active, 8] == 300)
    if p.shape[1] == 12:
        assert np.all((p[:, 11] >= 0) & (p[:, 11] <= 8))


def walk_windows(days, m):
    """Derive quarter boundaries from actual dates, not from stored fold offsets."""
    keys = np.array([(int(s[:4])-2024)*4 + (int(s[5:7])-1)//3 for s in days])
    assert np.array_equal(np.unique(keys), np.arange(12))
    cuts = np.searchsorted(keys, np.arange(13)).tolist()
    rows = read(BUILD / f"walk{m}.json")
    assert len(rows) == 10
    for q, begin, stop in zip(rows, cuts[2:-1], cuts[3:]):
        assert (q["begin"], q["stop"]) == (begin, stop)
        assert (q["start"], q["end"]) == (days[begin], days[stop-1])
        assert (q["trainStart"], q["trainEnd"]) == (days[max(0, begin-360)], days[begin-1])
        assert q["trainEnd"] < q["start"]
        for decision in q["results"].values():
            if decision is not None:
                validate_plans(integers(decision["plan"], (11,)))
    return rows


def reference_plans(reference):
    base = np.tile([0, 0, -1, 0, 0, 5, 0, 2, 300, 0, 0, 0], (len(reference), 1))
    base[:, 3:9] = reference
    return base


def moving_plan(row, signals, strength, live):
    key, sale, renew, condition, low, high = integers(row["key"], (6,))
    assert 0 <= key < 297*32 and key % 32 == 0
    assert (sale, renew) in {(0, 0), (1, 0), (1, 1), (1, 6), (2, 0),
                             (2, 1), (2, 6), (3, 1), (3, 6)}
    assert (low, high) in {(15, 45), (25, 65), (25, 95), (45, 85), (65, 95),
                           (65, 25), (95, 45)}
    if live:
        assert sale in (1, 2) and low in (15, 25, 65) and high <= 65
    assert 0 <= condition < strength.shape[1]
    ix = signals[key]
    expected = np.tile([key//32, 0, -1, sale, renew, 5, low, 2, 300, 0, key, 0], (len(ix), 1))
    expected[(ix >= 0) & strength[ix, condition], 6] = high
    return expected


def schedule(tag, plan, reference, windows, static, sizes, signals, strength):
    if tag in {f"r{i}" for i in range(9)}:
        assert np.array_equal(plan[:, :11], reference[:, :11]), "original schedule"
        assert np.all(plan[:, 11] == int(tag[1]))
    elif tag in {f"m{i}" for i in range(9)}:
        assert np.all(plan == [297, 0, 0, 1, 1, 5, 45, 2, 300, 0, 9504, int(tag[1])])
    elif tag.startswith("w_"):
        n = windows[0]["begin"]
        assert np.array_equal(plan[:n], reference[:n]), "first half of 2024"
        for q in windows:
            row = q["results"][tag[2:]]
            part = plan[q["begin"]:q["stop"]]
            if row is None:
                assert np.all(part[:, 6] == 0)
            else:
                assert np.all(part == row["plan"] + [0]), (tag, q["start"])
    elif tag.startswith("p_"):
        result = static["table"][tag[2:]]["train"]["plan"]
        assert np.all(plan == result + [0]), (tag, "retrospective")
    elif tag.startswith("d_"):
        n = windows[0]["begin"]
        assert np.array_equal(plan[:n], reference[:n])
        for q in windows:
            group = sizes[q["start"]]
            assert (group["start"], group["end"]) == (q["trainStart"], q["trainEnd"])
            sl = slice(q["begin"], q["stop"])
            expected = moving_plan(group[tag[2:]], signals[:, sl], strength, True)
            assert np.array_equal(plan[sl], expected), (tag, q["start"])
    elif tag.startswith("df_"):
        expected = moving_plan(sizes["full"][tag[3:]], signals, strength, False)
        assert np.array_equal(plan, expected), (tag, "retrospective size")
    else:
        raise AssertionError(("unknown plan", tag))


def account(a, days, first, e, policy, veto, plan):
    n = len(days)
    validate_plans(plan)
    day = first + np.arange(n)
    key, extra = plan[:, 10], plan[:, 11]
    raw = policy[key, day]
    active = (plan[:, 6] > 0) & (raw >= 0)
    assert np.array_equal(a["members"], np.where(active, raw, -1)), "unfiltered members"
    used = active & veto[raw, extra]
    want = np.where(used, raw, -1)
    selected = integers(a["selected"], (n, 3))
    daily = np.asarray(a["daily"], dtype=float)
    assert daily.shape == (n, 20) and np.isfinite(daily).all()
    assert np.array_equal(daily[:, 6], want), "daily nomination"
    assert np.all(selected[~used] == -1)
    assert np.array_equal(e[want[used], 0], day[used]), "nomination date"
    assert np.array_equal(e[want[used], 1:3], selected[used, :2]), "nomination time or stock"
    assert np.array_equal(selected[used, 2], plan[used, 3]), "committed exit"
    assert np.all(selected[used, 0] >= plan[used, 9])
    assert np.array_equal(daily[:, 7], np.where(used, selected[:, 0]+1, -1)), "execution time"
    assert np.array_equal(daily[:, 9], np.where(used, plan[:, 6]/100., -1)), "order budget"
    assert np.all(daily[~used, 5] != 1)
    assert np.all(daily[plan[:, 6] == 0, 5] == 11)
    orders = np.asarray(a["orders"], dtype=float).reshape(-1, 21)
    buys = orders[orders[:, 3] == 0]
    bought = np.flatnonzero(daily[:, 5] == 1)
    assert np.array_equal(buys[:, 0], day[bought])
    assert np.array_equal(buys[:, 1], selected[bought, 0]+1)
    assert np.array_equal(buys[:, 2], selected[bought, 1])
    assert np.array_equal(buys[:, 15], plan[bought, 6]/100.)
    anchor = policy[0, first:]
    reviews = np.asarray(a["reviews"], dtype=float).reshape(-1, 15)
    assert a["flags"] == dict(signals=int(used.sum()), entries=len(buys),
                              kept=int((reviews[:, 14] == 1).sum()),
                              swaps=int((used & (anchor >= 0) & (anchor != want)).sum()),
                              skipped=int((~used & (anchor >= 0)).sum()),
                              added=int((used & (anchor < 0)).sum()))
    return dict(days=n, signals=int(used.sum()), entries=len(buys),
                vetoed=int((active & ~used).sum()), inactive=int((plan[:, 6] == 0).sum()))


def evidence(pack, src, m, e):
    """Cross-check dates, visible event counts, prices and supporting source IDs."""
    features = load("features", m)
    sources = load("source", m)
    members = {v for a in pack["accounts"].values() for v in a["members"] if v >= 0}
    assert set(pack["facts"]) == {str(v) for v in members}
    for i in members:
        event, values, support = pack["facts"][str(i)]
        assert np.array_equal(e[i], event)
        assert np.array_equal(np.round(features[i], 9), values)
        assert np.array_equal(np.flatnonzero(sources[:, e[i, 0]] == i), support)
    assert len(pack["events"]) == len(src["dates"])
    assert set(pack["symbols"]) == set(np.unique(e[:, 2]).astype(str))
    rows = []
    for d, entries in enumerate(pack["events"], src["first"]):
        rows.extend([[d, *z] for z in entries])
    events = np.asarray(rows, dtype=float)
    assert events.shape == (len(e), 14)
    assert np.array_equal(events[:, :11], np.column_stack((e[:, :8], e[:, 18:21])))
    assert np.array_equal(events[:, 11], features[:, 7])
    np.testing.assert_allclose(events[:, 12], features[:, 0], rtol=0, atol=.005000001)
    np.testing.assert_allclose(events[:, 13], features[:, 2], rtol=0, atol=.000050001)


def released(src, m, e, policy, veto, reference):
    pack = read(PUB / f"{MODELS[m]}.json")
    days = pack["days"]
    assert days == src["dates"] and pack["accounts"]
    windows = walk_windows(days, m)
    static = read(BUILD / f"static{m}-full.json")
    sizes = read(BUILD / f"size{m}.json")
    assert (sizes["full"]["start"], sizes["full"]["end"]) == (days[0], days[-1])
    assert pack["walk"] == windows and pack["dynamic"] == sizes
    assert pack["static"]["full"] == static
    assert pack["static"]["front"] == read(BUILD / f"static{m}-front.json")
    evidence(pack, src, m, e)
    strength = np.column_stack((veto[:, [1, 3, 5, 6]], load("gate", m)[:, [4, 14, 19, 17, 23, 18]]))
    tags = ({f"{prefix}{i}" for prefix in "rm" for i in range(9)}
            | {"w_" + tag for tag in windows[0]["results"]}
            | {"p_" + tag for tag in static["table"]}
            | {"d_profit", "d_balance", "df_profit", "df_balance"})
    assert tags == set(pack["accounts"]), tags.symmetric_difference(pack["accounts"])
    reference = reference_plans(reference)
    checked = {}
    for tag, a in pack["accounts"].items():
        try:
            plan = integers(a["plan"], (len(days), 12))
            schedule(tag, plan, reference, windows, static, sizes, policy[:, src["first"]:], strength)
            changes = []
            if tag.startswith("d_"):
                changes = [[q["begin"], sizes[q["start"]][tag[2:]]["key"]] for q in windows]
            if tag.startswith("df_"):
                changes = [[0, sizes["full"][tag[3:]]["key"]]]
            assert a["changes"] == changes
            checked[tag] = account(a, days, src["first"], e, policy, veto, plan)
        except Exception as exc:
            raise AssertionError((MODELS[m], tag, str(exc))) from exc
    return checked


def main(smoke):
    src = catalog()
    report = dict(ok=True, smoke=smoke, first=src["dates"][0], last=src["dates"][-1],
                  days=len(src["dates"]), sources=sum(SIZES), models={},
                  notes=["从第 28 至 32 轮发布账本重建逐日提名，复核各轮和跨风格票数、过滤条件与同刻排序。",
                         "使用已记录的行情特征，未重训早期模型。按季度核对训练区间及计划生效日期。资金与成交独立复算见 audit.json。"])
    totals = Counter()
    for m, e in enumerate(event_tables(src)):
        a, reference = prior_signals(src, m, e)
        policy, veto = calendars(m, e, a)
        checked = {} if smoke else released(src, m, e, policy, veto, reference)
        counters = Counter(events=len(e), policies=len(policy),
                           policyDays=len(policy)*len(src["dates"]),
                           nominations=int((policy >= 0).sum()), accounts=len(checked))
        for result in checked.values():
            counters.update(result)
        report["models"][MODELS[m]] = dict(totals=dict(counters), accounts=checked)
        totals.update(counters)
        print(MODELS[m], dict(counters), flush=True)
    report["totals"] = dict(totals)
    path = ROOT / "tmpaudit/verify33-smoke.json" if smoke else PUB / "verify.json"
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".pending")
    tmp.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
                   encoding="utf-8")
    tmp.replace(path)
    print("R33 signal audit passed", dict(totals), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if sys.argv[1:] not in ([], ["--smoke"]):
        raise SystemExit("Usage: python -B verify33.py [--smoke]")
    main(bool(sys.argv[1:]))
