"""Recreate exit decisions from R3 quotes and frozen entry-quarter instructions.

Run python -B audit/signals.py with STOCKDATA set. No simulator or trade ledger
is imported. A lot's sales are read only after reconstructing all its expected
fills. This tests exit decisions conditional on the supplied purchase records.
"""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RELEASE = HERE.parent / "release"
sys.path.insert(0, str(HERE.parents[1] / "round3"))
import numpy as np
import market as M


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def hhmm(t):
    return f"{t//60:02d}:{t%60:02d}"


MINUTES = (*range(570,690,5), *range(780,900,5))
OPEN = tuple(hhmm(t) for t in MINUTES)
CLOSE = tuple(hhmm(t+5) for t in MINUTES)
AFTER = "样本期后"
BEGIN, LAST = M.dates.searchsorted(["2024-01-02","2026-12-26"])
DAYS = tuple(str(dt.date()) for dt in M.dates[BEGIN:LAST])
INDEX = {s:i for i,s in enumerate(DAYS)}
END = len(DAYS)*48


def stamp(t, close=False):
    if t is None:
        return ""
    if t >= END:
        return AFTER
    day,k = divmod(t,48)
    return DAYS[day]+" "+(CLOSE if close else OPEN)[k]


def locate(t):
    if t == AFTER:
        return END
    return INDEX[t[:10]]*48 + OPEN.index(t[11:])


class Prices:
    def __init__(self):
        with np.load(M.path/"daily.npz") as daily, np.load(M.path/"features.npz") as f:
            self.cl = daily["cl"][BEGIN:LAST]
            self.down = f["down"][BEGIN:LAST]
            self.fac = daily["fac"][BEGIN-1:LAST]
        self.tape = M.loadbars("r")[BEGIN-M.offset:LAST-M.offset]
        self.ids = {str(code): j for j,code in enumerate(M.codes)}

    def close(self,d,k,j):
        if k == 47 and self.cl[d,j] > 0:
            return float(self.cl[d,j])
        return int(self.tape[d,j,k,3])/100.

    def buy_px(self,t,j):
        d,k = divmod(t,48)
        _,h,l,_,v,a = map(int,self.tape[d,j,k])
        require(v > 0 and h >= l > 0, "no entry quote")
        return min(h/100.,max(l/100.,100.*a/v))

    def capacity(self,t,j,requested):
        d,k = divmod(t,48)
        line = self.tape[d,j,k]
        v = int(line[4])
        if v <= 0:
            return 0., "noVolume"
        if not int(line[0])/100. > self.down[d,j]+.001:
            return 0., "limitOrMissing"
        if requested <= v*.01:
            return requested, ""
        partial = min(int(requested//100),v//10000)*100.
        return partial, "partial" if partial else "tooSmall"


def regular_deadline(buy,quarter,d,close,price):
    """Rebuild conditional schedules from their entry-day close, never sale dates."""
    supplied = buy["deadline"]
    route = int(buy["entryrule"].endswith("补选"))
    spec = quarter["schedule"][route]
    options = re.findall(r"T\+(\d+) (\d\d:\d\d)",spec)
    if not options and not supplied:
        # The inherited R11 schedule is described in the original entry policy.
        match = re.search(r"收盘盈利则第(\d+)日(\d\d:\d\d)，否则次日(\d\d:\d\d)",
                          quarter["description"])
        require(match is not None, "cannot recover conditional deadline")
        options = [(match[1],match[2]), ("1",match[3])]
    if not options:
        when = locate(supplied)
    else:
        require(len(options) in (1,2), "unknown schedule "+spec)
        distance,clock = options[0 if len(options)==1 or close > price else 1]
        when = (d+int(distance))*48+OPEN.index(clock)
        require(not supplied or supplied == stamp(when), "buy deadline vs quarter schedule")
    require(when >= (d+1)*48, "deadline earlier than T+1")
    return when


def simulate_lot(buy,quarter,extra,prices,stat):
    """At each boundary, use only the preceding completed close to issue orders."""
    code = buy["code"]
    j = prices.ids[code]
    size = 200 if code.startswith("68") else 100
    held = float(buy["qty"])
    start = locate(buy["time"])
    d0 = start//48
    price = prices.buy_px(start,j)
    require(abs(float(buy["price"])-price)<5e-7 and held>=size,"entry price or size")
    end_mark = prices.close(d0,47,j)
    if not end_mark:
        observed = prices.tape[d0,j,start%48:,3]
        end_mark = int(observed[observed>0][-1])/100.
    deadline = regular_deadline(buy,quarter,d0,end_mark,price)
    stat["conditional"] += int(not buy["deadline"])
    loss,goal,mode,trail,begin,confirm,cut,scope = map(int,quarter["point"])
    require(scope in (0,1,2) and confirm >= 1, "invalid protection parameters")
    active = scope in (0,1+int(extra)) and bool(loss or goal or cut)
    take_profit = goal/10000.
    high = 0.
    run = 0
    first = (d0+1)*48
    stop_at, cause = deadline, "regular"
    half_at, remainder = None, 0.
    expected = []
    half_filled = early_filled = False
    # At t the bar ending immediately before t belongs to the old share basis
    # when t is a new session. Apply the new factor only AFTER evaluating it.
    for t in range(first,END):
        d,k = divmod(t,48)
        if active and t < stop_at:
            prev,bar = divmod(t-1,48)
            close = prices.close(prev,bar,j)
            if close > 0.:
                stat["observations"] += 1
                gain = close/price-1.
                high = max(high,gain)
                age = t-first
                if age >= begin:
                    run = run+1 if loss and gain <= -loss/10000. else 0
                    reached = goal and gain >= take_profit
                    if run >= confirm:
                        cause = "stops"
                    elif reached and mode == 1:
                        cause = "capped"
                    elif trail and high >= take_profit and gain <= high-trail/10000.:
                        cause = "trails"
                    elif cut and age >= cut and gain <= 0.:
                        cause = "timedLoss"
                    elif reached and mode in (2,4) and half_at is None:
                        target = int(held//200)*100
                        if target >= size:
                            remainder,half_at = target,t
                            stat["halfSignals"] += 1
                    if cause != "regular":
                        stop_at = t
                        stat["fullSignals"] += 1
        if k == 0:
            factor = float(prices.fac[d+1,j]/prices.fac[d,j])
            require(np.isfinite(factor) and factor>0, "adjustment factor")
            if factor != 1.:
                stat["adjustments"] += 1
                stat["halfCancelled"] += int(remainder>0)
                remainder = 0.
                held *= factor
                price /= factor
        if t >= stop_at:
            if remainder > 0:
                stat["halfSuperseded"] += 1
                remainder = 0.
            plan,ordered,action = stop_at,held,"full"
            trigger = stop_at-1 if stop_at < deadline else None
        elif remainder > 0:
            plan,ordered,action,trigger = half_at,remainder,"half",half_at-1
        else:
            continue
        qty,reason = prices.capacity(t,j,ordered)
        if reason:
            stat[reason] += 1
        if not qty:
            stat["blockedBars"] += 1
            continue
        expected.append((t,action,ordered,qty,plan,trigger,deadline))
        held -= qty
        if action=="half":
            stat["halves"] += int(not half_filled)
            stat["halfFills"] += 1
            half_filled = True
            remainder -= qty
        elif cause != "regular":
            stat["triggeredFullFills"] += 1
            if not early_filled and t < deadline:
                stat["accelerated"] += 1
                stat[cause] += 1
                early_filled = True
        else:
            stat["scheduledFills"] += 1
        if held == 0.:
            return expected,t
    stat["open"] += 1
    return expected,END


def compare(sales,expected):
    require(len(sales)==len(expected),f"sales {len(sales)} vs expected {len(expected)}")
    for row,(t,action,asked,qty,plan,trigger,deadline) in zip(sales,expected):
        require(trigger is None or trigger < plan <= t, "noncausal trigger")
        fields = dict(time=stamp(t),action=action,planned=stamp(plan),earliest=stamp(plan),
                      trigger=stamp(trigger,True),deadline=stamp(deadline))
        for field,value in fields.items():
            require(row[field] == value,f"{field} {row[field]} vs {value}")
        require(abs(float(row["requested"])-asked)<1.e-5 and abs(float(row["qty"])-qty)<1.e-5,
                f"{row['time']} inconsistent order or fill quantity")


def account(name,account,prices):
    policies = {}
    for q in account["quarters"]:
        for day in DAYS[INDEX[q["start"]]:INDEX[q["end"]]+1]:
            require(day not in policies, "overlapping quarters")
            policies[day] = q
    require(len(policies)==len(DAYS),"incomplete entry policy history")
    lots = defaultdict(list)
    with (RELEASE/(name+"-fills.csv")).open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            lots[row["entry"]].append(row)
    stat = Counter(accounts=1,entries=len(lots))
    active = {}
    for entry,rows in sorted(lots.items()):
        buy = rows[0]
        try:
            require(buy["side"]=="B" and buy["action"]=="buy" and entry==buy["time"],"lot entry")
            require(all(r["side"]=="S" and r["code"]==buy["code"] and r["slot"]==buy["slot"]
                        for r in rows[1:]), "sale lot identity")
            # A sale in the purchase bar has not freed a slot at the decision.
            active = {s:final for s,final in active.items() if final >= locate(entry)}
            require(buy["slot"] not in active,"duplicate active slot")
            stat["extra"] += int(bool(active))
            expected,final = simulate_lot(buy,policies[entry[:10]],bool(active),prices,stat)
            compare(rows[1:],expected)
            stat["sales"] += len(expected)
            active[buy["slot"]] = final
        except (IndexError,ValueError,KeyError,ArithmeticError) as exc:
            raise ValueError(f"{entry} {buy['code']} {exc}") from exc
    require(stat["entries"]==account["entries"],"entry count")
    require(stat["sales"]==stat["halfFills"]+stat["scheduledFills"]+stat["triggeredFullFills"],
            "sale count")
    for key in ("halves","accelerated","stops","capped","trails","extra","open"):
        require(stat[key]==account["stats"][key],f"{key} {stat[key]} vs {account['stats'][key]}")
    return stat


def main():
    report = json.loads((RELEASE/"report.json").read_text(encoding="utf-8-sig"))
    require(tuple(report["days"])==DAYS,"report calendar")
    prices = Prices()
    total = Counter()
    summary = dict(models={},errors={})
    for key,model in report["models"].items():
        counts = Counter()
        for tag,record in model["accounts"].items():
            name = key+"-"+tag
            try:
                counts.update(account(name,record,prices))
            except (ValueError,KeyError,IndexError,ArithmeticError,OSError) as exc:
                summary["errors"][name] = str(exc)
                print("FAIL",name,exc,flush=True)
        summary["models"][key] = dict(counts)
        total.update(counts)
    summary["total"] = dict(total)
    print(json.dumps(summary["total"],ensure_ascii=False))
    (HERE/"signals.json").write_text(json.dumps(summary,ensure_ascii=False,allow_nan=False,
                                               separators=(",",":"))+"\n",encoding="utf-8")
    if summary["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
