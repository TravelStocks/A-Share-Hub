"""Rebuild VWAP fills and account risk from the round 3 cache, without engine imports.

Run with the round 2 interpreter. STOCKDATA should reference the input data.
Only ../release/*-fills.csv is scanned. Ledger files and report stay here.
No signal or intent is inferred from fills. A fully idle week contributes zero.
"""
import sys
import os
from pathlib import Path
import csv
import math
import json
import hashlib
from datetime import date, timedelta

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1]/"round3"))
import numpy as np
import market as M

INITIAL = 100000.
START = date(2024, 1, 1)
DAYS = {d.strftime("%Y-%m-%d"): i for i,d in enumerate(M.dates)
        if "2024-01-02" <= str(d.date()) <= "2026-12-25"}
CODES = {str(c): j for j,c in enumerate(M.codes)}
CLOCK = [f"{m//60:02d}:{m%60:02d}" for m in (*range(570,690,5), *range(780,900,5))]
FIELDS = "time code side requested qty price fee cash reason entryrule".split()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inputs():
    require(len(DAYS)==723 and list(DAYS)[-1]=="2026-12-25", "calendar mismatch")
    with np.load(M.path/"daily.npz") as x, np.load(M.path/"features.npz") as f:
        return M.loadbars("r"), x["cl"], x["fac"], f["down"], f["up"]


def parse(records):
    events = {}
    prev = ""
    for row in records:
        t = row["time"]
        day, clock = t.split()
        require(day in DAYS and clock in CLOCK and t>prev, f"{t}: invalid or duplicate time")
        require(row["side"] in ("B","S") and row["code"] in CODES, f"{t}: invalid side/code")
        prev = t
        events.setdefault(day,{})[CLOCK.index(clock)] = row
    return events


def verify(name, records, data):
    tape, closes, fac, down, up = data
    events = parse(records)
    weeks = [dict(account=name, monday=str(START+timedelta(weeks=w)), ret=0., dd=0., closeDD=0.)
             for w in range(156)]
    marks, trades = [], []
    errors = dict(price=0., fee=0., cash=0., identity=0.)
    counts = dict(buys=0, sells=0, clippedBuys=0, clippedSells=0, adjustments=0, vwapClips=0)
    rates = {"B":0., "S":0.}
    costs = dict(commission=0., transfer=0., stamp=0., slippage=0.)
    cash = equity = peak = INITIAL
    maxdd = realized = 0.
    j, last_week = -1, -1
    qty = mark = 0.

    def match(key, actual, expected, tol):
        err = abs(float(actual)-expected)
        require(err<=tol, f"{name} {day} {CLOCK[k]} {key} supplied={actual}, reconstructed={expected}")
        errors[key] = max(errors[key], err)

    for day, i in DAYS.items():
        week = (date.fromisoformat(day)-START).days//7
        w = weeks[week]
        if week != last_week:
            week_open = week_peak = close_peak = equity
            last_week = week
        if j>=0:
            factor = float(fac[i,j]/fac[i-1,j])
            require(math.isfinite(factor) and factor>0, f"{day}: adjustment")
            counts["adjustments"] += int(factor!=1.)
            qty *= factor
            mark /= factor
        orders = events.get(day, {})
        for k in range(48):
            row = orders.get(k)
            if row is None and j<0:
                continue
            symbol = CODES[row["code"]] if row else j
            o,h,l,c,vol,amt = map(int,tape[i-M.offset,symbol,k])
            risk_cash, risk_qty = cash,qty
            if row:
                t = row["time"]
                side = row["side"]
                sell = side=="S"
                n = float(row["qty"])
                wanted = float(row["requested"])
                require(0<n<=wanted+1.e-6 and n<=vol*.01+1.e-6, f"{t}: size or volume")
                require(0<l<=h and c>0 and o*.01>down[i,symbol]+.001, f"{t}: invalid bar or limit down")
                require(sell or o*.01<up[i,symbol]-.001, f"{t}: limit up buy")
                rates[side] = max(rates[side], n/vol)
                vwap = 100.*amt/vol
                price = min(h*.01,max(l*.01,vwap))
                counts["vwapClips"] += int(vwap!=price)
                match("price",row["price"],price,5.01e-7)
                if sell:
                    require(j==symbol and entry_day<day, f"{t}: T+1 or code")
                    require(n<=qty+1.e-5, f"{t}: oversold")
                    if abs(n-qty)<=1.e-5:
                        n = qty  # reconstruct fractional final holdings before rounding
                require(n%100==0 or (sell and n==qty), f"{t}: odd lot")
                value = price*n
                parts = dict(commission=max(5.,.0003*value),transfer=.00001*value,
                             stamp=.0005*value if sell else 0.,slippage=.001*value)
                fee = sum(parts.values())
                for key,x in parts.items():
                    costs[key] += x
                match("fee",row["fee"],fee,.00501)
                cash += (value if sell else -value)-fee
                require(cash>=-1.e-6, f"{t}: negative cash")
                match("cash",row["cash"],cash,.00501)
                if sell:
                    risk_cash -= fee
                    counts["sells"] += 1
                    counts["clippedSells"] += int(n<wanted-1.e-5)
                    qty -= n
                    pnl += value-fee
                    pieces += 1
                    if not qty:
                        realized += pnl
                        trades.append(dict(account=name,code=row["code"],entry=entry,exit=t,net=pnl,
                                           sells=pieces,exitReason=row["reason"],entryRule=rule))
                        j = -1
                else:
                    require(j<0 and n>=(200 if row["code"].startswith("68") else 100),
                            f"{t}: overlapping or undersized entry")
                    counts["buys"] += 1
                    counts["clippedBuys"] += int(n<wanted-1.e-5)
                    entry_day,entry,rule = day,t,row["entryrule"]
                    j,qty,mark,pnl,pieces = symbol,n,price,-value-fee,0
                    risk_cash,risk_qty = cash,n
            # Hold the pre-sale quantity over the range, deducting that fill's fee first.
            if risk_qty>0 and c>0:
                high = risk_cash+risk_qty*(h*.01)
                low = risk_cash+risk_qty*(l*.01)
                peak = max(peak,high)
                week_peak = max(week_peak,high)
                w["dd"] = min(w["dd"],low/week_peak-1)
                maxdd = min(maxdd,low/peak-1)
            if j>=0 and c>0:
                mark = c*.01
            if j>=0 and k==47 and closes[i,j]>0:
                mark = float(closes[i,j])
            equity = cash+qty*mark
            peak = max(peak,equity)
            week_peak = max(week_peak,equity)
            close_peak = max(close_peak,equity)
            maxdd = min(maxdd,equity/peak-1)
            w["dd"] = min(w["dd"],equity/week_peak-1)
            w["closeDD"] = min(w["closeDD"],equity/close_peak-1)
        open_pnl = pnl+qty*mark if j>=0 else 0.
        match("identity",equity,INITIAL+realized+open_pnl,1.e-6)
        w["ret"] = equity/week_open-1
        marks.append(dict(account=name,date=day,nav=equity,cash=cash,holding=str(M.codes[j]) if j>=0 else "",
                          qty=qty,realized=realized,openPnl=open_pnl,dd=w["dd"],closeDD=w["closeDD"],mdd=maxdd))
    wr = np.array([w["ret"] for w in weeks])
    dd = np.array([w["dd"] for w in weeks])
    require(abs(np.prod(wr+1)-equity/INITIAL)<1.e-10, "weekly compounding mismatch")
    require(counts["buys"]==len(trades)+int(j>=0), "trade count mismatch")
    result = dict(weeks=len(weeks),ret=float(wr.mean()),dd=float(dd.mean()),worst=float(dd.min()),
                  closeDD=sum(w["closeDD"] for w in weeks)/len(weeks),mdd=maxdd,worstWeek=float(wr.min()),
                  cumulative=equity/INITIAL-1,fees=sum(costs.values()),costs=costs,trades=len(trades),
                  wins=sum(r["net"]>0 for r in trades),end_nav=equity,end_cash=cash,end_qty=qty,
                  open=int(j>=0),realized=realized,openPnl=open_pnl,maxErrors=errors,
                  buy_max_rate=rates["B"],sell_max_rate=rates["S"],**counts)
    return result,marks,weeks,trades


def smoke_test(data):
    # Two real first bars of 000001. No previously generated trades are needed.
    cash = INITIAL
    rows = []
    for day,side,price in [("2024-01-02","B",84582100/9018600),("2024-01-03","S",61285100/6665700),
                           ("2024-01-03","S",34339400/3734100)]:
        qty = 200 if side=="B" else 100
        gross = price*qty
        fee = 5+gross*(.00101 if side=="B" else .00151)
        cash += (-gross if side=="B" else gross)-fee
        rows.append(dict(time=day+(" 09:35" if len(rows)==2 else " 09:30"),code="000001",side=side,
                         requested=qty,qty=qty,price=price,fee=fee,cash=cash,reason="",entryrule=""))
    s,_,_,trades = verify("test",rows,data)
    require(abs(cash-s["end_nav"])<1.e-6 and trades[0]["sells"]==2, "split sale")
    expected = (s["end_nav"]/INITIAL-1)/156
    require(abs(expected-s["ret"])<1.e-12 and s["mdd"]<0, "weekly return")
    for key,bad in [("price",20.),("cash",0.),("qty",1.e6),("fee",100.)]:
        try:
            verify("bad",[dict(rows[0], **{key:bad})],data)
        except ValueError:
            continue
        raise ValueError("accepted corrupt "+key)
    print("Self-test passed: independent VWAP, split sale, 156 weeks, four invalid fills rejected")


def main():
    data = inputs()
    if "--self-test" in sys.argv:
        return smoke_test(data)
    files = sorted((HERE.parent/"release").glob("*-fills.csv"))
    require(files, "No *-fills.csv found in round13/release")
    report = {"accounts":{}, "errors":{}}
    tables = {"daily":[],"weeks":[],"trades":[]}
    for file in files:
        name = file.name[:-len("-fills.csv")]
        try:
            with file.open(encoding="utf-8-sig",newline="") as stream:
                records = csv.DictReader(stream)
                require(set(FIELDS)<=set(records.fieldnames or []), "missing columns")
                result,*rows = verify(name,records,data)
            result["sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
            report["accounts"][name] = result
            for dest,batch in zip(tables.values(),rows):
                dest.extend(batch)
            print(name, *(f"{k}={result[k]:.10g}" for k in ("trades","ret","dd","mdd","end_nav","fees")))
        except (ValueError,IndexError,KeyError,ArithmeticError) as err:
            report["errors"][name] = str(err)
            print("FAIL",name,err)
    for stem,rows in tables.items():
        with (HERE/("ledger-"+stem+".csv")).open("w",encoding="utf-8-sig",newline="") as stream:
            if rows:
                out = csv.DictWriter(stream,fieldnames=list(rows[0]))
                out.writeheader()
                out.writerows(rows)
    (HERE/"audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
    if report["errors"]:
        sys.exit(1)


if __name__=="__main__":
    main()
