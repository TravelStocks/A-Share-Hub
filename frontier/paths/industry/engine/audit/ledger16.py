"""Replay R16 fills from R3 quotes and each account's quarterly pause schedule.

Run python -B audit/ledger16.py [--self-test]. From release/report.json
only the account list and quarterly start/end/pause fields are used.
No engine, forecasts, performance metrics, or equity curves are imported.
The check is conditional on the supplied orders. Rejected intents, pattern
eligibility and the original budget cannot be recovered from fills.
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "round3"))
import numpy as np

INITIAL = 100000.
MONDAY = date(2024, 1, 1)
WEEKS = 156
CLOCK = tuple(f"{m//60:02d}:{m%60:02d}" for m in (*range(570,690,5), *range(780,900,5)))
FIELDS = ("time code side requested qty price fee cash reason entryrule entry planned earliest "
          "imputed slot action trigger deadline").split()
AFTER = "样本期后"
CLOSE_CLOCK = tuple(f"{m//60:02d}:{m%60:02d}" for m in (*range(575,695,5), *range(785,905,5)))


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass
class Market:
    days: tuple
    codes: dict
    tape: np.ndarray
    closes: np.ndarray
    factors: np.ndarray
    down: np.ndarray
    up: np.ndarray


def inputs():
    import market as M
    lo, hi = M.dates.searchsorted(["2024-01-02", "2026-12-26"])
    days = tuple(str(t.date()) for t in M.dates[lo:hi])
    require(len(days) == 723 and days[0] == "2024-01-02" and days[-1] == "2026-12-25",
            "calendar mismatch")
    with np.load(M.path / "daily.npz") as x, np.load(M.path / "features.npz") as f:
        return Market(days, {str(code): n for n, code in enumerate(M.codes)},
                      M.loadbars("r")[lo-M.offset:hi-M.offset], x["cl"][lo:hi],
                      x["fac"][lo-1:hi], f["down"][lo:hi], f["up"][lo:hi])


@dataclass
class Position:
    code: str
    j: int
    entry: str
    qty: float
    mark: float
    pnl: float
    extra: bool
    rule: str
    deadline: str
    sells: int = 0
    half_order: tuple = ()
    half_left: float = 0.
    half_fills: int = 0
    full_order: tuple = ()
    last_adjustment: str = ""


def timing(row, dates, days):
    """Check the action clocks in exchange time, including lunch and overnight."""
    stamp, entry = row["time"], row["entry"]
    action, trigger, deadline = row["action"], row["trigger"], row["deadline"]
    def scheduled(s):
        return (s[:10] in dates and s[10:11] == " " and s[11:] in CLOCK
                and entry[:10] < s[:10])
    if row["side"] == "B":
        # A close-dependent deadline is not known at the purchase.
        require(action == "buy" and not trigger, f"{stamp} invalid buy instruction")
        require(not deadline or deadline == AFTER or scheduled(deadline), f"{stamp} bad deadline")
        return
    require(action in ("half", "full"), f"{stamp} missing sale instruction")
    require(deadline == AFTER or scheduled(deadline), f"{stamp} bad sale deadline")
    plan = row["planned"]
    require(scheduled(plan) and plan == row["earliest"] and plan <= stamp,
            f"{stamp} invalid planned or earliest sale")
    if action == "half":
        require(deadline == AFTER or stamp < deadline, f"{stamp} reduction at or past deadline")
    if not trigger:
        require(action == "full" and plan == deadline, f"{stamp} missing early trigger")
        return
    require(trigger[:10] in dates and trigger[10:11] == " " and
            entry[:10]+" 15:00" <= trigger <= plan, f"{stamp} trigger chronology")
    # The bar ending at lunch may be stamped 11:30 or at the next opening.
    end = trigger[11:]
    require(end in CLOSE_CLOCK or end == "13:00", f"{stamp} invalid bar close")
    if end == "15:00":
        next_day = dates[trigger[:10]]+1
        require(next_day < len(days), f"{stamp} trigger beyond sample")
        next_open = days[next_day]+" 09:30"
    else:
        next_open = trigger[:11]+("13:00" if end == "11:30" else end)
    require(plan == next_open and (deadline == AFTER or plan < deadline),
            f"{stamp} early instruction not aligned to next tradable bar")


def sell_order(pos, row):
    """One reduction per lot. A full exit supersedes any outstanding reduction."""
    key = (row["trigger"], row["planned"])
    t = row["time"]
    if not pos.deadline:
        pos.deadline = row["deadline"]
    require(pos.deadline == row["deadline"], f"{t} changed original deadline")
    if row["action"] == "full":
        if pos.full_order:
            require(pos.full_order == key, f"{t} changed outstanding full order")
        else:
            require(not pos.half_order or pos.half_order[1] < key[1], f"{t} overlapping full order")
            pos.full_order = key
            pos.half_left = 0.
        return pos.qty
    require(not pos.full_order, f"{t} half after full order")
    require(row["trigger"][:10] >= pos.last_adjustment, f"{t} reduction cancelled by adjustment")
    if not pos.half_order:
        pos.half_left = int(pos.qty//200)*100.
        require(pos.half_left >= (200 if pos.code.startswith("68") else 100),
                f"{t} reduction below trading threshold")
        pos.half_order = key
    require(pos.half_order == key and pos.half_left > 0., f"{t} repeated or cancelled reduction")
    return pos.half_left


def parse(records, market):
    dates = {day: d for d, day in enumerate(market.days)}
    events = {}
    previous = (-1, -1, -2)
    last_buy = -1
    for row in records:
        stamp = row["time"]
        day, clock = stamp.split()
        side, slot = row["side"], int(row["slot"])
        require(day in dates and clock in CLOCK and stamp == day+" "+clock, f"{stamp} invalid time")
        require(row["code"] in market.codes and side in ("B","S") and slot in range(3),
                f"{stamp} invalid stock/side/slot")
        d, k = dates[day], CLOCK.index(clock)
        order = (d, k, -1 if side == "B" else slot)
        require(order > previous, f"{stamp} expected buy then sales in increasing slot order")
        previous = order
        if side == "B":
            require(last_buy < d and k > 0 and row["entry"] == stamp, f"{stamp} invalid daily entry")
            last_buy = d
        timing(row, dates, market.days)
        require(row["imputed"] in ("0", "1", 0, 1), f"{stamp} invalid imputation flag")
        events.setdefault((d,k), []).append((side == "S", slot, row))
    return events


def pause_calendar(days, quarters):
    """Map each trading day to its calendar quarter, never its entry or week."""
    def quarter(day):
        d = date.fromisoformat(day)
        return d.year, (d.month-1)//3

    values = {}
    for q in quarters:
        first, last, threshold = q["start"], q["end"], q["pause"]
        key = quarter(first)
        require(first <= last and key == quarter(last) and key not in values,
                f"duplicate or invalid quarter {first} to {last}")
        require(type(threshold) in (int, float) and 0 < threshold <= 1,
                f"invalid pause {threshold} at {first}")
        values[key] = (first, last, float(threshold))
    out = []
    for day in days:
        key = quarter(day)
        require(key in values, f"{day} missing quarter")
        first, last, pause = values[key]
        require(first <= day <= last, f"{day} outside reported quarter")
        out.append(pause)
    return out


def breaches(dd):
    # This target is independent of the strategy's daily entry lock.
    return int(np.count_nonzero(dd < -.03))


def verify(name, records, market, quarters):
    pauses = pause_calendar(market.days, quarters)
    events = parse(records, market)
    book = {}
    daily, trades = [], []
    weeks = [dict(account=name, monday=str(MONDAY+timedelta(weeks=w)), ret=0., dd=0.)
             for w in range(WEEKS)]
    cash = equity = peak = INITIAL
    realized = maxdd = exposure = max_close = max_weight = max_buy = max_sell = fees = 0.
    buys = sells = overlap = peak_names = extra = adjustments = imputed = clips = 0
    halves = half_fills = accelerated = cancelled = 0
    errors = dict(price=0., fee=0., cash=0., identity=0.)
    last_week = -1

    def match(key, given, computed, tolerance):
        err = abs(float(given)-computed)
        require(err <= tolerance, f"{name} {day} {CLOCK[k]} {key} {given} vs {computed}")
        errors[key] = max(errors[key], err)

    for d, day in enumerate(market.days):
        w = (date.fromisoformat(day)-MONDAY).days//7
        require(last_week <= w < WEEKS, f"{day} outside evaluation")
        week = weeks[w]
        if w != last_week:
            last_week = w
            week_open = week_peak = equity
            locked = False
        for pos in book.values():
            ratio = float(market.factors[d+1,pos.j] / market.factors[d,pos.j])
            require(math.isfinite(ratio) and ratio > 0., f"{day} invalid adjustment")
            adjustments += int(ratio != 1.)
            if ratio != 1.:
                cancelled += int(pos.half_left > 0.)
                pos.half_left = 0.
                pos.last_adjustment = day
            pos.qty *= ratio
            pos.mark /= ratio

        for k in range(48):
            batch = events.get((d,k), ())
            if not book and not batch:
                continue
            # Freeze all pre-sale quantities. A purchase cannot use this bar's
            # sale proceeds or a slot about to be vacated.
            risk = {s: (p.j, p.qty, p.mark) for s,p in book.items()}
            risk_cash = cash
            for sell, slot, row in batch:
                t, code = row["time"], row["code"]
                j = market.codes[code]
                o,h,l,c,v,a = map(int,market.tape[d,j,k])
                requested = float(row["requested"])
                supplied = float(row["qty"])
                require(v > 0 and c > 0 and 0 < l <= h and o/100. > market.down[d,j]+.001,
                        f"{t} {code} untradeable quote")
                require(math.isfinite(requested) and 0 < supplied <= requested+1e-5
                        and supplied <= v*.01+1e-6, f"{t} {code} invalid quantity")
                if sell:
                    pos = book.get(slot)
                    require(pos is not None and pos.code == code and pos.entry == row["entry"]
                            and pos.entry[:10] < day, f"{t} {code} wrong lot or T+1")
                    ordered = sell_order(pos,row)
                    require(abs(requested-ordered) <= 1e-5, f"{t} {code} exit order vs inventory")
                    # Adjusted share equivalents can be fractional at final liquidation.
                    amount = ordered if ordered <= v*.01 else min(int(ordered//100), v//10000)*100.
                else:
                    require(not locked, f"{t} buying after weekly stop")
                    require(slot not in book and slot == min(set(range(3))-book.keys()),
                            f"{t} occupied or out-of-order slot")
                    require(all(p.code != code for p in book.values()), f"{t} duplicate symbol")
                    require(o/100. < market.up[d,j]-.001, f"{t} limit-up entry")
                    signal = market.tape[d,j,k-1]
                    require(signal[3] > 0 and requested <= signal[4]*.01+1e-6 and requested % 100 == 0,
                            f"{t} invalid signal size")
                    amount = min(requested, v//10000*100)
                    require(amount >= (200 if code.startswith("68") else 100), f"{t} entry lot too small")
                require(amount > 0 and abs(supplied-amount) <= 1e-5, f"{t} {code} partial fill mismatch")
                raw = a*100./v
                price = min(h/100., max(l/100., raw))
                clips += int(price != raw)
                match("price", row["price"], price, 5.01e-7)
                value = amount*price
                fee = max(5., value*.0003) + value*(.00001+.0005*sell+.001)
                match("fee", row["fee"], fee, .00501)
                fees += fee
                imputed += int(row["imputed"])
                if sell:
                    sells += 1
                    max_sell = max(max_sell, amount/v)
                    cash += value-fee
                    risk_cash -= fee
                    if row["action"] == "half":
                        halves += int(pos.half_fills == 0)
                        half_fills += 1
                        pos.half_left -= amount
                        pos.half_fills += 1
                    elif pos.sells == pos.half_fills:
                        accelerated += int(pos.deadline == AFTER or t < pos.deadline)
                    pos.sells += 1
                    pos.qty -= amount
                    pos.pnl += value-fee
                    if pos.qty == 0:
                        realized += pos.pnl
                        trades.append(dict(account=name, slot=slot, code=code, entry=pos.entry,
                                           exit=t, net=pos.pnl, sells=pos.sells, extra=int(pos.extra),
                                           exitReason=row["reason"], entryRule=pos.rule,
                                           halfFills=pos.half_fills, deadline=pos.deadline,
                                           fullTrigger=pos.full_order[0]))
                        del book[slot]
                else:
                    buys += 1
                    extra += bool(book)
                    max_weight = max(max_weight, value/equity)
                    max_buy = max(max_buy, amount/v)
                    cash -= value+fee
                    risk_cash = cash
                    risk[slot] = j, amount, price
                    book[slot] = Position(code,j,t,amount,price,-(value+fee),bool(book),
                                          row["entryrule"],row["deadline"])
                    peak_names = max(peak_names,len(book))
                require(cash >= -1.e-6, f"{t} negative cash")
                match("cash", row["cash"], cash, .00501)

            high = low = assets = 0.
            for slot in sorted(risk):
                j, shares, mark = risk[slot]
                bar = market.tape[d,j,k]
                c = int(bar[3]) / 100.
                high += shares * (int(bar[1])/100. if c > 0 else mark)
                low += shares * (int(bar[2])/100. if c > 0 else mark)
                if slot in book:
                    pos = book[slot]
                    if c > 0:
                        pos.mark = c
                    if k == 47 and market.closes[d,j] > 0:
                        pos.mark = float(market.closes[d,j])
                    assets += pos.qty * pos.mark
            # The range precedes the bar-end mark. A high close may not
            # inflate the peak retroactively for this same bar's low.
            equity = cash+assets
            for top, bottom in ((risk_cash+high, risk_cash+low), (equity,equity)):
                peak = max(peak,top)
                week_peak = max(week_peak,top)
                week["dd"] = min(week["dd"], bottom/week_peak-1.)
                maxdd = min(maxdd,bottom/peak-1.)
            # Only a bar with exposure, including an entry or liquidation,
            # tests the active threshold. A looser quarter cannot unlock a week.
            locked |= week["dd"] <= -pauses[d]

        week["ret"] = equity/week_open-1.
        unrealized = sum(p.pnl+p.qty*p.mark for p in book.values())
        match("identity", equity, INITIAL+realized+unrealized, 1e-6)
        fraction = 1.-cash/equity
        exposure += fraction
        max_close = max(max_close,fraction)
        overlap += len(book) >= 2
        snapshot = dict(account=name, date=day, nav=equity, cash=cash, dd=week["dd"], live=len(book),
                        locked=int(locked), exposure=fraction, realized=realized, openPnl=unrealized, mdd=maxdd)
        for slot in range(3):
            pos = book.get(slot)
            snapshot[f"code{slot}"] = pos.code if pos else ""
            snapshot[f"qty{slot}"] = pos.qty if pos else 0.
            snapshot[f"value{slot}"] = pos.qty*pos.mark if pos else 0.
        daily.append(snapshot)

    returns = np.array([w["ret"] for w in weeks])
    dd = np.array([w["dd"] for w in weeks])
    require(abs(np.prod(1.+returns)-equity/INITIAL) < 1.e-9, f"{name} weekly compounding")
    require(buys == len(trades)+len(book), f"{name} inventory")
    wins = sum(t["net"] > 0. for t in trades)
    summary = dict(weeks=WEEKS, ret=float(returns.mean()), dd=float(dd.mean()), worst=float(dd.min()),
                   mdd=maxdd, total=equity/INITIAL-1., count=len(trades), win=wins/max(1,len(trades)),
                   vol=float(returns.std()), exposure=exposure/len(daily), breaches=breaches(dd),
                   open=len(book), split=sum(t["sells"]>1 for t in trades), maxWeight=max_weight,
                   maxBuy=max_buy, maxSell=max_sell, fees=fees, hits=int((returns >= .018).sum()),
                   overlap=overlap, peakNames=peak_names, extra=extra, maxClose=max_close,
                   carryEntries=sum(t["extra"] for t in trades),
                   carryWins=sum(t["extra"] and t["net"] > 0 for t in trades),
                   halves=halves, accelerated=accelerated, halfFills=half_fills, cancelledHalf=cancelled,
                   buys=buys, sells=sells, wins=wins, adjustments=adjustments, imputed=imputed,
                   vwapClips=clips, end_nav=equity, end_cash=cash, realized=realized,
                   openPnl=unrealized, maxErrors=errors)
    return summary, daily, weeks, trades


def self_test():
    # Three positions share one risk bar. The first two are sold in slot
    # order, one in two pieces following a fractional adjustment.
    days = ("2024-01-02","2024-01-03","2024-01-04","2024-01-05","2024-01-08")
    quarters = [dict(start=days[0],end=days[-1],pause=.035)]
    codes = ("000001","000002","000003","000004")
    prices = np.array([10,20,12,11])
    tape = np.empty((5,4,48,6), dtype=np.int32)
    tape[:,:,:,:4] = prices[None,:,None,None]*100
    tape[:,:,:,4] = 200000
    tape[:,:,:,5] = prices[None,:,None]*2000
    tape[2,0,0] = 0
    tape[2,0,1] = [1000,1150,850,1000,40000,4000]
    tape[2,1,1] = [2000,2100,1900,2000,200000,40000]
    tape[2,2,1] = [1200,1300,1100,1200,200000,24000]
    tape[3,2,0] = 0
    factors = np.ones((6,4))
    factors[3:,0] = 1.0255
    closes = np.tile(prices.astype(float),(5,1))
    closes[4,3] = 11.1
    data = Market(days,dict(zip(codes,range(4))),tape,closes,factors,np.zeros((5,4)),np.full((5,4),30.))
    rows, entries = [], {}
    cash = INITIAL
    def add(d,k,slot,j,side,qty,asked=None,*,action=None,trigger="",deadline="",plan=""):
        nonlocal cash
        t = days[d]+" "+CLOCK[k]
        if side == "B":
            entries[j] = t
        else:
            plan = plan or t
            deadline = deadline or plan
        amount = float(prices[j])*qty
        cost = max(5., amount*.0003)+amount*(.00151 if side=="S" else .00101)
        cash += (amount if side=="S" else -amount)-cost
        rows.append(dict(time=t,code=codes[j],side=side,slot=slot,qty=qty,requested=asked or qty,
                         price=prices[j],fee=cost,cash=cash,entry=entries[j],entryrule="",
                         reason="",imputed=0,planned=plan,earliest=plan,deadline=deadline,
                         trigger=trigger,action=action or ("buy" if side=="B" else "full")))
    add(0,1,0,0,"B",1000)
    add(1,1,1,1,"B",800)
    add(2,1,2,2,"B",500)
    add(2,1,0,0,"S",400,1025.5)
    add(2,1,1,1,"S",800)
    add(2,2,0,0,"S",625.5,plan=days[2]+" 09:35")
    add(3,1,2,2,"S",500)
    add(4,1,0,3,"B",100)
    s, daily, weekly, trades = verify("test",rows,data,quarters)
    risk = rows[2]["cash"]-rows[3]["fee"]-rows[4]["fee"]
    low = risk + 1025.5*8.50 + 800*19 + 500*11
    top = risk + 1025.5*11.50 + 800*21 + 500*13
    np.testing.assert_allclose([weekly[0]["dd"],s["mdd"],s["end_nav"]],
                               [low/top-1,low/top-1,cash+1110.],rtol=0,atol=1e-8)
    require(s["peakNames"]==3 and s["overlap"]==1 and s["extra"]==2 and s["split"]==1
            and s["open"]==1 and s["wins"]==1 and len(trades)==3 and s["carryEntries"]==2
            and s["adjustments"]==1 and daily[3]["locked"] and not daily[4]["locked"],"test accounting")
    require(len(weekly)==156 and all(w["ret"]==0 and w["dd"]==0 for w in weekly[2:]),"idle weeks")
    idle = verify("empty",[],data,quarters)[0]
    require(idle["end_nav"]==INITIAL and idle["peakNames"]==0 and idle["mdd"]==0,"idle account")
    rejected = 0
    def reject(test,expected=""):
        nonlocal rejected
        try:
            verify("invalid",test,data,quarters)
        except ValueError as exc:
            require(expected in str(exc), f"unexpected rejection: {exc}")
            rejected += 1
            return
        raise AssertionError("accepted invalid transaction")
    for n, change in ((0,dict(price=11)),(0,dict(cash=0)),(1,dict(fee=0)),(2,dict(slot=0)),
                      (2,dict(code=codes[0])),(3,dict(qty=500)),(3,dict(entry=rows[1]["entry"])),
                      (5,dict(requested=605)),(6,dict(earliest=days[4]+" 09:30"))):
        test = list(rows)
        test[n] = dict(test[n],**change)
        reject(test)
    reject(rows[:2]+[rows[3],rows[2]]+rows[4:])
    reject(rows[:3]+[rows[4],rows[3]]+rows[5:])
    reject(rows[:1]+[dict(rows[3],time=days[0]+" 09:40",planned="")])
    reject(rows[:1]+[dict(rows[1],time=days[0]+" 09:40",entry=days[0]+" 09:40")])
    reject(rows[:7]+[dict(rows[7],time=days[3]+" 09:40",entry=days[3]+" 09:40")])

    # 1,100 shares -> 500 share reduction in two fills, not two half orders.
    # Then exit 600 shares early in two fills, the last one at the deadline.
    rows, cash = [], INITIAL
    tape[1,1,0,4:] = [20000,4000]
    tape[1,1,24,4:] = [10000,2000]
    deadline = days[1]+" 13:05"
    earlier = days[0]+" 15:00"
    trim = dict(action="half",trigger=earlier,deadline=deadline,plan=days[1]+" 09:30")
    close = dict(trigger=days[1]+" 11:30",deadline=deadline,plan=days[1]+" 13:00")
    add(0,1,0,1,"B",1100,deadline=deadline)
    add(1,0,0,1,"S",200,500,**trim)
    add(1,1,0,1,"S",300,300,**trim)
    add(1,24,0,1,"S",100,600,**close)
    add(1,25,0,1,"S",500,500,**close)
    s, _, _, trades = verify("split-half",rows,data,quarters)
    require((s["halves"],s["halfFills"],s["accelerated"],s["split"],s["count"]) == (1,2,1,1,1),
            "half/full count")
    require(abs(s["end_cash"]-cash)<1e-6 and trades[0]["sells"]==4 and
            abs(trades[0]["net"]+s["fees"])<1e-6,"half/full cash")
    for n, change, msg in (
        (1,dict(requested=600),"inventory"), (2,dict(requested=500),"inventory"),
        (2,dict(trigger=days[1]+" 09:35",planned=days[1]+" 09:35",earliest=days[1]+" 09:35"),"repeated"),
        (1,dict(trigger=days[0]+" 14:55"),"chronology"),
        (1,dict(trigger=days[1]+" 09:35"),"chronology"),
        (1,dict(trigger=""),"missing early trigger"),
        (2,dict(deadline=days[1]+" 09:35"),"at or past deadline"),
        (2,dict(deadline=days[1]+" 14:30"),"changed original deadline"),
        (3,dict(requested=300),"inventory"),
        (3,dict(trigger=days[1]+" 11:25"),"not aligned"),
        (4,dict(trigger="",planned=deadline,earliest=deadline),"changed outstanding"),
    ):
        reject(rows[:n]+[dict(rows[n],**change)]+rows[n+1:],msg)
    # A new half after the full order has begun, even if capacity was tiny.
    reject(rows[:4]+[dict(rows[4],action="half",time=days[1]+" 13:00")], "increasing slot")
    late = days[1]+" 14:30"
    amended = [dict(r,deadline=late) for r in rows]
    reject(amended[:4]+[dict(amended[4],action="half")],"half after full")
    reject(amended[:3]+[dict(amended[3],action="half")],"repeated")

    # A full deadline pre-empts an unfilled remainder.
    rows, cash = [], INITIAL
    deadline = days[1]+" 09:35"
    add(0,1,0,1,"B",1100)
    add(1,0,0,1,"S",200,500,action="half",deadline=deadline,trigger=earlier)
    add(1,1,0,1,"S",900)
    s = verify("preempt",rows,data,quarters)[0]
    require(s["halves"]==1 and s["accelerated"]==0 and s["open"]==0,"deadline priority")

    # Overnight factor change cancels a pending reduction, but never creates
    # a second reduction. The full order uses the new equivalent inventory.
    rows, cash = [], INITIAL
    tape[1,0,47,4:] = [20000,2000]
    deadline = days[2]+" 09:45"
    add(0,1,0,0,"B",1000)
    add(1,47,0,0,"S",200,500,action="half",deadline=deadline,trigger=days[1]+" 14:55")
    add(2,3,0,0,"S",800*1.0255)
    s = verify("adjusted",rows,data,quarters)[0]
    require(s["cancelledHalf"]==1 and s["count"]==1 and abs(s["end_cash"]-cash)<1e-6,
            "adjustment cancellation")
    reject(rows[:2]+[dict(rows[1],time=days[2]+" 09:35",requested=300)],"cancelled by adjustment")

    # A 300-share STAR-board purchase cannot request a 100-share half.
    rows, cash = [], INITIAL
    data.codes["688001"] = 1
    add(0,1,0,1,"B",300)
    add(1,0,0,1,"S",100,100,action="half",deadline=AFTER,trigger=earlier)
    require(verify("ordinary",rows,data,quarters)[0]["halves"]==1,"ordinary reduction")
    reject([dict(r,code="688001") for r in rows],"below trading threshold")

    # A Monday low causes about 2.55% drawdown. Thursday starts another
    # calendar year and quarter but the same trading week.
    days = ("2024-12-30","2024-12-31","2025-01-02","2025-01-03","2025-01-06")
    data.days = days
    tape[:,:,:,:4] = prices[None,:,None,None]*100
    tape[:,:,:,4] = 200000
    tape[:,:,:,5] = prices[None,:,None]*2000
    factors[:] = 1.
    closes[:] = prices
    tape[0,1,2,2] = 1875
    rows, cash = [], INITIAL
    add(0,1,0,1,"B",2000)
    def schedule(a,b):
        return [dict(start=days[0],end=days[1],pause=a),
                dict(start=days[2],end=days[-1],pause=b)]
    def check_locks(a,b,wanted):
        s, log, _, _ = verify("year-boundary",rows,data,schedule(a,b))
        require([r["locked"] for r in log] == wanted, f"lock schedule {a}, {b}")
        require(-.03 < s["worst"] < -.02 and s["breaches"] == 0, "lock vs 3% breach")
        return s["worst"]
    drawdown = check_locks(.02,.03,[1,1,1,1,0])
    check_locks(.03,.03,[0,0,0,0,0])
    check_locks(.03,.02,[0,0,1,1,0])
    check_locks(-drawdown,.03,[1,1,1,1,0])
    quarters = schedule(.03,.02)
    add(2,1,1,0,"B",100)
    reject(rows,"buying after weekly stop")
    verify("same buy with looser rule",rows,data,schedule(.03,.03))
    # With no overnight position, Thursday's stricter threshold is not
    # evaluated on an idle bar. Friday's first purchase is allowed, then
    # subsequent entry locks until the following Monday.
    rows, cash = [], INITIAL
    add(0,1,0,1,"B",2000)
    add(1,1,0,1,"S",2000)
    add(3,1,0,0,"B",100)
    check_locks(.03,.02,[0,0,0,1,0])
    quarters = schedule(.02,.03)
    reject(rows,"buying after weekly stop")
    tape[0,1,2,2] = 1840
    s = verify("over 3 percent",rows[:2],data,schedule(.035,.035))[0]
    require(-.035 < s["worst"] < -.03 and s["breaches"] == 1,"3% breach")
    require(breaches(np.array([-.03,np.nextafter(-.03,0.),np.nextafter(-.03,-1.)])) == 1,
            "strict breach threshold")
    quarters = schedule(.03,.02)[:1]
    reject([],"missing quarter")
    quarters = schedule(.03,.02)*2
    reject([],"duplicate or invalid quarter")
    quarters = schedule(.03,.02)
    quarters[1]["start"] = days[3]
    reject([],"outside reported quarter")
    for invalid in (0, -.02, 2.5, float("nan"), True, None):
        quarters = schedule(.03,invalid)
        reject([],"invalid pause")
    print("PASS: three slots, pre-sale risk, adjustment, half/full partial fills, deadline priority,",
          "2% vs 3% lock, quarter rollover, idle bars, strict 3% breach, weekly reset,",
          rejected, "invalid ledgers rejected")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    if parser.parse_args().self_test:
        self_test()
        return
    root = HERE.parent / "release"
    files = sorted(root.glob("*-fills.csv"))
    require(files,"No R16 fills available")
    models = json.loads((root/"report.json").read_text(encoding="utf-8-sig"))["models"]
    quarters = {f"{ident}-{tag}": acc["quarters"]
                for ident, model in models.items() for tag, acc in model["accounts"].items()}
    del models
    names = {path.name.removesuffix("-fills.csv") for path in files}
    require(names == set(quarters), f"unpaired account/fills: {sorted(names ^ set(quarters))}")
    market = inputs()
    report = dict(accounts={},errors={})
    tables = {"daily":[], "weeks":[], "trades":[]}
    for path in files:
        name = path.name.removesuffix("-fills.csv")
        try:
            with path.open(encoding="utf-8-sig",newline="") as stream:
                reader = csv.DictReader(stream)
                require(set(FIELDS) <= set(reader.fieldnames or []),"incomplete header")
                summary, *batches = verify(name,reader,market,quarters[name])
            summary["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            report["accounts"][name] = summary
            for dest, batch in zip(tables.values(),batches):
                dest.extend(batch)
            print(name,summary["count"],summary["peakNames"],summary["ret"],summary["dd"],flush=True)
        except (ValueError,KeyError,IndexError,ArithmeticError,TypeError) as exc:
            report["errors"][name] = str(exc)
            print("FAIL",name,exc,flush=True)
    for stem, table in tables.items():
        with (HERE/f"ledger-{stem}.csv").open("w",encoding="utf-8-sig",newline="") as stream:
            if table:
                writer = csv.DictWriter(stream,fieldnames=list(table[0]))
                writer.writeheader()
                writer.writerows(table)
    (HERE/"audit.json").write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,
                                             separators=(",",":"))+"\n",encoding="utf-8")
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
