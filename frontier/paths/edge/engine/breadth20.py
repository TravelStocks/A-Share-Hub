"""Timestamped market breadth for R19. Run python -B breadth20.py with STOCKDATA.

Only yesterday's daily history, the effective corporate-action flag and an
intraday prefix ending at the specified five-minute close reach the estimator.
No labels, stock rankings, fills, or post-session fields are read for day t.
"""
import os
for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS","NUMBA_NUM_THREADS"):
    os.environ[var]="1"
from pathlib import Path
import json
import numpy as np
import pandas as pd
from numba import njit

ROOT=Path(__file__).resolve().parent
CACHE=ROOT.parent/"round18/clean/cache"
K=(0,38,44)
CLOCK=("09:35","14:15","14:45")
LABELS=dict(
    firstPremium="昨收涨停且前日未涨停的个股，当时相对昨收的平均涨幅。",
    chainPremium="昨收和前日收盘均涨停的个股，当时相对昨收的平均涨幅。",
    brokenPremium="昨日盘中触及涨停但收盘未封住的个股，当时相对昨收的平均涨幅。",
    limitPremium="昨收涨停个股的平均涨幅，基准为昨收。",
    limitLoss5="昨收涨停股中，当时跌幅严格超过 5% 的比例。",
    limitHold="昨收涨停股中，当时仍在今日涨停价的比例。",
    limitMove="昨收涨停股从今日首根开价到此时的平均涨幅。",
    upRate="当时处于涨停价的股票占全部有效股的比例。",
    downRate="当时处于跌停价的股票占全部有效股的比例。",
    breakRate="截至此时曾触及涨停价的股票中，现价低于涨停价的比例。",
    neg5="当时相对昨收跌幅至少 5% 的股票占比。",
    pos5="当时相对昨收涨幅至少 5% 的股票占比。",
    vwapBreadth="现价不低于日内累计成交均价的股票占比。分时成交额除以成交股数，限制在已观察到的最高与最低价之间。",
    trendMove="截至昨日复权五日涨幅前一成的股票，今日首根开价至当时的平均涨幅。",
    trendDD="同一强股组内，逐股计算五分钟收价相对开盘以来最高价的最深回撤，再取均值。含当根最高价，非正。",
    trendFade="同一强股组内，现价相对开盘以来最高价的平均回撤，非正。",
    activeSpread="按此前二十日平均成交额分组，前两成与后两成股票当时相对昨收的平均涨幅之差。",
    ySectorEdge="昨日排名前五行业的成分股当时等权涨幅减全部有效股票等权涨幅。",
    ySectorUp="昨日排名前五行业的成分股，当时高于昨收的比例。",
    ySectorSpread="昨日排名前五行业中，昨日复权涨幅不为正的成员当时高于昨收的比例。",
    sectorKeep="昨日与当时均位列前五的行业个数除以五。",
    sectorHHI="在当时有效行业内，涨幅至少 3% 的股票按行业分布的占比平方和。强股少于十只时缺失。",
    sectorTopCash="当时排名前五行业的累计成交额占当时全部有效行业累计成交额的比例。",
    strongSectors="当时等权涨幅为正且上涨家数至少六成的行业占当时有效行业的比例。",
    breadth="现价高于昨收的股票占比，平盘计入分母。",
    breadthDelta20="当前上涨占比减历史同刻上涨占比均值。",
    premiumDelta20="当前昨板平均涨幅减历史同刻昨板平均涨幅均值。",
    cashRatio20="当前有效股累计成交总额除以历史同刻有效股累计成交总额均值。",
    upDownDelta20="当前涨停占比减跌停占比，再减历史同刻该差值的均值。",
    trendMoveDelta20="当前昨日五日强股组日内平均涨幅减历史同刻各自强股组日内平均涨幅的均值。")
NAMES=list(LABELS)
assert len(NAMES)==30


@njit(cache=False)
def intraday(prefix):
    """Strictly bounded by the physical input. Prices in cents, cash in 100 yuan."""
    n,t,_=prefix.shape
    out=np.zeros((n,8),np.float64)
    for j in range(n):
        b=prefix[j]
        if b[0,0]<=0 or b[0,4]<=0 or b[-1,4]<=0 or b[-1,3]<=0:
            continue
        peak=0.
        low=1.e12
        draw=qty=cash=0.
        observed=0
        for k in range(t):
            o,h,l,c,v,a=b[k]
            if v<=0 or a<=0 or l<=0 or min(o,c)<l or max(o,c)>h:
                continue
            observed+=1
            peak=max(peak,h)
            low=min(low,l)
            draw=min(draw,c/peak-1.)
            qty+=v
            cash+=a
        if observed!=t:
            continue
        out[j,0]=b[0,0]
        out[j,1]=b[-1,3]
        out[j,2]=peak
        out[j,3]=low
        out[j,4]=draw
        out[j,5]=cash
        out[j,6]=min(peak,max(low,cash*10000./qty))
        out[j,7]=qty
    return out


def sector(g,ok,r):
    # Always prior-close industry membership. Industry 0 has no classification.
    n=int(g.max())+1
    good=ok&(g>0)
    count=np.bincount(g[good],minlength=n)
    totals=np.bincount(g[good],weights=r[good],minlength=n)
    avg=totals/np.maximum(1,count)
    valid=count>=10
    keys=np.flatnonzero(valid)
    top=keys[np.argsort(-avg[keys],kind="stable")[:5]]
    return top,valid,avg,count


def yesterday(history,ex,growth):
    # Daily histories are 20 rows, ending at d-1. Current ex-date is a
    # validity flag, never used to construct historical winners.
    cl,vol,amt,fac,st,groups,lmt,hit=history
    assert cl.shape[0]==20 and all(h.shape==cl.shape for h in history)
    p=np.rint(cl.astype(float)*100.)
    valid=(vol>0)&(amt>0)&(p>0)&(st==0)&(fac>0)
    eligible=valid[-2:].all(0)&(valid.sum(0)>=16)
    adjusted=p*fac
    prev=adjusted[-1]/adjusted[-2]-1.
    five=adjusted[-1]/adjusted[-6]-1.
    avg_cash=np.sum(np.where(valid,amt,0.),axis=0,dtype="d")/np.maximum(1,valid.sum(0))
    # Constituents are frozen before observing today's quotes.
    def group(score,mask,slices):
        idx=np.flatnonzero(mask&np.isfinite(score))
        order=idx[np.argsort(-score[idx],kind="stable")]
        size=(len(order)+slices-1)//slices
        top=np.zeros(len(score),bool)
        tail=top.copy()
        if size:
            top[order[:size]]=True
            tail[order[-size:]]=True
        return top,tail
    trend,_=group(five,eligible&valid[-6:].all(0),10)
    active,quiet=group(avg_cash,eligible,5)
    g=groups[-1].astype(int)
    leaders=sector(g,eligible,prev)[0]
    width=np.where(growth,20.,10.)
    base=p[-1]
    up=np.floor((base*(100+width)+50)/100)
    down=np.floor((base*(100-width)+50)/100)
    return dict(ok=eligible&~ex,base=base,up=up,down=down,group=g,leaders=leaders,
                trend=trend,active=active,quiet=quiet,prev=prev,limit=lmt[-1],prior=lmt[-2],
                broken=hit[-1]&~lmt[-1])


def mean(x,mask,minimum=1):
    return x[mask].mean() if mask.sum()>=minimum else np.nan


def market(q,y,idx,prior,verify):
    o,c,h,l,draw,cash,vwap,qty=q.T
    base=y["base"]
    ok=y["ok"]&(c>0)&(o>0)&(l>=y["down"])&(h<=y["up"])
    out=np.full(30,np.nan)
    history=np.full(5,np.nan)
    if ok.sum()<1000:
        return out,history,int(ok.sum())
    r=c/base-1.
    movement=c/o-1.
    rising=c>base
    limit=ok&y["limit"]
    trend=ok&y["trend"]
    sealed=c==y["up"]
    lower=c==y["down"]
    touched=h>=y["up"]
    g=y["group"]
    leaders=y["leaders"]
    top,valid,mu,n=sector(g,ok,r)
    leaders_now=ok&np.isin(g,leaders)
    covered=ok&valid[g]
    strong=covered&(100*c>=103*base)
    concentration=np.bincount(g[strong]).astype(float) if strong.any() else np.empty(0)
    up_count=np.bincount(g[covered&rising],minlength=len(n))
    out[:17]=[
        mean(r,limit&~y["prior"]),mean(r,limit&y["prior"]),mean(r,ok&y["broken"]),
        mean(r,limit),mean(c*100<base*95,limit),mean(sealed,limit),mean(movement,limit),
        mean(sealed,ok),mean(lower,ok),mean(~sealed,ok&touched),
        mean(100*c<=95*base,ok),mean(100*c>=105*base,ok),mean(c>=vwap,ok),
        mean(movement,trend,10),mean(draw,trend,10),mean(c/h-1.,trend,10),
        mean(r,ok&y["active"],10)-mean(r,ok&y["quiet"],10)]
    if len(leaders)==5:
        out[17:20]=[mean(r,leaders_now,10)-mean(r,ok),mean(rising,leaders_now,10),
                    mean(rising,leaders_now&(y["prev"]<=0),5)]
        if len(top)==5:
            out[20]=np.isin(leaders,top).mean()
    if strong.sum()>=10:
        out[21]=np.square(concentration/strong.sum()).sum()
    if len(top)==5:
        out[22]=cash[covered&np.isin(g,top)].sum()/cash[covered].sum()
    out[23]=mean((mu>0)&(up_count*5>=n*3),valid)
    out[24]=mean(rising,ok)
    history[:]=[out[24],out[3],cash[ok].sum(),out[7]-out[8],out[13]]
    assert len(prior)==min(20,idx)
    if len(prior)==20:
        count=np.isfinite(prior).sum(0)
        reference=np.where(count>=15,np.nansum(prior,axis=0)/np.maximum(1,count),np.nan)
        out[25:]=history-reference
        out[27]=history[2]/reference[2]
    if verify:
        # Independent direct industry means, unit conversions, rolling checks.
        expected=sorted(np.flatnonzero(valid),key=lambda z:(-r[ok&(g==z)].mean(),z))
        np.testing.assert_array_equal(top,expected[:5])
        if len(prior)==20:
            for j in range(5):
                v=prior[np.isfinite(prior[:,j]),j]
                value=history[j]/v.mean() if j==2 else history[j]-v.mean()
                np.testing.assert_allclose(out[25+j],value if len(v)>=15 else np.nan,
                                           atol=1e-12,rtol=1e-12,equal_nan=True)
        np.testing.assert_allclose(out[12],np.mean(c[ok]>=np.clip(1e4*cash[ok]/qty[ok],l[ok],h[ok])))
    return out,history,int(ok.sum())


def prefix_check(prefix,q):
    """Independent vector reconstruction on the detached prefix only."""
    o,h,l,c,v,a=prefix.astype("d").transpose(2,0,1)
    complete=((v>0)&(a>0)&(l>0)&(l<=np.minimum(o,c))&(h>=np.maximum(o,c))).all(1)
    high=h.max(1)
    low=l.min(1)
    dd=(c/np.maximum.accumulate(h,axis=1)-1.).min(1)
    mid=np.clip(a.sum(1)*1e4/v.sum(1),low,high)
    values=np.column_stack([o[:,0],c[:,-1],high,low,dd,a.sum(1),mid,v.sum(1)])
    values[~complete]=0.
    np.testing.assert_allclose(q,values,atol=1e-12,rtol=0.)
    return int(complete.sum())


def run():
    calendar=pd.read_parquet(Path(os.environ["STOCKDATA"])/"trade_calendar.parquet")
    dates=pd.DatetimeIndex(calendar.date[calendar.is_trading_day &
                         calendar.date.between("2021-09-01","2026-12-25")])
    offset=dates.searchsorted("2022-01-01")
    ds=dates[offset:]
    t=len(ds)
    with np.load(CACHE/"daily.npz") as a, np.load(CACHE/"features.npz") as b:
        panels=[a[k] for k in ("cl","vol","amt","fac","st","groups")]+[b["lmt"],b["hit"]]
        growth=b["growth"]
    n=len(growth)
    assert all(x.shape==(len(dates),n) for x in panels) and t==1207 and offset>=20
    tape=CACHE/"bars-all.i32"
    stride=n*48*6*4
    assert tape.stat().st_size==stride*t
    values=np.full((t,3,30),np.nan,dtype="f")
    past=np.full((t,3,5),np.nan)
    size=np.zeros((t,3),int)
    independent=[]
    # Include warm-up and rolling-window boundaries and calendar-year changes.
    tests={0,19,20,t-1,*range(49,t,83),*np.flatnonzero(ds.year[1:]!=ds.year[:-1])+1}
    for d in range(t):
        i=offset+d
        hist=[a[i-20:i] for a in panels]
        ex=panels[3][i]!=panels[3][i-1]
        y=yesterday(hist,ex,growth)
        raw=np.memmap(tape,mode="r",dtype="i4",offset=d*stride,shape=(n,48,6))
        for s,k in enumerate(K):
            prefix=raw[:,:k+1]
            prior=past[max(0,d-20):d,s]
            q=intraday(prefix)
            v,h,used=market(q,y,d,prior,d in tests)
            if d in tests:
                # Repeat with contiguous buffers that physically cannot access
                # later prices, today's daily bar, or the current rolling row.
                sliced=prefix.copy()
                complete=prefix_check(sliced,q)
                frozen=yesterday([a.copy() for a in hist],ex.copy(),growth.copy())
                test,test_hist,count=market(intraday(sliced),frozen,d,prior.copy(),False)
                assert count==used and np.array_equal(v,test,equal_nan=True)
                assert np.array_equal(h,test_hist,equal_nan=True)
                independent.append(dict(date=str(ds[d].date()),through=CLOCK[s],
                                        lastDaily=str(ds[d-1].date()) if d else str(dates[i-1].date()),
                                        complete=complete,stocks=used))
            values[d,s]=v
            size[d,s]=used
            past[d,s]=h
        if d%300==0:print(str(ds[d].date()),size[d].tolist(),flush=True)
    assert not np.isinf(values).any() and np.isfinite(values).any(0).all()
    assert np.isnan(values[:20,:,25:]).all()
    assert np.nanmax(values[:,:,14:16])<=0
    for i in (4,5,7,8,9,10,11,12,18,19,20,21,22,23,24):
        assert np.nanmin(values[:,:,i])>=0 and np.nanmax(values[:,:,i])<=1+1e-7
    test=(ds.year>=2024)
    def missing(a):
        return {k:row for k,row in zip(NAMES,np.isnan(a).mean(0).T.tolist())}
    def get(k):
        return values[:,:,NAMES.index(k)]
    rules=[
        ("moon","昨日封板平均溢价为正，昨日五日强股组日内涨幅为正，当前炸板率不高于一半。",
         "limitPremium > 0 & trendMove > 0 & breakRate <= 0.50",
         (get("limitPremium")>0)&(get("trendMove")>0)&(get("breakRate")<=.50)),
        ("bibabu","昨日首板平均溢价为正，昨日封板中跌超 5% 的不高于一成，当前涨停股多于跌停股。",
         "firstPremium > 0 & limitLoss5 <= 0.10 & upRate > downRate",
         (get("firstPremium")>0)&(get("limitLoss5")<=.10)&(get("upRate")>get("downRate"))),
        ("laiqu","昨日强行业跑赢市场，行业内昨日未上涨者当时至少过半上涨，市场站上均价的股票不低于一半。",
         "ySectorEdge > 0 & ySectorSpread >= 0.50 & vwapBreadth >= 0.50",
         (get("ySectorEdge")>0)&(get("ySectorSpread")>=.50)&(get("vwapBreadth")>=.50))]
    meta=dict(start=str(ds[0].date()),end=str(ds[-1].date()),days=t,times=list(CLOCK),bars=list(K),
              shape=list(values.shape),names=NAMES,labels=LABELS,missing=missing(values),
              missing2024=missing(values[test]),minStocks=size.min(0).tolist(),
              medianStocks=np.median(size,axis=0).tolist(),maxStocks=size.max(0).tolist(),
              checks=dict(snapshots=len(independent),fields=len(independent)*len(NAMES),
                          failures=0,samples=independent),
              rules=[dict(model=m,description=text,condition=expr,days2024=mask[test].sum(0).tolist())
                     for m,text,expr,mask in rules],
              notes=[
                 "按第十八轮修订快照计算。数组依次是交易日、收线时刻、指标列，所有涨幅、差值及占比均为小数，cashRatio20 为倍数。missing 为全期缺失率，missing2024 为 2024 年起缺失率，数组按时刻顺序。",
                 "股票池要求此前二十日内至少十六日且最近两个交易日均为非 ST、有成交额和成交股数、收价与因子有效。行业、板型与分组只用昨收及更早数据。今日仅按当日已生效的除权信息排除因子变化者，不取当日收盘或当日估值表。",
                 "首根到观测时刻每根五分钟价格、量、额均须有效。全天价带只按昨收和主板 10%、创业板及科创板 20% 以分取整重建。已观察高低越带者排除。连续分时缺失可能漏掉不活跃或长期封板股。全市场少于一千只有效股时该时刻全部缺失。",
                 "除另注外以昨收为涨幅基准，等权统计，分母为当时有效股票或对应子集；空组缺失。昨日首板只要求前日未封板，不限制更早涨停。地位分组先按昨日名单固定，再取当时有效成员。五日涨幅要求最近六日连续有效，按复权价比计算，前一成向上取整。活跃度按二十日内有效日的日均成交额，两端各两成向上取整，平局按快照证券顺序。",
                 "行业使用昨日二级行业，未知分类只在行业指标中排除。昨日按昨日复权涨幅、当时按当前涨幅分别求成员等权均值。各自至少十个有效成员方可排名，平局按行业编号。昨日前五只按昨日名单确定，不因当日缺报价另选。",
                 "五日强股与活跃组每组至少十股。昨日五强行业合计至少十个当日有效成员，昨日未涨子集至少五个。历史同刻比较均为此前二十个交易日，满窗且至少十五个有效值才计算。",
                 "时点核查用物理截断的独立分时数组重算，并用另一套向量化公式核对所有股票的日内最高、回撤、均价与量额，另查行业排名和历史窗口。推荐规则为待测的市场过滤条件，指标缺失时不通过。days2024 仅为 2024 年起各时刻满足条件的交易日数，未使用未来收益或交易记录。"
              ])
    target=ROOT/"build/breadth.npz"
    np.savez(target,x=values,names=np.asarray(NAMES))
    with np.load(target) as z:
        assert np.array_equal(values,z["x"],equal_nan=True) and z["names"].tolist()==NAMES
    (ROOT/"release/breadth.json").write_text(json.dumps(meta,ensure_ascii=False,allow_nan=False,
                                                        indent=2)+"\n",encoding="utf-8")
    print(values.shape,size.min(0),len(independent),meta["rules"],flush=True)


if __name__=="__main__":
    with np.errstate(invalid="ignore",divide="ignore"):
        run()
