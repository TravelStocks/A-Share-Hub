"""Create intraday research signals, never orders. Run from the input market.py directory."""
from __future__ import annotations
import json
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
import market as m
import numpy as np
from numba import njit

OUT = Path(os.environ.get("LAIQU_OUT", Path(__file__).resolve().parent))
MAIN = np.asarray(m.codes.str.startswith(("00", "60")))
AUDIT = ["leader_id", "capacity_id", "confirm_id", "confirm_ret", "confirm_vwap",
         "confirm_close", "group_3d", "stock_3d", "hs300_3d", "group_return_ex_self",
         "market_return", "peer_width_ex_self", "stock_vwap", "score"]


def history():
    # Only the ex-date reference price for today is used. The vendor derives it
    # from the last close and the effective corporate action, never today's OHLC.
    with np.load(m.path / "daily.npz") as z:
        x = {k: z[k] for k in ("cl", "lo", "vol", "amt", "groups", "fac", "idx", "st")}
    with np.load(m.path / "features.npz") as z:
        x.update({k: z[k] for k in ("vwap", "high5", "ref", "env")})
    return x


def preopen(x, i):
    """Freeze the watchlist and two distinct external references as of yesterday."""
    y = i - 1
    n = len(MAIN)
    g = x["groups"][y].astype(np.int32)
    ng = int(g.max()) + 1
    pv = x["ref"][i]
    cl = x["cl"][y]
    lo = x["lo"][y]
    avg = x["vwap"][y]
    key = x["high5"][y]
    env = x["env"][y]
    fac = x["fac"][i-21:i]
    adjusted = x["cl"][i-21:i] * fac
    with np.errstate(invalid="ignore", divide="ignore"):
        r3 = adjusted[-1] / adjusted[-4] - 1
        idx3 = x["idx"][y, 0] / x["idx"][y-3, 0] - 1
    amt = x["amt"][y] / 1e8
    adv3 = x["amt"][i-3:i].mean(axis=0) / 1e8
    # Current-session ST, delisting labels and daily prices are never read.
    market = (x["st"][y] == 0) & (pv > 0) & (cl > 0) & (x["vol"][y] > 0)
    valid = (market & MAIN & (g > 0) & np.isfinite(r3) & (avg > 0) & (lo > 0)
             & (np.abs(pv-cl) < .004) & np.all(x["vol"][i-21:i] > 0, axis=0))
    def totals(v):
        return np.bincount(g[valid], weights=v[valid], minlength=ng)
    cnt = np.bincount(g[valid], minlength=ng)
    group3 = totals(r3.clip(-.30, .30))/np.maximum(cnt, 1)
    width = totals((cl > x["ref"][y]+.001) & (cl >= avg))/np.maximum(cnt, 1)
    strong = ((cnt >= 10) & (group3 > idx3) & (width >= .35))
    liquid = valid & (cl >= 2.) & (adv3 >= 1.) & (amt >= 1.) & (key > 0)
    # Assign turnover percentiles and freeze the capacity and momentum references.
    # Each reference is a *different* stock, including when the candidate leads.
    members = np.flatnonzero(liquid & strong[g])
    order = members[np.lexsort((members, -adv3[members], g[members]))]
    layer = np.zeros(n, np.bool_)
    refs = np.full((n, 2), -1, np.int32)
    bounds = np.r_[0, np.cumsum(np.bincount(g[order], minlength=ng))]
    for sector in np.flatnonzero(strong):
        pool = order[bounds[sector]:bounds[sector+1]]
        if len(pool) < 3:
            continue
        bucket = pool[:max(3, (3*int(cnt[sector])+9)//10)]
        layer[bucket] = True
        leaders = bucket[np.lexsort((bucket, -r3[bucket]))][:3]
        for j in bucket:
            cap = bucket[0] if bucket[0] != j else bucket[1]
            lead = leaders[0]
            if lead in (j, cap):
                lead = leaders[1]
                if lead in (j, cap):
                    lead = leaders[2]
            refs[j] = (lead, cap)
    picks = np.flatnonzero(layer & (r3 >= group3[g]) & (r3 <= .14)
                          & (adjusted[-1] >= adjusted[-20:].mean(axis=0)*.985))
    assert np.all(refs[picks] >= 0)
    return (market, valid, picks, refs, g, group3, width, idx3, r3, adv3, pv,
            avg, key, lo, float(env[0]), float(env[1]))


@njit(cache=True)
def scan(day, tape, market, valid, picks, refs, group, group3, width, idx3,
         r3, adv3, pv, avg, key, prev_low, yesterday_breadth, trend):
    # Iterate from the opening bar. All state only advances after a bar has
    # closed. Truncating tape at any bar cannot affect an earlier observation.
    n, steps = tape.shape[:2]
    size = len(group3)
    cum_v = np.zeros(n)
    cum_cash = np.zeros(n)
    consecutive = np.zeros(n, np.int32)
    prior_top = np.zeros(n)
    high_close = np.zeros(n)
    mid_prev = np.zeros(n)
    latest = np.zeros(n)
    seen = np.zeros(n, np.int32)
    details = np.zeros((3*len(picks), 28), dtype=np.float64)
    pos = 0
    for k in range(min(steps, 42)):
        active = np.zeros(size)
        rising = np.zeros(size)
        hot = np.zeros(size)
        sector_ret = np.zeros(size)
        up = 0
        down = 0
        count = 0
        market_sum = 0.
        for j in range(n):
            c = tape[j,k,3]/100.
            v = tape[j,k,4]
            if not market[j] or v <= 0 or c <= 0:
                consecutive[j] = 0
                latest[j] = 0.
                continue
            latest[j] = c
            consecutive[j] += 1
            cum_v[j] += v
            cum_cash[j] += tape[j,k,5]*100.
            pct = c/pv[j]-1.
            up += int(c > pv[j]+.001)
            down += int(c < pv[j]-.001)
            market_sum += min(.10, max(-.10, pct))
            count += 1
            if valid[j]:
                s = group[j]
                active[s] += 1
                rising[s] += int(c > pv[j]+.001)
                hot[s] += int(c >= pv[j]*1.02)
                sector_ret[s] += min(.10, max(-.10, pct))
        br = up/max(1, up+down)
        mean = market_sum/max(1,count)
        # 10:05-11:25 and 13:15-14:30 Beijing time. k=0 closes at 09:35.
        in_window = (6 <= k <= 22 or 26 <= k <= 41)
        live = in_window and up+down >= 1500 and br >= .30 and mean > -.015
        for j in picks:
            c = latest[j]
            if c <= 0:
                continue
            b = tape[j]
            prior = prior_top[j]
            first = high_close[j] <= key[j]+.0001
            prior_top[j] = max(prior, b[k,1]/100.)
            high_close[j] = max(high_close[j], c)
            prior_vwap = mid_prev[j]
            mid = cum_cash[j]/cum_v[j]
            mid_prev[j] = mid
            if not live or consecutive[j] != k+1 or mid <= 0 or c < mid:
                continue
            pct = c/pv[j]-1.
            if pct < -.012 or pct > .075 or not .955 <= b[0,0]/100./pv[j] <= 1.06:
                continue
            s = group[j]
            peers = hot[s]-int(c >= pv[j]*1.02)
            if active[s] < 9 or peers < 1:
                continue
            peer_ret = (sector_ret[s]-pct)/(active[s]-1)
            peer_width = (rising[s]-int(c > pv[j]+.001))/(active[s]-1)
            if peer_width < .48 or peer_ret < mean+.0015 or peer_ret < -.003:
                continue
            # At least one distinct liquid peer is participating above its VWAP.
            # A simultaneous failure of both prior lows cancels the setup.
            leader = refs[j,0]
            capacity = refs[j,1]
            if latest[leader] <= 0 or latest[capacity] <= 0:
                continue
            if latest[leader] < prev_low[leader] and latest[capacity] < prev_low[capacity]:
                continue
            best = -1
            strongest = -1.
            accel = -1
            accel_ret = -1.
            for z in range(2):
                q = refs[j,z]
                if consecutive[q] < 4:
                    continue
                rr = latest[q]/pv[q]-1.
                if (rr <= 0 or latest[q] < prev_low[q] or cum_cash[q] <= 0
                    or latest[q]*cum_v[q] < cum_cash[q]):
                    continue
                if rr > strongest:
                    strongest = rr
                    best = q
                if (rr >= .015 and latest[q] >= tape[q,k-3,3]/100.*1.004
                    and rr > accel_ret):
                    accel = q
                    accel_ret = rr
            if best < 0:
                continue
            v5 = 0.
            for a in range(k-5,k):
                v5 += b[a,4]
            vr = b[k,4]*5./v5
            prev = b[k-1,3]/100.
            prev_high = b[k-1,1]/100.
            low = b[k-1,2]/100.
            pat = 0
            anchor = 0.
            # A. Last bar contracted into yesterday's VWAP. Require a closing reclaim.
            if (trend >= 0 and .99*avg[j] <= low <= 1.01*avg[j]
                and b[k-1,4]*5. < v5-b[k-1,4]+b[k-6,4]
                and c > max(prev_high, avg[j]) and c <= avg[j]*1.035
                and b[k,2]/100. >= avg[j]*.97 and pct <= .04):
                pat = 1
                anchor = avg[j]
            # B. First closing break of the previous five-day high, without a chase.
            elif (first and c > key[j] and c <= key[j]*1.025 and vr >= 1.30
                  and br >= .45 and pct >= .004):
                pat = 2
                anchor = key[j]
            # C. A peer accelerates as the candidate recovers from a VWAP test.
            elif (accel >= 0 and pct >= .003 and pct <= .055 and vr >= 1.10
                  and low <= prior_vwap*1.006 and prev >= prior_vwap*.99
                  and c > max(prev_high, b[k-2,1]/100., b[k-3,1]/100.)
                  and c >= prev*1.002 and c <= mid*1.025 and c <= prior*1.015):
                pat = 3
                anchor = prior_vwap
                best = accel
            if pat == 0 or seen[j] & (1<<pat):
                continue
            seen[j] |= 1<<pat
            refret = latest[best]/pv[best]-1.
            score = (5.*(peer_ret-mean) + .16*peer_width + .045*min(peers,5.)
                     + 1.6*(group3[s]-idx3) + .85*(r3[j]-group3[s])
                     + 1.6*refret + .02*np.log(adv3[j]) + .022*min(3.,vr)
                     - .65*max(0.,pct-.035))
            row = details[pos]
            row[0] = day
            row[1] = k
            row[2] = j
            row[3] = pat
            row[5] = br
            row[6] = br-yesterday_breadth
            row[7] = peers
            row[8] = width[s]
            row[9] = trend
            row[10] = pct
            row[11] = vr
            row[12] = anchor
            row[13] = c
            row[14] = leader
            row[15] = capacity
            row[16] = best
            row[17] = refret
            row[18] = cum_cash[best]/cum_v[best]
            row[19] = latest[best]
            row[20] = group3[s]
            row[21] = r3[j]
            row[22] = idx3
            row[23] = peer_ret
            row[24] = mean
            row[25] = peer_width
            row[26] = mid
            row[27] = score
            pos += 1
    return details[:pos].copy()


def ranked(rows):
    if not len(rows):
        return rows
    rows = rows[np.lexsort((rows[:,2], -rows[:,27], rows[:,1]))]
    start = np.r_[0,np.where(np.diff(rows[:,1]) != 0)[0]+1]
    rows[:,4] = np.arange(len(rows))-np.repeat(start,np.diff(np.r_[start,len(rows)]))
    return rows


def build():
    start = time.monotonic()
    x = history()
    tape = m.loadbars("r")
    T = len(tape)
    result = []
    checks = 0
    # A physical copy of only the data available by each close is re-evaluated.
    checked_days = set(np.linspace(0, T-1, min(18,T), dtype=int))
    for d in range(T):
        i = d+m.offset
        if i < 21:
            result.append(np.empty((0,28)))
            continue
        # Expose at most yesterday's row to the selection code. ref is the
        # pre-open ex-rights reference price (the sole same-day field).
        known = {key: matrix[:i+int(key=="ref")] for key,matrix in x.items()}
        args = preopen(known, i)
        full = ranked(scan(d, tape[d], *args))
        if d in checked_days:
            cuts = {6, 13, 22, 30, 39}
            if len(full):
                cuts.add(int(full[len(full)//2,1]))
            for cutoff in cuts:
                prefix = np.ascontiguousarray(tape[d,:,:cutoff+1])
                prefix.flags.writeable = False
                trial = ranked(scan(d,prefix,*args))
                assert np.array_equal(trial,full[full[:,1] <= cutoff]), (d,cutoff)
                checks += 1
        result.append(full)
    n = np.array([len(t) for t in result],dtype=np.int32)
    sig = np.zeros((T,max(1,n.max()),14),dtype=np.float64)
    evidence = np.zeros_like(sig)
    for d,rows in enumerate(result):
        sig[d,:len(rows)] = rows[:,:14]
        evidence[d,:len(rows)] = rows[:,14:]
    valid = np.concatenate(result)
    assert np.isfinite(valid).all()
    assert (valid[:,2] != valid[:,14]).all() and (valid[:,2] != valid[:,15]).all()
    assert (valid[:,14] != valid[:,15]).all() and (valid[:,19] >= valid[:,18]-1e-8).all()
    assert (valid[:,1]>=2).all() and (valid[:,1]<=45).all()
    counts = np.bincount(valid[:,3].astype(int),minlength=4)[1:].tolist()
    qc = dict(days=T, active_days=int((n>0).sum()), signals=int(n.sum()), by_pattern=counts,
              max_per_day=int(n.max()),prefix_checks=checks, first=str(m.dates[m.offset].date()),
              last=str(m.dates[-1].date()))
    OUT.mkdir(exist_ok=True,parents=True)
    np.savez(OUT/"events.npz", sig=sig, n=n)
    np.savez_compressed(OUT/"evidence.npz", data=evidence, columns=np.array(AUDIT))
    (OUT/"meta.json").write_text(json.dumps(metadata(qc),ensure_ascii=False,indent=2),encoding="utf8")
    print(qc,"seconds",round(time.monotonic()-start,2),flush=True)


def metadata(qc):
    return {
        "title":"来去由心 · 强行业与参照股联动",
        "patterns":["缩量回踩昨均价","放量首破五日高点","参照股加速后再启动"],
        "rules":[
            "先看行业能否持续跑赢沪深 300，再观察行业内活跃个股是否同步走强。以下是独立研究规则，未复刻个人实盘。",
            "缩量回踩昨日成交均价、放量首破前五日高点、参照股加速时重新走强。每只股票每种信号每天只记录一次。",
            "仅在 10:05 至 11:25、13:15 至 14:30 的五分钟收盘判断。量比为该根成交量除以前五根均量。",
            "按昨日资料筛选主板。行业至少有 10 只合格股，三日平均涨幅跑赢沪深 300，昨日上涨且收在均价以上的占比至少 35%。昨日及近三日日均成交额均须达 1 亿元，按三日均额取行业前 30%，三日涨幅不低于行业且不超过 14%。",
            "收盘须站上当日成交均价。回踩须前一根缩量触及昨均价上下 1% 后收复前高。首破须量比至少 1.3。再启动须参照股近 15 分钟上涨至少 0.4%，本股突破前三根高点且量比至少 1.1。最早下一根尝试成交。",
            "卖点由组合撮合模块统一计算，买入当日不卖出。",
            "市场上涨占涨跌家数至少 30%。剔除本股后，同业平均涨幅领先市场至少 0.15 个百分点，至少一只涨幅达 2%。选同业三日均额和涨幅领先的另外两只股票，至少一只上涨、站上日内均价且守住昨日低点。"
        ],
        "evidence_columns":AUDIT,
        "checks":qc,
    }


if __name__ == "__main__":
    build()
