"""Rolling five-minute signals. Launch in a directory with market.py and cache/.
MOON_OUT overrides the output path. No execution simulation or same-bar fills.
"""
from pathlib import Path
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
import numpy as np
from numba import njit
from market import loadbars, path, offset, dates

DEST = Path(os.environ.get("MOON_OUT", Path(__file__).resolve().parent))
DEPTH = 16
MAX_K = 45
COLUMNS = ("day bar ticker pattern rank breadth repair peers width "
           "market_trend change volume_ratio anchor signal_close").split()


@njit(inline='always')
def hot(price,base):
    # Both prices are quoted in whole cents. Count exactly +2.00% as strong.
    return int(round(price*100.))*100 >= int(round(base*100.))*102


@njit
def scan_day(tape, day, ref, groups, eligible, growth, liquid, old_breadth, trend, ng):
    """One prefix. Daily vectors are prepared before the open, OHLCV read in order."""
    n = tape.shape[0]
    out = np.zeros(((MAX_K+1)*DEPTH, 14))
    count = 0
    cash = np.zeros(n)
    volume = np.zeros(n)
    high = np.zeros(n)
    highbar = np.zeros(n, np.int32)
    streak = np.zeros(n, np.int32)
    flags = np.zeros(n, np.int32)
    # group 0 = market total; stocks without point-in-time group never generate signals
    number = np.zeros((MAX_K+1, ng))
    strength = np.zeros_like(number)
    advancing = np.zeros_like(number)
    strong = np.zeros_like(number)
    first = np.zeros(ng)
    second = np.zeros(ng)
    third = np.zeros(ng)
    scores = np.zeros(DEPTH)
    slots = np.zeros(DEPTH, np.int32)
    pat = np.zeros(n, np.int32)
    indicators = np.zeros((n, 6))

    for k in range(min(MAX_K+1, tape.shape[1])):
        first[:] = 0.
        second[:] = 0.
        third[:] = 0.
        falls = 0
        marketcash = 0.
        # Build current sector aggregates without a finalized-day completeness test.
        for j in range(n):
            if not eligible[j]:
                continue
            x = tape[j,k]
            if x[3] <= 0 or x[4] <= 0 or x[5] <= 0:
                streak[j] = 0
                continue
            streak[j] += 1
            c = x[3]*.01
            r = c/ref[j]-1.
            if x[1] > high[j]:
                high[j] = x[1]
                highbar[j] = k
            cash[j] += x[5]*1e-6  # 100 RMB units to 100 million RMB
            volume[j] += x[4]
            marketcash += cash[j]
            v = min(.08,max(-.08,r))
            g = groups[j]
            number[k,0] += 1.
            strength[k,0] += v
            if c > ref[j]+.001:
                advancing[k,0] += 1.
            elif c < ref[j]-.001:
                falls += 1
            if not g:
                continue
            number[k,g] += 1.
            strength[k,g] += v
            if c > ref[j]+.001:
                advancing[k,g] += 1.
            if hot(c,ref[j]):
                strong[k,g] += 1.
            # Capacity ordering includes sealed stocks and others that cannot enter.
            a = cash[j]
            if a > first[g]:
                third[g], second[g], first[g] = second[g], first[g], a
            elif a > second[g]:
                third[g], second[g] = second[g], a
            elif a > third[g]:
                third[g] = a

        # A full five observed preceding bars are required for the volume comparison.
        if k < 5 or advancing[k,0]+falls < 1500 or marketcash <= 0:
            continue
        br = advancing[k,0]/(advancing[k,0]+falls)
        if br < .28:
            continue
        market = strength[k,0]/number[k,0]
        lag = k-2
        if number[lag,0] < 1500:
            continue
        lag_market = strength[lag,0]/number[lag,0]
        size = 0
        scores[:] = -1e9
        for j in range(n):
            g = groups[j]
            # Ignore missing bars through k. Later outages cannot affect today's past.
            if (not liquid[j] or g <= 0 or streak[j] != k+1 or cash[j] < third[g]
                    or cash[j] < 1. or cash[j] < marketcash*.00045):
                continue
            b = tape[j]
            pv = ref[j]
            c = b[k,3]*.01
            r = c/pv-1.
            if r < .01-1.e-12 or r > (.125 if growth[j] else .085)+1.e-12:
                continue
            peers = strong[k,g]-int(hot(c,pv))
            den = number[k,g]-1
            if peers < 2 or den < 6 or number[lag,g] < 7:
                continue
            width = (advancing[k,g]-1.)/den
            sector = (strength[k,g]-min(.08,r))/den
            excess = sector-market
            if width < .45 or excess < .002 or r < sector+.003:
                continue
            mid = cash[j]*1e8/volume[j]
            if mid <= 0 or not (.997 <= c/mid <= 1.038):
                continue
            v = float(b[k,4])
            prior = 0.
            for u in range(k-5,k):
                prior += b[u,4]
            vr = v*5./prior
            if vr < .65:
                continue
            clv = (b[k,3]-b[k,2])/max(1,b[k,1]-b[k,2])
            if clv < .55 or b[k,3] <= b[k,0]:
                continue
            back = b[lag,3]*.01
            old = back/pv-1.
            before = (strength[lag,g]-min(.08,max(-.08,old)))/(number[lag,g]-1)-lag_market
            change = excess-before
            diffusion = peers-(strong[lag,g]-int(hot(back,pv)))
            mode = 0
            anchor = 0.
            # I. A morning jump in the number of other leaders, relative to a moving market.
            if (k < 24 and not (flags[j]&1) and diffusion >= 2 and change >= .0018
                    and r >= .018 and c >= 1.005*back and vr >= 1.05 and clv >= .65):
                mode, anchor = 1, back
            # II. At least two bars since the high, contracting selling and a firm bid.
            if (mode == 0 and not (flags[j]&2) and k-highbar[j] >= 2
                    and not (24 <= k < 27) and width >= .5):
                support = min(b[k-2,2],b[k-1,2])*.01
                retrace = 1.-support/(high[j]*.01)
                contracted = b[k-1,4]*2. < b[k-3,4]+b[k-4,4]
                if (.012 <= retrace <= .05 and contracted and b[k-1,3] < b[k-2,3]
                        and b[k,2]*.01 >= support*.997 and c >= support*1.005
                        and c >= mid and v >= b[k-1,4]*1.12 and vr >= .85):
                    mode, anchor = 2, support
            # III. Rotation since the morning close, measured against the broad market.
            if (mode == 0 and k >= 26 and not (flags[j]&4) and number[23,g] >= 7
                    and number[23,0] >= 1500 and width >= .52):
                noon = b[23,3]*.01
                noon_sector = (strength[23,g]-min(.08,max(-.08,noon/pv-1)))/(number[23,g]-1)
                noon_excess = noon_sector-strength[23,0]/number[23,0]
                noon_peers = strong[23,g]-int(hot(noon,pv))
                if (noon_excess <= .006 and excess-noon_excess >= .005 and peers >= noon_peers+2
                        and c/noon-1 >= max(.008, sector-noon_sector+.003) and vr >= 1.1
                        and b[k,2] >= b[k-1,2] and c >= mid):
                    mode, anchor = 3, noon
            if not mode:
                continue
            capacity = 1. if cash[j] == first[g] else (.6 if cash[j] == second[g] else .3)
            score = (25*min(.04,excess) + .6*width + .04*min(10.,peers)
                     + 14.*min(.045,r-sector) + .3*capacity
                     + .15*np.log(1.+cash[j]) + .2*clv + .12*min(3.,vr))
            # Stable descending ranking at this bar only, tie-break on the input ticker index.
            pos = size
            while pos > 0 and score > scores[pos-1]:
                if pos < DEPTH:
                    scores[pos] = scores[pos-1]
                    slots[pos] = slots[pos-1]
                pos -= 1
            if pos < DEPTH:
                slots[pos] = j
                scores[pos] = score
                size = min(size+1, DEPTH)
                pat[j] = mode
                indicators[j,0] = peers
                indicators[j,1] = width
                indicators[j,2] = r
                indicators[j,3] = vr
                indicators[j,4] = anchor
                indicators[j,5] = c
        for rank in range(size):
            j = slots[rank]
            mode = pat[j]
            flags[j] |= 1 << (mode-1)
            z = out[count]
            z[0],z[1],z[2],z[3],z[4] = day,k,j,mode,rank
            z[5],z[6],z[7],z[8],z[9] = br,br-old_breadth,indicators[j,0],indicators[j,1],trend
            z[10],z[11],z[12],z[13] = indicators[j,2],indicators[j,3],indicators[j,4],indicators[j,5]
            count += 1
    return out[:count].copy()


def build():
    DEST.mkdir(parents=True,exist_ok=True)
    bars = loadbars("r")
    T,N = bars.shape[:2]
    assert bars.shape[2:] == (48,6) and T == len(dates)-offset and offset >= 10
    with np.load(path/"daily.npz") as daily:
        st,groups,close,amt = [daily[k] for k in ("st","groups","cl","amt")]
    with np.load(path/"features.npz") as f:
        ref,env,growth = [f[k] for k in ("ref","env","growth")]
        oldrank = f["rank"][0] if "rank" in f.files else None  # counts only, never a gate
    outputs, tests = [], []
    fresh = 0
    dates_checked = set(np.linspace(0,T-1,12,dtype=int).tolist())
    for d in range(T):
        i = d+offset
        y = i-1
        ng = int(groups[y].max())+1
        # ref[i] is yesterday's adjusted close at today's pre-open scale.
        # Discard reference jumps. No contemporary ST, final OHLC or rank required.
        eligible = ((st[y] == 0) & (close[y] > 0) & (ref[i] > 0)
                    & (np.abs(close[y]-ref[i]) < .005))
        history = amt[i-10:i]
        liquid = (eligible & (close[y] >= 2.) & (history.min(axis=0)>0)
                  & (history.mean(axis=0) >= 1e8))
        args = (d,ref[i],groups[y],eligible,growth,liquid,float(env[y,0]),float(env[y,1]),ng)
        assert np.isfinite(env[y,:2]).all()
        result = scan_day(bars[d],*args)
        outputs.append(result)
        if oldrank is not None:
            fresh += int((~np.isin(result[:,2], oldrank[y])).sum())
        if d in dates_checked:
            for last in (5,12,23,28,39,44):
                prefix = np.array(bars[d,:,:last+1,:],copy=True,order='C')
                prefix.flags.writeable=False
                short = scan_day(prefix,*args)
                full = result[result[:,1]<=last]
                assert np.array_equal(short,full), (d,last)
                tests.append([str(dates[i].date()),last,len(short)])
        if d%100 == 0:
            print("days",d+1,"events",sum(map(len,outputs)),flush=True)
    n = np.asarray(list(map(len,outputs)),dtype=np.int32)
    sig = np.zeros((T,max(1,int(n.max())),14))
    for d,rows in enumerate(outputs):
        sig[d,:n[d]] = rows
    merged = np.concatenate(outputs)
    assert np.isfinite(merged).all()
    assert np.all((merged[:,1]>=5) & (merged[:,1]<=MAX_K))
    np.savez(DEST/"events.npz",sig=sig,n=n)
    report = {
        "title":"动态板块与容量股承接",
        "patterns":["早盘板块扩散","容量股缩量承接","午后板块换挡"],
        "rules":[
          "观察资金是否从一只领涨股扩散到同业，再看成交能否容纳仓位。只模拟盘中强势方向，未覆盖首日新股或竞价交易。",
          "早盘看同业强股扩散，盘中看大成交股缩量回撤后的承接，午后看行业相对午收转强。三个分支都要求同业有独立确认。",
          "每根五分钟线收完再排序。10:00 起观察，14:50 截止。每只股票每个分支每日最多记录一次，下一根才检查能否成交。",
          "按昨日行业分组。近十日每天有成交且日均至少一亿元。盘中累计成交额居行业前三，达到一亿元和样本成交额的 0.045%，涨幅至少 1%，强于同业均值至少 0.3 个百分点。",
          "早盘十分钟内同业强股净增至少两只且个股涨幅至少 0.5%。缩量分支要求从日内高点回落 1.2% 至 5% 后放量企稳。午后分支要求同业较午收相对市场提升至少 0.5 个百分点，个股同步走强。",
          "本模块仅记录信号，卖点由独立成交模拟器按持仓状态计算。",
          "上涨家数占涨跌家数至少 28%。剔除候选自身后，同业至少六只，涨幅达 2% 的至少两只，上涨占比至少 45%，平均涨幅超市场至少 0.2 个百分点。"
        ],
        "columns":COLUMNS,"from":str(dates[offset].date()),"through":str(dates[-1].date()),
        "days":T,"daysWithSignals":int((n>0).sum()),"events":int(n.sum()),
        "outsidePriorRank32":fresh if oldrank is not None else None,
        "eventsByPattern":np.bincount(merged[:,3].astype(int),minlength=4)[1:].tolist(),
        "maxDaily":int(n.max()),"prefixChecks":tests,"maxPerBar":DEPTH,
        "rankBasis":"每根线按行业超额、上涨占比、强股数、个股相对涨幅、容量、收盘位置和量比降序排列。相同得分按输入序号排列。",
        "limits":"历史行业替代实时题材。日内价格均按未复权记录，分组和风险警示取昨日状态。剔除除权参考跳变及截至当前存在缺失线的候选。"
    }
    (DEST/"meta.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print({k:v for k,v in report.items() if k not in ("rules","prefixChecks","columns")},flush=True)
    print("prefix comparisons",len(tests),"passed",flush=True)


if __name__=="__main__":
    build()
