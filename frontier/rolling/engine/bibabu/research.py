"""Rebuild the three Bibabu signal families without inspecting forward returns.

Run in the market data directory with STOCKDATA set as for market.py.
BIBABU_OUT optionally selects an output directory. No orders are simulated here.
"""
from pathlib import Path
import json
import os
import sys

import numpy as np
from numba import njit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
from market import codes, dates, offset, loadbars

OUT = Path(os.environ.get("BIBABU_OUT", Path(__file__).resolve().parent))
PATTERNS = ["低位首板晋级", "一字定向与换手助攻", "多头均线回踩"]
COLS = ("day bar symbol pattern rank breadth repair peers priorWidth priorMarket "
        "returnToReference volumeRatio anchor signalClose").split()
RULES = [
    "先识别板块联动或趋势结构，再等可观察的主动买盘。只记录模拟观察事件，不能凭日后表现选择当时的方向。",
    "用原型 01、02、09 的三种场景。第一种看低位首板晋级，第二种看一字股与换手板共同指向的第三只，第三种看多头均线回踩。",
    "仅用已收完的五分钟线，09:45 至 14:50。每股每个模式每天最多报一次，同根按助攻、首板、均线依次排序，再比同行走强占比、量比、昨额和代码。",
    "沪深主板，昨非 ST 且有行业，连续 21 日有成交，昨收至少 2 元、昨额至少 1 亿元、五日均额至少 5000 万元。跳过除权切换、涨跌停开盘及缺失分时的候选。",
    "首板要求量增越过前十分钟高点。助攻要求一字未破、另一只换手封板、第三只越过昨收开盘及均价。均线要求回踩昨日五日线后站上均价并越过上一根高点。信号只在收线后可知，最早下一根尝试。",
    "本模块不执行卖单。按独立资金引擎的 T+1、退出与无法成交顺延规则核算。",
    "盘中宽度取昨非 ST 且有报价的涨跌家数，平盘不入分母。至少 1500 只涨跌样本。同行强股为当前涨幅至少 2% 的其他股票，行业分类、行业宽度和指数趋势均沿用昨日数据。"
]


@njit(cache=False)
def scan_day(d, bars, main, prior_cl, prior_vol, prior_amt, prior_fac,
             prior_low, industry, st, limits, yesterday_hit_limit, before_hit_limit,
             ref, up, ex_day, width, prior_breadth, prior_index, groups_n):
    """bars can be a strict intraday prefix. All daily history ends at yesterday."""
    n = len(main)
    steps = min(46, bars.shape[1])
    results = np.empty((n*3, 15), np.float64)
    rows = 0
    # Keep the same cross-sectional environment columns as signals.py. Stock
    # selection is main-board only. Environment includes both 10% and 20% boards.
    advances = np.zeros(steps, np.int32)
    declines = np.zeros(steps, np.int32)
    hot = np.zeros((steps, groups_n), np.int32)
    observed = np.zeros((steps, groups_n), np.int32)
    unopened = np.zeros((steps, groups_n), np.bool_)
    exchanged = np.zeros((steps, groups_n), np.bool_)
    limit_count = np.zeros(groups_n, np.int32)
    eligible = np.zeros(n, np.bool_)
    cash5 = np.zeros(n)
    # Third stock in branch 02 must be a prior turnover leader in this group.
    best = np.full((groups_n, 3), -1, np.int32)
    for j in range(n):
        g = industry[j]
        if st[j] != 0 or not ref[j] > 0:
            continue
        if g > 0 and main[j] and yesterday_hit_limit[j]:
            limit_count[g] += 1
        px = ref[j]
        cut = up[j]
        a = bars[j]
        o = a[0,0]/100.
        main_observer = main[j] and g>0 and not ex_day[j] and cut>px
        # A is locked at limit from the opening print. B must open lower
        # than its own limit. These roles cannot refer to the same security.
        locked = main_observer and abs(o-cut)<.001
        follower = main_observer and o>=px*1.02-1e-6 and o<cut-.001
        for k in range(steps):
            c = a[k,3]/100.
            if c<=0 or a[k,4]<=0:
                locked=False
                follower=False
                continue
            if c>px+.001:
                advances[k]+=1
            elif c<px-.001:
                declines[k]+=1
            if g<=0:
                continue
            observed[k,g]+=1
            if c>=px*1.02-1e-6:
                hot[k,g]+=1
            locked = locked and abs(a[k,2]/100.-cut)<.001 and abs(c-cut)<.001
            if locked:
                unopened[k,g]=True
            if follower and abs(c-cut)<.001:
                exchanged[k,g]=True

        if not main_observer or not (prior_cl[-1,j]>=2 and prior_amt[-1,j]>=1e8):
            continue
        if not (px*.9+.001<o<cut-.001):
            continue
        ok=True
        for t in range(21):
            if not (prior_cl[t,j]>0 and prior_vol[t,j]>0 and prior_fac[t,j]>0):
                ok=False
                break
        if not ok:
            continue
        total=0.
        for t in range(16,21):
            total+=prior_amt[t,j]
        if not total>=2.5e8:
            continue
        cash5[j]=total/5.
        eligible[j]=True
        candidate=j
        for p in range(3):
            pos=best[g,p]
            if pos<0:
                best[g,p]=candidate
                break
            if prior_amt[-1,candidate]>prior_amt[-1,pos]:
                best[g,p]=candidate
                candidate=pos

    for j in range(n):
        if not eligible[j]:
            continue
        g=industry[j]
        px=ref[j]
        a=bars[j]
        o=a[0,0]/100.
        # Historical prices use only ex-date factors published up to yesterday.
        adj=prior_fac[-1,j]
        # Daily inputs are float32 prices in currency units. Restore their
        # quoted tick before adjustment so equality never creates a crossing.
        c10=round(prior_cl[-11,j]*100.)/100.*prior_fac[-11,j]/adj
        last_close=round(prior_cl[-1,j]*100.)/100.
        low_first=(yesterday_hit_limit[j] and not before_hit_limit[j]
                   and prior_low[j]<limits[j]-.001 and limit_count[g]>=2
                   and last_close<1.3*c10-1e-8 and px-.001<=o<=px*1.075+.00001)
        assist=(best[g,0]==j or best[g,1]==j or best[g,2]==j)
        trend=False
        ma5=0.
        if cash5[j]>=3e8:
            # SMA20 rises iff yesterday's adjusted close exceeds the outgoing one.
            total=0.
            ma10=0.
            for lag in range(1,21):
                total+=round(prior_cl[-lag,j]*100.)/100.*prior_fac[-lag,j]/adj
                if lag==5:
                    ma5=total/5
                if lag==10:
                    ma10=total/10
            outgoing=round(prior_cl[0,j]*100.)/100.*prior_fac[0,j]/adj
            trend=(ma5>ma10+1e-8 and ma10>total/20+1e-8 and last_close>outgoing+1e-8)
        if not (low_first or assist or trend):
            continue
        money=0.
        volume=0.
        first_high=0.
        prev=0.
        prev_low=0.
        prev_high=0.
        for k in range(steps):
            c=a[k,3]/100.
            h=a[k,1]/100.
            lo=a[k,2]/100.
            v=a[k,4]*1.
            if c<=0 or v<=0 or lo<=0 or h<c-.001 or lo>c+.001 or a[k,5]<=0:
                break
            volume+=v
            money+=a[k,5]*100.
            mid=money/volume
            if k<2:
                first_high=max(first_high,h)
            denom=advances[k]+declines[k]
            if k>=2 and denom>=1500 and c>mid+1e-8 and c<up[j]-.001 and c>px*.9+.001:
                vsum=0.
                for p in range(max(0,k-5),k):
                    vsum+=a[p,4]
                vr=v*min(k,5)/vsum
                # Origin model measures breakout volume over four available
                # prior bars. Output column 11 uses five for engine parity.
                prior4=vsum-a[k-5,4] if k>=5 else vsum
                br=advances[k]/denom
                peers=hot[k,g]-(1 if c>=px*1.02-1e-6 else 0)
                ratio=peers/max(1,observed[k,g]-1)
                one=(low_first and c>=px*1.03-1e-6 and c>o and
                     prev<=first_high<c and min(lo,prev_low)>=px*.99-1e-6
                     and v*min(k,4)>=prior4)
                two=(assist and unopened[k,g] and exchanged[k,g] and
                     c>max(o,px)+1e-8 and c<=px*1.07+1e-6)
                three=(trend and prev_low<=ma5+1e-8 and c>max(ma5,prev_high)+1e-8)
                for m in range(1,4):
                    if m==1 and one:
                        anchor=first_high
                        low_first=False
                    elif m==2 and two:
                        anchor=max(o,px,mid)
                        assist=False
                    elif m==3 and three:
                        anchor=ma5
                        trend=False
                    else:
                        continue
                    r=results[rows]
                    r[0]=d
                    r[1]=k
                    r[2]=j
                    r[3]=m
                    r[4]=0.
                    r[5]=br
                    r[6]=br-prior_breadth
                    r[7]=peers
                    r[8]=width[j]
                    r[9]=prior_index
                    r[10]=c/px-1.
                    r[11]=vr
                    r[12]=anchor
                    r[13]=c
                    r[14]=ratio
                    rows+=1
            prev=c
            prev_low=lo
            prev_high=h
            if not (low_first or assist or trend):
                break
    return results[:rows]


def inputs():
    arrays={}
    for name,fields in (("daily","cl vol amt fac lo groups st"),
                        ("features","ref up width env lmt")):
        with np.load(Path("cache")/(name+".npz")) as payload:
            arrays.update({f:payload[f] for f in fields.split()})
    arrays["main"]=np.asarray(codes.str.startswith(("00","60")))
    arrays["code"]=np.asarray(codes,dtype=np.int64)
    return arrays


def day_events(d, bars, x):
    i=d+offset
    y=i-1
    if i<21 or bars.shape[1]<3 or not np.isfinite(x["env"][y,:2]).all():
        return np.empty((0,14),np.float64)
    # No daily close, turnover, industry, high, low or ST status from today.
    # Today's published ex-reference and price cap are pre-open information.
    g=x["groups"][y]
    result=scan_day(d,bars,x["main"],*(x[key][i-21:i] for key in ("cl","vol","amt","fac")),
                    x["lo"][y],g,x["st"][y],x["up"][y],x["lmt"][y],x["lmt"][y-1],
                    x["ref"][i],x["up"][i],x["fac"][i]!=x["fac"][y],
                    x["width"][y],x["env"][y,0],x["env"][y,1],int(g.max())+1)
    # Ranks are local to a *completed bar*. A later candidate cannot displace
    # a prior event. All ranks, including ranks >= 10, remain in the output.
    if len(result)==0:
        return np.empty((0,14),np.float64)
    ids=result[:,2].astype(np.int32)
    priority=np.array([9,1,0,2])[result[:,3].astype(np.int32)]
    order=np.lexsort((x["code"][ids],-x["amt"][y,ids],-result[:,11],-result[:,14],
                      priority,result[:,1]))
    events=np.ascontiguousarray(result[order,:14])
    seq=np.arange(len(events))
    changed=np.r_[True,np.diff(events[:,1])!=0.]
    events[:,4]=seq-np.maximum.accumulate(seq*changed)
    return events


def verify_prefix(events,tape,x):
    # Re-run the complete scanner for every five-minute prefix on samples
    # spanning the period and representatives of each observed family.
    cases=set(np.linspace(0,len(events)-1,min(6,len(events)),dtype=int))
    for kind in range(1,4):
        cases.update([next((i for i,rows in enumerate(events)
                           if np.any(rows[:,3]==kind)),0)])
    tested=0
    for d in sorted(cases):
        rows=events[d]
        for k in range(2,46):
            short=day_events(int(d),tape[d,:,:k+1,:],x)
            expected=rows[rows[:,1]<=k]
            if not np.array_equal(short,expected):
                raise ValueError(f"prefix mismatch on {d} at {k}")
            tested+=1
    return dict(checks=tested,sessions=[str(dates[offset+i].date()) for i in sorted(cases)])


def build():
    x=inputs()
    tape=loadbars()
    assert not tape.flags.writeable and tape.shape==(len(dates)-offset,len(codes),48,6)
    events=[day_events(d,tape[d],x) for d in range(len(tape))]
    n=np.asarray([len(e) for e in events],np.int32)
    sig=np.zeros((len(events),max(1,int(n.max())),14),np.float64)
    for d,rows in enumerate(events):
        assert np.isfinite(rows).all()
        assert np.all((rows[:,1]>=2)&(rows[:,1]<=45))
        assert np.all(rows[:,7]>=0)
        assert len(np.unique(rows[:,2:4],axis=0))==len(rows)
        sig[d,:len(rows)]=rows
    test=verify_prefix(events,tape,x)
    meta=dict(title="比巴卜作手 · 首板、助攻与多头均线",patterns=PATTERNS,rules=RULES,
        columns=COLS,period=[str(dates[offset].date()),str(dates[-1].date())],
        rank="同一根已收线的全体新事件从 0 排序。没有日终重排或事后截断。",
        approximation="主板行业替代真实题材，日线价格与五分钟量价无法核验封单及真实成交。"
            "前一交易日 ST 和行业标签可见，新的风险警示若未提前披露到数据中，可能漏排。",
        thresholds=[
            "昨天首板且盘中有换手，行业含自身至少两只涨停，十日涨幅低于30%。"
            "开涨0至7.5%，收涨至少3%，站上开盘和均价，近两根低点不低于昨收99%，"
            "收盘从下方穿越前十分钟最高，量不低于此前最多四根均量。",
            "甲开盘至信号一直一字，乙开涨至少2%且非涨停开盘并在当前封板。"
            "丙为本组可选股中昨额前三，收于昨收、开盘及成交均价上方，涨幅至多7%。",
            "昨日五日线高于十日线，十日线高于向上的二十日线，五日均额至少3亿元。"
            "前一根最低触及或穿过昨日五日线，本根收盘站上五日线、当日均价及前一根最高价。"],
        volume="第11列量比为本根成交量除以前五根可用均量，开盘不足五根时用已有根数。",
        prefix=test,sessions=len(n),daysWithEvents=int(np.count_nonzero(n)),
        events=int(n.sum()),maximumPerDay=int(n.max()),
        counts=[int(np.sum(sig[:,:,3]==m)) for m in (1,2,3)])
    OUT.mkdir(parents=True,exist_ok=True)
    np.savez(OUT/"events.npz",sig=sig,n=n)
    (OUT/"meta.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(sig.shape,meta["counts"],meta["daysWithEvents"],test,flush=True)


if __name__=="__main__":
    build()
