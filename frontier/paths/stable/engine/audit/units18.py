"""Read-only bar-unit audit. Run with STOCKDATA set, using Python -B.

Only units18.json beside this file is written. Prices are cents, notional
is in hundreds of yuan, quantity in shares. Diagnostic daily comparisons
never enter a decision mask. No model or execution engine is imported.
"""
from pathlib import Path
import csv
import json
import os
import sys
import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
R = WORK / "round17"
SRC = Path(os.environ["STOCKDATA"])


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def calendar():
    a = pd.read_parquet(SRC/"trade_calendar.parquet")
    dates = pd.DatetimeIndex(a.date[a.is_trading_day & a.date.between("2021-09-01", "2026-12-25")])
    basic = pd.read_parquet(SRC/"stock_basic.parquet").sort_values("stock_code")
    extra = pd.read_csv(WORK/"round2/raw/new.csv", dtype={"stock_code":str})
    codes = pd.Index(pd.concat([basic, extra], ignore_index=True).stock_code)
    assert dates.is_unique and dates.is_monotonic_increasing and codes.is_unique
    return codes, dates[dates >= "2022"], int(dates.searchsorted("2022"))


def ratio(b):
    return b[...,5] * 10000. / b[...,4] / b[...,3]


def flagged(b):
    # The correction uses only the already completed bar. Quarantine
    # ambiguous cases, e.g. fractional converted shares, rather than guess.
    x = ratio(b)
    return (x > .008) & (x < .02) & (b[...,4] > 0) & (b[...,4] % 100 == 0)


def summary(v):
    a = np.asarray(v, float)
    assert np.isfinite(a).all()
    return dict(zip(("min", "p05", "median", "p95", "max"), np.percentile(a,[0,5,50,95,100]).tolist()))


def ranges(dates, mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1,2)
    return [dict(start=str(dates[l].date()), end=str(dates[h-1].date()), days=int(h-l))
            for l,h in edges]


def sweep(tape, codes, dates, daily):
    shape = tape.shape[:2]
    anomalies = np.zeros(shape, "i1")
    other = np.zeros(shape, "i1")
    positive = np.zeros(shape, "i1")
    all_days = np.zeros(shape, bool)
    first = np.zeros(shape, bool)
    opposite = zero_amount = irregular = severe = 0
    # Single-pass census, bounded working memory.
    for start in range(0,len(tape),8):
        s = slice(start,start+8)
        bars = tape[s]
        qty = bars[...,4]
        cash = bars[...,5]
        x = ratio(bars)
        live = (qty>0)&(bars[...,3]>0)
        candidate = live & (x>.008) & (x<.02)
        opposite += int(np.count_nonzero(live & (x>50) & (x<125)))
        zero_amount += int(np.count_nonzero(live & (cash<=0)))
        irregular += int(np.count_nonzero(candidate & (qty%100!=0)))
        anomalies[s] = candidate.sum(axis=2)
        positive[s] = live.sum(axis=2)
        # A >25% cash/close discrepancy alone does not identify a unit.
        # Ignore deviations compatible with rounding notional to 100 yuan.
        unusual = live & ~candidate & (cash>0) & ((x<.75)|(x>1.25))
        money = cash * 10000.
        unusual &= (money + 5000 < qty.astype("d") * bars[...,2]) | (money - 5000 > qty.astype("d") * bars[...,1])
        other[s] = unusual.sum(axis=2)
        first[s] = unusual[:,:,0]
        severe += int(np.count_nonzero(unusual & ((x<.2)|(x>5))))
        normal = (daily["vol"][s]>0) & (daily["amt"][s]>0)
        rel = qty.sum(axis=2)/daily["vol"][s]
        rel_cash = cash.sum(axis=2)*100./daily["amt"][s]
        all_days[s] = normal & (rel_cash>.80)&(rel_cash<1.20) & (rel>50)&(rel<125)
    hit = anomalies>0
    ids = np.flatnonzero(hit.any(0))
    day_ratio = daily["amt"]/daily["vol"]/daily["cl"]
    res = dict(start=str(dates[0].date()),end=str(dates[-1].date()),days=len(tape),codes=len(codes),
               bars=int(positive.sum()),candidateBars=int(anomalies.sum()),candidateDays=int(hit.sum()),
               candidateCodes=codes[ids].tolist(),oppositeBars=opposite,nonintegralCorrection=irregular,
               zeroCachedAmount=zero_amount,partialDays=int(np.sum(hit & (positive<48))),
               dailyHundredfold=int(all_days.sum()),dailyOnly=int((all_days&~hit).sum()),
               dailyAmountVolumeCloseOutlier=int(np.sum(((day_ratio>.008)&(day_ratio<.02)) |
                                                         ((day_ratio>50)&(day_ratio<125)))),
               residual=dict(bars=int(other.sum()),days=int((other>0).sum()),codes=int(other.any(0).sum()),
                             openingBars=int(first.sum()),severeBars=severe,
                             mostOnOneDay=int(other.max())))
    print("Universe", res, flush=True)
    assert irregular == 0 and np.array_equal(hit, all_days)
    assert np.array_equal(anomalies[hit],positive[hit])
    return res, ids, hit, other, first


def check_source(code, raw, dates, bad):
    # Read only the affected stock from each original annual partition.
    verified = np.zeros_like(bad)
    for year in sorted(set(dates.year)):
        df = pd.read_parquet(SRC/f"5min_clean_year={year}_part-0.parquet",
                             filters=[("stock_code","=",code)],
                             columns=["datetime","close","volume","amount"])
        x = df.amount / df.volume / df.close
        mask = (x>.008)&(x<.02)
        y = df.loc[mask]
        tm = pd.DatetimeIndex(y.datetime)
        d = dates.get_indexer(tm.normalize())
        minute = np.asarray(tm.hour*60+tm.minute)
        k = (minute-570-(minute>720)*90)//5-1
        assert np.all((d>=0)&(k>=0)&(k<48)) and tm.is_unique
        np.testing.assert_array_equal(raw[d,k,4],y.volume.to_numpy())
        np.testing.assert_array_equal(raw[d,k,5],np.rint(y.amount.to_numpy()/100.))
        verified[d,k] = True
    np.testing.assert_array_equal(verified,bad)
    return int(verified.sum())


def reconcile(code, dates, raw, adjusted, bad, day, j):
    hit = bad.any(1)
    assert np.array_equal(raw[~bad],adjusted[~bad])
    assert np.array_equal(raw[...,[0,1,2,3,5]],adjusted[...,[0,1,2,3,5]])
    assert np.all(adjusted[bad,4]*100==raw[bad,4])
    dvol = day["vol"][hit,j].astype(float)
    dmoney = day["amt"][hit,j].astype(float)
    dvwap = dmoney/dvol
    def state(m):
        volume=m[hit,:,4].sum(1)
        cash=m[hit,:,5].sum(1)*100
        vwap=cash/volume
        b=m[bad].astype(float)
        v=b[:,4]
        price=b[:,5]*100./v
        outside=(price<b[:,2]/100.)|(price>b[:,1]/100.)
        far=(price+50./v<b[:,2]/100.)|(price-50./v>b[:,1]/100.)
        return dict(shares=int(volume.sum()),yuan=int(cash.sum()),weightedPrice=float(cash.sum()/volume.sum()),
                    daySharesRatio=summary(volume/dvol),dayCashRatio=summary(cash/dmoney),
                    dayVWAPRatio=summary(vwap/dvwap),barVWAPCloseRatio=summary(ratio(b)),
                    outsideHighLow=int(outside.sum()),outsideAfterRounding=int(far.sum()))
    before,after=state(raw),state(adjusted)
    assert before["yuan"] == after["yuan"] and before["shares"] == 100*after["shares"]
    assert after["dayVWAPRatio"]["min"]>.999 and after["dayVWAPRatio"]["max"]<1.001
    yr={str(y):int(bad[dates.year==y].sum()) for y in sorted(set(dates.year))}
    example_i = int(np.flatnonzero(hit & (dates>="2024"))[0])
    t = raw[example_i,0]
    example = dict(day=str(dates[example_i].date()),bar="09:30–09:35",
                   low=t[2]/100.,high=t[1]/100.,yuan=int(t[5])*100,
                   shares=int(t[4]),correctedShares=int(t[4])//100,
                   rawVWAP=t[5]*100./t[4],correctedVWAP=t[5]*10000./t[4])
    return dict(code=code,ranges=ranges(dates,hit),barsByYear=yr,
                matchedOriginalBars=check_source(code,raw,dates,bad),
                daily=dict(shares=float(dvol.sum()),yuan=float(dmoney.sum()),
                           weightedPrice=float(dmoney.sum()/dvol.sum())),
                before=before,after=after,example=example)


def outcome(d,u,tape,fac,up,dn,minimum):
    """Independent R8 audit on one security, retaining the same candidate rows."""
    y=np.full((2,4),np.nan,dtype="f")
    if d+7>=len(tape):return y
    k={0:0,2:2,11:44}[u]
    signal=tape[d,k]
    base=signal[3]/100.
    def price(b):
        return min(b[1]/100.,max(b[2]/100.,b[5]*100./max(1,b[4])))
    def total(q,b,sale):
        v=q*price(b)
        cost=max(5.,v*.0003)+v*(.00101+.0005*sale)
        return v-cost if sale else v+cost
    for lag in (0,1):
        b=tape[d,k+1+lag]
        at=b[0]/100.
        qty=int(min(70000/(base*1.01*1.00131),signal[4]*.01,b[4]*.01)/100)*100
        if qty<minimum or not dn[d]+.001<at<up[d]-.001 or abs(at/base-1)>.01000001:
            y[lag]=0.
            continue
        paid=total(qty,b,False)
        for h,wait in enumerate((0,42,90,186)):
            previous=d
            balance=qty
            revenues=0.
            for q in range(wait+lag,7*48):
                day=d+1+q//48
                if previous!=day:
                    balance*=fac[day]/fac[previous]
                    previous=day
                bar=tape[day,q%48]
                if bar[0]/100.<=dn[day]+.001 or bar[4]<=0:continue
                take=balance if balance<=bar[4]*.01 else min(int(balance//100),int(bar[4])//10000)*100
                if take<=0:continue
                revenues+=total(take,bar,True)
                balance-=take
                if balance<=0:
                    y[lag,h]=np.clip((revenues-paid)/70000.,-.25,.25)
                    break
    return y


def propagation(j,code,dates,daily,off,raw,fixed,bad,other,first):
    ids=np.memmap(R/"build/ids.i32",mode="r",dtype="i4").reshape(-1,4)
    rows=np.flatnonzero(ids[:,1]==0)
    d,_,stock,mask=ids[rows].T
    hit=bad.any(1)
    with np.load(R/"round8/build/memory.npz") as z:
        which=z["rows"]
    assert np.array_equal(which,np.flatnonzero(np.isin(ids[:,1],(0,2,11))))
    pick=np.flatnonzero(ids[which,2]==j)
    local=ids[which[pick]]
    y=np.load(R/"round8/build/outcomes.npy",mmap_mode="r")[pick]
    with np.load(R/"cache/features.npz") as f:
        up=f["up"][off:,j]
        dn=f["down"][off:,j]
    fac=daily["fac"][:,j]
    def replay(bars):
        return np.array([outcome(t,k,bars,fac,up,dn,200 if code.startswith("68") else 100)
                         for t,k,_,_ in local])
    original=replay(raw)
    np.testing.assert_array_equal(y,original)
    adjusted=replay(fixed)
    changed=~((original==adjusted)|(np.isnan(original)&np.isnan(adjusted)))
    delta=adjusted-original
    # Count exact changes in secVWAP from this security only on the old R17 rows.
    # Other peers and cash remain unaltered. Corporate actions and ST exclusions
    # follow the definition in sector16.snapshot.
    def support(x):
        o,h,l,c,v,m=x[:,0].astype(float).T
        return c>np.clip(m*10000./v,l,h)
    valid_day=((daily["groups"][:,j]>0) & (daily["vol"][:,j]>0)
               & (daily["st"][:,j]==0) & (daily["cl"][:,j]>0))
    active=np.roll(valid_day,1)&(fac==np.roll(fac,1))
    active[0]=False
    o,h,l,c,v,m=raw[:,0].astype(float).T
    prev=np.roll(np.rint(daily["cl"][:,j].astype(float)*100),1)
    active&=(v>0)&(m>0)&(l>0)&(l<=o)&(o<=h)&(l<=c)&(c<=h)&(np.abs(c/prev-1.)<=.21)
    switch=active&(support(raw)!=support(fixed))
    with np.load(R/"round16/build/sector.npz") as z:
        assert np.array_equal(rows,z["rows"])
        sec=z["sector"]
        old=z["x"][:,list(z["names"]).index("secVWAP")]
    target=(stock!=j)&(sec==daily["groups"][d-1,j])&np.isfinite(old)&switch[d]
    accounts=read(R/"release/fixed.json")
    records=[data for model in accounts.values() for data in model.values()]
    prior_fills=0
    paths=list((WORK/"round16/release").glob("*-fills.csv"))
    for p in paths:
        with p.open(encoding="utf-8-sig",newline="") as stream:
            prior_fills+=sum(r["code"]==code for r in csv.DictReader(stream))
    return dict(
        allTimeRows=int(np.sum((ids[:,2]==j)&hit[ids[:,0]])),openingRows=int(np.sum((stock==j)&hit[d])),
        r8Rows=int(np.sum(hit[local[:,0]])),r8Checked=len(local),r8ChangedRows=int(changed.any((1,2)).sum()),
        r8ChangedOpeningRows=int(np.sum(changed.any((1,2))&(local[:,1]==0))),
        r8ChangedLabels=int(changed.sum()),r8ChangedByDelayAndHorizon=changed.sum(0).tolist(),
        r8MaxAbsDelta=float(np.nanmax(np.abs(delta))),r8MeanDeltaChanged=float(np.nanmean(delta[changed])),
        peerVWAPChangedDates=int(switch.sum()),sectorVWAPChangedRows=int(target.sum()),
        sectorVWAPChangedTestRows=int(np.sum(target & (dates[d]>="2024"))),
        r17Accounts=len(records), r17Picks=sum(a["picks"].count(code) for a in records),
        r17Buys=sum(a["buys"].count(code) for a in records), r16Accounts=len(paths),r16Fills=prior_fills,
        otherOutlierOpenings=int(first[d,stock].sum()),otherOutlierStockDays=int((other[d,stock]>0).sum()))


def main():
    codes,dates,off=calendar()
    tape=np.memmap(WORK/"round3/cache/bars-all.i32",mode="r",dtype="i4").reshape(len(dates),len(codes),48,6)
    with np.load(R/"cache/daily.npz") as z:
        day={k:z[k][off:] for k in ("vol","amt","cl","fac","groups","st")}
    universe,ids,hit,other,first=sweep(tape,codes,dates,day)
    report=dict(universe=universe,checks=[],notes=[
        "范围为2022年起全部缓存五分钟线。仅使用当根成交额、成交量及收盘价识别百倍异常。原始日线仅用于事后校核。",
        "用百元成交额乘10000除以成交量和分计收盘价，比值严格在0.008和0.02之间且成交量可被100整除时，仅将该根成交量除以100。",
        "以相同股日五分钟合计与日线比较。日线均价为日成交额元除以日成交股数。软件按分钟均价截断前的原始值核查高低价，另检验允许成交额四舍五入50元后的越界。",
        "其他异常指成交额为正、均价与收盘价比低于0.75或高于1.25，且超出高低价并排除50元舍入误差。只提示差异，不据此修改其单位。",
        "R8按原候选逐笔重算四卖期两延迟的训练标签。R16统计以原09:35候选为准的其他股票同行均价支持率变化。未重新选股、训练或测算组合净收益。",
        "复算时须先规范成交股数，再重跑R7扫描、R8行为及标签、R9流通换手与联动、R16同行均价、R18微观特征和受影响模型及交易。"
    ])
    for j in ids:
        raw=tape[:,j].copy()
        bad=flagged(raw)
        np.testing.assert_array_equal(bad.any(1),hit[:,j])
        fixed=raw.copy()
        fixed[:,:,4][bad]//=100
        record=reconcile(codes[j],dates,raw,fixed,bad,day,j)
        record["impact"]=propagation(j,codes[j],dates,day,off,raw,fixed,bad,other,first)
        print(codes[j],record["impact"],flush=True)
        report["checks"].append(record)
    result=json.dumps(report,allow_nan=False,ensure_ascii=False,indent=2)
    (HERE/"units18.json").write_text(result+"\n",encoding="utf-8")


if __name__=="__main__":
    with np.errstate(invalid="ignore",divide="ignore"):
        main()
