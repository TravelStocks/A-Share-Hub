"""First observed leader: four fixed same-security timings and four predeclared exits.

Run from round21 with STOCKDATA set: python -B check/same21.py.
Uses clean R18 observations and R16 execution. Never reads labels, predictions,
or the winner of another run to construct signals.
"""
from pathlib import Path
import csv
import json
import os
import sys

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "release"
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(HERE/"build/numba-same21")
for key in ("NUMBA_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(HERE))
import numpy as np
import base21 as base
from base19 import basic
sys.path.insert(0, str(HERE.parent/"round16"))
from engine16 import run, describe, scenarios, states

L, T = base.start, base.T
IDS, CLOCK = base.ids, base.clock
TIMES = base.times
CASH = np.load(base.work/"cash.npy", mmap_mode="r")
BUY = dict(now="立即尝试", next="下个时点", again="后续首次", pull="回落再起")
SELL = ["次日开盘", "次日 14:30", "第 2 日 14:30", "第 4 日 14:30"]
EXIT = (0, 42, 90, 186)
CASES = dict(normal="常规", buy="买晚五分钟", sell="卖晚五分钟", both="双侧晚五分钟",
             reset="双侧晚五分钟，买入前刷新参照")
assert [scenarios[k] for k in CASES] == [0, 10, 11, 3, 12]
assert len(IDS) == len(CASH) and T-L == 723 and len(CLOCK)==12
assert np.all(np.diff(IDS[:,0]*12+IDS[:,1])>=0)
DATES = [base.date(d) for d in range(T)]
STOCK = [str(c) for c in base.codes]
NAMES = basic.stock_name.astype(str).tolist()
HEADER = "买入规则 卖出规则 成交日期 时段 证券代码 证券名称 操作 委托股数 成交股数 成交均价 费用含滑点 剩余现金 开仓日期 首选收线 首选序号 买入信号收线 信号序号 原定卖出 持仓位".split()


def environment():
    tape, fac, lots, close, up, down = base.info19()
    ratio = np.ones_like(fac, dtype="f8")
    ratio[1:] = fac[1:]/fac[:-1]
    week = (((base.ds-base.ds[0]).days.to_numpy()+base.ds[0].day_of_week)//7).astype("i8")
    policies = np.array([[1,k,k,0] for k in EXIT],"i")
    cfg = np.array([[0,2,-1,-1,0,45,300]],"i")
    protect = np.array([[0,0,0,0,0,1,0,0]],"i")
    args = (IDS,tape,ratio,lots,close,up,down,week,np.ones(1),
            np.zeros(len(IDS),"i1"),policies,np.arange(len(IDS),dtype="i4"),
            CLOCK[IDS[:,1],None].astype("i1"),np.array([.01]),
            np.zeros((T,base.N),"i2"),np.zeros(T))
    return cfg,protect,args


def decisions(m, tape):
    """Scan increasing observation clocks. No lookahead for either winner or wait."""
    picks = np.full((4,T),-1,"i")
    hist = [np.zeros(12,"i") for _ in BUY]
    edges = np.searchsorted(IDS[:,0]*12+IDS[:,1],np.arange(L*12,T*12+1))
    # The four style scores are mutually comparable only within this specified
    # baseline. Missing style bits must never compete for highest score.
    flags = (IDS[:,3]>>(4*m))&15
    good = (flags>0)&(CASH>=800.)
    raw = base.form[:,4*m:4*m+4]
    for b in range(4):
        assert np.array_equal(np.isfinite(raw[:,b]),(flags&(1<<b))!=0)
    best = np.fmax.reduce(raw,axis=1)
    ties = checks = 0
    for d in range(L,T):
        anchor = j = trough = cursor = -1
        for u in range(12):
            w = (d-L)*12+u
            a,b = edges[w:w+2]
            k = int(CLOCK[u])
            if anchor >= 0:
                # Count only completed, positive-volume closes strictly between
                # the original signal and this clock. A single bar cannot do both.
                while cursor<k:
                    bar = tape[d,j,cursor]
                    if bar[4]>0 and bar[3]>0:
                        trough = min(trough,int(bar[3]))
                    cursor += 1
            if b<=a:
                continue
            ix = a+np.flatnonzero(good[a:b])
            if not len(ix):
                continue
            if anchor<0:
                rank = best[ix]
                i = int(ix[rank.argmax()])
                ties += int((rank==best[i]).sum()>1)
                anchor,j = u,int(IDS[i,2])
                first = int(tape[d,j,k,3])
                assert first>0 and tape[d,j,k,4]>0
                trough,cursor = first,k+1
                picks[0,d] = i
            else:
                same = ix[IDS[ix,2]==j]
                if not len(same):
                    continue
                assert len(same)==1
                i = int(same[0])
                if u==anchor+1:
                    picks[1,d] = i
                if picks[2,d]<0:
                    picks[2,d] = i
                current = int(tape[d,j,k,3])
                if picks[3,d]<0 and 100*trough<=99*first and 1000*current>=1005*trough:
                    picks[3,d] = i
            assert tape[d,j,k,5]/100. == CASH[i] and CASH[i]>=800.

        # Independent check: reconstruct the eligible first block and the
        # complete set of recurrences, then compare all earliest firing times.
        a,b = edges[(d-L)*12],edges[(d-L+1)*12]
        ix = a+np.flatnonzero(good[a:b])
        if not len(ix):
            assert np.all(picks[:,d]<0)
            continue
        first_set = ix[IDS[ix,1]==IDS[ix[0],1]]
        ranks = np.nanmax(raw[first_set],axis=1)
        idx = first_set[np.flatnonzero(ranks==max(ranks))[0]]
        _,u,j,_ = IDS[idx]
        later = ix[(IDS[ix,2]==j)&(IDS[ix,1]>u)]
        test = [idx,-1,-1,-1]
        if len(later):
            test[2] = later[0]
            if IDS[later[0],1]==u+1:
                test[1] = later[0]
            for i in later:
                s,t = int(CLOCK[u]),int(CLOCK[IDS[i,1]])
                bars = tape[d,j,s+1:t]
                closes = bars[(bars[:,4]>0)&(bars[:,3]>0),3]
                if len(closes) and int(closes.min())<=int(tape[d,j,s,3])*.99+1.e-8 and (
                        int(tape[d,j,t,3])+1.e-8>=int(closes.min())*1.005):
                    test[3] = i
                    break
        assert np.array_equal(test,picks[:,d])
        checks += 1
        for r,i in enumerate(test):
            if i>=0:
                hist[r][IDS[i,1]] += 1
    counts = {name:dict(zip(TIMES,h.tolist())) for name,h in zip(BUY,hist)}
    return picks,dict(picks=checks,tied=ties,bySlot=counts,variants=[])


def reconcile(result, args, selected, h, case):
    """Check attempt and execution timing, capacity, fees, T+1 and account totals."""
    stats,wr,dd,daily,orders = result
    s = describe(stats)
    tape,ratio,lots = args[1:4]
    lag = int(case in ("buy","both","reset"))
    sell_lag = int(case in ("sell","both","reset"))
    expect = selected[L:]
    assert np.array_equal(daily[:,6],expect)
    assert np.array_equal(daily[:,7],np.where(expect<0,-1,CLOCK[IDS[expect,1]]+1+lag))
    assert len(wr)==len(dd)==s["weeks"]==156
    np.testing.assert_allclose([wr.mean(),dd.mean(),dd.min(),np.prod(1+wr)-1],
                               [s["ret"],s["dd"],s["worst"],s["total"]],rtol=0,atol=1e-10)
    trades = {}
    cash = 100000.
    slots = {}
    for row in orders:
        d,k,j,side = map(int,row[:4])
        want,n,px,fee,after = row[4:9]
        why,owner,planned,z = map(int,row[9:13])
        assert owner>=L and d>=owner and planned==(owner+1)*48+EXIT[h]
        assert selected[owner]>=0 and j==IDS[selected[owner],2] and 0<=k<48
        bar = tape[d,j,k]
        assert n>0 and n<=want+1.e-6 and n<=.01*bar[4]+1.e-6
        price = np.clip(bar[5]*100./bar[4],bar[2]/100.,bar[1]/100.)
        assert abs(px-price)<1.e-8
        val = px*n
        assert abs(fee-max(5.,val*.0003)-val*(.00151 if side else .00101))<1.e-8
        if side==0:
            u = IDS[selected[d],1]
            ref = k-1 if case=="reset" else int(CLOCK[u])
            assert d==owner and k==CLOCK[u]+1+lag and ref<k
            assert abs(bar[0]/tape[d,j,ref,3]-1.)<=.01000001
            assert want<=tape[d,j,ref,4]*.01+1.e-6 and n%100==0 and n>=lots[j]
            assert z not in slots and len(slots)<2 and d not in trades and row[15]==.45
            assert why==0 and daily[d-L,5]==1 and all(trades[t]["j"]!=j for t in slots.values())
            trades[d] = dict(j=j,price=px,value=val,net=-val-fee,closed=False,qty=n,last=d)
            slots[z] = d
            cash -= val+fee
        else:
            assert d>owner and d*48+k>=planned+sell_lag and slots[z]==owner
            p = trades[owner]
            p["qty"] *= ratio[p["last"]+1:d+1,j].prod()
            assert abs(want-p["qty"])<1.e-6
            p["last"] = d
            p["qty"] -= n
            p["net"] += val-fee
            cash += val-fee
            if why==2:
                assert abs(p["qty"])<1.e-6
                p["closed"] = True
                del slots[z]
            else:
                assert why==1 and p["qty"]>0
        assert abs(cash-after)<1.e-6 and cash>=-1.e-7
    for z,day in slots.items():
        p = trades[day]
        j,n,value = daily[-1,11+z*3:14+z*3]
        assert p["j"]==j and abs(p["qty"]*ratio[p["last"]+1:,int(j)].prod()-n)<1.e-6
        p["net"] += value
    assert len(trades)==s["count"]+s["open"]==np.sum(daily[:,5]==1)
    assert len(slots)==s["open"] and abs(cash-daily[-1,1])<1.e-6
    assert abs(sum(p["net"] for p in trades.values())-100000*s["total"])<1.e-6
    return s,trades


def paired(original, waited, selected):
    common = sorted(original.keys() & waited.keys())
    match = [t for t in common if original[t]["closed"] and waited[t]["closed"]]
    earlier = original.keys()-waited.keys()
    later = waited.keys()-original.keys()
    assert all(original[t]["j"]==waited[t]["j"] for t in common)
    def rate(a):
        return sum(a[t]["net"]/a[t]["value"] for t in match)/len(match) if match else None
    a,b = rate(original),rate(waited)
    now_only = sum(original[t]["net"] for t in earlier)
    wait_only = sum(waited[t]["net"] for t in later)
    common_delta = sum(waited[t]["net"]-original[t]["net"] for t in common)
    return dict(common=len(common),closed=len(match),nowOnly=len(earlier),waitOnly=len(later),
                nowRet=a,waitRet=b,delta=b-a if match else None,
                price=sum(waited[t]["price"]/original[t]["price"]-1. for t in common)/len(common)
                      if common else None,
                missed=sum(int(selected[t]<0) for t in earlier),nowOnlyNet=now_only,waitOnlyNet=wait_only,
                commonDeltaNet=common_delta,netDelta=common_delta+wait_only-now_only)


def save_orders(writer, buy, h, picks, selected, orders):
    for d,k,j,_,want,n,px,fee,cash,why,owner,planned,z,*_ in orders:
        d,k,j,owner,z = map(int,(d,k,j,owner,z))
        i,t = int(picks[0,d if why==0 else owner]),int(selected[owner])
        date,bar = divmod(int(planned),48)
        deadline = DATES[date]+" "+base.stamp(bar) if date<T else "样本期后"
        writer.writerow([BUY[buy],SELL[h],DATES[d],base.stamp(k),STOCK[j],NAMES[j],
                         ["买入","分批卖","清仓"][int(why)],want,n,px,fee,cash,DATES[owner],
                         TIMES[IDS[i,1]],i,TIMES[IDS[t,1]],t,deadline,z+1])


def compare(m, cfg, protect, args):
    name = base.names[m]
    picks,item = decisions(m,args[1])
    item["file"] = f"{name}-same.csv"
    source = np.zeros((1,T,5),"i")
    now = {}
    legs = 0
    with (OUT/item["file"]).open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        for b,buy in enumerate(BUY):
            selected = picks[b]
            signals = int((selected>=0).sum())
            assert signals==sum(item["bySlot"][buy].values())
            for h in range(4):
                source[0,:,3] = h
                v = dict(buy=buy,sell=h,signals=signals,absent=item["picks"]-signals,scenario={})
                for case in CASES:
                    sim = run(L,T,cfg,protect,scenarios[case],True,source,picks[b:b+1],*args)
                    s,trades = reconcile(sim,args,selected,h,case)
                    legs += len(sim[4])
                    if case!="normal":
                        v["scenario"][case] = s
                        continue
                    if buy=="now":
                        now[h] = trades
                    pair = paired(now[h],trades,selected)
                    assert abs(pair["netDelta"]-sum(t["net"] for t in trades.values())+
                               sum(t["net"] for t in now[h].values()))<1.e-6
                    counts = np.bincount(sim[3][:,5].astype("i"),minlength=len(states))
                    assert int(counts[0])==T-L-signals
                    v.update(stats=s,entries=len(trades),pair=pair,status=counts.tolist(),
                             weekly=np.column_stack(sim[1:3]).tolist())
                    save_orders(writer,buy,h,picks,selected,sim[4])
                all_s = [v["stats"],*v["scenario"].values()]
                v.update(minimum=min(s["ret"] for s in all_s),worstMean=min(s["dd"] for s in all_s))
                item["variants"].append(v)
                print(name,buy,h,signals,v["entries"],*[round(100*x,4) for x in (
                    v["stats"]["ret"],v["stats"]["dd"],v["minimum"])],flush=True)
    return item,legs


def main():
    OUT.mkdir(exist_ok=True)
    context = environment()
    out = dict(start=DATES[L],end=DATES[-1],days=T-L,weeks=156,initial=100000,budget=.45,pause=.03,
               capacity=2,buys=BUY,sells=SELL,cases=CASES,states=states,times=TIMES,models={})
    n = 0
    for m,name in enumerate(base.names):
        out["models"][name],legs = compare(m,*context)
        n += legs
    out.update(audit=dict(paths=len(base.names)*len(BUY)*len(SELL)*len(CASES),fills=n,
                          signalDays=T-L,matched=True),
        fields=dict(picks="有首选的交易日数",bySlot="各入场规则的信号收线时刻和日数",tied="最高分并列日数",
            signals="出现该入场信号的日数，包含账户受限未成交的记录",absent="有首选但等不到该信号的日数",
            entries="常规开仓笔数，含期末未平",status="常规情境每日状态计数，顺序见 states，零号含没有首选和等候缺席",
            stats="常规账户统计，比例为小数",scenario="其余四种执行情境",minimum="五种情境中最低周均收益",
            worstMean="五种情境中最深的周平均回撤",weekly="常规账户的周净收益与周内最大回撤，含整周休市",
            pair="同一卖期、常规情境与立即尝试配对。common 为同日同股实际开仓数，closed 为均平仓数。nowOnly 和 waitOnly 分别为仅立即、仅本规则买入数，missed 为仅立即中本规则未等到信号数。",
            pairedRates="nowRet 和 waitRet 为双方均平仓交易的平均每笔净损益除以该笔买入金额，delta 为等待减立即。price 为共同实际买入逐笔成交价之比减一的均值，负值表示等到更低买价。",
            pairedYuan="commonDeltaNet 为共同入场的净损益差，waitOnlyNet 和 nowOnlyNet 为各自独有交易的净损益，均为元，含费用及期末未平市值。netDelta 为三者按共同差额加等待独有减立即独有的账户净差。"),
        notes=[
          "每日在十二个固定时点中首次出现本系统形态且该根成交额至少 800 万元时，锁定当时形态原分最高的一只。多形态取最高分，同分取原表靠前行。当天不再改选，每组最多尝试一次。",
          "立即尝试在首选收线后下单。下个时点只检查紧邻的下一个观察时点。后续首次允许等到当日任一更晚观察时点首次达标。两种等待均要求同股再次满足本系统任一形态及单根成交额门槛，无需再次排名第一。",
          "回落再起要求首选后至少一根已完成且有成交的五分钟收盘较首选收线下跌至少 1%，随后在首次重新达标且较中间最低收盘反弹至少 0.5% 的观察时点尝试。当天未达条件则跳过。",
          "信号形成后最早下一根成交，限开价偏离参照收盘 1% 以内，按五分钟成交均价撮合并受成交量 1% 约束。十万元起步，每笔预算 45%，最多两只，周内回撤触及 3% 后至周末禁开仓。原仓继续执行既定卖出，受阻时顺延。",
          "四种等待方式和四个固定卖期完整列出，未按结果挑选。主比较使用全部 156 周独立账户，含等候缺席、仓满、停开及未成交。共同交易为事后交集，仅用于解释差异，不能据此筛选入场或推断未来表现。"
        ])
    encoded = json.dumps(out,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf8")
    assert len(encoded)<2_000_000
    (OUT/"same.json").write_bytes(encoded)
    print(out["audit"],"bytes",len(encoded),flush=True)


if __name__=="__main__":
    main()
