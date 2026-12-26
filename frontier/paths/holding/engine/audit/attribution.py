"""Attribute R7 fixed and R8 account P&L. Run after ledger.py, or pass --old-only.

The input trade is a flat-to-flat interval. Cash flows come from the fills;
the independent attribution marks each day's remaining shares separately.
Only summary.json and trades.csv in this directory are written.
"""
import sys
import json
import csv
import math
import argparse
import hashlib
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/"round3"))
import numpy as np
import market as M

INITIAL = 100000.
STAGES = ("sameDay", "overnight", "later", "costs", "net")
DAYS = {str(d.date()): i for i,d in enumerate(M.dates) if "2024-01-02"<=str(d.date())<="2026-12-25"}
CODES = {str(v):j for j,v in enumerate(M.codes)}
SLOTS = [f"{n//60:02d}:{n%60:02d}" for n in (*range(570,690,5), *range(780,900,5))]
FIELDS = ["round","account","code","entry","exit","asof","entryEquity","entryPrice","entryShares",
          "daysHeld","sellFills","adjustments","openQty","endMark",*STAGES,
          *(key+"Ratio" for key in STAGES),"cashPnl","difference"]


def require(value, message):
    if not value:
        raise ValueError(message)


def rows(file):
    with file.open(encoding="utf-8-sig",newline="") as stream:
        yield from csv.DictReader(stream)


def holdings(file, round_name, account, ledger, tape, cl, fac, reference=None):
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    require(ledger['sha256']==digest, f"{account}: audit.json does not match these fills")
    events = defaultdict(list)
    last = ""
    for row in rows(file):
        d, clock = row["time"].split()
        require(d in DAYS and clock in SLOTS and row["time"]>last, row)
        require(row["side"] in ("B","S") and row["code"] in CODES, row)
        events[d].append((SLOTS.index(clock),row))
        last = row["time"]
    errors = defaultdict(float)
    entries = []
    cash = nav = INITIAL
    realized = qty = mark = 0.
    pos = None
    no_open = 0
    def match(key, a, b, tol=1.e-5):
        diff = abs(a-b)
        require(diff<=tol, f"{account} {day} {key} {a} vs {b}")
        errors[key] = max(errors[key],diff)

    def current():
        return cash+qty*mark-pos["entryEquity"]

    def check_pnl():
        value = math.fsum(pos[z] for z in STAGES[:-1])
        match("position",value,current())
        return value

    def finish(closed):
        nonlocal realized,pos
        net = check_pnl()
        pos.update(net=net,asof=day,daysHeld=i-entered,openQty=qty,endMark=mark if qty else 0.,
                   cashPnl=current(),difference=net-current())
        pos.update({k+"Ratio":pos[k]/pos["entryEquity"] for k in STAGES})
        entries.append(pos)
        if closed and reference is not None:
            outside = reference[account,pos["entry"]]
            require((outside["code"],outside["exit"],int(outside["sells"]))==
                    (pos["code"],pos["exit"],pos["sellFills"]), (account,pos["entry"],"exit mismatch"))
            match("ledger.position",net,float(outside["net"]))
        if closed:
            realized += net
            pos = None

    def day_mark(j, fallback):
        official = float(cl[i,j])
        if official>0:
            return official
        prices = tape[i-M.offset,j,:,3]
        live = np.flatnonzero(prices>0)
        return float(prices[live[-1]])/100. if len(live) else fallback

    for day,i in DAYS.items():
        d = i-M.offset
        if pos:
            # Express both shares and the previous mark in today's units before the gap.
            factor = float(fac[i,j]/fac[i-1,j])
            require(factor>0 and math.isfinite(factor), (day,j,"factor"))
            qty *= factor
            mark /= factor
            pos["adjustments"] += int(factor!=1.)
            bars = tape[d,j]
            valid = np.flatnonzero((bars[:,0]>0)&(bars[:,3]>0)&(bars[:,4]>0))
            if len(valid):
                opening = float(bars[valid[0],0])/100.
            else:
                # No valid opening print. A new official mark belongs to the gap,
                # otherwise carry forward the last observed value without a return.
                opening = day_mark(j,mark)
                no_open += 1
            pos["overnight"] += qty*(opening-mark)
            mark = opening
        for k,row in events[day]:
            buy = row["side"]=="B"
            symbol = CODES[row["code"]]
            q,px,fee = (float(row[x]) for x in ("qty","price","fee"))
            bar = tape[d,symbol,k]
            volume = int(bar[4])
            require(0<q<=volume*.01+1.e-6,row)
            fair = min(bar[1]/100.,max(bar[2]/100.,100.*int(bar[5])/volume))
            match("vwap",px,fair,5.01e-7)
            gross = q*px
            match("fee",fee,max(5.,gross*.0003)+gross*(.00101 if buy else .00151),.00501)
            if buy:
                require(pos is None and qty==0 and cash>0,row)
                entered,j = i,symbol
                pos = dict(round=round_name,account=account,code=row["code"],entry=row["time"],exit="",
                           entryEquity=cash,entryPrice=px,entryShares=q,adjustments=0,sellFills=0,
                           sameDay=0.,overnight=0.,later=0.,costs=-fee)
                qty,mark = q,px
                cash -= gross+fee
            else:
                require(pos and symbol==j and i>entered and q<=qty+1.e-6,row)
                pos["sellFills"] += 1
                # Each clip earns only its own open-to-fill move. Unsold shares
                # retain the same opening basis until the final mark below.
                pos["later"] += q*(px-mark)
                pos["costs"] -= fee
                qty -= q
                if abs(qty)<1.e-7:
                    qty = 0.
                cash += gross-fee
            match("fillCash",cash,float(row["cash"]))
            check_pnl()
            if not qty:
                pos["exit"] = row["time"]
                finish(True)
        if pos:
            close = day_mark(j,mark)
            pos["sameDay" if i==entered else "later"] += qty*(close-mark)
            mark = close
        nav = cash+qty*mark
        open_pnl = check_pnl() if pos else 0.
        match("daily",nav,INITIAL+realized+open_pnl)
    if pos:
        finish(False)
    closed = [p for p in entries if p["exit"]]
    count = len(entries)
    amount = {z:math.fsum(t[z] for t in entries) for z in STAGES}
    mean = {z:math.fsum(t[z+"Ratio"] for t in entries)/count if count else None for z in STAGES}
    wins = sum(t["net"]>0 for t in closed)
    match("net",amount["net"],nav-INITIAL)
    match("compounding",math.prod(1+t["netRatio"] for t in entries)*INITIAL,nav)
    summary = dict(entries=count,closed=len(closed),open=int(bool(pos)),wins=wins,
                   winRate=wins/len(closed) if closed else None,
                   meanDaysHeld=sum(t["daysHeld"] for t in entries)/count if count else None,
                   split=sum(t["sellFills"]>1 for t in entries),
                   adjustments=sum(t["adjustments"] for t in entries),noOpenMarkDays=no_open,
                   end_nav=nav,end_cash=cash,end_qty=qty,realized=realized,openPnl=open_pnl,
                   amounts=amount,mean=mean,sha256=digest)
    compare = dict(buys=count,sells=sum(t["sellFills"] for t in entries),trades=len(closed),
                   fees=-amount["costs"],cumulative=nav/INITIAL-1)
    for z in ("wins","open","adjustments","end_nav","end_cash","end_qty","realized","openPnl"):
        compare[z] = summary[z]
    for z,v in compare.items():
        match("ledger."+z,v,ledger[z])
    summary["maxErrors"] = dict(errors)
    return summary,entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-only",action="store_true",help="only check round 7 fixed accounts")
    args = parser.parse_args()
    require(len(DAYS)==723,"unexpected calendar")
    tape = M.loadbars("r")
    with np.load(M.path/"daily.npz") as f:
        cl,fac = f["cl"],f["fac"]
    output = {"method":{
        "sameDay":"买入成交价至买入日收盘。",
        "overnight":"结转持股和盯市价经复权换算，再计算至次日首个有效五分钟开价。若全日无开价，仅计新增的收盘盯市变化。",
        "later":"后续交易日每份持股由当日开价至实际卖价，剩余部分计至收盘。",
        "costs":"所有成交的佣金、过户费、印花税和模拟滑点，记为负数。",
        "net":"以上四项合计，含未平仓按期末收盘盯市的盈亏。",
        "amounts":"全期所有持仓分段金额之和，单位元。",
        "mean":"每笔金额除以该笔开仓前账户权益，再对所有开仓取算术均值，含未平仓。0.01 代表 1%。",
        "meanDaysHeld":"开仓日至最终卖出或期末相隔的交易日数。胜率只计已平仓。"}}
    all_trades = []
    for name in (["round7"] if args.old_only else ["round7","round8"]):
        root = ROOT/name
        folder = root/"release"
        files = sorted(folder.glob("*-fixed-fills.csv" if name=="round7" else "*-fills.csv"))
        require(len(files)==3 if name=="round7" else bool(files), f"{name}: missing fills")
        options = [root/"audit/audit.json",folder/"audit.json"]
        if name=="round7":
            options.reverse()
        audit = next((p for p in options if p.is_file()),None)
        require(audit, f"{name}: run ledger.py first")
        ledger = json.loads(audit.read_text(encoding="utf-8-sig"))
        details = root/"audit"/("trades.csv" if name=="round7" else "ledger-trades.csv")
        reference = {(r["account"],r["entry"]):r for r in rows(details)} if details.is_file() else None
        output[name] = {}
        for f in files:
            key = f.name.removesuffix("-fills.csv")
            require(key in ledger["accounts"] and key not in ledger.get("errors",{}), (name,key,"missing ledger"))
            summary,trades = holdings(f,name,key,ledger["accounts"][key],tape,cl,fac,reference)
            output[name][key] = summary
            all_trades.extend(trades)
            print(name,key,summary["entries"],[round(a,2) for a in summary["amounts"].values()],
                  "NAV",round(summary["end_nav"],2),"diff",summary["maxErrors"]["ledger.end_nav"])
    target = HERE/"trades.csv"
    if target.exists():
        with target.open(encoding="utf-8-sig") as stream:
            require(next(csv.reader(stream),[])==FIELDS,"trades.csv belongs to a different program")
    text = json.dumps(output,ensure_ascii=False,allow_nan=False,indent=2)
    with target.open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_trades)
    (HERE/"summary.json").write_text(text+"\n",encoding="utf8")


if __name__=="__main__":
    main()
