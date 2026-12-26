"""Draw unfiltered candidate stocks first, then replay the complete frozen accounts."""
from pathlib import Path
import sys
import os
import hashlib
import json
from unittest.mock import patch

sys.dont_write_bytecode = True
os.environ.setdefault("NUMBA_NUM_THREADS", "4")
os.environ["OPENBLAS_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import numba

# Keep the upstream njit implementations intact, but do not write any cache files.
_njit = numba.njit
def uncached(*args, **kwargs):
    kwargs["cache"] = False
    return _njit(*args, **kwargs)

with patch.object(numba, "njit", uncached):
    import opening as R

PATHS = 4096
SEED = 931752
COMMON = (4,1)
Q = {"p025":.025, "p05":.05, "p25":.25, "p50":.50, "p75":.75, "p95":.95, "p975":.975}


def quantiles(values):
    return dict(zip(Q, np.quantile(values,list(Q.values())).tolist()))


def draw(m,ids,gate):
    # This function does not take prices, scores, fill information or outcome masks.
    pool = np.flatnonzero((ids[:,0]>=R.start) & (ids[:,1]==0) &
                          ((ids[:,3] & (1<<(4*m)))!=0) & gate[ids[:,0]])
    assert np.all(np.diff(ids[pool,0])>=0)
    edges = np.searchsorted(ids[pool,0], np.arange(R.T+1))
    counts = np.diff(edges)
    eligible = np.flatnonzero(counts)
    rng = np.random.Generator(np.random.PCG64([SEED,m]))
    picks = np.full((PATHS+1,R.T),-1,dtype=np.int32)
    for d in eligible:
        members = pool[edges[d]:edges[d+1]]
        assert len(members)==len(np.unique(ids[members,2]))
        picks[1:,d] = members[rng.integers(len(members),size=PATHS)]
    assert np.all((picks[1:]>=0)==(counts>0)[None,:])
    summary = dict(gateDays=int(gate[R.start:].sum()),days=len(eligible),events=len(pool),
                   soloDays=int(np.sum(counts==1)),choiceDays=int(np.sum(counts>=2)),
                   poolSize=quantiles(counts[eligible]),
                   poolHash=hashlib.sha256(pool.astype("<i4").tobytes()).hexdigest(),
                   drawHash=hashlib.sha256(picks[1:,R.start:].astype("<i4",copy=False).tobytes()).hexdigest())
    return picks,pool,edges,summary


def reference(m,ids,pool,edges,base,picks):
    # Independently recover the deterministic winner from old forecasts.
    ix,r,s = map(int,R.grid[base["index"]])
    rank = 1 if m==1 else 3
    assert R.entries[ix].tolist()==[0,0,rank,2]
    assert (r,s)==[(4,1),(4,3),(3,1)][m]
    where = np.flatnonzero(np.isin(ids[:,1],R.slots))
    local = np.searchsorted(where,pool)
    assert np.array_equal(where[local],pool)
    pred = np.load(R.build8/"predictions.npy",mmap_mode="r")[local].astype(float)
    assert np.isfinite(pred).all()
    score = pred[:,1] if rank==1 else (pred[:,:4]/R.scale).max(axis=1)
    for d in np.flatnonzero(np.diff(edges)):
        lo,hi = edges[d:d+2]
        picks[0,d] = pool[lo+np.argmax(score[lo:hi])]
    prior = np.load(R.build8/(R.names[m]+"-picks.npy"),mmap_mode="r")[ix]
    assert np.array_equal(picks[0,R.start:],prior[R.start:])
    return (r,s),rank


def compare(picks,inputs,r,s):
    # Candidate row 0 is the old ranker. Rows 1..PATHS are pre-drawn paths,
    # identical between the common and post-hoc policy runs.
    rules = np.empty((PATHS+1,3),dtype=np.int32)
    rules[:,0] = np.arange(PATHS+1)
    rules[:,1:] = r,s
    metrics = R.sweep(R.start,R.T,rules,0,(picks,*inputs))
    assert np.isfinite(metrics).all()
    assert np.all(metrics[:,0]==156) and np.max(metrics[:,16:18])<=.0100000001
    original = R.stats(metrics[0])
    random = metrics[1:]
    values = random[:,1]
    less = int(np.count_nonzero(values<original["ret"]))
    ties = int(np.count_nonzero(values==original["ret"]))
    return dict(r=r,sz=s,exit=R.sales[r],budget=float(R.sizes[s]),original=original,
                percentile=(less+.5*ties)/PATHS,less=less,ties=ties,greater=PATHS-less-ties,
                returns=values.tolist(),quantiles=quantiles(values),mean=float(values.mean()),
                sd=float(values.std()),positive=int(np.sum(values>0)),
                medianExcess=original["ret"]-float(np.median(values)),
                target=int(np.sum((values>=.018)&(random[:,2]>=-.04))),
                randomQuantiles={R.metrics[k]:quantiles(random[:,k]) for k in (2,3,4,5,6,9,11,12,18)})


def main():
    numba.set_num_threads(min(4,numba.config.NUMBA_NUM_THREADS))
    prior = R.get(R.lab.parent/"round8/release/pack.json")
    assert prior["days"]==[R.asday(d) for d in range(R.start,R.T)]
    report = dict(paths=PATHS,seed=SEED,rng="PCG64([seed,model_index])",numpy=np.__version__,
                  first=prior["days"][0],last=prior["days"][-1],days=R.T-R.start,weeks=156,
                  models={},method=[
                    "每个系统仅取09:35第一形态，市场上涨占比至少55%且均涨低于1.25%。先按日从原始合格证券均匀抽一只，保留未成交、持仓占用和周内暂停，不递补。",
                    "同一系统的两种预算及退出设置共用完全相同的随机选择。按预测择期时，每只抽到的股票仍使用其当时的退出预测。",
                    "每条路径独立按10万元起步，以156个自然周收益的算术平均比较。returns 按抽签序保留，percentile 为随机结果严格较低的占比加一半平手占比。",
                    "考察给定市场、形态和卖法下的股票排序作用。候选池与历史最优设置已在同一时期筛选，分位数不能作为独立样本显著性或未来胜率。"])
    ids = R.read()[0]
    env = np.load(R.out/"state.npz")["env"][:,0]
    gate = (env[:,0]>=.55)&(env[:,1]<.0125)
    assert int(R.clock[0])==0
    # Freeze all random books before loading the execution tape.
    frozen = [draw(m,ids,gate) for m in range(3)]
    inputs = R.market_inputs()
    assert np.array_equal(inputs[0],ids)
    for m,key in enumerate(R.names):
        picks,pool,edges,meta = frozen[m]
        base = prior["models"][key]["post"]["base"]
        rule,rank = reference(m,ids,pool,edges,base,picks)
        assert np.all((inputs[-1][pool]>=0)&(inputs[-1][pool]<4))
        common = compare(picks,inputs,*COMMON)
        post = common if rule==COMMON else compare(picks,inputs,*rule)
        expected = base["results"][0]
        assert set(expected)==set(post["original"])
        error = max(abs(post["original"][k]-v) for k,v in expected.items())
        assert error<1e-8, (key,error)
        report["models"][key] = dict(pool=meta,style=R.titles[4*m],rank=rank,
             postIndex=base["index"],postMaxError=error,common=common,post=post)
        for label,data in (("common",common),("post",post)):
            print(key,label,meta["days"],"ret",data["original"]["ret"],"median",data["quantiles"]["p50"],
                  "percentile",data["percentile"],"postError",error,flush=True)
    (R.release/"random.json").write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,separators=(",",":")),encoding="utf8")


if __name__=="__main__":
    main()
