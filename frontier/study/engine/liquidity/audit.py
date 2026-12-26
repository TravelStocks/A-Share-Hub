"""Offline matched-trade price and volume sensitivity audit. No order re-optimization."""
import sys
sys.dont_write_bytecode = True
import ast, csv, gzip, json, math, hashlib
from collections import Counter
from functools import lru_cache
import numpy as np
import pandas as pd
from market_quality import OUT, WORK, R2, R3, DATES, BASE, BEGIN, stamp, m

NAMES = ("moon","bibabu","laiqu")
VARIANTS = ("fixed","rule","learn","test")
times = [stamp(k) for k in range(48)]
trading = dict(zip(DATES.strftime("%Y-%m-%d"),range(len(DATES))))
ids = dict(zip(m.codes,range(len(m.codes))))
data = m.loadbars("r")
original = np.memmap(R2/"cache/bars-all.i32", dtype=np.int32, mode="r", shape=data[BEGIN:].shape)
with np.load(R3/"cache/daily.npz") as src:
    dly = {k:src[k][m.offset:] for k in ("op","cl","fac","st","vol")}
with np.load(R3/"cache/features.npz") as src:
    limit = {k:src[k][m.offset:] for k in ("up","down")}
with np.load(R2/"cache/signals.npz") as src:
    old,oldn = src["sig"],src["n"]
events = np.load(R3/"cache/gathered.npy",mmap_mode="r")
trigger = set((int(i),int(d),int(k),int(j),round(float(c),3))
              for i,d,k,j,c in events[:,[14,0,1,2,13]])
fixed_params=json.loads((R2/"results/frozen.json").read_text(encoding="utf8"))
source = ast.parse((R3/"sim.py").read_text(encoding="utf8"))
exits = next(ast.literal_eval(s.value.args[0]) for s in source.body if isinstance(s,ast.Assign)
             and isinstance(s.targets[0],ast.Name) and s.targets[0].id=="EXITS")
SCENARIOS=("delay","vwap","vwap_flat","delay_vwap")

def readtime(s):
    day,clock = s.split()
    return trading[day],times.index(clock)

def moment(d,k):
    return str(DATES[d].date())+" "+times[k]

def source_time(d,k):
    return str(DATES[d].date())+" 11:30" if k==24 else moment(d,k)

def close_time(d,k):
    m0=575+k*5+90*(k>=24)
    return f"{str(DATES[d].date())} {m0//60:02}:{m0%60:02}"

def reconstruct(tape,d,k,e,h,j,price,params,reason):
    """Independent one-position replay of the recorded exit from acquisition."""
    fixed = tape is original
    stop,take,age_max,last,trail,below = params
    stop_px = price*(1-stop)
    high = price
    wait = 0
    trigger = None
    missing = 0
    blocked = 0
    day_low = price
    min_close = price
    for session in range(d,e+1):
        if session>d:
            q0 = dly["fac"][session,j]/dly["fac"][session-1,j]
            high /= q0
            price /= q0
        qty = 0.
        cash = 0.
        age = session-d
        for slot in range(k if age==0 else 0,48):
            b = tape[session-BEGIN if fixed else session,j,slot]
            op,c,v = b[0]/100.,b[3]/100.,b[4]
            if wait and age>0:
                if op<=0 or v<=0:
                    missing+=1
                elif op<=limit["down"][session,j]+.001:
                    blocked+=1
                else:
                    label=(["","跌破止损","达到止盈","移动保护","持有期结束"] if fixed else
                           ["","止损","止盈","移动保护","持有到期","均价保护"])[wait]
                    return dict(trigger_time=trigger, matched_exit=bool((session,slot,label)==(e,h,reason)),
                                trigger_age=trigger_age,blocked_lower=blocked,blocked_missing=missing,
                                buy_day_low_stop=bool(day_low<=stop_px),buy_day_close_stop=bool(min_close<=stop_px),
                                stop_frac=stop,realized_before_cost=op/price-1,
                                stop_overrun_bp=10000*(1-stop-op/price) if wait==1 else None)
            if c<=0:
                continue
            if age==0:
                day_low = min(day_low,b[2]/100.)
                min_close=min(min_close,c)
            high=max(high,c)
            cash+=float(b[5])*100
            qty+=v
            if wait or (age==0 and (fixed or slot!=47)):
                continue
            if c<=price*(1-stop):
                wait=1
            elif c>=price*(1+take):
                wait=2
            elif trail>0 and high>=price*(1+trail) and c<=high*(1-trail):
                wait=3
            elif age>=1 and below and slot>=5 and c<price and c*qty<cash*.997:
                wait=5
            elif (age>=age_max and slot>=last) or (not fixed and age>age_max):
                wait=4
            if wait:
                trigger=close_time(session,slot)
                trigger_age=age
    raise AssertionError((str(m.codes[j]),moment(d,k),moment(e,h),reason))

def fee(cash,side):
    return max(5.,cash*.0003)+cash*(.00001+.001+(.0005 if side=="sell" else 0))

def q(values):
    a = np.asarray([x for x in values if x is not None and math.isfinite(x)])
    if not len(a):
        return {"n":0}
    return {"n":len(a),"mean":float(a.mean()),"min":float(a.min()),"max":float(a.max()),
            **dict(zip(("p05","p50","p95","p99"),map(float,np.quantile(a,[.05,.5,.95,.99]))))}

@lru_cache(None)
def extension(code):
    name = ("sh" if code.startswith("6") else "sz")+code
    file = R2/"raw/dec"/(name+".gz")
    if not file.exists():
        return {}
    name, rows = json.load(gzip.open(file))
    return {str(x[0])[:16]:float(x[6] or 0) for x in rows}

def bar(tape,d,j,k,qty):
    if d>=len(DATES):
        return {"observed":False,"vwap_flag":"outside_sample","d":d,"k":k}
    b = tape[d if tape is data else d-BEGIN,j,k]
    o,h,l,c = map(lambda x:int(x)/100.,b[:4])
    v,a = int(b[4]),int(b[5])*100
    dn,up = float(limit["down"][d,j]),float(limit["up"][d,j])
    ok = o>0 and v>0 and l>0 and h>=l and c>0
    price = a/v if ok and a>0 else None
    proxy = False
    if ok and d+m.offset >= m.cut:
        # For the December extension the preparation script imputes omitted
        # notional as OHLC4 * volume. Use the archived raw row to mark it.
        minutes = 575+5*k+90*(k>=24)
        key = f"{str(DATES[d].date())} {minutes//60:02}:{minutes%60:02}"
        proxy = extension(str(m.codes[j])).get(key,0)<=0
    if not ok:
        reason = "no_bar"
    elif price is None:
        reason = "no_amount"
    elif proxy:
        reason = "synthetic_or_unverified_extension"
    elif a+50<l*v-1e-6 or a-50>h*v+1e-6:
        reason = "out_of_range"
    elif not l<=price<=h:
        reason = "rounded_outside"
    else:
        reason = "usable"
    return dict(d=d,k=k,time=moment(d,k),observed=ok,open=o,high=h,low=l,close=c,volume=v,amount=a,
                participation=qty/v if v>0 else None,upper=up,lower=dn,limit_known=math.isfinite(dn+up),
                open_up=ok and o>=up-.001,open_dn=ok and o<=dn+.001,
                touch_up=ok and h>=up-.001,touch_dn=ok and l<=dn+.001,
                locked_up=ok and l>=up-.001,locked_dn=ok and h<=dn+.001,
                flat=ok and h==l,vwap=price,vwap_flag=reason)

def price_check(side,level,b,reference,cap,j):
    if level is None or not b["observed"]:
        return "missing"
    if not b["limit_known"]:
        return "unknown_limit"
    if level<=b["lower"]+.001 or (side=="buy" and level>=b["upper"]-.001):
        return "at_limit"
    if side=="buy" and (level>cap+.000001 or level<reference*.99-.000001):
        return "outside_order"
    if side=="buy" and dly['st'][b['d'],j]!=0:
        return "st_or_unknown"
    return "pass"

def leg(key,variant,who,trade,side,recorded,qty,j,d,k,tape,signal):
    sign = 1 if side=="buy" else -1
    cap = signal*(1.005 if who==2 else 1.01)
    b = bar(tape,d,j,k,qty)
    assert b['observed']
    newd = d+int(k==47)
    # If a sell moves past the last bar, keep its new share count and price
    # consistent with the original engine's adjustment-factor convention.
    mult = float(dly["fac"][newd,j]/dly["fac"][d,j]) if newd<len(DATES) else 1.
    later = bar(tape,newd,j,(k+1)%48,qty*mult)
    slip = recorded*(1+.001*sign)
    out = dict(ledger=key,variant=variant,trade=trade,code=str(m.codes[j]),side=side,
               price=recorded,shares=qty,notional=recorded*qty,
               open_match=abs(recorded-b['open'])<.00001,
               price_inside=b["low"]<=recorded<=b["high"],
               slip_outside=not b["low"]-.000001<=slip<=b["high"]+.000001,
               slip_breaks_limit=slip>b["upper"]+.000001 or slip<b["lower"]-.000001,
               fractional_shares=abs(qty-round(qty))>.000001,
               current_check=price_check(side,recorded,b,signal,cap,j),
               first_daily_open_diff=recorded-float(dly['op'][d,j]) if k==0 else None,
               crossed_lunch=(k==23),crossed_day=(k==47),
               prior_participation=(qty/int(tape[d if tape is data else d-BEGIN,j,k-1,4])) if k and tape[d if tape is data else d-BEGIN,j,k-1,4]>0 else None,
               **b)
    out.update(next_time=later.get("time"),next_volume=later.get("volume"),
               next_participation=later.get("participation"),next_vwap_flag=later['vwap_flag'])
    strict=b["vwap"] if b['vwap_flag']=="usable" else None
    for name,r,px,scale in (("delay",later,later.get("open"),mult),
                            ("vwap",b,strict,1.),
                            ("vwap_flat",b,b['open'] if b['flat'] else strict,1.),
                            ("delay_vwap",later,later.get("vwap") if later["vwap_flag"]=="usable" else None,mult)):
        if not r["observed"]: px = None
        out[name+"_status"] = price_check(side,px,r,signal,cap,j)
        out[name+"_price"] = px
        out[name+"_bp"] = (px*scale/recorded-1)*sign*1e4 if px is not None else None
        out[name+"_cash"] = px*scale*qty if px is not None else None
    return out

def ledger(who,variant):
    fixed = variant in ("fixed","test")
    model = NAMES[who]
    key = model+"-"+variant
    file = ((R2/"results"/(model+("-test" if variant=="test" else "")+"-trades.csv"))
            if fixed else R3/"output"/(key+"-trades.csv"))
    if fixed:
        p=fixed_params[model]['params']
        params=[p[3],p[4],p[5],41,p[8],0]
    else:
        policy={c["q"]:exits[c["holding"]] for c in json.loads((R3/"output"/(key+"-choices.json")).read_text(encoding='utf8'))}
    tape = original if fixed else data
    rows = list(csv.DictReader(file.open(encoding="utf-8-sig",newline="")))
    fills = []
    pairs = []
    for number,r in enumerate(rows,1):
        d,k = readtime(r["entry"])
        j = ids["302132" if r["code"]=="300114" else r["code"]]
        assert k>0
        ask = float(r["buy"])
        shares = int(r["shares"])
        signal = tape[d if not fixed else d-BEGIN,j,k-1,3]/100.
        if fixed:
            ts = old[who,d-BEGIN,:oldn[who,d-BEGIN]]
            hit = (ts[:,1]==k-1)&(ts[:,2]==j)&(np.abs(ts[:,13]-signal)<1e-6)
            signal_ok = bool(hit.any())
        else:
            signal_ok = (r["signal_time"]==source_time(d,k) and abs(float(r["signal_close"])-signal)<1e-6
                         and (who,d,k-1,j,round(signal,3)) in trigger)
        b = leg(key,variant,who,number,"buy",ask,shares,j,d,k,tape,signal)
        b["signal_verified"] = signal_ok
        b["signal_time"] = source_time(d,k)
        b["signal_price"] = signal
        b["reason"] = r["reason"]
        b["source_code"] = r["code"]
        fills.append(b)
        if not r["exit"]:
            continue
        e,h = readtime(r["exit"])
        sold = shares*float(dly["fac"][e,j]/dly["fac"][d,j])
        s = leg(key,variant,who,number,"sell",float(r["sell"]),sold,j,e,h,tape,signal)
        s["source_code"] = r["code"]
        s["reason"] = r["reason"]
        s["sessions_held"] = e-d
        s.update(reconstruct(tape,d,k,e,h,j,ask,params if fixed else policy[r['q']],r['reason']))
        fills.append(s)
        net = float(r["netYuan" if fixed else "net_yuan"])
        def profit(buy,sell):
            return sell-fee(sell,"sell")-buy-fee(buy,"buy")
        check = profit(b["notional"],s["notional"])
        pair = dict(ledger=key,trade=number,code=r["code"],entry=r["entry"],exit=r["exit"],original_net=net,
                    net_error=check-net,shares_adjusted=abs(sold-shares)>.000001,age=e-d)
        for label in SCENARIOS:
            bc = b[label+"_cash"]; sc = s[label+"_cash"]
            ok = b[label+"_status"]==s[label+"_status"]=="pass"
            paired = bc is not None and sc is not None
            alt = profit(bc,sc) if paired else None
            pair[label+"_observed"] = paired
            pair[label+"_pass"] = ok
            pair[label+"_pnl"] = alt
            pair[label+"_change"] = alt-check if paired else None
            pair[label+"_return_bp_delta"] = ((alt/(bc+fee(bc,"buy"))-check/(b['notional']+fee(b['notional'],"buy")))*10000 if paired else None)
        pairs.append(pair)
    return fills,pairs,{"path":file.relative_to(WORK).as_posix(),"sha256":hashlib.sha256(file.read_bytes()).hexdigest()}

def summarize_leg(rows):
    n = len(rows)
    answer = {"count":n, "total_yuan":sum(r["notional"] for r in rows),
              "open_mismatch":sum(not r["open_match"] for r in rows),
              "price_outside":sum(not r["price_inside"] for r in rows),
              "limit_unknown":sum(not r["limit_known"] for r in rows),
              "status":dict(Counter(r["current_check"] for r in rows)),
              "times":dict(Counter(r["time"][-5:] for r in rows)),
              "vwap_quality":dict(Counter(r["vwap_flag"] for r in rows)),
              "first_daily_open_diff_gt_1cent":sum(abs(r["first_daily_open_diff"] or 0)>.0101 for r in rows)}
    for label in ("participation","prior_participation","next_participation"):
        a = [r[label] for r in rows if r[label] is not None]
        answer[label] = {**q(a),**{"gt_"+str(cap)+"bp":sum(v>cap/1e4+1e-12 for v in a) for cap in [10,50,100,200,500,1000]}}
    for field in ("slip_outside","slip_breaks_limit","fractional_shares","open_up","open_dn","touch_up","touch_dn",
                  "locked_up","locked_dn","flat","crossed_lunch","crossed_day"):
        answer[field] = sum(bool(r[field]) for r in rows)
    for label in SCENARIOS:
        view = {"status":dict(Counter(r[label+"_status"] for r in rows))}
        for tag,condition in (("observed",lambda r:r[label+"_bp"] is not None),
                              ("within_order",lambda r:r[label+"_status"]=="pass")):
            selected = [r for r in rows if condition(r)]
            bp = [r[label+"_bp"] for r in selected]
            weights = [r["notional"] for r in selected]
            view[tag] = {**q(bp),"weighted_bp":float(np.average(bp,weights=weights)) if selected else None,
                         "adverse_gt_10bp":sum(x>10+1e-6 for x in bp),"adverse_gt_100bp":sum(x>100+1e-6 for x in bp)}
        answer[label] = view
    return answer

def summarize_pairs(pairs):
    result = {"count":len(pairs),"days_held":q([p['age'] for p in pairs]),
              "t1_violation":sum(p["age"]<1 for p in pairs),"factor_changes":sum(bool(p["shares_adjusted"]) for p in pairs),
              "max_abs_net_error_yuan":max(abs(p["net_error"]) for p in pairs)}
    for label in SCENARIOS:
        result[label] = {}
        for tag in ("observed","pass"):
            sel = [p for p in pairs if p[label+"_"+tag]]
            result[label][tag] = dict(n=len(sel), excluded=len(pairs)-len(sel),
                 net_before=sum(p["original_net"] for p in sel),net_after=sum(p[label+"_pnl"] for p in sel),
                 delta_yuan=sum(p[label+"_change"] for p in sel),
                 winners_to_losses=sum(p["original_net"]>0 and p[label+"_pnl"]<=0 for p in sel),
                 losses_to_winners=sum(p["original_net"]<=0 and p[label+"_pnl"]>0 for p in sel),
                 return_bp_delta=q([p[label+"_return_bp_delta"] for p in sel]))
    return result

def summarize(rows,pairs):
    buys = [r for r in rows if r['side']=='buy']
    sells = [r for r in rows if r['side']=='sell']
    return {"buy":summarize_leg(buys),"sell":summarize_leg(sells),
            "signal_failed":sum(not r["signal_verified"] for r in buys),
            "signal_close_equals_fill_timestamp":sum(r["time"]==r["signal_time"] for r in buys),
            "exits":{"mismatch":sum(not r["matched_exit"] for r in sells),
                     "same_day_close_trigger":sum(r["trigger_age"]==0 for r in sells),
                     "sold_t1":sum(r["sessions_held"]==1 for r in sells),
                     "t1_at_open":sum(r["sessions_held"]==1 and r["k"]==0 for r in sells),
                     "buy_day_low_below_stop":sum(r["buy_day_low_stop"] for r in sells),
                     "buy_day_five_min_close_below_stop":sum(r["buy_day_close_stop"] for r in sells),
                     "delayed_order":sum(bool(r["blocked_lower"] or r["blocked_missing"]) for r in sells),
                     "locked_bars":sum(r["blocked_lower"] for r in sells),
                     "missing_bars":sum(r["blocked_missing"] for r in sells),
                     "stop_overrun_bp":q([r["stop_overrun_bp"] for r in sells])},
            "signal_shares_gt_1pct":sum((r["prior_participation"] or 0)>.01000000001 for r in buys),
            "round_trips":summarize_pairs(pairs)}

def dump(rows,name):
    pd.DataFrame(rows).to_csv(OUT/name,index=False,float_format="%.10g",encoding="utf-8-sig")

def main():
    result = {"scope":"All recorded fixed, rolling-rule and rolling-model trades. Test-only ledgers excluded from aggregate.",
              "units":"participation is shares / bar volume. bp = adverse basis points, positive is worse. Monetary values in CNY.",
              "method":"Matched trade sensitivity only. Freeze quantities, signals, exit dates and selections. Recompute all fees. Do not compound.",
              "ledgers":{}}
    rows = []
    pairs = []
    for who in range(3):
        for variant in VARIANTS:
            r,p,info = ledger(who,variant)
            key = NAMES[who]+"-"+variant
            result["ledgers"][key] = {**info,**summarize(r,p)}
            rows.extend(r)
            pairs.extend(p)
    dump(rows,"fills.csv")
    dump(pairs,"paired.csv")
    main_rows = [r for r in rows if r["variant"]!="test"]
    main_pairs = [p for p in pairs if not p["ledger"].endswith("-test")]
    result["all_full_ledgers"] = summarize(main_rows,main_pairs)
    summary = []
    for ledger_id,ledger_data in result["ledgers"].items():
        leg_stats = ledger_data["round_trips"]
        metrics = {"ledger":ledger_id, "closed":leg_stats["count"],
                   "signal_mismatches":ledger_data["signal_failed"],
                   "exit_mismatches":ledger_data["exits"]["mismatch"],
                   "t1_errors":leg_stats["t1_violation"],
                   "entry_day_stop_close":ledger_data["exits"]["buy_day_five_min_close_below_stop"],
                   "exit_delayed":ledger_data["exits"]["delayed_order"]}
        for side in ("buy","sell"):
            stats = ledger_data[side]
            metrics.update({side+"_"+label:stats["participation"][label] for label in ("p50","p95","max","gt_100bp")})
            metrics[side+"_time_0930"] = stats["times"].get("09:30",0)
            metrics[side+"_delay_failed"] = stats['count']-stats['delay']['within_order']['n']
            metrics[side+"_vwap_missing"] = stats['count']-stats['vwap']['observed']['n']
        for scenario in SCENARIOS:
            o = leg_stats[scenario]["observed"]
            metrics.update({scenario+"_comparable":o["n"],scenario+"_eligible":leg_stats[scenario]["pass"]["n"],
                            scenario+"_delta_yuan":o["delta_yuan"],scenario+"_delta_bp":o["return_bp_delta"]["mean"]})
        summary.append(metrics)
    dump(summary,"summary.csv")
    result["special_times"] = {side:{t:summarize_leg([r for r in main_rows if r["side"]==side and r["time"][-5:]==t])
                   for t in ("09:30","09:35","10:00","11:25","13:00","14:30","14:55")}
                   for side in ("buy","sell")}
    def convert(v):
        if isinstance(v,np.generic): return v.item()
        raise TypeError(repr(v))
    (OUT/"audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False,default=convert),encoding="utf8")
    for key,info in result["ledgers"].items():
        print(key,info["buy"]["count"],info["sell"]["count"],info["signal_failed"],info["round_trips"]["max_abs_net_error_yuan"])


if __name__=="__main__":
    main()
