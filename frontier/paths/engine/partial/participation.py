"""Replay frozen yearly plans, then constrain both sides to 1% of executed-bar volume."""
from pathlib import Path
import csv
import hashlib
import json
import os
import sys
import tempfile
from collections import Counter

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
_jit = tempfile.TemporaryDirectory(dir=HERE)
os.environ["NUMBA_DISABLE_JIT"] = "0"
os.environ["NUMBA_CACHE_DIR"] = _jit.name
R5 = HERE.parent
sys.path[:0] = [str(R5), str(R5.parent / "round3")]
import numpy as np
import engine as E

REASONS = ("开仓", "到期", "减仓", "止损", "参照破位", "止盈", "分时转弱")
NAMES = {"moon":"乌江望月", "bibabu":"比巴卜", "laiqu":"来去由心"}


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def stamp(day, bar, end=False):
    minute = 570 + int(bar)*5 + 90*(bar >= 24) + 5*end
    return f"{E.ds[day].date()} {minute//60:02d}:{minute%60:02d}"


def fee(value, sell):
    return max(5., value*.0003) + value*(.00001 + .001 + .0005*sell)


def execution_price(bar, average):
    return sum(map(int,bar[:4]))/400. if average else int(bar[0])*.01


def sell_size(remaining, volume, closing):
    # Keep an odd remainder until it fits into the final sale in full.
    if closing and remaining <= volume*.01:
        return remaining
    return min(int(remaining//100), int(volume)//10000)*100


def walk(key, plan, inputs, case):
    rec,picks,gates,bars,weeks,ratio,cl,dn,up,lot,refs,clock,sizes = inputs
    capped = case == "participation"
    average = case != "baseline"
    whole = case in ("full_no_cap", "participation")
    start, end = E.start, E.T
    total_weeks = int(weeks[end-1]-weeks[start]+1)
    returns, low_dd, close_dd = np.zeros((3,total_weeks))
    daily = np.zeros((end-start,7))
    cash = net = high_water = E.CASH
    max_dd = exposure = fees = 0.
    count = Counter({k:0 for k in (
        "entries","denied","attempts","trades","wins","delays","half","refs",
        "buy_clipped","buy_rejected_by_size","sell_partial_fills","sell_no_lot",
        "sell_no_quote_or_limit","sell_fills","split_liquidations","odd_final",
        "adjustments","incomplete_scale_overridden")})
    fills = []
    stock = -1
    qty = 0.
    last_week = -1
    for d in range(start,end):
        w = int(weeks[d]-weeks[start])
        if w != last_week:
            last_week = w
            wk = peak = close_peak = net
            locked = False
        u,m,b,p,q,s,e,r,size = map(int,plan[d])
        row = int(picks[d,u,m,b,p,q,s]) if u>=0 and gates[d,u,e] else -1
        at = int(clock[u])+1 if row>=0 else -1
        if stock>=0:
            factor = ratio[d,stock]
            assert np.isfinite(factor) and factor>0
            if factor != 1:
                count["adjustments"] += 1
                qty *= factor
                buy /= factor
                mark /= factor
                stop /= factor
                if pending==2 and part_left>0:
                    part_left = max(100.,int(part_left*factor//100)*100.)
        cv = ca = op = 0.
        for k in range(48):
            if stock<0:
                if locked or k>at:
                    break
                if k<at:
                    continue
                candidate = int(rec[row,2])
                assert tuple(rec[row,:2])==(d,u) and k==clock[u]+1
                sig = bars[d,candidate,k-1]
                bar = bars[d,candidate,k]
                price = execution_price(bar,average)
                opening = bar[0]*.01
                upper = sig[3]*.0101
                lower = sig[3]*.0099
                wanted = int(min((net*sizes[size]-5.)/(upper*1.00131),sig[4]*.01)/100)*100
                filled = min(wanted,int(bar[4])//10000*100) if capped else wanted
                value = price*filled
                charge = fee(value,False)
                count["attempts"] += 1
                valid = (bar[4]>0 and dn[d,candidate]+.001<opening<up[d,candidate]-.001
                         and lower-1e-7<=opening<=upper+1e-7 and lower-1e-7<=price<=upper+1e-7)
                if not valid or filled<lot[candidate] or value+charge>cash:
                    count["denied"] += 1
                    count["buy_rejected_by_size"] += int(valid and filled<lot[candidate]<=wanted)
                    continue
                stock, entry, record, policy = candidate,d,row,r
                pending = 0
                scaled = False
                part_left = 0.
                final_clips = 0
                mark = buy = price
                stop = price*.97
                qty = float(filled)
                cash -= value+charge
                fees += charge
                pnl = -value-charge
                count["entries"] += 1
                count["buy_clipped"] += int(filled<wanted)
                signal = queued = stamp(d,k-1,True)
                signal_px = sig[3]*.01
                fills.append((count["entries"],record,stock,policy,signal,signal_px,queued,d,k,
                              0,wanted,filled,price,charge,qty,cash))

            bar = bars[d,stock,k]
            opening,high,low,close = [int(x)*.01 for x in bar[:4]]
            age = d-entry
            if k==0:
                op = opening
            # For full-bar risk, take the position before selling and after buying.
            risk_cash, risk_qty = cash,qty
            due = age>=1 and (policy==0 or (policy==1 and k>=2) or
                              (policy==2 and k>=42) or (policy>=3 and age>=3 and k>=42))
            if due and pending in (0,2):
                count["incomplete_scale_overridden"] += int(pending==2 and part_left>0)
                pending = 1
                queued = stamp(d,k-1,True) if k>0 else stamp(d,0)[:10]+" 盘前"
            if age>0 and pending:
                if pending==2 and not part_left:
                    part_left = max(100.,int(qty/200)*100.)
                wanted = qty if pending!=2 else part_left
                filled = sell_size(wanted,int(bar[4]),pending!=2) if capped else wanted
                if bar[4]<=0 or opening<=dn[d,stock]+.001:
                    count["delays"] += 1
                    count["sell_no_quote_or_limit"] += 1
                elif filled<=0:
                    count["delays"] += 1
                    count["sell_no_lot"] += 1
                else:
                    price = execution_price(bar,average)
                    value = price*filled
                    charge = fee(value,True)
                    fees += charge
                    risk_cash -= charge
                    cash += value-charge
                    qty -= filled
                    pnl += value-charge
                    count["sell_fills"] += 1
                    count["sell_partial_fills"] += int(filled<wanted)
                    assert qty>=0 and (filled%100==0 or (pending!=2 and qty==0))
                    count["odd_final"] += int(filled%100!=0)
                    fills.append((count["entries"],record,stock,policy,signal,signal_px,queued,d,k,
                                  pending,wanted,filled,price,charge,qty,cash))
                    if pending==2:
                        part_left -= filled
                        if not part_left:
                            count["half"] += 1
                            pending = 0
                            scaled = True
                    else:
                        final_clips += 1
                        if not qty:
                            count["trades"] += 1
                            count["wins"] += int(pnl>0)
                            count["refs"] += int(pending==4)
                            count["split_liquidations"] += int(final_clips>1)
                            stock = -1
                            pending = 0
            if not whole:
                risk_cash, risk_qty = cash,qty
            if risk_qty>0 and close>0 and (whole or not (average and age==0 and k==at)):
                top = risk_cash+risk_qty*high
                bottom = risk_cash+risk_qty*low
                peak = max(peak,top)
                high_water = max(high_water,top)
                low_dd[w] = min(low_dd[w],bottom/peak-1)
                max_dd = min(max_dd,bottom/high_water-1)
            if stock>=0:
                if close>0:
                    mark = close
                    cv += bar[4]
                    ca += bar[5]*100.
                if k==47 and cl[d,stock]>0:
                    mark = float(cl[d,stock])
                # Conditions observed at bar close may only affect a later fill.
                trigger = 0
                if policy in (4,5) and refs[policy-4,record]==d*48+k and pending in (0,2):
                    trigger = 4
                elif policy>=2 and close>0 and (age>=1 or k==47) and pending in (0,2):
                    weak = policy==6 and age>=1 and k>=2 and close<op and close*cv<ca
                    if close<=stop:
                        trigger = 3
                    elif policy>=3 and close>=buy*1.09:
                        trigger = 5
                    elif weak and scaled:
                        trigger = 6
                    elif policy>=3 and not scaled and qty>=200 and pending==0 and (close>=buy*1.045 or weak):
                        trigger = 2
                    if policy>=3 and k==47 and close>=buy*1.03:
                        stop = max(stop,buy*1.003)
                if trigger:
                    count["incomplete_scale_overridden"] += int(pending==2 and part_left>0)
                    pending = trigger
                    queued = stamp(d,k,True)
            net = cash + (qty*mark if stock>=0 else 0.)
            high_water = max(high_water,net)
            peak = max(peak,net)
            close_peak = max(close_peak,net)
            max_dd = min(max_dd,net/high_water-1)
            close_dd[w] = min(close_dd[w],net/close_peak-1)
            low_dd[w] = min(low_dd[w],net/peak-1)
            locked = locked or low_dd[w]<=-.035
        returns[w] = net/wk-1
        exposure += 1-cash/net
        daily[d-start] = (net,cash,low_dd[w],close_dd[w],max_dd,locked,stock)
    result = E.metrics([total_weeks,returns.mean(),low_dd.mean(),close_dd.mean(),low_dd.min(),
                        max_dd,net/E.CASH-1,count["trades"],count["wins"]/max(1,count["trades"]),
                        returns.min(),returns.std(),exposure/(end-start),count["attempts"],count["denied"],
                        count["delays"],count["entries"]-count["trades"],(low_dd<-.04).sum(),
                        (returns>=.018).sum(),count["half"],count["refs"],fees,np.median(returns)])
    check = np.prod(1+returns)*E.CASH
    assert abs(check-net)<1e-6 and count["attempts"]==count["denied"]+count["entries"],(check,net,count)
    result.update(count)
    result.update(end_nav=net, end_cash=cash, end_qty=qty, paused_days=int(daily[:,5].sum()))
    return result,returns,low_dd,close_dd,daily,fills


def audit_fills(key, trial, inputs, capped):
    result,*_,fills = trial
    bars,ratio = inputs[3],inputs[5]
    cash,qty,last_d,entry = E.CASH,0.,E.start,-1
    output = []
    for trade,record,j,policy,signal,signal_px,queued,d,k,reason,wanted,executed,px,cost,left,balance in fills:
        raw = bars[d,j,k]
        participation = executed/raw[4]
        assert 0<executed<=wanted and (not capped or participation<=.010000000001)
        order = stamp(d,k-1,True) if k>0 else stamp(d,0)[:10]+" 盘前"
        assert d>=last_d and (not output or output[-1]["bar_end"]<=stamp(d,k))
        if capped:
            assert abs(px-sum(map(int,raw[:4]))/400.)<1e-9
            assert abs(cost-fee(px*executed,bool(reason)))<1e-8
            assert raw[0]/100.>inputs[7][d,j]+.001
            if reason:
                assert executed%100==0 or (reason!=2 and left==0)
            else:
                assert queued==order==signal and executed%100==0
                assert raw[0]/100.<inputs[8][d,j]-.001
        if reason:
            assert d>entry
            qty *= np.prod(ratio[last_d+1:d+1,j])
            qty -= executed
            cash += px*executed-cost
        else:
            assert abs(qty)<1e-7
            entry = d
            qty = executed
            cash -= px*executed+cost
            assert abs(px/signal_px-1)<=.0100001 and abs(raw[0]*.01/signal_px-1)<=.0100001
        assert abs(qty-left)<1e-7 and abs(cash-balance)<1e-6
        last_d = d
        output.append(dict(account=key,trade=trade,signal_row=record,code=E.codes[j],policy=E.exits[policy],
                           signal_time=signal,signal_price=signal_px,intent_time=queued,order_time=order,
                           bar_start=stamp(d,k),bar_end=stamp(d,k,True),side="卖" if reason else "买",
                           cause=REASONS[reason],requested=wanted,executed=executed,bar_volume=int(raw[4]),
                           participation=participation,open=raw[0]/100.,high=raw[1]/100.,low=raw[2]/100.,
                           close=raw[3]/100.,price=px,fee=cost,remaining_position=left,cash=balance))
    assert abs(cash-result["end_cash"])<1e-6
    assert abs(sum(z["fee"] for z in output)-result["fees"])<1e-6
    for side,name in [("买","buy"),("卖","sell")]:
        rates = [x["participation"] for x in output if x["side"]==side]
        result[name+"_max_rate"] = max(rates,default=0.)
        result[name+"_over_1pct"] = sum(int(p>.01) for p in rates)
    return output


def compare(actual,trial):
    metrics = np.array([trial[0][k] for k in E.fields])
    diffs = [float(np.max(np.abs(a-b))) for a,b in zip(actual[:5],(metrics,*trial[1:5]))]
    assert max(diffs)<1e-6, diffs
    return dict(zip(("metrics","weekly_ret","weekly_dd","weekly_close_dd","daily"),diffs))


def main():
    assert sell_size(350.,22000,True)==200 and sell_size(150.,15000,True)==150
    assert sell_size(200.,9999,True)==0 and sell_size(150.,15000,False)==100
    files = [R5/"engine.py",R5/"choices.py",R5/"build/selected.npy",R5/"build/signals.npy",
             R5/"build/state.npy",R5/"refs/refs.npz",R5/"refs/fixed.npz",Path(__file__).resolve()]
    files += [R5/"build"/(key+"-plan.npy") for key in NAMES]
    hashes = {p.name:digest(p) for p in files}
    report = dict(start=str(E.ds[E.start].date()),end=str(E.ds[-1].date()),initial_cash=E.CASH,
                  daily_count=E.T-E.start,participation_cap=.01,prices="OHLC4",
                  hashes=hashes,accounts={})
    rows = []
    source = E.data()
    for key,title in NAMES.items():
        plan = np.load(E.out/(key+"-plan.npy"))
        account = report["accounts"][key] = {"name":title,"checks":{}}
        for case,mode in [("baseline",0),("ohlc4",3),("full_no_cap",None),("participation",None)]:
            trial = walk(key,plan,source,case)
            ledger = audit_fills(key,trial,source,case=="participation")
            if mode is not None:
                observed = E.run(E.start,E.T,plan,mode,True,*source)
                account["checks"][case] = compare(observed,trial)
            if case=="participation":
                rows.extend(ledger)
            account[case] = trial[0]
            print(key,case,[trial[0][i] for i in ["ret","dd","mdd","cumulative","trades","fees"]],flush=True)
    assert all(digest(file)==hashes[file.name] for file in files)
    report["fill_rows"] = len(rows)
    with (HERE/"fills.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (HERE/"summary.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding="utf8")


if __name__=="__main__":
    main()
