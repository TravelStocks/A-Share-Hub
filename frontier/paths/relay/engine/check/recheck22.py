"""Read-only independent reconstruction of R22 event screens.

Run with python -B check/recheck22.py, STOCKDATA set as for base21.
No imports from capture22, no labels, forecasts, positions or future bars.
"""
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
for v in ("NUMBA_NUM_THREADS","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[v] = "1"
sys.path.insert(0,str(ROOT.parent/"round21"))
from base21 import T, N, cache, date, offset, ds, codes
import numpy as np

CLOCK = [0,1,2,3,5,8,11,17,22,29,38,44]
INTRA = "ret gap move vwap fade bounce speed change pos pulse cash bar vol dd hold low openBoard break3 industry broad strong vwPeers touches premium limits lockedPremium peersUp distHigh peers trough".split()
HIST = "yRet yGap yBody yVwap yAmount adv expansion r3 r5 r10 r20 risk lead yTurn yHit yLock count5 count10 streak failed5 yPeers groupSize growth slot".split()
SEED = 220022
BUILD = ROOT/"build"


def check(actual, expected, labels, context, errors):
    if len(expected)==0:
        return
    expected = expected.astype(np.float32)
    assert actual.shape==expected.shape
    delta = np.abs(expected.astype(float)-actual)
    mismatch = ~np.isclose(actual,expected,rtol=1.e-6,atol=2.e-8,equal_nan=True)
    if mismatch.any():
        i,j = np.argwhere(mismatch)[0]
        raise ValueError((context, "row", int(i), labels[j], "actual", actual[i,j],
                          "expected", expected[i,j], "count", int(mismatch.sum())))
    for label,val in zip(labels,np.nan_to_num(delta,nan=0.).max(0)):
        errors[label] = max(errors.get(label,0.),float(val))


def panel():
    # Inputs for each event are sliced through the previous session in prior().
    with np.load(cache/"daily.npz") as a:
        panel = {key:a[key] for key in ("hi","cl","lo","op","vol","amt","groups","st","fac")}
    with np.load(ROOT.parent/"round5/floatdata/float.npz") as f:
        panel["turn"] = f["turnover"]
    # Independently reconstruct reference prices, including suspension gaps.
    cl,fac = panel["cl"],panel["fac"]
    ref = np.full(cl.shape,np.nan)
    last = np.full(N,np.nan,dtype="f4")
    for d in range(len(cl)):
        ref[d] = np.floor(last.astype(float)/fac[d]*100+.50001)/100
        active = np.isfinite(cl[d])
        last[active] = (cl[d]*fac[d])[active]
    panel["ref"] = ref
    return panel


def prior(arr, i):
    # Yesterday's data, plus the effective ST status and ex-date factor.
    h = {k:v[i-21:i] for k,v in arr.items()}
    g = h["groups"][-1]
    growth = np.asarray(codes.str.startswith(("30","68")))
    width = np.where(growth,20,10)
    quote = np.rint(h["cl"][-1].astype(float)*100.)
    active = ((h["st"][-1]==0)&(arr["st"][i]==0)&(g>0)&(arr["fac"][i]==h["fac"][-1])
              &(quote>0)&np.isfinite(quote))
    hi = np.floor((quote*(100+width)+50)/100)
    lo = np.floor((quote*(100-width)+50)/100)
    yesterday_cap = np.floor((np.rint(h["ref"]*100)*(100+width)+50)/100)
    touches = (h["st"]==0)&(np.rint(h["hi"].astype(float)*100)>=yesterday_cap)
    closed = (h["st"]==0)&(np.rint(h["cl"].astype(float)*100)>=yesterday_cap)
    touched, sealed = touches[-1], closed[-1]
    money = h["amt"][-1]/1e8
    liquidity = h["amt"][-5:].mean(0)/1e8
    ready = active & (money>=.4)&(liquidity>=.5)&(quote>=200)&(h["vol"]>0).all(0)
    prices = h["cl"]*h["fac"]
    five = prices[-1]/prices[-6]-1.
    universe = np.isfinite(five)&(g>0)&(h["st"][-1]==0)
    count = np.bincount(g[universe],minlength=g.max()+1)[g]
    peers = np.bincount(g[sealed],minlength=g.max()+1)[g]-sealed
    lead = five-np.bincount(g[universe],weights=five[universe],minlength=g.max()+1)[g]/np.maximum(1,count)
    # Sort the two highest-volume candidates separately for each industry.
    pool = ready&touched
    other = np.flatnonzero(ready&~growth&~touched&(lead>0)&(liquidity>=1)&(peers>0))
    for industry in np.unique(g[other]):
        names = other[g[other]==industry]
        best = sorted(names,key=lambda j:(-float(liquidity[j]),j))[:2]
        pool[best] = True
    category = np.full(N,4,dtype="i4")
    category[touched] = 3
    category[sealed] = 1
    category[sealed&closed[-2]] = 2
    return dict(h=h,g=g,ref=quote,hi=hi,lo=lo,active=active,pool=pool,cat=category,
                touched=touched,sealed=sealed,touches=touches,closed=closed,
                money=money,liquidity=liquidity,prices=prices,lead=lead,
                count=count,peers=peers,growth=growth)


def history(p, js, slots):
    h = p["h"]
    cl,op,amt,vol = (h[k][-1,js] for k in ("cl","op","amt","vol"))
    vwap = np.clip(amt/vol,h["lo"][-1,js],h["hi"][-1,js])
    ret = h["cl"][-20:,js]/h["ref"][-20:,js]-1
    cum = p["prices"][:,js]
    closed = p["closed"][-10:,js]
    streak = np.zeros(len(js),int)
    for row in closed:
        streak = np.where(row,streak+1,0)
    return np.column_stack([ret[-1],op/h["ref"][-1,js]-1,cl/op-1,cl/vwap-1,
        p["money"][js],p["liquidity"][js],p["money"][js]/p["liquidity"][js],
        *[cum[-1]/cum[-1-k]-1 for k in (3,5,10,20)],ret.std(0),p["lead"][js],
        h["turn"][-1,js],p["touched"][js],p["sealed"][js],closed[-5:].sum(0),
        closed.sum(0),streak,(p["touches"][-5:,js]&~closed[-5:]).sum(0),p["peers"][js],
        p["count"][js],p["growth"][js],slots])


def intraday(p, prefix):
    """Only a detached, truncated tape is accessible. Rebuild whole cross section."""
    k = prefix.shape[1]-1
    g,quote = p["g"],p["ref"]
    op,hi,lo,cl,vol,amt = prefix.transpose(2,0,1)
    good = p["active"] & ((lo>0)&(amt>0)&(vol>0)&(hi>=np.maximum(op,cl))&
         (lo<=np.minimum(op,cl))&(hi<=p["hi"][:,None])&(lo>=p["lo"][:,None])).all(1)
    n = np.bincount(g[good],minlength=g.max()+1)[g]-1
    c = cl[:,-1].astype(float)
    cash = amt.sum(1)
    eligible = good&p["pool"]&(n>=4)&(amt[:,-1]>=30000)&(cash>=120000)&(c>=200)&(c>p["lo"])&(c<p["hi"])
    js = np.flatnonzero(eligible)
    high = np.maximum.accumulate(hi,axis=1)
    low = np.minimum.accumulate(lo,axis=1)
    vwap = np.clip(np.cumsum(amt,axis=1)*10000./np.cumsum(vol,axis=1),low,high)
    ret = c/quote-1
    above = cl>=vwap
    # Recompute each peer group directly, excluding the target from every denominator.
    sector = np.empty((len(js),9))
    for i,j in enumerate(js):
        others = (g==g[j])&good
        others[j] = False
        hit,locked = others&p["touched"],others&p["sealed"]
        sector[i] = [ret[others].mean(),np.mean(c[others]*10000>quote[others]*10001),
                     (100*c[others]>=102*quote[others]).sum(),above[others,-1].mean(),
                     hit.sum(),ret[hit].mean() if hit.any() else 0.,
                     locked.sum(),ret[locked].mean() if locked.any() else 0.,
                     (c[others]==p["hi"][others]).sum()]
    c = c[js]
    initial = op[js,0]
    ref_volume = p["h"]["vol"][-1,js]
    recent = vol[js,max(k-5,0):k].mean(1) if k else ref_volume.astype(float)/48
    resistance = hi[js,max(k-3,0):k].max(1) if k else initial
    return js,np.column_stack([ret[js],initial/quote[js]-1,c/initial-1,c/vwap[js,-1]-1,
        c/high[js,-1]-1,c/low[js,-1]-1,c/(cl[js,k-3] if k>=3 else initial)-1,c/op[js,-1]-1,
        (c-lo[js,-1])/np.maximum(1,hi[js,-1]-lo[js,-1]),vol[js,-1]/np.maximum(1.,recent),
        cash[js]/1e6,amt[js,-1]/1e6,vol[js].sum(1)/np.maximum(1.,ref_volume),
        (cl[js]/high[js]-1).min(1),above[js].mean(1),low[js,-1]<=quote[js],
        high[js,-1]==p["hi"][js],c/resistance-1,sector,
        c/np.rint(100*p["h"]["hi"][-1,js].astype(float))-1,n[js],low[js,-1]/quote[js]-1])


def run():
    z = np.memmap(BUILD/"id.i32","i4","r").reshape(-1,4)
    x = np.memmap(BUILD/"base.f32","f4","r").reshape(len(z),54)
    key = (z[:,0]*12+z[:,1])*N+z[:,2]
    assert np.all(np.diff(key)>0) and np.all((z[:,0]>=21)&(z[:,0]<T))
    assert np.all((z[:,1]>=0)&(z[:,1]<12)&(z[:,2]>=0)&(z[:,2]<N)&(z[:,3]>=1)&(z[:,3]<=4))
    years = ds.year.to_numpy()
    rng = np.random.default_rng(SEED)
    sample = {int(z[0,0]),int(z[-1,0]),*(np.flatnonzero(years[1:]!=years[:-1])+1)}
    for y in np.unique(years):
        for category in range(1,5):
            have = np.unique(z[(years[z[:,0]]==y)&(z[:,3]==category),0])
            sample.update(map(int,rng.choice(have,3,replace=False)))
    panel_data = panel()
    errors = {}
    by_year = {}
    signals = dict(flip=0,pullback=0,surge=0,lowAtReference=0,flat=0)
    stride = N*48*6*4
    for d in range(21,T):
        p = prior(panel_data,offset+d)
        l,r = np.searchsorted(z[:,0],[d,d+1])
        slots,js,cat = z[l:r,1:].T
        assert p["pool"][js].all(), (d,"prior pool")
        np.testing.assert_array_equal(cat,p["cat"][js])
        check(x[l:r,30:],history(p,js,slots),HIST,date(d),errors)
        a = x[l:r]
        np.testing.assert_array_equal(a[:,15],a[:,29]<=0)
        for j in (0,1,25,27,29):
            assert not ((np.abs(a[:,j])<1e-10)&(a[:,j]!=0)).any(),(d,j,"sub-cent noise")
        if d not in sample:
            continue
        annual = by_year.setdefault(str(years[d]),np.zeros(4,int))
        annual += np.bincount(cat,minlength=5)[1:]
        raw = np.memmap(cache/"bars-all.i32","i4","r",offset=d*stride,shape=(N,48,6))
        for u,k in enumerate(CLOCK):
            j,expected = intraday(p,raw[:,:k+1].copy())
            mask = slots==u
            np.testing.assert_array_equal(j,js[mask],err_msg=f"{date(d)} {u} pool")
            actual = a[mask,:30]
            check(actual,expected,INTRA,(date(d),u),errors)
            def flags(v):
                green = (v[:,7]>0)&(v[:,3]>=0)
                return dict(flip=green&(v[:,0]>0)&(v[:,15]>0),
                            pullback=green&(v[:,4]<=-.01)&(v[:,5]>=.005),
                            surge=green&(v[:,17]>0),lowAtReference=v[:,29]==0,flat=v[:,0]==0)
            ref = flags(expected.astype("f4"))
            for field,flag in flags(actual).items():
                np.testing.assert_array_equal(flag,ref[field])
                signals[field] += int(flag.sum())
        del raw
    assert len(errors)==54 and all((row>0).all() for row in by_year.values())
    total = int(sum(v.sum() for v in by_year.values()))
    summary = dict(seed=SEED,rows=len(z),historyFields=24,intradayFields=30,
                   categories=["昨日首板","昨日连板","昨日触及未封","主板行业补充"],
                   counts=np.bincount(z[:,3])[1:].tolist(),sampleDays=len(sample),
                   sampleDates=[date(d) for d in sorted(sample)],snapshots=len(sample)*12,
                   sampledRows=total,byYear={k:v.tolist() for k,v in by_year.items()},
                   clocks=CLOCK,signals=signals,maxAbs=errors,failures=0,
                   notes=["全表检查时间顺序与唯一性、事件类别、昨日条件、同行补充名单和 24 列历史特征。换手率对照上一轮已建矩阵，未复查该矩阵源数据。",
                          "每年四类各抽三个交易日，再加首末日和跨年边界。所选日依次截断到十二个收线时点，独立复算完整市场筛选和 30 列分时特征，逐行比对入选及遗漏，并检查翻红、回踩和突破条件。",
                          "日线历史止于前一日。仅使用当日生效的风险警示与因子变化排除条件。不能证明原始字段的历史发布时间或修订时间。金额与价格按源表量纲，浮点列相对容差 1e-6、绝对容差 2e-8。"])
    (ROOT/"release/recheck.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(len(z),len(sample),total,summary["byYear"],signals,max(errors.values()))


if __name__=="__main__":
    with np.errstate(invalid="ignore",divide="ignore"):
        run()
