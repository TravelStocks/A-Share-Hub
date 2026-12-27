"""Paired R18 clean replays with the same 09:35 selections and confirmation events.

Use the existing STOCKDATA and run python -B check/same19.py in round19.
The published R18 path is an audit reference, never a filter based on fills.
"""
import os
import sys
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent / "round18"
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(HERE/"build/numba-same")
os.environ["NUMBA_NUM_THREADS"] = "2"
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name] = "1"
sys.path.insert(0,str(ROOT))
import sim18 as sim
import numpy as np


BUY = {"original": None, "1415": 38, "1445": 44}
SELL = {"original": None, "open": 0, "1430": 2}
CASES = {name:sim.scenarios[name] for name in ("normal","buy","sell","both","reset")}
TAGS = ("joint","roll")
Q = sim.start
END = sim.T
CLOCK = tuple(f"{v//60:02}:{v%60:02}" for v in (*range(570,690,5),*range(780,900,5)))
assert CLOCK[39]=="14:15" and CLOCK[45]=="14:45" and CLOCK[42]=="14:30"
assert CASES == dict(normal=0,buy=10,sell=11,both=3,reset=12)
assert sim.defenses[0,:2].tolist()==[1,0] and sim.defenses[2,:2].tolist()==[1,42]


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def compare(numeric, published, tol=1.e-10):
    a,b=np.asarray(numeric,dtype=float),np.asarray(published,dtype=float)
    assert a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all()
    np.testing.assert_allclose(a,b,atol=tol,rtol=0.)
    return float(np.max(np.abs(a-b),initial=0.))


def schedule(pack,context,book):
    """Rebuild selection and confirmation from the calendar, not daily fills."""
    market,win,climate,_=context
    ids,original=market[0],market[12]
    quarters=pack["quarters"]
    assert len(quarters)==12
    for q,l,h in zip(quarters,sim.qs[4:-1],sim.qs[5:],strict=True):
        assert q["start"]==sim.date(l) and q["end"]==sim.date(h-1)
    plan=sim.path([q["plan"] for q in quarters])
    plan[:Q]=0
    _,_,source,picks=sim.prep(Q,END,plan,win,climate)
    confirmed=np.full(END,-1,"i")
    lookup={}
    for d,row in enumerate(book["daily"],Q):
        i=picks[0,d]
        code=""
        if i>=0:
            assert ids[i,0]==d and ids[i,1]==0
            code=str(sim.codes[ids[i,2]])
            confirmed[d]=original[market[11][i],source[0,d,1]]
            assert -1<=confirmed[d]<=6
        if confirmed[d]>=0:
            stamp=CLOCK[confirmed[d]+1]
            lookup[stamp]=lookup.get(stamp,0)+1
        else:
            stamp=""
        assert (row[6],row[7])==(code,stamp),(d,code,stamp,row[6:8])
    n=int((picks[0,Q:]>=0).sum())
    assert n==pack["signals"] and sum(lookup.values())==int((confirmed>=0).sum())
    return plan,picks,confirmed,dict(picks=n,confirmed=sum(lookup.values()),
                                    skippedWithoutBuy=n-sum(lookup.values()),
                                    confirmationTimes=dict(sorted(lookup.items())))


def compare_control(replay,pack,book,stats,cases):
    """Check full equity path, fills and all R18 statistics including delayed runs."""
    errors=[]
    for name,result in [("normal",stats),*cases.items()]:
        expected=pack["stats"] if name=="normal" else pack["scenario"][name]
        assert result.keys()==expected.keys()
        errors.append(compare([result[k] for k in expected],list(expected.values()),1e-8))
    weekly=compare(np.column_stack(replay[1:3]),pack["weekly"])
    day=compare(replay[3][:,:2],[r[:2] for r in book["daily"]],5.1e-6)
    compare(replay[3][:,2:6],[r[2:6] for r in book["daily"]])
    qty=[]
    value=[]
    for a,b in zip(replay[4],book["orders"],strict=True):
        d,k,j,side=map(int,a[:4])
        assert [d-Q,k,str(sim.codes[j]),side]==b[:4]
        qty.append(a[4:9])
        value.append(b[4:9])
    return dict(statsMaxAbs=max(errors),weeklyMaxAbs=weekly,dailyBalanceMaxAbs=day,
                orders=len(qty),fillMaxAbs=compare(qty,value,1e-8))


def replay_one(settings,picks,confirmed,context,buy,sell,pack,book):
    market,win,climate,_=context
    # Change only the sale policy index, preserving quarterly exposure,
    # the number of slots and the lock threshold for the active calendar day.
    plan=settings.copy()
    if SELL[sell] is not None:
        plan[Q:,5]=SELL[sell]
    cfg,protect,source,selected=sim.prep(Q,END,plan,win,climate)
    np.testing.assert_array_equal(selected,picks)
    np.testing.assert_array_equal(cfg[Q:][:,[5,6,1]],settings[Q:,6:9])
    market=list(market)
    old=market[12]
    bar=BUY[buy]
    # Delay the timestamp of existing confirmations only. The execution
    # engine uses the completed bar at this time for price and volume.
    if bar is not None:
        market[12]=np.where(old>=0,bar,-1).astype(old.dtype)
        assert np.array_equal(old>=0,market[12]>=0)
    expected=np.where(confirmed<0,-1,(confirmed if bar is None else bar)+1)
    all_stats={}
    for name,kind in CASES.items():
        run=sim.run(Q,END,cfg,protect,kind,True,source,selected,*market)
        v=sim.describe(run[0])
        all_stats[name]=v
        live=run[3]
        lag=int(name in ("buy","both","reset"))
        np.testing.assert_array_equal(live[:,6],picks[0,Q:])
        np.testing.assert_array_equal(live[:,7],np.where(expected[Q:]<0,-1,expected[Q:]+lag))
        fills=run[4][run[4][:,3]==0]
        assert len(fills)==v["count"]+v["open"]==np.sum(live[:,5]==1)
        for event in fills:
            d,k,j=map(int,event[:3])
            assert expected[d]>=1 and k==expected[d]+lag
            assert j==market[0][picks[0,d],2]
            # Delayed orders retain the previous reference unless reset
            # explicitly refreshes it from the last completed bar.
            ref=k-1 if name=="reset" else expected[d]-1
            sig=market[1][d,j,ref]
            assert ref<k and ref>=confirmed[d] and event[4]<=sig[4]*.01+1.e-6
            assert abs(market[1][d,j,k,0]/sig[3]-1.)<=.01000001
        assert len(run[1])==len(run[2])==v["weeks"]==156
        compare([np.mean(run[1]),np.mean(run[2]),np.min(run[2]),np.prod(1.+run[1])-1],
                [v["ret"],v["dd"],v["worst"],v["total"]])
        if name=="normal":
            normal=run
    stats=all_stats.pop("normal")
    minimum=min(s["ret"] for s in (stats,*all_stats.values()))
    worst=min(s["dd"] for s in (stats,*all_stats.values()))
    outcome=dict(buy=buy,sell=sell,stats=stats,scenario=all_stats,minimum=minimum,worstMean=worst,
                 weekly=np.column_stack(normal[1:3]).tolist(),entries=stats["count"]+stats["open"])
    if buy==sell=="original":
        outcome["control"]=compare_control(normal,pack,book,stats,all_stats)
        compare([minimum,worst],[pack["minimum"],pack["worstMean"]])
        assert outcome["entries"]==pack["entries"]
    return outcome


def run_account(report,who,tag,context):
    book=load(ROOT/"release"/f"{who}-{tag}.json")["clean"]
    pack=report["models"][who]["accounts"][tag]["clean"]
    plan,picks,confirmed,out=schedule(pack,context,book)
    out["variants"]=[]
    for buy in BUY:
        for sell in SELL:
            a=replay_one(plan,picks,confirmed,context,buy,sell,pack,book)
            out["variants"].append(a)
            print(who,tag,buy,sell,a["entries"],"weekly %, dd %, min %",
                  *[round(100*v,4) for v in (a["stats"]["ret"],a["stats"]["dd"],a["minimum"])],flush=True)
    assert len(out["variants"])==9
    return out


def main():
    report=load(ROOT/"release/report.json")
    dates=report["days"]
    assert dates==[sim.date(t) for t in range(Q,END)] and len(dates)==723
    out=dict(start=dates[0],end=dates[-1],days=len(dates),weeks=156,initial=100000,
             source="../round18/release",version="clean",tags={k:report["modes"][k] for k in TAGS},
             buys={"original":"原买点","1415":"延至 14:15","1445":"延至 14:45"},
             sells={"original":"原卖出方案","open":"次日开盘","1430":"次日 14:30"},
             cases={"normal":"基准","buy":"买晚五分钟","sell":"卖晚五分钟",
                    "both":"双侧晚五分钟","reset":"双侧晚五分钟，买入前刷新参照"},
             fields=dict(picks="09:35 首选天数",confirmed="原买点出现天数",confirmationTimes="原确认收线时刻和天数",
                         entries="基准实际开仓次数，含未平仓",stats="基准统计，沿用第十八轮字段",
                         scenario="四种延迟情境统计",minimum="五种情境最低周均收益",worstMean="五种情境最差周均回撤",
                         weekly="基准 156 周，每行依次为周净收益、周内最深回撤，均为小数。首周从 2024-01-01 开始，整周休市计零。",
                         control="与第十八轮完整修正版对照的最大绝对偏差，逐日净值与现金输出保留五位小数。"),
             notes=[
                 "从第十八轮的完整修正版逐季计划重建每日首选与买点，保留确认后原本可能因费用、价带、暂停、占用或限量而没有买入的日期。无确认时三种入场均跳过。下午不重新择股。",
                 "14:15 和 14:45 是委托所在五分钟区间的起点，用刚结束一根的收盘和成交量重算下单依据。买入延迟情境继续沿用该参照，刷新情境改取延后委托前一根。成交按该区间均价与成交量限制重算。",
                 "保留各季仓位预算、最大持仓数、周回撤停开阈值与执行费用。原卖出方案按真实模拟入场后的走势重新触发。固定次日开盘或 14:30 替换整个卖出方案，不叠加原来的提前止盈止损。无法卖出时顺延。",
                 "每项从十万元重新撮合，实际持股和现金随路径变化。原首选相同不保证买入相同。两套逐季计划均来自同一历史研究，方案间不独立，此处未进行再选参。"
             ],models={})
    controls=[]
    for m,who in enumerate(sim.names):
        context=sim.data("clean",m)
        accounts=out["models"].setdefault(who,dict(accounts={}))["accounts"]
        for tag in TAGS:
            a=run_account(report,who,tag,context)
            accounts[tag]=a
            controls.append(a["variants"][0]["control"])
        del context
    assert len(controls)==6
    out["audit"]=dict(controls=len(controls),paths=len(controls)*9*len(CASES),
                      orders=sum(z["orders"] for z in controls),
                      **{k:max(z[k] for z in controls) for k in controls[0] if k!="orders"})
    print(out["audit"],flush=True)
    (HERE/"release/same.json").write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,
                                                    separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
