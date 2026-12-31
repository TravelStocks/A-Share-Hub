"""Replay R36 selected signals and audit weekly P/L by code and signal role.

Use python -B audit36.py after all three releases have been generated.
--smoke converts R35 nomination and transfer fixtures in memory only.
Input plans and nominations are not inferred from their eventual fills. No strategy
engine or fitted model is loaded. Only normal execution is independently replayed.
"""
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from types import SimpleNamespace
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "round35"
MARKET = ROOT.parent / "round34"
sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(ROOT.parent / "round31"))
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
    assert np.all((rows[:, 3] >> (10*s.model)) & 1023), "event outside selected style"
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
        assert due[d] == exit_id, (s.dates[i], "committed sale")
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



def signal_roles(s, rows):
    """Classify the nomination itself. The later execution status is irrelevant."""
    source = rows // 2
    f = s.features[source]
    d, k, j, mask = s.pool[2*source].T
    peers, lead = f[:, 63:65].T.astype(np.int64)
    assert np.isfinite(f).all() and np.array_equal(peers, f[:, 63])
    assert np.all((5 <= peers) & (peers <= 8)) and np.array_equal(lead, f[:, 64])
    assert np.all((lead >= 0) & (lead < len(s.lot)) & (j != lead))
    assert np.array_equal(k, f[:, 82])
    assert np.all((f[:, 83].astype(int) & (mask >> (s.model*10) & 1023)) > 0)
    # Both prices are at the LAST completed five-minute bar, never at the fill.
    # Candidates and peers with an ex-date or changed reference are excluded.
    for stock, column in ((j, 6), (lead, 65)):
        mark = s.tape[d, stock, k, 3]
        base = np.rint(s.close[d-1, stock].astype(float)*100)
        assert np.all((mark > 0) & (base > 0) & (s.ratio[d, stock] == 1))
        assert np.allclose(mark/base-1, f[:, column], atol=1e-7, rtol=0)
    chosen = s.pool[rows, 2]
    is_switch = chosen == lead
    assert np.array_equal(is_switch, (rows % 2) == 1)
    assert np.array_equal(chosen, np.where(is_switch, lead, j))
    return np.where(is_switch, 2, 1)


def recovery(labels, nav):
    """Underwater spells, measured peak-to-recovery in elapsed calendar weeks."""
    assert len(nav) == len(labels) and np.all(nav > 0)
    peak = trough = 0
    periods = []
    def record(end, recovered):
        periods.append(dict(peak=labels[peak], trough=labels[trough],
                            recovered=labels[end] if recovered else None,
                            weeks=end-peak, drawdown=float(nav[trough]/nav[peak]-1),
                            endDrawdown=float(min(0.,nav[end]/nav[peak]-1))))
    for i in range(1, len(nav)):
        if nav[i] >= nav[peak]*(1-1e-12):
            if trough != peak:
                record(i, True)
            peak = trough = i
        elif nav[i] < nav[trough]:
            trough = i
    if peak != trough:
        record(len(nav)-1, False)
    worst = min(periods, key=lambda p:p["drawdown"], default=None)
    longest = max(periods, key=lambda p:p["weeks"], default=None)
    current = periods[-1] if peak != trough else None
    return dict(weekendMdd=worst["drawdown"] if worst else 0., deepest=worst,
                longest=longest, current=current)


def signs(week, month):
    """Flat weeks, including market closures, do break the loss streak."""
    loss = week < -1e-12
    breaks = np.r_[-1, np.flatnonzero(~loss), len(week)]
    return dict(weeks=len(week), months=len(month),
                positiveWeeks=int((week > 1e-12).sum()),
                positiveMonths=int((month > 1e-12).sum()),
                losingWeeks=int(loss.sum()), losingMonths=int((month < -1e-12).sum()),
                longestLosingWeeks=int(np.diff(breaks).max()-1))


def role_audit(a, s, result, ids, codes, state, weekly, buckets, check):
    """Sum each lot's signed P/L in the week it accrues. No missed-order P/L."""
    daily = np.asarray(a["daily"], float)
    by_day = np.zeros(len(daily), dtype=np.int8)
    by_day[ids] = codes
    result["roleByDay"] = ''.join(map(str, by_day))
    filled = state == 1
    rate = np.asarray(a["weekly"], float)[:, 0]
    weeks = s.weeks[s.first:s.end]
    # Backfill a fully closed market week with the last available closing NAV.
    # Period 0 is the initial cash at the preceding Friday's close.
    last_index = np.searchsorted(weeks, np.arange(len(rate)), side="right")-1
    assert last_index[0] >= 0 and last_index[-1] == len(daily)-1
    nav = np.r_[1e5, daily[last_index, 0]]
    stamp = date.fromisoformat(s.dates[0])
    first = stamp - timedelta(days=stamp.weekday()+3)
    friday = [(first+timedelta(weeks=i)).isoformat() for i in range(len(nav))]
    assert friday[-1] == s.dates[-1]
    check.check("weekendNav", nav[1:]/nav[:-1]-1, rate, 1e-11)
    months = np.array([stamp[:7] for stamp in friday[1:]])
    starts = np.flatnonzero(np.r_[True, months[1:] != months[:-1]])
    assert len(starts) == 36
    end = np.r_[starts[1:], len(rate)]
    monthly = nav[end]/nav[starts]-1
    check.check("monthCompounding", np.multiply.reduceat(1+rate, starts)-1, monthly, 1e-11)
    rhythm = dict(**signs(rate, monthly), **recovery(friday, nav))
    check.check("weekendMdd", np.min(nav/np.maximum.accumulate(nav))-1,
                rhythm["weekendMdd"], 1e-11)
    assert rhythm["weekendMdd"]+1e-11 >= result["mdd"]
    result["rhythm"] = rhythm
    legs = {}
    total_week = np.zeros_like(rate)
    total_month = np.zeros_like(monthly)
    for num, name in enumerate(("self", "peer"), 1):
        use = codes == num
        picked = use[filled]
        # Multiplication by actual week-open NAV converts returns to yuan.
        # Normalize the whole month's net by actual month-open NAV once.
        week = weekly[:, picked].sum(1)
        month = np.add.reduceat(week*nav[:-1], starts)/nav[starts]
        total_week += week
        total_month += month
        group = buckets[name]
        by_status = {str(v):int((use & (state==v)).sum()) for v in (1,2,3,4,5,6,7,9)}
        assert by_status["1"] == group["entries"] == int(picked.sum())
        assert sum(by_status.values()) == int(use.sum())
        check.check("roleLedger", (week*nav[:-1]).sum(), group["pnl"], 1e-6)
        legs[name] = dict(**group, **signs(week, month), signals=int(use.sum()),
                          missed=int((use & ~filled).sum()), byStatus=by_status)
    assert sum(p["signals"] for p in legs.values()) == result["signals"]
    check.check("roleWeek", total_week, rate, 1e-11)
    check.check("roleMonth", total_month, monthly, 1e-11)
    result["roles"] = legs


def role_slice(a, s, result, codes, ids, valid, buys, ob, trade_ix, weekly, week_base, check):
    """Partition contributions by the initial decision, not the later stock return."""
    daily = np.asarray(a["daily"], dtype=float)
    role = codes[valid]-1
    weeks = s.weeks[s.first:s.end]
    # Rebuild overnight exposure from prior close, retaining the initial order's role.
    carry_day, slot = np.nonzero(daily[:-1,11::3] >= 0)
    d = carry_day + s.first + 1
    sec = daily[carry_day,11+3*slot].astype(int)
    raw = s.tape[d, sec, 0]
    op, hi, lo, close, vol, amt = raw.T
    ok = ((vol > 0) & (amt > 0) & (lo > 0) & (lo <= np.minimum(op,close)) &
          (hi >= np.maximum(op,close)) & (hi <= s.up[d,sec]*100 + .1) &
          (lo >= s.down[d,sec]*100 - .1))
    mark = daily[carry_day,13+3*slot]
    adj = daily[carry_day,12+3*slot] * s.ratio[d,sec]
    overnight = np.where(ok,adj*op*.01-mark,0.)
    hold_role = np.full(len(carry_day),-1,dtype=int)
    for h in range(3):
        use = slot == h
        rows = np.flatnonzero(buys[:,12] == h)
        pos = np.searchsorted(buys[rows,0], d[use], side="left")-1
        assert np.all(pos >= 0)
        assert np.array_equal(buys[rows[pos],2],sec[use])
        hold_role[use] = role[rows[pos]]
    assert np.all(hold_role >= 0)
    week_gap = np.zeros((156,2))
    cost = np.zeros_like(week_gap)
    np.add.at(week_gap,(s.weeks[d],hold_role),overnight)
    np.add.at(cost,(s.weeks[ob[:,0].astype(int)],role[trade_ix]),-ob[:,7])
    week_gap /= week_base[:,None]
    cost /= week_base[:,None]
    total = np.column_stack([weekly[:,role == h].sum(1) for h in (0,1)])
    by_field = dict(overnight=week_gap, cost=cost, session=total-week_gap-cost, ret=total)
    out = []
    if "segments" not in result:
        # Independent checks work even for users of only the fill audit.
        return
    for n,ref in enumerate([result["allWeeks"]]+result["segments"]):
        start,end = (0,156) if n==0 else (52*(n-1),52*n)
        mask = (weeks[ids] >= start) & (weeks[ids] < end)
        block = {}
        for h,tag in enumerate(("self","peer")):
            keep = mask & (codes == h+1)
            entries = int((keep & valid).sum())
            signals = int(keep.sum())
            values = {key:float(seq[start:end,h].mean()) for key,seq in by_field.items()}
            block[tag] = dict(**values,entries=entries,signals=signals,fillRate=(entries/signals if signals else None))
            if not n:
                role_info = result["roles"][tag]
                assert role_info["signals"] == signals and role_info["entries"] == entries
                check.check("sliceRole",values["ret"],role_info["weekly"],1e-11)
            if n==3:
                check.check("sliceLast",values["ret"],result["roles"][tag]["last52"],1e-11)
        for key in (*by_field, "entries"):
            check.check("slice"+key.title(),sum(v[key] for v in block.values()),ref[key],1e-11)
        out.append(block)
    result["roleSlice"] = out


def limit_audit(a, s, result):
    """Ex-post fill labels only. No next-bar high or close enters any decision."""
    check = ledger.Compare()
    daily = np.asarray(a["daily"], float)
    picks = np.asarray(a["selected"], int)
    n = len(daily)
    ids = np.flatnonzero(picks[:, 0] >= 0)
    d, k, j = s.first + ids, picks[ids, 0]+1, picks[ids, 1]
    state = daily[ids, 5].astype(int)
    sig = s.tape[d, j, k-1]
    op, high, low, close, vol, cash = s.tape[d, j, k].T
    cap = np.rint(s.up[d, j]*100).astype(np.int64)
    bottom = np.rint(s.down[d, j]*100).astype(np.int64)
    assert np.all((cap > bottom) & (bottom > 0))
    assert np.all(np.abs(cap - s.up[d, j]*100) <= .1)
    assert np.all(np.abs(bottom - s.down[d, j]*100) <= .1)
    # Tape uses integer cents. A price one cent away remains distinct.
    offered = vol > 0
    limit_open = offered & (op == cap)
    floor_open = offered & (op == bottom)
    assert np.all(~offered | ((op >= bottom) & (op <= cap)))
    # Position cap, weekly stop, and duplicate holdings have priority.
    price_check = ~np.isin(state, [2, 3, 9])
    assert np.isin(state, [1, 2, 3, 4, 5, 6, 7, 9]).all()
    assert np.array_equal(state == 4, price_check & (limit_open | floor_open | ~offered))
    refused = limit_open & (state == 4)
    floor_refused = floor_open & (state == 4)
    missing = ~offered & (state == 4)
    signal_sealed = sig[:, 3] == cap
    valid = state == 1
    assert np.all(offered[valid] & (cash[valid] > 0))
    assert np.all((op[valid] < cap[valid]) & (op[valid] > bottom[valid]))
    assert np.all((low[valid] <= np.minimum(op[valid], close[valid])) &
                  (high[valid] >= np.maximum(op[valid], close[valid])) &
                  (high[valid] <= cap[valid]) & (low[valid] >= bottom[valid]))
    # One entry at most per day. All its sales retain the original owner date.
    ob = np.asarray(a["orders"], float).reshape(-1, 21)
    is_buy = ob[:, 3] == 0
    buys = ob[is_buy]
    m = len(buys)
    owner = d[valid]
    assert len(owner) == m == result["entries"] and (np.diff(owner) > 0).all()
    assert np.array_equal(buys[:, :3], np.column_stack((owner, k[valid], j[valid])))
    assert np.array_equal(buys[:, 10], owner)
    trade_ix = np.searchsorted(owner, ob[:, 10])
    assert np.array_equal(ob[:, 10], owner[trade_ix])
    assert np.array_equal(ob[:, 2], buys[trade_ix, 2])
    assert np.array_equal(ob[:, 12], buys[trade_ix, 12])
    assert np.all(ob[:, 5] > 0) and np.all(ob[:, 5] <= ob[:, 4]+1e-8)
    assert np.all(buys[:, 6] <= cap[valid]/100. + 1e-9)
    allowed = np.minimum(buys[:, 4], vol[valid] // 10000 * 100)
    assert np.array_equal(allowed, buys[:, 5])
    # Link each closing position to the most recent buy in that slot. A slot
    # can be reused after an earlier sale. Terminal shares keep their marks.
    mv = np.zeros((n, m))
    day = ob[:, 0].astype(int) - s.first
    for slot in range(3):
        h = 11 + 3*slot
        holding_days = np.flatnonzero(daily[:, h] >= 0)
        purchased = np.flatnonzero(buys[:, 12] == slot)
        pos_ix = np.searchsorted(owner[purchased], holding_days+s.first, side='right')-1
        assert (pos_ix >= 0).all()
        pos = purchased[pos_ix]
        assert np.array_equal(buys[pos, 2], daily[holding_days, h])
        mv[holding_days, pos] = daily[holding_days, h+2]
    settled = np.bincount(trade_ix[ob[:, 9] == 2], minlength=m)
    assert np.array_equal(settled, (mv[-1] == 0).astype(int))
    assert int(settled.sum()) == result["count"]
    active = mv[-1] > 0
    assert int(active.sum()) == result["open"]
    fees = np.bincount(trade_ix, weights=ob[:, 7], minlength=m)
    splits = np.bincount(trade_ix[~is_buy], minlength=m)
    # Daily economic profit for each entry includes price changes, fees,
    # partial sales and held inventory. Never shift it all to the sale date.
    flows = (2*ob[:, 3]-1)*ob[:, 5]*ob[:, 6] - ob[:, 7]
    pnl = mv.copy()
    pnl[1:] -= mv[:-1]
    np.add.at(pnl, (day, trade_ix), flows)
    account_base = np.r_[100000., daily[:-1, 0]]
    check.check("entryFlow", pnl.sum(1), daily[:, 0]-account_base, 1e-7)
    total_pnl = np.bincount(trade_ix, weights=flows, minlength=m) + mv[-1]
    check.check("entryMark", pnl.sum(0), total_pnl, 1e-7)
    check.check("entryFees", fees.sum(), result["fees"], 1e-7)
    weeks = s.weeks[s.first:s.end]
    reset = np.r_[True, np.diff(weeks) != 0]
    week_base = np.ones(156)
    week_base[weeks[reset]] = account_base[reset]
    weekly = np.zeros((156, m))
    np.add.at(weekly, weeks, pnl)
    weekly /= week_base[:, None]
    check.check("entryWeekly", weekly.sum(1), np.asarray(a["weekly"])[:, 0], 1e-11)
    partial = buys[:, 5] < buys[:, 4]
    touched = high[valid] == cap[valid]
    sealed = close[valid] == cap[valid]
    assert np.all(~sealed | touched)
    codes = signal_roles(s, daily[ids, 6].astype(int))
    role = codes[valid]
    groups = dict(all=np.ones(m, bool), touched=touched, sealed=sealed,
                  broken=touched & ~sealed, clean=~touched,
                  self=role == 1, peer=role == 2)
    buckets = {}
    for label, use in groups.items():
        closed = use & ~active
        remaining = use & active
        won = closed & (total_pnl > 0)
        buckets[label] = dict(entries=int(use.sum()), closed=int(closed.sum()),
                              open=int(remaining.sum()), winning=int(won.sum()),
                              partialBuy=int((use & partial).sum()),
                              splitSell=int((use & (splits > 1)).sum()),
                              realized=float(total_pnl[closed].sum()),
                              carried=float(total_pnl[remaining].sum()),
                              pnl=float(total_pnl[use].sum()),
                              cost=float(fees[use].sum()),
                              weekly=float(weekly[:, use].sum(1).mean()),
                              last52=float(weekly[-52:, use].sum(1).mean()))
    for parent, left, right in [('all', 'touched', 'clean'), ('touched', 'sealed', 'broken'),
                                ('all', 'self', 'peer')]:
        for field, overall in buckets[parent].items():
            check.check("entryPartitions", buckets[left][field]+buckets[right][field],
                        overall, 1.e-6 if field in ('realized','carried','pnl','cost') else 1.e-11)
    check.check("entryCount", buckets["all"]["winning"]/max(1, result["count"]),
                a["stats"]["win"], 1e-12)
    check.check("entryTotal", buckets["all"]["pnl"], daily[-1, 0]-100000., 1e-6)
    check.check("entryRet", buckets["all"]["weekly"], result["ret"], 1e-11)
    check.check("entryTail", buckets["all"]["last52"], a["stats"]["lastRet"], 1e-11)
    role_audit(a, s, result, ids, codes, state, weekly, buckets, check)
    role_slice(a,s,result,codes,ids,valid,buys,ob,trade_ix,weekly,week_base,check)
    del buckets["self"], buckets["peer"]
    result["maxError"].update(check.errors)
    status = dict(openAtLimit=int(limit_open.sum()), openRejected=int(refused.sum()),
                  lowerRejected=int(floor_refused.sum()), missing=int(missing.sum()),
                  notAttempted=int((limit_open & ~price_check).sum()),
                  sealedSignals=int(signal_sealed.sum()),
                  sealedThenRejected=int((signal_sealed & refused).sum()),
                  sealedThenBought=int((signal_sealed & valid).sum()))
    assert status["openAtLimit"] == status["openRejected"] + status["notAttempted"]
    assert status["openRejected"] + status["lowerRejected"] + status["missing"] == int((state == 4).sum())
    result["limit"] = dict(**status, **buckets)
    return status



def smoke_errors(a, s, codes, symbols):
    """Exercise independent failure paths on local, in-memory R35 samples only."""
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


def smoke_empty(s, codes):
    """All quarters paused, no signals, orders, holdings, positive weeks or losses."""
    n = len(s.dates)
    daily = np.zeros((n, 20))
    daily[:, :2] = 1e5
    daily[:, 5] = 11
    daily[:, 6:10] = -1
    daily[:, 11::3] = -1
    account = dict(plan=[[0]*10+[-1,0]]*n, selected=[[-1]*3]*n, daily=daily,
                   orders=[], reviews=[], weekly=[[0,0]]*156, scenario=[[0]*8]*15,
                   stats={**dict.fromkeys(ledger.FIELDS,0), "weeks":156, "lastRet":0., "lastDD":0.})
    result = verify(account, s, codes, {})
    cross_foot(account, s, result)
    attribution(account, s, codes, result)
    limit_audit(account, s, result)
    assert result["rhythm"]["current"] is None and result["rhythm"]["weekendMdd"] == 0
    assert not result["roles"]["self"]["signals"] and result["roles"]["peer"]["weekly"] == 0
    test = np.array([100., 90., 80., 100., 110., 110., 109., 104.])
    spells = recovery(list(range(len(test))), test)
    assert spells["deepest"]["peak"] == 0 and spells["deepest"]["trough"] == 2
    assert spells["deepest"]["recovered"] == 3 and spells["longest"]["weeks"] == 3
    assert spells["current"]["peak"] == 5 and spells["current"]["weeks"] == 2
    assert spells["current"]["recovered"] is None
    freq = signs(np.diff(test), np.array([-1.,1.,0.]))
    assert freq["longestLosingWeeks"] == 2 and freq["positiveMonths"] == 1


def main(smoke=False):
    src = PRIOR / "release" if smoke else ROOT / "release"
    dst = ROOT / ("tmpaudit/audit36-smoke.json" if smoke else "release/audit.json")
    s = ledger.raw()
    from common18 import codes
    s.bars = lru_cache(maxsize=4096)(lambda d, j: s.tape[d, j].tolist())
    s.smoke = smoke
    assert (s.dates[0], s.dates[-1], len(s.dates)) == ("2024-01-02", "2026-12-25", 723)
    breadth = np.load(MARKET / "build/state.npy", mmap_mode="r")[:, :, 0, 4]
    assert breadth.shape == (s.end, 45) and np.all((breadth >= 0) & (breadth <= 1))
    s.market = np.ascontiguousarray(breadth[:, :, None])
    rows = np.memmap(PRIOR / "build/rows.bin", dtype=np.int32, mode="r").reshape(-1, 4)
    info = ledger.read(PRIOR / "release/events.json")
    assert len(rows) == info["rows"]
    days, bars, stocks, masks = rows.T
    assert np.all((days >= 0) & (days < s.end)) and days[0] < s.first
    assert np.all((bars >= 0) & (bars < 45))
    assert np.all((stocks >= 0) & (stocks < len(s.lot)))
    assert np.all((masks > 0) & (masks < (1 << 30)))
    keys = (days.astype(np.int64)*45 + bars)*len(s.lot) + stocks
    assert (np.diff(keys) > 0).all(), "duplicate or unsorted rows"
    s.features = np.memmap(PRIOR / "build/feats.bin", dtype=np.float32, mode="r").reshape(len(rows), 96)
    assert info["columns"][6] == "ret" and info["columns"][63:66] == ["linked", "leader", "leaderRet"]
    if smoke:
        s.pool = np.repeat(rows, 2, axis=0)
        s.pool[1::2,2] = s.features[:,64]
    else:
        s.pool = np.load(ROOT / "build/rows.npy", mmap_mode="r")
    assert s.pool.shape == (2*len(rows),4) and np.issubdtype(s.pool.dtype,np.integer)
    assert np.array_equal(s.pool[::2],rows)
    assert all(np.array_equal(s.pool[1::2,i],rows[:,i]) for i in (0,1,3))
    assert np.array_equal(s.pool[1::2,2],s.features[:,64])
    assert np.all((s.pool[1::2,2] >= 0) & (s.pool[1::2,2] < len(s.lot)))
    assert np.all(s.pool[1::2,2] != rows[:,2])
    if smoke:
        s.model = 0
        smoke_empty(s, codes)
    report = dict(ok=True, smoke=smoke, first=s.dates[0], last=s.dates[-1],
                  originalEvents=len(rows), pairedKeys=len(s.pool),
                  days=len(s.dates), weeks=156, models={}, scenarioFields=METRICS,
                  notes=[
                      "核对指定信号的候选归属、时间、股票、预算与卖出计划，逐根重算基准成交、持仓和回撤。其余情境仅检查指标范围与回撤关系，未重跑选股或训练模型。",
                      "sizing 按信号价、资金与成交量重核报单。overTarget 为实际买入市值超过目标权重的笔数，maxOver 为超出比例的最大值，stoppedSignals 为因周内停买而未执行的信号数。",
                      "每周用期初权益作分母，含休市周。每股每天的净贡献等于持仓市值变动加卖出所得、减买入支出和费用，再除以周初权益。跨段持仓按发生日期拆分。",
                      "隔夜按前一日收盘持仓到下一个交易日首根开盘的复权市值变化计算。无有效开盘报价时暂估隔夜变动为零，实际变动归入日内。",
                      "连续三个 52 周区间不重置资金。区间首末日期为首末实际交易日。净贡献为周均数，同一股票先合并区间内所有损益，再按正贡献降序取前三。",
                      "topThreeShare 以区间所有净贡献为正的股票贡献之和为分母。topCodes 每项为股票代码和周均净贡献。没有正值时占比留空。",
                      "codes 统计有收盘持仓或成交的不同代码。HHI 先将各股票每日收盘持仓占权益比相加，再除以所有股票权重总和，最后加总权重的平方。全期空仓时留空。",
                      "limit 按实际买入根分组。touched 为最高价触及涨停，含收盘涨停 sealed 与触及未封 broken，clean 为未触及。按整数分与当日涨停价比较，不以接近涨停代替触及。收线时涨停无法确认排队或封单情况。",
                      "openAtLimit 为信号次根有量且开盘涨停。持仓已满、周内停买或已有同股的优先拦截计 notAttempted，其余计 openRejected。状态 4 另外包括 lowerRejected 开盘跌停与 missing 无量。午前最后信号的下一根从 13:00 开始。",
                      "sealedSignals 为信号收盘达到涨停的提名数。其中 sealedThenRejected 仅计次根正量开盘涨停触发的拒单，sealedThenBought 为实际买入数。均不把未来收线用于当时决策。",
                      "entries 以实际买入为一笔，成交量不足委托为 partialBuy。splitSell 表示有多次卖出成交，closed 表示清仓。realized 是全平交易合计净利，carried 是尚未全平的交易净利，包括部分卖出款和末日持仓市值。pnl 为二者合计，已扣 cost，单位元。",
                      "weekly 和 last52 按买入根分组，将各日持仓变动和交易现金流按每周起始权益归一，分别取 156 周及最后 52 周平均贡献。成交后分类不能当作可提前选定的策略。",
                      "roleByDay 按每个交易日记录，0 无提名，1 选原候选，2 改选同一时刻的带动股。每日事件编号的一半向下取整为原事件，末位奇偶标记选择。带动股指组内其他股票中当时涨幅最高者，其涨幅可能低于原候选。",
                      "roleSlice 依次为全期与三个连续 52 周。每组把同一笔持仓的隔夜、盘中与负费用按实际发生周归属到开仓时的原候选或带动股。fillRate 表示提名中的买入占比，零提名记空值。",
                      "roles.self 和 roles.peer 按提名时归属统计。signals 含未成交 missed，byStatus 对应 daily 的执行状态，状态 1 为成交。未成交贡献为零，不模拟假设买入。跨周持仓沿用原归属，各组周均贡献可相加。",
                      "rhythm 按周五标记周末，无交易周沿用前值，月度按当月最后一个周五截取。组内月收益贡献为各周实际净损益之和除以月初账户权益，正收益数按组内净贡献判断。绝对收益率不超过 1e-12 视为持平，持平中断连续亏损。",
                      "weekendMdd 为周末权益相对历史最高周末权益的最大回撤，区别于盘中 mdd。deepest、longest、current 分别为最深、历时最长和期末仍在回撤的区间。weeks 从回撤前最后一个峰值周算到恢复周或期末，尚未恢复则 recovered 为空。drawdown 为区间最深回撤，endDrawdown 为区间结束时仍未恢复的幅度。起始本金放在首周前一周五。",
                      "多个模拟账户可能重复持有同一笔交易，汇总计数表示复核工作量。"])
    if smoke:
        report["notes"].insert(0, "仅用第 35 轮模拟账户及同刻换股流水做预检，未用于第 36 轮正式统计。")
    fixtures = ledger.read(PRIOR / "release/pairAccounts.json") if smoke else None
    total, largest = Counter(), Counter()
    for m, who in enumerate(MODELS):
        s.model = m
        pack = ledger.read(src / f"{who}.json")
        assert pack["days"] == s.dates
        accounts = pack["accounts"]
        assert accounts
        if smoke:
            # Convert global R35 IDs to even R36 IDs. Transfer fixtures carry
            # dense indices, so use the matching original nomination day.
            for a in accounts.values():
                for row in a["daily"]:
                    if row[6] >= 0:
                        row[6] *= 2
            for tag in ("g0m11", "g2m12", "g2m15"):
                a = fixtures[who][tag]
                ref = accounts[tag[:-1]]
                for i,(row,pick) in enumerate(zip(a["daily"],a["selected"])):
                    if pick[0] < 0:
                        continue
                    src_key = int(ref["daily"][i][6])
                    assert src_key >= 0
                    changed = int(pick[1] != ref["selected"][i][1])
                    row[6] = src_key + changed
                    pack["symbols"][str(pick[1])] = [str(codes[pick[1]]),""]
                accounts[tag] = a
        summary, worst, checked = Counter(), Counter(), {}
        for name, a in accounts.items():
            try:
                result = verify(a, s, codes, pack["symbols"])
                gap = cross_foot(a, s, result)
                attribution(a, s, codes, result)
                status = limit_audit(a, s, result)
            except Exception as exc:
                raise AssertionError((who, name, str(exc))) from exc
            checked[name] = result
            summary.update(status)
            for label in ("self","peer"):
                for kind in ("signals","entries"):
                    summary[label+kind.title()] += result["roles"][label][kind]
            for label in ("touched", "sealed", "broken", "clean"):
                summary[label+"Entries"] += result["limit"][label]["entries"]
            summary["accounts"] += 1
            for key in SUMS:
                summary[key] += result[key]
            for key in ("nights", "unpriced"):
                summary[key] += gap[key]
            for key, value in result["maxError"].items():
                worst[key] = max(worst[key], value)
                largest[key] = max(largest[key], value)
        assert summary["selfSignals"] + summary["peerSignals"] == summary["signals"]
        assert summary["selfEntries"] + summary["peerEntries"] == summary["entries"]
        if smoke:
            smoke_errors(next(iter(accounts.values())), s, codes, pack["symbols"])
            assert checked["g0m11"]["roles"]["self"]["signals"] == 0
            assert checked["g2m12"]["roles"]["self"]["signals"] > 0
            assert checked["g2m12"]["roles"]["peer"]["signals"] > 0
            assert checked["g2m15"]["signals"] == 0
        total.update(summary)
        report["models"][who] = dict(totals=dict(summary), maxError=dict(worst),
                                     candidateKeys="global", accounts=checked)
        print(who, dict(summary), "max code week error", worst["codeWeekNet"], flush=True)
        s.bars.cache_clear()
        del pack, accounts
    report.update(totals=dict(total), maxError=dict(largest))
    encoded = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    dst.parent.mkdir(exist_ok=True)
    tmp = dst.with_suffix(".pending")
    tmp.write_text(encoded, encoding="utf-8")
    tmp.replace(dst)
    print("R35 fixture passed" if smoke else "R36 ledger passed", dict(total), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if sys.argv[1:] not in ([], ["--smoke"]):
        raise SystemExit("Usage: python -B audit36.py [--smoke]")
    main(bool(sys.argv[1:]))
