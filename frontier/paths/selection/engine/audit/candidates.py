"""Verify the 09:35 books and quarterly training counts without models or return labels."""
import sys
from pathlib import Path
import json
import hashlib
from collections import defaultdict
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0,str(ROOT.parent/"round3"))
import market as M

B7 = ROOT.parent/"round7/build"
B8 = ROOT.parent/"round8/build"
B9 = ROOT/"build"
DATES = [str(t.date()) for t in M.dates[M.offset:]]
T = len(DATES)
QTR = sorted({i for i,t in enumerate(DATES) if t>="2023" and
              (int(t[5:7])-1)//3!=(int(DATES[i-1][5:7])-1)//3}) + [T]
MODELS = ("base","capital","peer","both","style","rank")
OWNERS = ("moon","bibabu","laiqu")


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def check(ok, message):
    if not ok:
        raise ValueError(str(message))


def load():
    all_ids = np.memmap(B7/"ids.i32",mode="r",dtype="i4").reshape(-1,4)
    rows = np.flatnonzero(all_ids[:,1]==0)
    ids = all_ids[rows]
    d,_,j,_ = ids.T
    check(np.all((d[1:]>d[:-1])|((d[1:]==d[:-1])&(j[1:]>j[:-1]))),"event order")
    orig = read(B7/"names.json")["features"]
    raw = np.memmap(B7/"input.f32",mode="r",dtype="f4").reshape(len(all_ids),len(orig))[rows]
    amt = np.exp(raw[:,orig.index("amt")])
    first = M.loadbars("r")[d,j,0,5]
    check(np.allclose(amt,first/1.e6,rtol=1.e-6),"log amount")
    edge = np.flatnonzero((amt>=.30)!=(first>=300000))
    check(np.all(d[edge]<QTR[0]),"live 30m amount threshold")
    r8 = np.flatnonzero(np.isin(all_ids[:,1],[0,2,11]))
    pos = np.searchsorted(r8,rows)
    old = np.load(B8/"predictions.npy",mmap_mode="r")[pos].astype("d")
    with np.load(B8/"memory.npz") as f:
        check(np.array_equal(f["rows"],r8),"R8 rows")
        memory, memory_names = f["x"][pos],f["names"].tolist()
    pieces = [raw,memory]
    base_names = orig+memory_names
    extension = {}
    for model in ("capital","peer"):
        with np.load(B9/(model+".npz")) as a:
            check(np.array_equal(a["rows"],rows),model+" rows")
            names,values = a["names"].tolist(),a["x"]
            pieces.append(values)
            extension[model] = names
            if model=="capital":
                cap = values[:,names.index("capPct")]
                check(np.array_equal(raw[:,orig.index("turn")],values[:,names.index("turnPrev")],
                                     equal_nan=True),"turnPrev duplicate")
    labels = base_names+extension["capital"]+extension["peer"]
    fingerprint = defaultdict(list)
    constant = []
    for name,values in zip(labels,np.column_stack(pieces).T):
        nonmissing = values[np.isfinite(values)]
        if len(nonmissing)==len(values) and nonmissing.min()==nonmissing.max():
            constant.append(name)
        canonical = np.where(np.isnan(values),np.nan,np.where(values==0,0.,values))
        fingerprint[hashlib.sha256(canonical.tobytes()).digest()].append(name)
    columns = dict(count=len(labels),equalValues=[v for v in fingerprint.values() if len(v)>1],
                   preLiveThresholdRounding=[dict(row=int(rows[t]),day=DATES[d[t]],code=str(M.codes[j[t]]),
                       amountYi=float(first[t]/1.e6),recoveredYi=float(amt[t])) for t in edge],
                   distinctValues=len(fingerprint),constant=constant,
                   note="合并模型保留全部输入列。turnPrev 与 turn 的值及缺失位置逐行相同。其余逐列相同或常数仅指 09:35 样本。")
    check(len(labels)==146,columns)
    with np.load(B7/"state.npz") as state:
        env = state["env"][:,0]
        state_counts = state["count"][:,0]
    for bit in range(12):
        check(np.array_equal(np.bincount(d,weights=(ids[:,3]>>bit)&1,minlength=T),
                             state_counts[:,bit]),("shape",bit))
    scores,logs = [],{}
    for model in MODELS:
        meta = read(B9/(model+"-train.json"))
        expected = base_names if model=="base" else base_names+extension[model] if model in extension else labels
        check(meta["features"]==expected,(model,"feature order"))
        check(meta["candidates"]==len(rows) and len(meta["scope"])==16,(model,"sizes"))
        z = np.load(B9/(model+"-scores.npy"),mmap_mode='r')
        check(z.shape==(len(rows),3),model)
        for m in range(3):
            live = d>=QTR[0]
            if model=="style":
                live &= (ids[:,3]&(15<<(4*m)))!=0
            check(np.array_equal(live,np.isfinite(z[:,m])),(model,m,"score coverage"))
        scores.append(z)
        logs[model] = meta
    return ids,rows,old,np.stack(scores,axis=2),cap,first,env,columns,logs


def ranks(values):
    # Exact tie midpoint from the first and last insertion positions.
    r = np.empty_like(values)
    for j,a in enumerate(values.T):
        keys = np.sort(-a)
        r[:,j] = (np.searchsorted(keys,-a)+np.searchsorted(keys,-a,side="right")+1)*.5
    percentile = 1.-(r-1.)/len(values)
    blend = percentile[:,1:].mean(axis=1)
    return np.column_stack((values,blend,(blend+percentile[:,0])/2)),(r[:,1:]<=((len(values)+4)//5)).sum(1)


def books(ids,rows,old,new,cap,cash,environment):
    first = QTR[0]
    day = ids[:,0]
    edge = np.searchsorted(day,np.arange(T+1))
    result = {}
    for m,key in enumerate(OWNERS):
        previous = old[:,1] if m==1 else np.max(old[:,:4]/[1.,1.35,2.,3.5],axis=1)
        allscores = np.column_stack((previous,new[:,m]))
        chosen = np.load(B9/(key+"-chosen.npy"),mmap_mode="r")
        counts = np.load(B9/(key+"-count.npy"),mmap_mode="r")
        check(chosen.shape==(720,T) and counts.shape==(2,5,T),key)
        reconstructed = np.full_like(chosen,-1,subok=False)
        sizes = np.zeros_like(counts,subok=False)
        for d in range(first,T):
            breadth,avg,gain,index = environment[d,:4]
            gates = np.flatnonzero([breadth>=0,breadth>=.45,breadth>=.55 and avg<.0125,
                breadth>=.60 and avg<.0175,breadth>=.50 and gain>=.05,
                index>0 and breadth>=.45,breadth>=.55,breadth>=.55 and avg<.02])
            lo,hi = edge[d:d+2]
            for family,bits in enumerate([1,15]):
                ix = lo+np.flatnonzero(ids[lo:hi,3]&(bits<<(4*m)))
                if not len(ix):
                    continue
                check(np.isfinite(allscores[ix]).all(),(key,d,"unscored"))
                value,votes = ranks(allscores[ix])
                filters = [np.ones(len(ix),bool),cap[ix]<.5,cap[ix]>=.5,votes>=3,cash[ix]>=300000]
                for f,mask in enumerate(filters):
                    accepted = np.flatnonzero(mask)
                    sizes[family,f,d] = len(accepted)
                    if not len(accepted):
                        continue
                    # Stable ordering retains the earlier original symbol for exact ties.
                    order = np.argsort(-value[accepted],axis=0,kind="stable")[0]
                    winners = rows[ix[accepted[order]]]
                    template = family*360+40*np.arange(9)[:,None]+5*gates+f
                    reconstructed[template,d] = winners[:,None]
        mismatch = np.argwhere(reconstructed!=chosen)
        bad_size = np.argwhere(sizes!=counts)
        live = reconstructed[:,first:].reshape(2,9,8,5,T-first)>=0
        result[key] = dict(templates=720,checked=720*(T-first),countChecks=10*(T-first),
            discrepancies=len(mismatch),countDiscrepancies=len(bad_size),
            firstDifferences=mismatch[:5].tolist(),firstBadCounts=bad_size[:5].tolist(),
            nonempty=int(live.sum()),byFamily=live.sum(axis=(1,2,3,4)).tolist(),
            byRank=live.sum(axis=(0,2,3,4)).tolist(),byGate=live.sum(axis=(0,1,3,4)).tolist(),
            byFilter=live.sum(axis=(0,1,2,4)).tolist())
        print(key,result[key]["nonempty"],len(mismatch),len(bad_size),flush=True)
    return result


def eligibility(ids):
    """Historical completion only. No returns, targets, future-price labels or outputs.

    An unfilled buy has no shares left. Of the four sale schedules, the latest
    one is the only binding test: every earlier schedule can only reduce the
    balance, and a sale subject to a volume cap preserves this ordering.
    """
    tape = M.loadbars("r")
    with np.load(M.path/"features.npz") as f:
        lower,upper = f["down"][M.offset:],f["up"][M.offset:]
    with np.load(M.path/"daily.npz") as f:
        fac = f["fac"][M.offset:]
    lots = np.where(np.asarray(M.codes.str.startswith("68")),200,100)
    day,_,j,_ = ids.T
    complete = day+7<T
    for lag in (0,1):
        take = np.flatnonzero(complete)
        d,s = day[take],j[take]
        base = tape[d,s,0,3]/100.
        opening = tape[d,s,1+lag,0]/100.
        available = np.minimum(tape[d,s,0,4],tape[d,s,1+lag,4])*.01
        qty = np.floor(np.minimum(70000./(base*1.01*1.00131),available)/100)*100
        bought = (qty>=lots[s]) & (opening>lower[d,s]+.001) & (opening<upper[d,s]-.001)
        bought &= abs(opening/base-1)<=.01000001
        take,qty = take[bought],qty[bought]
        for bar in range(186+lag,7*48):
            if not len(take):
                break
            d,s = day[take],j[take]
            active = d+1+bar//48
            if bar==186+lag:
                qty *= fac[active,s]/fac[d,s]
            elif bar%48==0:
                qty *= fac[active,s]/fac[active-1,s]
            volume = tape[active,s,bar%48,4]
            allowed = tape[active,s,bar%48,0]/100.>lower[active,s]+.001
            capacity = np.where(allowed,volume,0)
            left = qty>capacity*.01
            qty = (qty-(capacity//10000)*100)[left]
            take = take[left]
        complete[take] = False
    return complete


def windows(ids,logs):
    check(len(QTR)==17,QTR)
    d,_,_,flags = ids.T
    mature = eligibility(ids)
    report = []
    for q,(start,end) in enumerate(zip(QTR,QTR[1:])):
        # Only use a completion when its last possible observation precedes the live quarter.
        eligible = (d>=start-500)&(d+7<start)
        train = eligible&mature
        actual = d[train]
        base = dict(start=DATES[start],end=DATES[end-1],firstTrain=DATES[actual.min()],
                    lastTrain=DATES[actual.max()],lastLabel=DATES[actual.max()+7],
                    scored=int(((d>=start)&(d<end)).sum()))
        style = [int((train&((flags&(15<<(4*m)))!=0)).sum()) for m in range(3)]
        check(base["lastLabel"]<base["start"],base)
        for model,log in logs.items():
            check(log["complete"]==int(mature.sum()),(model,"complete",log["complete"],mature.sum()))
            expected = dict(base,n=style if model=="style" else [int(train.sum())])
            recorded = log["scope"][q]
            check(recorded==expected,(model,q,expected,recorded))
        report.append(dict(base,train=int(train.sum()),byStyle=style,
                           excluded=int((eligible&~mature).sum())))
    return report,int(mature.sum())


def main():
    ids,rows,old,new,cap,cash,env,columns,logs = load()
    results = books(ids,rows,old,new,cap,cash,env)
    training,complete = windows(ids,logs)
    ok = not any(r['discrepancies'] or r['countDiscrepancies'] for r in results.values())
    out = dict(passed=ok,first=DATES[QTR[0]],last=DATES[-1],days=T-QTR[0],
        candidates=len(rows),complete=complete,scored=int((ids[:,0]>=QTR[0]).sum()),
        templatesPerStyle=720,chosenComparisons=2160*(T-QTR[0]),countComparisons=30*(T-QTR[0]),
        models=list(MODELS),results=results,columns=columns,quarters=training,
        note="按首根行情成交额、历史市值分位及存档打分独立复算所有模板。训练资格仅由历史成交量、涨跌停及七日清仓期限核对。未读取收益标签，未重训模型。")
    (ROOT/"release/candidates.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(out['chosenComparisons'],out['countComparisons'],out['scored'],complete,columns,ok)
    check(ok,"selection mismatch")


if __name__=="__main__":
    main()
