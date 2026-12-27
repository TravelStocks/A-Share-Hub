"""Run python -B touch22.py with STOCKDATA set as in base21.

All arrays are CLOSE-DATED. At date d use row d-1, guarding d=0.
No fabricated bars, cross-day backfill, or intrabar order assumptions.
"""
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(ROOT/"build/numba-touch")
for key in ("NUMBA_NUM_THREADS","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(ROOT.parent/"round21"))
from base21 import cache, codes, ds, date, T, N, offset, start, stamp
import numpy as np
from numba import njit


FIELDS = {
    "first": "最高价首次达到涨停价的五分钟柱号。未触及或不可用为 −1。",
    "firstSeal": "首次收在涨停价的五分钟柱号。未封或不可用为 −1。",
    "last": "最近一段连续收在涨停价的起始柱号，首次封住也算，后来打开不追溯删除。未封或不可用为 −1。",
    "locked": "收在涨停价的五分钟柱数。",
    "breaks": "前一柱收在涨停价、本柱收盘低于涨停价的相邻转换次数。",
    "opens": "前一柱收在涨停价、本柱最低价低于涨停价的次数，含柱内打开后收回，每柱最多一次。",
    "straight": "日线开高低收与全部五分钟柱的价格均为涨停价。",
    "hit": "可用且至少一根五分钟柱的最高价达到涨停价。",
    "lmt": "可用且最后一根五分钟柱收在涨停价。",
    "good": "满足日线、常规价带、分时连续性及触板与收板状态核对条件。其他列须先按本列筛选。",
    "bars": "价格有效且成交量、额均大于零的五分钟柱数，含不可用股票日，供缺失审计。"
}


@njit(cache=True)
def path_of_day(day, upper, lower):
    # day is the only tape argument, with no data from the next session.
    n = len(day)
    z = np.zeros((n,10), np.int8)
    for j in range(n):
        cap = upper[j]
        first = seal = last = -1
        prev = False
        straight = True
        within = True
        bars = locked = breaks = opens = 0
        for k in range(48):
            o,h,l,c,v,a = day[j,k]
            if l<=0 or v<=0 or a<=0 or l>min(o,c) or h<max(o,c):
                continue
            bars += 1
            if h>cap or l<lower[j]:
                within = False
            if l!=cap:
                straight = False
            if h==cap and first<0:
                first = k
            at = c==cap
            if at:
                locked += 1
                if seal<0:
                    seal = k
                if not prev:
                    last = k
            if prev and not at:
                breaks += 1
            if prev and l<cap:
                opens += 1
            prev = at
        z[j,0],z[j,1],z[j,2] = first,seal,last
        z[j,3],z[j,4],z[j,5] = locked,breaks,opens
        z[j,6],z[j,7],z[j,8],z[j,9] = straight,prev,bars,within
    return z


def cents(x):
    return np.rint(np.where(np.isfinite(x),x,0).astype(np.float64)*100).astype("i4")


def alternate(day, upper, lower, z):
    # Independent vector reconstruction, only on detached same-day arrays.
    o,h,l,c,v,a = day.transpose(2,0,1)
    valid = (l>0)&(l<=np.minimum(o,c))&(h>=np.maximum(o,c))&(v>0)&(a>0)
    np.testing.assert_array_equal(valid.sum(1),z[:,8])
    full = valid.all(1)
    cap = upper[full,None]
    inside = ((h[full]<=cap)&(l[full]>=lower[full,None])).all(1)
    np.testing.assert_array_equal(inside,z[full,9])
    hit = h[full]==cap
    lock = c[full]==cap
    prev = np.pad(lock[:,:-1],((0,0),(1,0)))
    starts = lock&~prev
    k = np.arange(48)
    first = lambda x: np.where(x.any(1), x.argmax(1), -1)
    check = np.column_stack([first(hit), first(lock), np.where(starts,k,-1).max(1),
                             lock.sum(1), (prev&~lock).sum(1), (prev&(l[full]<cap)).sum(1),
                             (l[full]==cap).all(1), lock[:,-1]])
    np.testing.assert_array_equal(check,z[full,:8])
    return int(full.sum())


def write():
    assert T==1207 and len(codes)==N and len(ds)==T
    with np.load(cache/"features.npz") as f:
        upper,lower = [cents(f[k][offset:]) for k in ("up","down")]
        hit,lmt = [f[k][offset:] for k in ("hit","lmt")]
    with np.load(cache/"daily.npz") as a:
        op,hi,lo,cl = [cents(a[k][offset:]) for k in ("op","hi","lo","cl")]
        normal = a["st"][offset:]==0
        volume = a["vol"]>0
        traded = volume[offset:] & (a["amt"][offset:]>0)
        mature = np.cumsum(volume,axis=0,dtype=np.int16)[offset:]>5
    daily = normal & traded & mature & (lo>0) & (lo<=np.minimum(op,cl)) & (hi>=np.maximum(op,cl))
    inband = (lower>0)&(upper>lower)&(hi<=upper)&(lo>=lower)
    daily_one = (lo==upper)&(hi==upper)
    np.testing.assert_array_equal(hit, normal & (upper>0) & (hi>=upper))
    np.testing.assert_array_equal(lmt, normal & (upper>0) & (cl>=upper))
    assert not (lmt&~hit).any()
    del op,lo,normal,volume,mature,traded

    tape = cache/"bars-all.i32"
    stride = N*48*6*4
    assert tape.stat().st_size==stride*T
    raw = np.zeros((T,N,10),np.int8)
    samples = {0,start,T-1,*range(31,T,47),*(np.flatnonzero(ds.year[:-1]!=ds.year[1:])+1)}
    tested = 0
    high_match = np.empty_like(hit)
    close_match = np.empty_like(hit)
    for d in range(T):
        day = np.memmap(tape,dtype="i4",mode="r",shape=(N,48,6),offset=d*stride)
        raw[d] = path_of_day(day,upper[d],lower[d])
        high_match[d] = day[:,:,1].max(1)==hi[d]
        close_match[d] = day[:,-1,3]==cl[d]
        if d in samples:
            tested += alternate(day.copy(),upper[d],lower[d],raw[d])
        del day
    first,seal,last,locked,breaks,opens,straight,end,bars,within = raw.transpose(2,0,1)
    complete = bars==48
    comparable = daily & inband & complete & (within==1)
    same_hit = (first>=0)==hit
    same_lmt = (end==1)==lmt
    good = comparable & same_hit & same_lmt
    out = dict(first=np.where(good,first,-1),firstSeal=np.where(good,seal,-1),
               last=np.where(good,last,-1),locked=np.where(good,locked,0),
               breaks=np.where(good,breaks,0),opens=np.where(good,opens,0),
               straight=good & daily_one & (straight==1),hit=good & (first>=0),
               lmt=good & (end==1),good=good,bars=bars)
    assert list(out)==list(FIELDS) and all(z.shape==(T,N) for z in out.values())
    assert all(z.dtype in (np.int8,np.bool_) for z in out.values())
    assert np.array_equal(out["hit"],hit&good) and np.array_equal(out["lmt"],lmt&good)
    assert np.array_equal(out["firstSeal"]>=0,out["locked"]>0)
    assert np.array_equal(out["last"]>=0,out["locked"]>0)
    assert (out["breaks"]<=out["opens"]).all() and (out["breaks"]<=out["locked"]).all()
    assert not (out["straight"] & (locked!=48)).any()
    assert not (good&(seal>=0)&((seal<first)|(last<seal))).any()
    assert not (good&(locked>0)&(breaks==0)&~lmt).any()
    assert not (good&lmt&(locked<48-last)).any()

    def stats(rows):
        def count(mask):
            return int(mask[rows].sum())
        def coverage(mask):
            total = count(mask)
            kept = count(mask&good)
            return dict(total=total, available=kept, missing=total-kept,
                        share=kept/total if total else None)
        def audit(mask):
            return dict(**coverage(mask),incomplete=count(mask&~complete),
                        comparable=count(mask&comparable),
                        mismatchHit=count(mask&comparable&~same_hit),
                        mismatchLimit=count(mask&comparable&~same_lmt))
        return dict(good=count(good),normalMature=count(daily),inBand=count(daily&inband),
                    comparable=count(comparable),mismatchHit=count(comparable&~same_hit),
                    mismatchLimit=count(comparable&~same_lmt),
                    highDiffWhenGood=count(good&~high_match),closeDiffWhenGood=count(good&~close_match),
                    hit=audit(hit),lmt=audit(lmt),broken=audit(hit&~lmt),
                    straightQuote=audit(daily_one&lmt),straight=count(out["straight"]),
                    atLeastOneClose=count(good&(locked>0)),resealed=count(good&lmt&(breaks>0)),
                    lowReopened=count(good&lmt&(opens>0)))
    info = dict(start=date(0),end=date(T-1),shape=[T,N],fields=FIELDS,
                times=[stamp(j+1) if j!=23 else "11:30" for j in range(48)],
                all=stats(slice(None)),since2024=stats(slice(start,None)),
                years={str(y):stats(ds.year==y) for y in np.unique(ds.year)},
                checks=dict(sampleDays=len(samples),sampleSymbols=N*len(samples),
                            completePaths=tested,errors=0),
                notes=[
                    "数据取第十八轮修订的五分钟及日线缓存，与第二十一轮使用同一交易日和股票序号。第 d 行是当日收盘后状态，盘中只可用 d−1 及更早行。首日没有前一行。",
                    "按非风险警示、有量额、日线价格有效且已超过前五个有成交交易日筛选。上下限取既有日线缓存中的复权参考价与常规 10% 或 20% 价带，按分比较。非常规限价、停复牌等仍可能误判。",
                    "要求 48 根五分钟线均有量额且价格有效，日线和分时均未越带。与缓存日线的曾触及、收盘封住两个标志都相符才可用。未要求最高价和收盘价逐分相等，两者不同的数量单列。",
                    "柱号从 0 至 47，times 为每根结束时间。首触和末封仅为五分钟代理，无法识别委托队列、逐笔首封及柱内多次开板。breaks 和 opens 均以上一根收盘封住为前提。",
                    "不可用日 first、firstSeal 和 last 为 −1，其余统计量为零或假，bars 保留实际有效柱数。缺失可能集中于封板无成交和不活跃股票，不可把这些零值当成没有开板。",
                    "覆盖率以对应原始日线标志为分母，straightQuote 仅指日线最高和最低都等于涨停价，straight 还需分时核实。incomplete 与其他剔除原因可能重合。"
                ])
    dest = ROOT/"build/touch.npz"
    np.savez_compressed(dest,**out)
    with np.load(dest) as z:
        for k,v in out.items():
            assert np.array_equal(z[k],v)
    (ROOT/"release/touch.json").write_text(json.dumps(info,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf8")
    print(info["shape"],info["checks"],info["all"],info["since2024"],flush=True)


if __name__=="__main__":
    write()
