"""Read-only independent replay of the event labels. No strategy modules are imported."""
from pathlib import Path
import hashlib
import json
import os
import sys
from collections import Counter
from math import floor

sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
CACHE = WORK / "round3/cache"
DATA = Path(os.environ["STOCKDATA"])
OUTCOMES = HERE.parent / "build/outcomes.npy"
IDS = WORK / "round7/build/ids.i32"
TRAINING = HERE.parent / "build/training.json"
SEED = 775102
SLOTS = {0: 0, 2: 2, 11: 44}
EXITS = [(1,0), (1,42), (2,42), (4,42)]
NOTIONAL = 70000


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def calendar():
    cal = pd.read_parquet(DATA / "trade_calendar.parquet")
    dt = pd.DatetimeIndex(cal.date[cal.is_trading_day & cal.date.between("2022-01-01","2026-12-25")])
    original = pd.read_parquet(DATA / "stock_basic.parquet",columns=["stock_code"]).stock_code
    extra = pd.read_csv(WORK / "round2/raw/new.csv",dtype=str,usecols=["stock_code"]).stock_code
    codes = np.array(sorted(original.tolist()) + extra.tolist(),dtype="U6")
    return dt,codes


def costs(value, sell=False):
    return max(5.,3*value/10000) + value/100000 + value/1000 + (value/2000 if sell else 0.)


def price(bar, stat):
    v = int(bar[5])*10000/int(bar[4])   # raw cents/share
    lo,hi = int(bar[2]),int(bar[1])
    if not lo<=v<=hi:
        stat["vwapClipped"] += 1
    return sorted([lo,v,hi])[1]/100


def purges(dates,day,finite,errors):
    # Reconstruct the quarterly boundaries from the calendar, not the training report.
    t = json.loads(TRAINING.read_text(encoding="utf8"))
    observed = []
    for quarter in pd.period_range("2023Q1","2026Q4",freq="Q"):
        first = int(dates.searchsorted(quarter.start_time))
        end = int(dates.searchsorted(quarter.end_time,side="right"))
        selected = day[(day>=first-500) & (day+7<first) & finite]
        f,l = int(selected.min()),int(selected.max())
        observed.append(dict(firstTrain=str(dates[f].date()),lastTrain=str(dates[l].date()),
            lastLabel=str(dates[l+7].date()),first=str(dates[first].date()),end=str(dates[end-1].date()),
            sample=len(selected),live=int(np.count_nonzero((day>=first)&(day<end)))))
    if observed!=t["scope"] or t["rows"]!=len(day) or t["complete"]!=int(finite.sum()):
        errors["quarterlyScope"] += 1
    return observed


def main():
    dates,codes = calendar()
    T,N = len(dates),len(codes)
    stream = np.memmap(IDS,dtype=np.int32,mode="r").reshape(-1,4)
    source = np.flatnonzero(np.isin(stream[:,1],list(SLOTS)))
    day,slot,stock,flags = stream[source].T
    y = np.load(OUTCOMES,mmap_mode="r",allow_pickle=False)
    assert y.shape==(len(source),2,4) and y.dtype==np.float32
    assert np.all(np.diff(day)>=0) and day.min()>=0 and day.max()==T-1
    assert stock.min()>=0 and stock.max()<N and np.all(flags>0)
    tape = np.memmap(CACHE/"bars-all.i32",mode="r",dtype=np.int32,shape=(T,N,48,6))
    with np.load(CACHE/"daily.npz") as df,np.load(CACHE/"features.npz") as ft:
        fac,vol = [df[k][-T:] for k in ("fac","vol")]
        ceiling,floor_px = [ft[k][-T:] for k in ("up","down")]
    assert all(v.shape==(T,N) for v in (fac,vol,ceiling,floor_px))
    errors = Counter()
    examples = []
    years = np.asarray(dates.year)[day]
    star = np.char.startswith(codes,"68")[stock]
    tail = day>=T-7
    finite = np.isfinite(y).all(axis=(1,2))
    incomplete = (~tail)&(~finite)
    if not np.isnan(y[tail]).all():
        errors["tailNotBlank"] += 1
    if np.isinf(y).any() or np.nanmax(np.abs(y))>.25:
        errors["bounds"] += 1
    changes = np.zeros(len(day),bool)
    missing = np.zeros(len(day),bool)
    for offset in range(1,8):
        t = np.minimum(day+offset,T-1)
        changes |= (fac[t,stock]!=fac[day,stock]) & ~tail
        missing |= ~(vol[t,stock]>0) & ~tail

    # Sample by signal year, time and board, then include all rare risk cases.
    rng = np.random.default_rng(SEED)
    pick = tail | changes | missing | incomplete
    strata = []
    def add(mask,n):
        pool = np.flatnonzero(mask)
        sample = rng.choice(pool,min(n,len(pool)),replace=False)
        pick[sample] = True
        return len(sample)
    for year in np.unique(years):
        for u in SLOTS:
            pool = (years==year)&(slot==u)&~tail
            strata.append(dict(year=int(year),slot=u,population=int(pool.sum()),
                ordinary=add(pool&~star,300),star=add(pool&star,120)))
    for lag in range(2):
        add((y[:,lag]==0).all(axis=1),300)
        for r in range(4):
            add(np.abs(y[:,lag,r])==.25,80)

    # All-event entry check. Rebuild buy sizes by integer lots (one lot per
    # 10,000 shares) and cents, independently of the simulated fill price.
    k = np.select([slot==u for u in SLOTS],list(SLOTS.values()),default=-1)
    signal = tape[day,stock,k]
    cents = signal[:,3].astype(float)
    assert (cents>0).all()
    cashlots = np.floor(NOTIONAL/(cents*1.01*1.00131)).astype(np.int64)
    slotted = np.minimum(cashlots,signal[:,4]//10000)
    entries = []
    for delay in (0,1):
        bar = tape[day,stock,k+1+delay]
        quotes = bar[:,0]
        playable = ((quotes>np.rint(floor_px[day,stock]*100)) &
                    (quotes<np.rint(ceiling[day,stock]*100)))
        band = np.abs(quotes-cents)*100<=cents
        lots = np.minimum(slotted,bar[:,4]//10000)
        ok = (lots>=np.where(star,2,1)) & band & playable & ~tail
        rejected = ~ok & ~tail
        wrong = rejected & ~(y[:,delay]==0).all(axis=1)
        if wrong.any():
            errors["unfilledLabel"] += int(wrong.sum())
        if np.any(ok & (y[:,delay]==0).all(axis=1)):
            errors["unexpectedAllZero"] += int(np.sum(ok & (y[:,delay]==0).all(axis=1)))
        entries.append(dict(delay=delay,accepted=int(ok.sum()),rejected=int(rejected.sum()),
            bandFail=int((~band&~tail).sum()),limitOrNoPrice=int((~playable&~tail).sum()),
            belowMinLot=int(((lots<np.where(star,2,1))&~tail).sum()),
            noVolume=int(((bar[:,4]<=0)&~tail).sum())))
        for mask in (~band,~playable,lots<np.where(star,2,1),bar[:,4]<=0):
            add(rejected&mask,100)

    def event(i):
        return dict(index=int(i),sourceRow=int(source[i]),date=str(dates[day[i]].date()),
                    slot=int(slot[i]),code=str(codes[stock[i]]))

    # Recalculate sampled labels in calendar order. Each sale is expressed in
    # entry-date share equivalents, avoiding the upstream day-to-day roll loop.
    counters = [[Counter() for r in EXITS] for lag in (0,1)]
    buy = [Counter(),Counter()]
    maxerr = 0.
    byslot = Counter()
    for i in np.flatnonzero(pick&~tail):
        d,j,start = int(day[i]),int(stock[i]),int(k[i])
        sig = tape[d,j,start]
        byslot[int(slot[i])] += 1
        base = int(sig[3])/100
        for lag in (0,1):
            bs = buy[lag]
            ib = tape[d,j,start+1+lag]
            open_ok = (floor_px[d,j]+.001<ib[0]/100<ceiling[d,j]-.001
                       and abs(int(ib[0])-int(sig[3]))*100<=int(sig[3]))
            size = min(floor(NOTIONAL/(int(sig[3])*1.01*1.00131)),int(sig[4])//10000,int(ib[4])//10000)*100
            eligible = open_ok and size>=(200 if star[i] else 100)
            if eligible:
                paid = price(ib,bs)
                cost = costs(paid*size)
                total = paid*size+cost
                bs["filled"] += 1
                bs["fees"] += cost
                bs["minCommission"] += int(paid*size*.0003<5)
                bs["vwapBeyondBand"] += int(abs(paid/base-1)>.01000001)
                bs["aboveNotional"] += int(total>NOTIONAL)
                bs["maxParticipation"] = max(bs["maxParticipation"],size/int(ib[4]))
                assert size*100<=int(sig[4]) and size*100<=int(ib[4]) and size%100==0
            else:
                bs["rejected"] += 1
            for r,(offset,minute) in enumerate(EXITS):
                stat = counters[lag][r]
                expected = 0. if not eligible else np.nan
                if eligible:
                    remaining,net,pieces = float(size),0.,0
                    adjusted = no_bar = blocked = thin = False
                    for date in range(d+offset,d+8):
                        factor = float(fac[date,j]/fac[d,j])
                        adjusted |= factor!=1
                        first = minute+lag if date==d+offset else 0
                        for bar in tape[date,j,first:]:
                            volume = int(bar[4])
                            if not volume:
                                no_bar = True
                                continue
                            if int(bar[0])<=round(floor_px[date,j]*100):
                                blocked = True
                                continue
                            current = remaining*factor
                            if current*100<=volume:
                                sold = current
                                remaining = 0.
                            else:
                                sold = 100*min(floor(current/100),volume//10000)
                                if not sold:
                                    thin = True
                                    continue
                                remaining -= sold/factor
                                assert sold%100==0
                            assert 0<sold<=volume*.01+1e-9
                            val = sold*price(bar,stat)
                            fee = costs(val,True)
                            net += val-fee
                            pieces += 1
                            stat["fees"] += fee
                            stat["minCommission"] += int(val*.0003<5)
                            stat["maxParticipation"] = max(stat["maxParticipation"],sold/volume)
                            if remaining<=0:
                                break
                        if remaining<=0:
                            break
                    stat["adjusted"] += int(adjusted)
                    stat["noVolume"] += int(no_bar)
                    stat["limitDown"] += int(blocked)
                    stat["insufficientLot"] += int(thin)
                    stat["multiFill"] += int(pieces>1)
                    stat["fills"] += pieces
                    if remaining<=0:
                        pnl = (net-total)/NOTIONAL
                        expected = float(np.clip(pnl,-.25,.25))
                        stat["clipped"] += int(abs(pnl)>.25)
                        stat["closed"] += 1
                    else:
                        stat["unclosed"] += 1
                actual = float(y[i,lag,r])
                if np.isfinite(expected) and np.isfinite(actual):
                    maxerr = max(maxerr,abs(actual-expected))
                if not (np.isnan(expected) and np.isnan(actual)) and not np.isclose(
                        actual,expected,rtol=0,atol=1e-8):
                    errors["label"] += 1
                    if len(examples)<8:
                        examples.append(dict(**event(i),lag=lag,exit=r,
                            expected=expected if np.isfinite(expected) else None,
                            actual=actual if np.isfinite(actual) else None))
    quarters = purges(dates,day,finite,errors)
    report = dict(passed=not errors,errors=dict(errors),examples=examples,
        seed=SEED,events=len(day),shape=list(y.shape),complete=int(finite.sum()),
        sampled=int(pick.sum()),replayed=int((pick&~tail).sum()),bySlot=dict(byslot),
        labelsChecked=int(pick.sum()*8),maxAbsError=maxerr,entryCheck=entries,
        coverage=dict(tailBlank=int(tail.sum()),incompleteBeforeTail=int(incomplete.sum()),
                      factorChangeWithin7=int(changes.sum()),dailyVolumeMissingWithin7=int(missing.sum())),
        strata=strata,buys=buy,sales=counters,quarters=quarters,
        policy=dict(signalTime=["09:35","09:45","14:45"],lags=[0,1],sellDayAndBar=EXITS,
            notional=NOTIONAL,participation=.01,feeFloor=5,clip=.25,
            rejection="zero",unclosed="missing",lastDaysExcluded=7),
        notes=["每个交易年和信号时段按是否科创板抽样，另覆盖全部七日内复权变更、日线无量、末尾与其余缺标签事件。",
               "按买入日等效股数结算分批卖出，收益以七万元为分母。每个退出标签都单独扣费，不能将各退出情形的费用相加作为账户费用。",
               "无成交和无报价的分时空档统一顺延，无法据此区分停牌与数据缺失。未成交的入场记零，七日内未清仓记缺失。",
               "成交均价越过开价带仍成交，七万元是下单基数，实际成本可超过此值。"],
        hashes={f.name:sha(f) for f in (IDS,OUTCOMES,TRAINING)})
    (HERE/"labels.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
    print("sampled",report["sampled"],"replayed",report["replayed"],"errors",dict(errors),"maxError",maxerr)
    if errors:
        raise SystemExit(1)


if __name__=="__main__":
    main()
