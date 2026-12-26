"""Recreate each exit from the entry-quarter rule and raw bars, without running the simulator."""
import sys
import json
from pathlib import Path
from collections import Counter
import numpy as np

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent/"round3"))
import market as M

DEST = ROOT/"release"
DATES = [str(d.date()) for d in M.dates[M.offset:]]
DAY = {v:k for k,v in enumerate(DATES)}
SYMBOL = {str(v):k for k,v in enumerate(M.codes)}
TIME = [f"{m//60:02d}:{m%60:02d}" for m in (*range(570,690,5),*range(780,900,5))]
COUNT = Counter()


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def stamp(tick):
    d,k = divmod(tick,48)
    return DATES[d]+" "+TIME[k]


def vwap(bar):
    _,h,l,_,vol,amount = map(int,bar)
    return min(h/100.,max(l/100.,100.*amount/vol))


def first_plan(day, rule, cost, bars, factors):
    """Find the earliest permitted sale, irrespective of liquidity or the recorded sale."""
    deadline = 48*(day+1) + [0,2,42,42,90][rule]
    scheduled = ["次日开盘到期","次日 09:40 到期","次日 14:30 到期",
                 "次日 14:30 到期","第二个交易日 14:30 到期"][rule]
    if rule<3:
        return deadline,scheduled
    # Peak starts at the purchase VWAP and only incorporates T+1 or later completed closes.
    peak = cost
    for d in range(day+1,min(len(DATES),1+deadline//48)):
        factor = factors[d]/factors[d-1]
        cost /= factor
        peak /= factor
        tape = bars[d,:min(48,deadline-48*d)]
        close = tape[:,3]/100.
        valid = close>0
        if rule==3:
            vol = np.cumsum(np.where(valid,tape[:,4],0),dtype=np.float64)
            amount = np.cumsum(np.where(valid,tape[:,5],0),dtype=np.float64)*100.
            hit = valid & (close<tape[0,0]/100.) & (close*vol<amount)
            conditions = [(hit,"收线低于当日开盘价和分时均价")]
        else:
            peaks = np.maximum.accumulate(np.maximum(peak,close))
            peak = peaks[-1]
            k = np.arange(len(tape))
            conditions = [(close<=peaks*.965,"较跟踪高点回落至少3.5%"),
                          ((k>=5)&(close<cost),"10时起收线低于买入价"),
                          ((k==47)&(close<1.04*cost),"收盘涨幅较买入价不足4%")]
        hits = np.flatnonzero(valid & np.logical_or.reduce([v for v,_ in conditions]))
        if hits.size:
            k = int(hits[0])
            planned = d*48+k+1
            if planned<deadline:
                return planned,"、".join(label for flag,label in conditions if flag[k])
            break
    return deadline,scheduled


def sales(entry, rule, bars, factors, floor):
    day = DAY[entry["date"]]
    k = TIME.index(entry["time"])
    buy = bars[day,k]
    qty = float(entry["qty"])
    check(entry["date"]==entry["origin"] and 0<qty<=buy[4]*.01 and qty%100==0,entry)
    price = vwap(buy)
    check(abs(price-entry["price"])<.0000051,entry)
    start,reason = first_plan(day,rule,price,bars,factors)
    for d in range(day+1,len(DATES)):
        qty *= float(factors[d]/factors[d-1])
        for k in range(max(0,start-d*48),48):
            bar = bars[d,k]
            vol = int(bar[4])
            if vol<=0 or bar[0]/100.<=floor[d]+.001:
                COUNT["no_market"] += 1
                continue
            # A fractional remainder after a corporate action is allowed only at final liquidation.
            fill = qty if qty<=vol*.01 else min(vol//10000,int(qty//100))*100
            if fill<=0:
                COUNT["no_lot"] += 1
                continue
            qty -= fill
            tick = d*48+k
            yield (tick,fill,vol,vwap(bar),qty,reason,start)
            if not qty:
                return


def account(obj,tape,fac,down):
    orders = obj["orders"]
    result = []
    last = ""
    while len(result)<len(orders):
        buy = orders[len(result)]
        origin,code = buy["date"],buy["code"]
        check(buy["action"]=="开仓" and origin+" "+buy["time"]>last,buy)
        last = origin+" "+buy["time"]
        terms = [q for q in obj["quarters"] if q["first"]<=origin<=q["end"]]
        check(len(terms)==1 and terms[0]["last"]<origin and "rule" in terms[0],origin)
        rule = terms[0]["rule"][1]
        check(rule in range(5),rule)
        j = SYMBOL[code]
        result.append(None)
        COUNT["buys"] += 1
        for tick,n,vol,price,left,reason,start in sales(buy,rule,tape[:,j],fac[:,j],down[:,j]):
            expected = stamp(tick)
            pos = len(result)
            check(pos<len(orders),("missing exit",code,origin,expected))
            row = orders[pos]
            check(row["origin"]==origin and row["code"]==code and
                  row["date"]+" "+row["time"]==expected and expected>last and
                  row["action"]==("分批" if left else "清仓") and
                  abs(row["qty"]-n)<.000051 and abs(row["price"]-price)<.0000051 and
                  abs(row["share"]-n/vol)<.000000051 and n<=vol*.01+1.e-7,
                  (pos,code,origin,expected,n,reason,row))
            result.append(f"{reason} · {stamp(start)} 起")
            last = expected
            COUNT["sales"] += 1
            COUNT["later"] += int(tick>start)
            COUNT["partial"] += int(left>0)
            COUNT["dynamic"] += int("到期" not in reason)
    return result


def main():
    tape = M.loadbars('r')
    with np.load(M.path/'daily.npz') as x, np.load(M.path/'features.npz') as f:
        fac,down = x["fac"][M.offset:],f["down"][M.offset:]
    out = {}
    for owner in ("moon","bibabu","laiqu"):
        for mode in ("fixed","adaptive","delay","extend","flex","guard","confirm","steady"):
            key = owner+"-"+mode
            source = json.loads((DEST/(key+".json")).read_text(encoding="utf8"))
            check(source["id"]==key,key)
            try:
                out[key] = account(source,tape,fac,down)
            except Exception as exc:
                raise ValueError(f"{key} {exc}") from exc
    print(len(out),dict(COUNT))
    (DEST/"exits.json").write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding="utf8")


if __name__=="__main__":
    main()
