"""R23 calibration on signals, before execution. Read-only except calibration.json.

Run python -B calibration23.py with STOCKDATA pointing to the trading calendar.
No model training or labels are used to choose or substitute signals.
"""
from pathlib import Path
import json
import os
import sys

sys.dont_write_bytecode = True
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent/"round22/build"
BUILT = ROOT/"build"
RELEASE = ROOT/"release"
GROUPS = ["all","moon","bibabu","laiqu"]
SLOTS = {"first":None,"09:35":0,"10:00":4,"14:45":11}
PROB = np.array([.05,.1,.2,.3])


def calendar():
    t = pd.read_parquet(Path(os.environ["STOCKDATA"])/"trade_calendar.parquet",
                        columns=["date","is_trading_day"],use_threads=False)
    dates = pd.DatetimeIndex(t.date[t.is_trading_day & t.date.between("2022-01-01","2026-12-25")])
    assert dates.is_unique and dates.is_monotonic_increasing and len(dates)==1207
    return dates


def verify_folds(dates,d,slot,g,carry):
    logged = json.loads((RELEASE/"folds.json").read_text(encoding="utf-8-sig"))
    edges = dates.searchsorted(pd.date_range("2023-01-01","2027-01-01",freq="QS"))
    assert len(logged)==len(edges)-1==16
    valid = np.isfinite(g)&np.isfinite(carry)
    assert not valid[d==len(dates)-1].any()
    folds = []
    for i,(lo,hi) in enumerate(zip(edges[:-1],edges[1:])):
        left = max(21,int(lo)-484)
        # For a candidate at t the opening on t+1 must precede the quarter.
        train = np.flatnonzero(valid & (d>=left) & (d<=lo-2))
        slots = np.unique(12*d[train]+slot[train])
        eligible = len(train)
        if eligible>180000:
            train = np.random.default_rng(i+2300).choice(train,180000,replace=False)
        first,last = int(d[train].min()),int(d[train].max())
        label = lambda t:str(dates[t].date())
        q = dict(first=label(first),last=label(last),mature=label(last+1),
                 start=label(lo),end=label(hi-1),rows=len(train),
                 testing=int(((d>=lo)&(d<hi)).sum()),slots=len(slots))
        assert q==logged[i], (i,q,logged[i])
        assert last+1<lo and slots.max()//12+1<lo
        folds.append(dict(**q,eligible=eligible))
    return edges,folds


def select(pool,d,slot,stock,key):
    if SLOTS[key] is None:
        # The pool is already in time order. Never scan forward for a valid target.
        _,pos = np.unique(stock[pool],return_index=True)
        chosen = pool[np.sort(pos)]
    else:
        chosen = pool[slot[pool]==SLOTS[key]]
    assert np.unique(stock[chosen]).size==len(chosen)
    assert (np.diff(d[chosen])>=0).all()
    return chosen


def ranks(v):
    return pd.Series(v).rank(method="average").to_numpy()


def same_time_rank(p,y,session):
    # Do not compare a morning signal for one name to afternoon signals for others.
    q = pd.DataFrame(dict(p=p,y=y)).groupby(session).rank(method="average").to_numpy()
    count = np.bincount(session)
    q = q-(count[session,None]+1)*.5
    a,b = q.T
    num = np.bincount(session,a*b)
    den = np.sqrt(np.bincount(session,a*a)*np.bincount(session,b*b))
    ok = (count>=5)&(den>0)
    return (float(np.mean(num[ok]/den[ok])) if ok.any() else None),int(ok.sum())


def baseline(chosen,d,g,edges):
    # Per-quarter probability from the same selection rule, frozen at quarter open.
    day = d[chosen]
    y = g[chosen]
    out = np.full(len(chosen),np.nan)
    rates = []
    for lo,hi in zip(edges[4:-1],edges[5:]):
        trained = (day>=max(21,lo-484))&(day+1<lo)&np.isfinite(y)
        assert trained.any() and day[trained].max()+1<lo
        rate = float(np.mean(y[trained]<=-.03))
        out[(day>=lo)&(day<hi)] = rate
        rates.append(dict(n=int(trained.sum()),rate=rate))
    assert np.isfinite(out[day>=edges[4]]).all()
    return out[day>=edges[4]],rates


def metrics(predicted,observed,sessions,prior=None):
    binary = prior is not None
    assert np.isfinite(predicted).all()
    # Cut points use only selected forecasts. No target-dependent migration
    # between bins. Quantile cutoffs are descriptive and never used to trade.
    thresholds = PROB if binary else np.quantile(predicted,[.2,.4,.6,.8])
    groups = np.searchsorted(thresholds,predicted,side="right")
    valid = np.isfinite(observed)
    p,y = predicted[valid],observed[valid]
    if binary:
        y = (y<=-.03).astype(np.float64)
    assert len(y)>0
    diff = p-y
    mse = float(np.mean(diff**2))
    bins = []
    for b in range(5):
        mask = groups[valid]==b
        n = int(mask.sum())
        row = dict(selected=int((groups==b).sum()),n=n,pred=None,actual=None,bias=None)
        if n:
            row.update(pred=float(p[mask].mean()),actual=float(y[mask].mean()),
                       bias=float(diff[mask].mean()))
        if binary:
            row.update(events=int(y[mask].sum()))
        bins.append(row)
    assert sum(b["n"] for b in bins)==len(y)
    assert sum(b["selected"] for b in bins)==len(observed)
    for field,sample in [("pred",p),("actual",y),("bias",diff)]:
        np.testing.assert_allclose(sum(b["n"]*b[field] for b in bins if b["n"])/len(y),
                                   sample.mean(),atol=1e-13,rtol=0)
    spread = bins[-1]["actual"]-bins[0]["actual"] if bins[0]["n"] and bins[-1]["n"] else None
    out = dict(n=len(y),missing=len(observed)-len(y),pred=float(p.mean()),actual=float(y.mean()),
               bias=float(diff.mean()),mae=float(np.mean(np.abs(diff))),rmse=float(np.sqrt(mse)),
               cuts=thresholds.tolist(),bins=bins,spread=spread)
    if binary:
        assert np.all((p>=0)&(p<=1)) and np.isin(y,[0,1]).all()
        positive = int(y.sum())
        negative = len(y)-positive
        assert positive*negative>0 and positive==sum(b["events"] for b in bins)
        auc = (ranks(p)[y==1].sum()-positive*(positive+1)/2)/(positive*negative)
        ref = float(y.mean()*(1-y.mean()))
        past = float(np.mean((prior[valid]-y)**2))
        out.update(events=positive,brier=mse,reference=ref,skill=1-mse/ref,
                   rollingReference=past,rollingSkill=1-mse/past,auc=float(auc),
                   ece=sum(abs(b["bias"])*b["n"] for b in bins if b["n"])/len(y))
        np.testing.assert_allclose(ref,np.mean((y-y.mean())**2),atol=1e-14)
        assert 0<=auc<=1 and out["ece"]+1e-12>=abs(out["bias"])
    else:
        corr,n = same_time_rank(p,y,sessions[valid])
        out.update(rankIC=float(np.corrcoef(ranks(p),ranks(y))[0,1]),
                   sameTimeRankIC=corr,sameTimeGroups=n)
    return out


def main():
    dates = calendar()
    z = np.memmap(OLD/"id.i32","i4","r").reshape(-1,4)
    d,slot,j,_ = z.T
    assert len(z)==1533750 and np.all((0<=slot)&(slot<12)) and np.all((0<=j)&(j<5570))
    key = d*12+slot
    stock = d*5570+j
    assert (np.diff(key*5570+j)>0).all()
    with np.load(BUILT/"gap.npz") as labels:
        g,carry = labels["g"],labels["carry"]
        first = np.flatnonzero(labels["first"])
    edges,folds = verify_folds(dates,d,slot,g,carry)
    cutoff = edges[4]
    assert str(dates[cutoff].date())=="2024-01-02" and len(dates)-cutoff==723
    with np.load(BUILT/"predict.npz") as fitted:
        mix,prob = fitted["mix"],fitted["prob"]
        linear,tree,base = fitted["linear"],fitted["tree"],fitted["base"]
    assert g.shape==carry.shape==prob.shape==(len(z),) and mix.shape==(len(z),2)
    ix = np.flatnonzero(d>=cutoff)
    np.testing.assert_array_equal(prob[ix],tree[ix,2])
    np.testing.assert_array_equal(mix[ix],.32*linear[ix]+.68*tree[ix,:2]+base[key[ix],:2])
    assert np.isfinite(mix[ix]).all() and np.all((prob[ix]>=0)&(prob[ix]<=1))
    del linear,tree,base
    mix,prob = mix.astype(float),prob.astype(float)
    models = {}
    sizes = {}
    for m,who in enumerate(GROUPS):
        if m==0:
            pool = np.arange(len(z))
        else:
            with np.load(OLD/f"policy{m-1}.npz") as prev:
                pool = prev["ix"]
            assert pool[0]>=0 and pool[-1]<len(z) and (np.diff(pool)>0).all()
        sizes[who] = int((d[pool]>=cutoff).sum())
        models[who] = {}
        for mode in SLOTS:
            chosen = select(pool,d,slot,stock,mode)
            if who=="all" and mode=="first":
                np.testing.assert_array_equal(chosen,first)
            prior,rates = baseline(chosen,d,g,edges)
            cases = chosen[d[chosen]>=cutoff]
            session = key[cases]
            item = dict(selected=len(cases),days=int(np.unique(d[cases]).size),
                        g=metrics(mix[cases,0],g[cases],session),
                        carry=metrics(mix[cases,1],carry[cases],session),
                        prob=metrics(prob[cases],g[cases],session,prior))
            item["prob"]["past"] = rates
            assert item["prob"]["n"]==item["g"]["n"]
            assert item["prob"]["events"]==int((g[cases]<=-.03).sum())
            models[who][mode] = item
        r = models[who]["first"]
        print(who,r["selected"],r["g"]["n"],"g,carry rank IC",r["g"]["rankIC"],r["carry"]["rankIC"],
              "actual,pred,Brier,skill,rolling skill,AUC",*[round(r["prob"][k],6) for k in
                 ("actual","pred","brier","skill","rollingSkill","auc")],flush=True)
    summary = json.loads((RELEASE/"gap.json").read_text(encoding="utf-8"))
    anchor = summary["since2024"]["0"]
    main = models["all"]["first"]
    assert (main["selected"],main["g"]["n"],main["prob"]["events"])==(
        anchor["stockDays"],anchor["valid"],anchor["drop3"])
    np.testing.assert_allclose([main["g"]["actual"],main["carry"]["actual"],main["prob"]["actual"]],
                               [anchor["gap"]["mean"],anchor["firstCarry"]["mean"],anchor["rate3"]],
                               rtol=0,atol=1e-13)
    meta = dict(start=str(dates[cutoff].date()),end=str(dates[-1].date()),slots=SLOTS,groups=GROUPS,
                cuts=PROB.tolist(),event=-.03,notes=[
        "按信号日统计，全部为第 22 轮原始候选，分系统取其各自候选池。各池可重叠，不能相加。主口径为各自每股日首次入池，另取三个固定时点。先确定候选再排除对应标签缺失，不递补。",
        "g 是当日收盘至次日首根开盘的复权毛回报，carry 是信号收价至当日收盘的毛回报。实际收益保留未截尾值。prob 预测 g 不高于 −3% 的概率，按可测股票日等权，偏差为预测减实际。原始数据口径见隔夜标签说明。",
        "收益按本组全部已选预测的五分位分箱，概率按 5%、10%、20%、30% 固定切分，分界值归入右组。区间由低到高，spread 为最后一组与第一组的实际均值差。分箱仅用于事后诊断。",
        "rankIC 是预测与实际收益的全样本秩相关。sameTimeRankIC 是同日同时点至少五只且两组秩均有变化的截面秩相关等权平均。概率 auc 为按平均秩处理并列的曲线下面积，ece 是各箱绝对偏差按有效数加权。",
        "Brier 为预测概率与结果之差的平方均值。reference 以整段实际发生率为常数，仅作事后对照。rollingReference 每季用该池该选择方式此前最多 484 个交易日、标签已在季前成熟的样本计算常数概率。两种 skill 均为一减模型 Brier 与相应基准之比，正值表示误差较小。",
        "独立复算训练日界、取样和预测合成，未重训模型。按季滚动的历史检验仍有样本选择和行情相关性，不能推断交易净收益或未来盈利。"
    ])
    checks = dict(folds=folds,quarters=len(folds),evaluationQuarters=len(folds)-4,
                  candidateRows=sizes,predictions=len(ix),errors=0)
    out = dict(meta=meta,checks=checks,models=models)
    (RELEASE/"calibration.json").write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,
                                            separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
