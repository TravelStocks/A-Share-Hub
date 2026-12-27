"""Paired replay of the R7 opening universe with one historical sector repair.

Reuses only the three documented R7 predicate functions. The unmodified replay
must reproduce every R7 stock and pattern before the counterfactual is accepted.
No simulated account or new scores are produced. Original arrays are read-only.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent
sys.path.insert(0,str(WORK/"round3"))
sys.path.insert(0,str(WORK/"round7"))
import market as M
import moon, bibabu, laiqu
import numpy as np
import pandas as pd

NAMES = ("moon","bibabu","laiqu")
TARGET = M.codes.get_loc("302132")
SOURCE = "300114"
FIRST = int(M.dates.searchsorted("2024-01-02"))
MISSING = ("001381","688827")


def day(t):
    return str(M.dates[t].date())


def load():
    with np.load(M.path/"daily.npz") as data:
        x = {k:data[k] for k in ("cl","vol","st","amt","fac","groups")}
    with np.load(M.path/"features.npz") as data:
        x.update({k:data[k] for k in ("growth","ma5","ref","up","down","high5",
                                       "hit","lmt","change","env")})
    return x


def active(x,t,adjusted):
    """R7 yesterday universe except the sector requirement."""
    value = x["amt"][t-5:t]/1.e8
    adv = value.mean(0,dtype="d").astype("f")
    valid = ((x["st"][t-1] == 0) & (x["cl"][t-1] >= 2.) & (value[-1] >= .4)
             & (adv >= .5) & (x["vol"][t-21:t] > 0.).all(0)
             & np.isfinite(adjusted[-1]/adjusted[0]))
    return valid,adv


def replay(x,t,g,prior,bar,history):
    """Rebuild all Shanghai/Shenzhen predicates from the completed opening bar."""
    y = t-1
    adj = (x["cl"][t-21:t]*x["fac"][t-21:t]).astype("f")
    valid,avg5 = active(x,t,adj)
    r5 = adj[-1]/adj[-6]-1.
    ref,up,dn = (x[key][t] for key in ("ref","up","down"))
    op,hi,lo,close = bar[:,:4].astype(float).T/100.
    vol,cash = bar[:,4].astype(float),bar[:,5]/1.e6
    rv = vol/np.maximum(100.,history.mean(0))
    vw = np.clip(cash*1.e8/np.maximum(vol,1.),np.minimum(lo,op),np.maximum(hi,op))
    move,ret = close/op-1.,close/ref-1.
    broad = (g>0)&(x["st"][y]==0)
    ok = broad & (ref>0) & (close>0) & (abs(ret)<=.21)
    def sums(values,mask):
        return np.bincount(g[mask],values[mask],minlength=int(g.max())+1)[g]
    def other(values):
        return sums(values,ok)-values.astype(float)
    old_members = broad & np.isfinite(r5)
    lead = (r5-sums(r5,old_members)/np.maximum(1.,sums(old_members,old_members))).astype("f")
    count = other(ok)
    market = ret[ok].mean()
    breadth = (ok&(ret>.0001)).sum()/(ok&(abs(ret)>.0001)).sum()
    yret = x["change"][y]
    before = (x["st"][y-1]==0)&(prior>0)&(abs(yret)<=.21)
    previous = (before&(yret>.0001)).sum()/(before&(abs(yret)>.0001)).sum()
    tradable = (valid & ok & (x["st"][t]==0) & (x["fac"][t]==x["fac"][y])
                & (op>0) & (op>=dn-.001) & (op<=up+.001) & (count>=4) & (cash>=.12)
                & (vol>0) & (close>=2) & (close>dn+.005) & (close<up-.005)
                & (abs(move)<.25) & (vw>0))
    safe = np.maximum(1.,count)
    fields = dict(k=0,main=~x["growth"],high=hi,low=lo,last=close,prev=op,ref=ref,up=up,
                  op=op,gap=op/ref-1,ret=ret,move=move,speed=move,prevVW=op,priorHigh=op,
                  priorLow=op,last3High=op,barOpen=op,barLow=lo,barHigh=hi,barCash=cash,
                  cash=cash,rv=rv,pulse=rv,vwap=vw,away=close/vw-1,bounce=close/lo-1,
                  fade=close/hi-1,high10=hi,market=market,lead=lead,sectorN=count,
                  sectorR=other(ret)/safe-market,sectorBreadth=other(ret>.0001)/safe,
                  strong=other(ret>=.02),boards=other(close>=up-.001),adv5=avg5,
                  r5=r5,r10=adj[-1]/adj[-11]-1.,r20=adj[-1]/adj[0]-1.,prior=yret,
                  limit=x["lmt"][y],first=x["lmt"][y]&~x["lmt"][y-1],
                  ma5=x["ma5"][y],ma20=adj[-20:].mean(0,dtype="d").astype("f")/x["fac"][y],
                  high5=x["high5"][y],sealed5=x["lmt"][t-5:t].sum(0),hit5=x["hit"][t-5:t].sum(0))
    out = []
    for m,rules in enumerate((moon,bibabu,laiqu)):
        mask,_ = rules.scan(fields)
        mask &= tradable & (True if m==0 else fields["main"])
        out.append(np.sum(mask * np.array([1,2,4,8])[:,None],axis=0))
    env = [float(breadth),float(market),float(breadth-previous)]
    gates = np.array([breadth>=.55 and market<.0125, breadth>=.55 and market<.02,
                      breadth>=.45 and x["env"][y,1]>0, breadth>=.60 and market<.0125])
    return (np.stack(out),env,gates,bool(valid[TARGET]),bool(tradable[TARGET]),
            fields["sectorR"],fields["strong"])


def fillable(x,t,j,first,next_bar):
    """Post-signal feasibility only. An isolated 50% order from 100,000 yuan."""
    o,h,l,c,v,a = map(int,next_bar[j])
    base = first[j,3]/100.
    if v<=0 or not x["down"][t,j]+.001<o/100.<x["up"][t,j]-.001:
        return False
    wanted = int(min(50000./(base*1.01*1.00131),first[j,4]*.01)/100)*100
    qty = min(wanted,v//10000*100)
    return bool(abs(o/100./base-1.)<=.01000001 and qty>=(200 if M.codes[j].startswith("68") else 100))


def run():
    x = load()
    records = pd.read_csv(M.SOURCE/"raw/all-industry.csv",dtype=str,keep_default_na=False)
    raw = records.pivot(index="date",columns="stock_code",values="industry")
    raw.index = pd.DatetimeIndex(raw.index)
    # An explicit removal is an empty string, not a missing record to forward-fill.
    old = raw[SOURCE].reindex(raw.index.union(M.dates)).sort_index().ffill().reindex(M.dates)
    industry = pd.factorize(records.industry,sort=True)[1]
    group = industry.get_loc("S6505")+1
    assigned = x["groups"][:,TARGET].copy()
    repair = (assigned==0)&(old.to_numpy()=="S6505")
    assigned[repair] = group
    last_fix = int(np.flatnonzero(repair)[-1])
    assert day(last_fix)=="2024-08-21" and assigned[last_fix+1]==group
    assert (x["groups"][:,M.codes.get_loc(SOURCE)]==0).all()
    # The day after the last affected signal can still change prior breadth.
    stop = last_fix+3
    universe = np.memmap(WORK/"round7/build/ids.i32",mode="r",dtype="i4").reshape(-1,4)
    opening = universe[universe[:,1]==0]
    env = np.load(WORK/"round7/build/state.npz")["env"][:,0]
    data = np.empty((stop-FIRST+20,M.N,2,6),dtype="i4")
    for a in range(FIRST-20,stop,16):
        b = min(a+16,stop)
        data[a-FIRST+20:b-FIRST+20] = M.loadbars("r")[a-M.offset:b-M.offset,:,:2,:]
    totals = {key:dict(base=0,corrected=0,added=0,removed=0,maskChanges=0,
                       addedPrimary=0,addedClimate0=0,addedTradable=0,newSignalDays=0,
                       lostSignalDays=0,peerRows=0) for key in NAMES}
    res = dict(currentCode="302132",historicalCode=SOURCE,sector="S6505",
               membershipLast=day(last_fix),signalFirst=day(FIRST),signalLast=day(last_fix+1),
               baselineDays=stop-FIRST,missingActive=0,tradableBeforeShape=0,
               envChanged=0,climateChanges=[0]*4,models=totals,changes=[],gates=[])
    for t in range(FIRST,stop):
        d = t-M.offset
        a = t-FIRST+20
        first = data[a,:,0]
        hist = data[a-20:a,:,0,4]
        g,prior = x["groups"][t-1],x["groups"][t-2]
        before,e0,c0,_,_,strength0,strong0 = replay(x,t,g,prior,first,hist)
        left,right = opening[:,0].searchsorted([d,d+1])
        expected = opening[left:right]
        mask = before[0]+16*before[1]+256*before[2]
        np.testing.assert_array_equal(np.flatnonzero(mask),expected[:,2],err_msg=day(t))
        np.testing.assert_array_equal(mask[expected[:,2]],expected[:,3],err_msg=day(t))
        np.testing.assert_allclose(e0,env[d,:3],atol=1e-10,rtol=0,err_msg=day(t))
        corrected,preceding = g.copy(),prior.copy()
        corrected[TARGET] = assigned[t-1]
        preceding[TARGET] = assigned[t-2]
        after,e1,c1,active_y,valid,strength1,strong1 = replay(x,t,corrected,preceding,first,hist)
        res["missingActive"] += int(active_y and repair[t-1])
        res["tradableBeforeShape"] += int(valid and repair[t-1])
        res["envChanged"] += int(e0!=e1)
        if (c0!=c1).any():
            res["gates"].append(dict(date=day(t),before=c0.tolist(),after=c1.tolist()))
            for n in np.flatnonzero(c0!=c1):
                res["climateChanges"][n] += 1
        for m,key in enumerate(NAMES):
            old_flags,new_flags = before[m],after[m]
            stats = totals[key]
            new = (old_flags==0)&(new_flags>0)
            stats["base"] += int((old_flags>0).sum())
            stats["corrected"] += int((new_flags>0).sum())
            stats["added"] += int(new.sum())
            stats["removed"] += int(((old_flags>0)&(new_flags==0)).sum())
            stats["addedPrimary"] += int((((old_flags&1)==0)&((new_flags&1)>0)).sum())
            stats["addedClimate0"] += int(new.sum())*int(c1[0])
            stats["maskChanges"] += int((old_flags!=new_flags).sum())
            stats["peerRows"] += int(((g==group)&(old_flags>0)&repair[t-1]).sum())
            had = bool(c0[0] and (old_flags&1).any())
            has = bool(c1[0] and (new_flags&1).any())
            stats["newSignalDays"] += int(has and not had)
            stats["lostSignalDays"] += int(had and not has)
            for j in np.flatnonzero(old_flags!=new_flags):
                ok = fillable(x,t,j,first,data[a,:,1])
                stats["addedTradable"] += int(new[j] and ok)
                res["changes"].append(dict(date=day(t),model=key,code=str(M.codes[j]),
                                           before=int(old_flags[j]),after=int(new_flags[j]),
                                           sector=industry[corrected[j]-1],
                                           sectorExcess=[float(strength0[j]) if g[j] else None,
                                                         float(strength1[j])],
                                           strongPeers=[int(strong0[j]) if g[j] else None,int(strong1[j])],
                                           gates=c1.tolist(),nextBar=ok))
    res["unknown"] = {}
    for code in MISSING:
        j = M.codes.get_loc(code)
        assert code not in raw.columns
        missing = []
        for t in range(FIRST,len(M.dates)):
            a = x["amt"][t-5:t,j]/1.e8
            if (x["groups"][t-1,j]==0 and x["st"][t-1,j]==0 and x["cl"][t-1,j]>=2
                and a[-1]>=.4 and a.mean()>=.5 and (x["vol"][t-21:t,j]>0).all()):
                missing.append(day(t))
        res["unknown"][code] = dict(eligibleDays=len(missing),first=missing[0],last=missing[-1])
    res["industryThrough"] = records.date.max()
    res["notes"] = [
        "仅在前一交易日旧代码有 S6505 且新代码无行业时，补入该行业。首次行情日另向前取 20 日首根量。原始文件未变。",
        "基准与修正各跑全市场三组四形态。最后多核对一日的昨日广度，故基准天数比修复天数多一。",
        "形态位 1、2、4、8 分别对应各系统第 1 至第 4 种形态。市场门槛顺序同 R11 的四档。",
        "sectorExcess 和 strongPeers 分别为剔除本股后的同行均涨减市场均涨（小数）、同行上涨至少 2% 的股票数，先列原值再列修正值。",
        "addedTradable 仅检验候选下一根开价带、交易限制和 10 万元账户半仓下的容量。未重训排序，不能推断真实买入或盈亏。",
        "newSignalDays 只计首选形态通过第 0 档市场门槛的净新增日期。2026 年两只新股缺申万二级历史，未使用其他分类回填。"
    ]
    return res


if __name__ == "__main__":
    with np.errstate(invalid="ignore",divide="ignore"):
        result = run()
    payload = json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    (ROOT/"release/coverage.json").write_text(payload+"\n",encoding="utf-8")
    print(payload)
