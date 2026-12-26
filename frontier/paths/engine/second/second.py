"""Standalone point-in-time comparison. Only --out is written."""
from pathlib import Path
import sys, os, argparse, tempfile, csv, json, hashlib
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
R3 = HERE.parents[1] / 'round3'
sys.path.insert(0, str(R3))
import numpy as np

def setup():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, default=HERE)
    args = p.parse_args()
    args.out = args.out.resolve()
    if not args.out.is_relative_to(HERE):
        p.error('Output must be inside the second/ experiment directory.')
    args.out.mkdir(parents=True, exist_ok=True)
    return args.out

OUT = setup()
JIT = tempfile.TemporaryDirectory(dir=OUT)
os.environ['NUMBA_CACHE_DIR'] = JIT.name
import market as m
import sim
from laiqu import research as r
from numba import njit

# Never use a later bar, even to pick the symbol for a failed attempt.
@njit
def scan(day, tape, yesterday, market, valid, picks, refs, group, group3,
         width, idx3, r3, adv3, pv, avg, key, prev_low, yesterday_breadth, trend):
    n, steps = tape.shape[:2]
    size = len(group3)
    vol = np.zeros(n)
    cash = np.zeros(n)
    yesterday_cash = np.zeros(n)
    ok = np.zeros(n, np.int32)
    prior_ok = np.zeros(n, np.int32)
    last = np.zeros(n)
    first = np.full(n, -1, np.int32)
    back = np.full(n, -1, np.int32)
    second = np.full(n, -1, np.int32)
    floor = np.full(n, np.inf)
    # Path 3 logs possible floating-point ties for an upstream parity check only.
    rows = np.zeros((len(picks)*42, 32))
    nrows = 0
    for k in range(min(steps,42)):
        active = np.zeros(size)
        rising = np.zeros(size)
        hot = np.zeros(size)
        sec_ret = np.zeros(size)
        up = down = num = pair = 0
        total = curr_cash = prev_cash = 0.
        for j in range(n):
            if not market[j]:
                continue
            c = tape[j,k,3]/100.
            v = tape[j,k,4]
            if yesterday[j,k,4] > 0 and yesterday[j,k,5] > 0:
                prior_ok[j] += 1
                yesterday_cash[j] += yesterday[j,k,5]*100.
            if c <= 0 or v <= 0:
                ok[j] = 0
                last[j] = 0.
                continue
            last[j] = c
            ok[j] += 1
            vol[j] += v
            cash[j] += tape[j,k,5]*100.
            if prior_ok[j] == k+1 and ok[j] == k+1:
                pair += 1
                curr_cash += cash[j]
                prev_cash += yesterday_cash[j]
            pct = c/pv[j]-1.
            up += int(c > pv[j]+.001)
            down += int(c < pv[j]-.001)
            total += min(.10, max(-.10, pct))
            num += 1
            if valid[j]:
                s = group[j]
                active[s] += 1
                rising[s] += int(c > pv[j]+.001)
                hot[s] += int(c >= pv[j]*1.02)
                sec_ret[s] += min(.10, max(-.10, pct))
        br = up/max(1, up+down)
        mean = total/max(1,num)
        turnover = curr_cash/max(1.,prev_cash)
        grade = int(mean >= 0)+int(br >= .50)+int(pair >= 1500 and turnover >= 1.)
        for j in picks:
            if ok[j] != k+1 or second[j] >= 0:
                continue
            c = last[j]
            b = tape[j]
            if first[j] < 0:
                if c <= key[j]:
                    continue
                if c <= key[j]+.0001:
                    which = 3
                else:
                    first[j] = k
                    which = 1
            else:
                if first[j] >= 6:
                    continue
                floor[j] = min(floor[j], b[k,2]/100.)
                if c <= key[j]+.0001:
                    if back[j] < 0:
                        back[j] = k
                    continue
                if back[j] < 0:
                    continue
                second[j] = k
                which = 2
            if not (6 <= k <= 22 or 26 <= k <= 41):
                continue
            s = group[j]
            pct = c/pv[j]-1.
            mid = cash[j]/vol[j]
            peers = hot[s]-int(c >= pv[j]*1.02)
            pret = (sec_ret[s]-pct)/max(1.,active[s]-1)
            pw = (rising[s]-int(c > pv[j]+.001))/max(1.,active[s]-1)
            leader, cap = refs[j,0], refs[j,1]
            both = last[leader] > 0 and last[cap] > 0 and not (
                last[leader] < prev_low[leader] and last[cap] < prev_low[cap])
            best = -1
            rr = -1.
            for p in range(2):
                q = refs[j,p]
                if ok[q] < 4:
                    continue
                other = last[q]/pv[q]-1.
                if (other > 0 and last[q] >= prev_low[q] and cash[q] > 0
                    and last[q]*vol[q] >= cash[q] and other > rr):
                    best = q
                    rr = other
            v5 = 0.
            for a in range(k-5,k):
                v5 += b[a,4]
            vr = b[k,4]*5./v5
            low = b[k-1,2]/100.
            # Preserve upstream priority of pattern A over B, including on a tie.
            a_wins = (trend >= 0 and .99*avg[j] <= low <= 1.01*avg[j]
                      and b[k-1,4]*5. < v5-b[k-1,4]+b[k-6,4]
                      and c > max(b[k-1,1]/100., avg[j]) and c <= avg[j]*1.035
                      and b[k,2]/100. >= avg[j]*.97 and pct <= .04)
            score = (5.*(pret-mean)+.16*pw+.045*min(peers,5.)+1.6*(group3[s]-idx3)
                     +.85*(r3[j]-group3[s])+1.6*rr+.02*np.log(adv3[j])
                     +.022*min(3.,vr)-.65*max(0.,pct-.035))
            row = rows[nrows]
            nrows += 1
            row[0], row[1], row[2], row[3] = day,k,j,2
            row[5], row[6], row[7], row[8] = br,br-yesterday_breadth,peers,width[s]
            row[9], row[10], row[11], row[12], row[13] = trend,pct,vr,key[j],c
            row[14], row[15], row[16] = which,first[j],back[j]
            row[17], row[18], row[19] = grade, mean, turnover
            row[20] = which != 2 or floor[j] >= prev_low[j]-.0001
            row[21] = .955 <= b[0,0]/100./pv[j] <= 1.06 and .004 <= pct <= .075
            row[22] = mid > 0 and c >= mid
            row[23] = up+down >= 1500 and br >= .45 and mean > -.015
            row[24] = active[s] >= 9 and peers >= 1 and pw >= .48 and pret >= mean+.0015 and pret >= -.003
            row[25] = both and best >= 0
            row[26] = not a_wins
            row[27],row[28],row[29],row[30],row[31] = score,leader,cap,best,mid
    early = (first >= 0) & (first < 6)
    counts = np.array([len(picks),np.sum(first>=0),np.sum(early),np.sum(back>=0),np.sum(second>=0)])
    return rows[:nrows].copy(),counts

def collect(x, tape):
    counters = np.zeros(5, np.int64)
    blocks = []
    prefix = 0
    for d in range(sim.start,sim.T):
        i = d+m.offset
        history = {k: v[:i+int(k=='ref')] for k,v in x.items()}
        args = r.preopen(history, i)
        rows, counts = scan(d,tape[d],tape[d-1],*args)
        counters += counts
        if (d-sim.start) % 36 == 0 or d == sim.T-1:
            for cutoff in [5,6,13,22,25,26,35,41]:
                partial,_ = scan(d,tape[d,:,:cutoff+1],tape[d-1],*args)
                assert np.array_equal(partial,rows[rows[:,1]<=cutoff]),(d,cutoff)
                prefix += 1
        blocks.append(rows)
    z = np.vstack(blocks)
    assert np.isfinite(z).all()
    # Day, then bar, then descending upstream score, then original security order.
    z = z[np.lexsort((z[:,2],-z[:,27],z[:,1],z[:,0]))]
    return z, dict(zip(('picks','cross','early','return_below','second'),map(int,counters))),prefix

def market_inputs(x,tape):
    with np.load(m.path/'features.npz') as f:
        up,dn = f['up'][m.offset:],f['down'][m.offset:]
    ratio = x['fac'][m.offset:]/x['fac'][m.offset-1:-1]
    lot = np.where(np.array(m.codes.str.startswith('68')),200,100).astype('i')
    return (tape,ratio,lot,x['cl'][m.offset:],up,dn,x['groups'][m.offset-1:-1],
            x['st'][m.offset:],sim.weeks,sim.EXITS,sim.SIZES)

def gates(z, path, grade, ceiling):
    which = {'cache': z[:,14]!=2, 'first': z[:,14]==1, 'second': z[:,14]==2,
             'either': z[:,14]!=3}[path]
    tests = [
        ('window',which), ('support',z[:,20]==1), ('open_and_return',z[:,21]==1),
        ('signal_band',z[:,13]<=z[:,12]*ceiling), ('volume',z[:,11]>=1.30),
        ('vwap',z[:,22]==1), ('breadth',z[:,23]==1), ('industry',z[:,24]==1),
        ('references',z[:,25]==1), ('not_A',z[:,26]==1), ('market_score',z[:,17]>=grade)]
    funnel = {}
    mask = np.ones(len(z),dtype=bool)
    for name,condition in tests:
        mask &= condition
        funnel[name] = int(mask.sum())
    ids = np.flatnonzero(mask)
    if path == 'cache':
        # A tiny below-cent threshold discrepancy may fire before the true crossing.
        # Keep the first passing B per symbol per session as research.scan does.
        ids = ids[np.sort(np.unique(z[ids,0].astype(int)*m.N+z[ids,2].astype(int),return_index=True)[1])]
    funnel['signals'] = len(ids)
    return ids,funnel

def parity(z):
    ids,_ = gates(z,'cache',0,1.025)
    fixed,_ = gates(z,'first',0,1.025)
    with np.load(m.path/'laiqu'/'events.npz') as archive:
        rows = np.vstack([x[:n] for x,n in zip(archive['sig'][sim.start:], archive['n'][sim.start:])])
    before = rows[rows[:,3]==2]
    # Column 4 is rank among A/B/C. Here B runs in a separate account.
    cols = [0,1,2,3,*range(5,14)]
    assert np.allclose(z[ids][:,cols],before[:,cols],rtol=0,atol=1e-10)
    ties = z[ids[z[ids,14]==3]]
    assert np.all(np.rint(ties[:,12]*100)==np.rint(ties[:,13]*100))
    prior = {(int(a[0]),int(a[2])): int(a[1]) for a in ties}
    later = np.setdiff1d(fixed,ids)
    assert all(prior[(int(z[h,0]),int(z[h,2]))] < z[h,1] for h in later)
    return dict(exact=len(ids),ties=len(ties),real_after_tie=len(later),fixed=len(fixed),
                max_tie_difference=float(np.max(ties[:,13]-ties[:,12],initial=0.)))

def time5(k,close=False):
    k = int(k)
    if k < 0:
        return ''
    t = 570+5*(k+int(close))+90*(k>=24)
    return f'{t//60:02}:{t%60:02}'

def date(d):
    return str(sim.ds[int(d)].date())

def dump(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

SIZING = 0
EXIT = 6
SLIP = .001
# Four independent control variables. These configurations are enumerated, never optimized.
CONFIGS = {
    'first_strict': ('first',3,1.02,1.),
    'second_strict': ('second',3,1.02,1.),
    'either_strict': ('either',3,1.02,1.),
    'second_score2': ('second',2,1.02,1.),
    'second_no_score': ('second',0,1.02,1.),
    'second_open99': ('second',3,1.02,.99),
    'second_band25': ('second',3,1.025,1.),
    'cache_original': ('cache',0,1.025,.99),
    'round3_first': ('first',0,1.025,.99),
    'round3_second': ('second',0,1.025,.99),
}

def run(key, cfg, z, args, records):
    tape = args[0]
    path,minimum,ceiling,bid = cfg
    ids, funnel = gates(z,path,minimum,ceiling)
    days = z[ids,0].astype(int)
    picks = ids[np.flatnonzero(np.r_[True,days[1:]!=days[:-1]])] if len(ids) else ids
    funnel['one_per_day'] = len(picks)
    # Selection is now immutable. This is an execution check, never a re-ranking.
    d,k,j = z[picks,:3].astype(int).T
    quote = tape[d,j,k+1,0]/100.
    price = z[picks,13]
    unavailable = quote <= 0
    low = (~unavailable)&(quote < bid*price)
    high = quote > price*1.005+.000001
    offered = ~(unavailable|low|high)
    funnel['open_band'] = int(offered.sum())
    reasons = dict(missing=int(unavailable.sum()),below=int(low.sum()),above=int(high.sum()))
    orders = np.full((1,sim.T),-1,np.int32)
    orders[0,d[offered]] = picks[offered]
    variant = np.array([[0,EXIT,SIZING]],np.int32)
    def execute(order):
        return sim.execute(2,sim.start,sim.T,SLIP,True,order,variant,False,z,*args)
    metrics,wr,wd,track,trades = execute(orders)
    if bid == .99:
        # Removing orders failing the intrinsic quote range must not alter the ledger.
        uncapped = orders.copy()
        uncapped[0,d] = picks
        old = execute(uncapped)
        assert np.array_equal(trades,old[4]) and np.array_equal(track,old[3])
    stats = sim.stat(metrics)
    assert np.all(track[:,3] >= -.00001)
    assert np.isclose(np.prod(1.+wr)-1,stats['total'])
    assert stats['count']+stats['open']==len(trades)
    funnel['filled'] = len(trades)
    funnel['closed'] = stats['count']
    reasons['engine_denied'] = stats['denied']
    reasons['weekly_lock'] = int(offered.sum())-len(trades)-stats['denied']
    assert reasons['weekly_lock']>=0
    assert sum(reasons.values())+len(trades)==len(picks)
    fills = {int(t[3]) for t in trades}
    price_ok = set(picks[offered])
    chosen = {int(s):i for i,s in enumerate(picks)}
    for h in ids:
        a = z[h]
        d0,k0,j0 = map(int,a[:3])
        at = chosen.get(int(h))
        if at is None:
            state = 'later_or_lower_priority'
        elif h in fills:
            state = 'filled'
        elif h in price_ok:
            state = 'engine_or_lock'
        else:
            state = 'missing' if unavailable[at] else 'below' if low[at] else 'above'
        records['signals'].append(dict(run=key,date=date(d0),code=m.codes[j0],kind=int(a[14]),
            first=time5(a[15],True),pullback=time5(a[16],True),signal=time5(k0,True),
            key_price=a[12],close=a[13],volume_ratio=a[11],vwap=a[31],breadth=a[5],
            mean_return=a[18],amount_ratio=a[19],score=int(a[17]),rank_score=a[27],
            confirm=m.codes[int(a[30])],next_open=quote[at] if at is not None else '',status=state))
    pnl = gross = fees = 0.
    annual = {}
    for t in trades:
        d0,k0,j0,h = map(int,t[:4])
        e,u = map(int,t[8:10])
        assert h in price_ok and (d0,k0-1,j0)==tuple(z[h,:3])
        assert t[4]==tape[d0,j0,k0,0]/100 and t[5] <= tape[d0,j0,k0-1,4]*.01
        assert args[7][d0,j0]==0 and args[5][d0,j0]<t[4]<args[4][d0,j0]
        if e >= 0:
            assert e>d0 and t[10]==tape[e,j0,u,0]/100.
            calc = t[19]*t[10]-t[5]*t[4]-t[7]-t[11]
            assert abs(calc-t[12])<.001
            pnl += calc
            gross += t[19]*t[10]-t[5]*t[4]
            fees += t[7]+t[11]
            year = date(e)[:4]
            annual[year] = annual.get(year,0.)+calc
        records['trades'].append(dict(run=key,code=m.codes[j0],kind=int(z[h,14]),
            signal=date(d0)+' '+time5(k0-1,True),entry=date(d0)+' '+time5(k0),buy=t[4],
            shares=t[5],weight=t[6],entry_fee=t[7],exit=date(e)+' '+time5(u) if e>=0 else '',
            sell=t[10],exit_fee=t[11],profit=t[12],net=t[13],reason=int(t[14])))
    mondays = np.array(sim.ds[sim.start:].to_period('W-SUN').start_time,dtype='datetime64[D]')
    for w in range(len(wr)):
        records['weeks'].append(dict(run=key,monday=str(mondays[0]+np.timedelta64(7*w,'D')),
            ret=wr[w],dd=wd[w]))
    final = track[-1,0]
    if not stats['open']:
        assert abs(final-sim.CASH-pnl)<.001
    assert abs(gross-fees-pnl)<.001
    stats.update(end_equity=final,realized_yuan=pnl,profit_yuan=final-sim.CASH,
                 gross_realized_yuan=gross,cost_closed_yuan=fees,realized_by_exit_year=annual,
                 marked_remainder=final-sim.CASH-pnl,positive_weeks=int(np.sum(wr>0)),
                 changed_weeks=int(np.sum(abs(wr)>1e-12)))
    return dict(params=dict(path=path,score=minimum,signal_cap=ceiling,open_floor=bid),
                funnel=funnel,denials=reasons,stats=stats)

def influence(z,args):
    # Diagnostic only. Select the best newly admitted trade AFTER both backtests.
    # Its date is never used by scan, gates, or any reported trading policy.
    def schedule(tag):
        path,minimum,ceiling,bid = CONFIGS[tag]
        ids,_ = gates(z,path,minimum,ceiling)
        days = z[ids,0].astype(int)
        ids = ids[np.r_[True, days[1:]!=days[:-1]]]
        d,k,j = z[ids,:3].astype(int).T
        price = z[ids,13]
        quote = args[0][d,j,k+1,0]/100.
        ok = (quote>=bid*price)&(quote<=price*1.005+.000001)
        orders = np.full((1,sim.T),-1,np.int32)
        orders[0,d[ok]] = ids[ok]
        return orders
    def execute(orders):
        return sim.execute(2,sim.start,sim.T,SLIP,True,orders,
                           np.array([[0,EXIT,SIZING]],np.int32),False,z,*args)
    strict = execute(schedule('second_strict'))[4]
    orders = schedule('second_band25')
    wide = execute(orders)[4]
    before = {int(t[3]) for t in strict}
    after = {int(t[3]) for t in wide}
    top = max((t for t in wide if t[8]>=0 and int(t[3]) not in before),key=lambda t:t[12])
    d,k,j = map(int,top[:3])
    orders[0,d] = -1
    result = execute(orders)
    return dict(ex_post_diagnostic_only=True, added=len(after-before),displaced=len(before-after),
                omitted_entry=date(d)+' '+time5(k),code=m.codes[j],one_trade_yuan=top[12],
                without_entry_day_yuan=result[3][-1,0]-sim.CASH,
                without_entry_day_stats=sim.stat(result[0]))

def main():
    x = r.history()
    tape = m.loadbars('r')
    assert date(sim.start)=='2024-01-02' and date(sim.T-1)=='2026-12-25'
    z,counts,checks = collect(x,tape)
    print('paths',counts,'prefix',checks,flush=True)
    audit = parity(z)
    print('cache',audit,flush=True)
    args = market_inputs(x,tape)
    rows = {k:[] for k in ('signals','trades','weeks')}
    report = dict(start=date(sim.start),end=date(sim.T-1),days=sim.T-sim.start,
                  cash=sim.CASH,slippage=SLIP,exit=sim.EXITS[EXIT].tolist(),
                  size=sim.SIZES[SIZING].tolist(),supply=counts,prefix_checks=checks,
                  parity=audit,runs={})
    for name,cfg in CONFIGS.items():
        out = run(name,cfg,z,args,rows)
        report['runs'][name]=out
        print(name,out['funnel'],round(out['stats']['profit_yuan'],2),flush=True)
    report['second_band25_influence']=influence(z,args)
    print('diagnostic only', report['second_band25_influence'],flush=True)
    report['sha256'] = {str(p.relative_to(HERE.parents[1])).replace(chr(92),'/'):
        hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (Path(__file__).resolve(), R3/'laiqu/research.py',R3/'sim.py',R3/'market.py',
                  R3/'history.py',m.path/'laiqu/events.npz')}
    for name,values in rows.items():
        dump(name+'.csv',values)
    (OUT/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,
                                            allow_nan=False)+'\n', encoding='utf-8')

if __name__ == '__main__':
    main()
