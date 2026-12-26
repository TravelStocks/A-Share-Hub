"""Rerank frozen annual predictions on 09:35 candidates, then re-execute each cash account."""
from pathlib import Path
import csv, json, sys, hashlib
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
R4 = WORK/'round4/build'
SITE = WORK.parent/'outputs/A-Share-Hub/frontier/study'
sys.path.insert(0,str(WORK/'round3'))
import market as m
import numpy as np

ds = m.dates[m.offset:]
start = int(ds.searchsorted('2024-01-02'))
week = ((ds-ds[start]).days.to_numpy()+ds[start].day_of_week)//7
assert str(ds[-1].date())=='2026-12-25' and len(ds)-start==723
tape = m.loadbars('r')
with np.load(m.path/'daily.npz') as daily, np.load(m.path/'features.npz') as feat:
    close,fac,st,g = [daily[k] for k in ['cl','fac','st','groups']]
    amount,volume = daily['amt']/1.e8,daily['vol']
    up,dn,ref = [feat[k][m.offset:] for k in ['up','down','ref']]

def pick():
    # No label or fill filters. The fitted scores are from models trained before each year.
    audit = json.loads((R4/'training.json').read_text())
    assert all(a['lastLabel'] < a['first'] for a in audit)
    assert {2024,2025,2026} <= {a['year'] for a in audit}
    rows = np.load(R4/'records.npy',mmap_mode='r')
    pred = np.load(R4/'pred.npy',mmap_mode='r')
    flag = (rows[:,0]>=start)&(rows[:,1]==0)&((rows[:,3]&4)!=0)
    selected = rows[flag]
    a,b,p = pred[flag].T
    score = .35*(a+b)+.022*(p-.5)
    assert np.isfinite(score).all()
    stored = np.load(R4/'learned.npy',mmap_mode='r')[:,0,2,3,0]
    with np.load(R4/'pool.npz') as pool:
        universe = pool['env'][:,0,:2]
    picks = np.full(len(ds),-1,int)
    signal_count = 0
    for d in range(start,len(ds)):
        i = m.offset+d
        t = tape[d,:,0]  # 09:30-09:35 completed; no later intraday inputs
        with np.errstate(divide='ignore',invalid='ignore'):
            ret = t[:,3]/100./ref[d]-1
        valid = (t[:,3]>0)&(st[i-1]==0)&np.isfinite(ret)&(g[i-1]>0)&(abs(ret)<=.21)
        n = int(np.sum(valid&(abs(ret)>.0001)))
        assert n>=1500
        br = np.sum(valid&(ret>.0001))/n
        avg = ret[valid].mean()
        assert np.array_equal(np.array([br,avg],dtype='f'),universe[d]),d
        left,right = np.searchsorted(selected[:,0],[d,d+1])
        # Recreate the complete first-bar candidate list independently. Same-day risk flag,
        # reference and factor are assumed known at the open. No later candle is accessed.
        y = i-1
        group = g[y]
        o,h,l,c = t[:,:4].T/100.
        traded = t[:,5]/1.e6
        vol = t[:,4]
        adv = amount[i-5:i].mean(axis=0,dtype='d').astype('f')
        with np.errstate(divide='ignore',invalid='ignore'):
            trend = close[y]*fac[y]/(close[i-21]*fac[i-21])-1
            speed = c/o-1
            rv = traded/adv/((1/48)**.70)
            avgpx = np.clip(traded*1.e8/vol,l,h)
        base = (adv>=.5)&(amount[y]>=.4)&(close[y]>=2)&(volume[i-21:i]>0).all(axis=0)
        base &= np.isfinite(trend)&(st[y]==0)&(st[i]==0)&(fac[i]==fac[y])&(ref[d]>0)
        base &= (o>0)&(o>=dn[d]-.001)&(o<=up[d]+.001)&valid
        peers = np.bincount(group,weights=valid)[group]-1
        strong = np.bincount(group,weights=valid&(ret>=.02))[group]-(ret>=.02)
        fresh = base&(vol>0)&(c>dn[d]+.005)&(c<up[d]-.005)&(peers>=4)&(c>=2)&(abs(speed)<.25)
        names = np.flatnonzero(fresh&(strong>=1)&(ret>=.045)&(traded>.8)&(rv>=1)&(c>=avgpx)&(h<up[d]-.001))
        assert np.array_equal(names,selected[left:right,2]),(d,names,selected[left:right,2])
        signal_count += len(names)
        j = int(selected[left+np.argmax(score[left:right]),2]) if right>left else -1
        assert j==stored[d],d
        if j>=0:
            assert ret[j]>=.045 and t[j,5]>.8e6 and t[j,1]/100.<up[d,j]-.001
        if universe[d,0]>=np.float32(.55) and universe[d,1]<np.float32(.0125):
            picks[d] = j
    return picks,signal_count

def stamp(d,k):
    minute = 570+5*k+90*(k>=24)
    return f'{ds[d].date()} {minute//60:02d}:{minute%60:02d}'

def fee(value,sell):
    return max(5.,value*.0003)+value*(.00101+.0005*sell)

def avg_fill(bar):
    """Amount is in 100 yuan, volume in individual shares. Ignore unquoted bars."""
    if bar[4]<=0:
        return 0.,False
    assert bar[5]>0 and 0<bar[2]<=bar[1]
    raw = int(bar[5])*100./int(bar[4])
    lo,hi = int(bar[2])/100.,int(bar[1])/100.
    bounded = min(hi,max(lo,raw))
    assert lo<=bounded<=hi and np.isfinite(bounded)
    return bounded,bounded!=raw

def walk(picks,budget,average,cap,full,lock_high,vwap_policy=None):
    # One position. Do not replace a candidate when an earlier sale spills into its entry bar.
    cash = nav = peak = cp = 100000.
    worst = cw = fees = 0.
    ret,dd,cd = np.zeros((3,week[-1]+1))
    stock = -1
    qty = 0.
    fills,logs = [],[]
    clips = splits = delays = rejects = overlap = attempts = locked_count = 0
    over_buy = over_sell = below = above = quote_band = 0
    small = limit = 0
    accepted_low = accepted_high = clip_buy = clip_sell = 0
    worst_over = max_weight = 0.
    assert vwap_policy in (None,'vwap_band','vwap_open')
    maxbuy = maxsell = 0.
    for d in range(start,len(ds)):
        w = int(week[d])
        if d==start or week[d-1]!=w:
            ws = wp = wc = nav
            locked = False
        i = m.offset+d
        if stock>=0:
            factor = fac[i,stock]/fac[i-1,stock]
            assert factor>0 and np.isfinite(factor)
            qty *= float(factor)
            mark /= float(factor)
        for k in range(48):
            if k==1 and picks[d]>=0:
                if locked:
                    locked_count += 1
                elif stock>=0:
                    overlap += 1
                else:
                    attempts += 1
                    j = int(picks[d])
                    sig = tape[d,j,0]
                    upper,lower = sig[3]*.0101,sig[3]*.0099
                    budget_cash = min(nav*budget,cash-6.)
                    wanted = int(min(budget_cash/(upper*1.00131),sig[4]*.01)/100)*100
                    bar = tape[d,j,k]
                    o = bar[0]/100.
                    if vwap_policy:
                        px,adjusted = avg_fill(bar)
                    else:
                        px = sum(map(int,bar[:4]))/400. if average else o
                    take = min(wanted,int(bar[4])//10000*100) if cap else wanted
                    value = px*take
                    cost = fee(value,0)
                    minimum = 200 if m.codes[j].startswith('68') else 100
                    # vwap_open commits on an eligible opening quote even if the full
                    # five-minute average leaves the range. Never resize at the average.
                    price_ok = vwap_policy=='vwap_open' or lower-1e-7<=px<=upper+1e-7
                    if (take>=minimum and bar[4]>0 and dn[d,j]+.001<o<up[d,j]-.001
                        and lower-1e-7<=o<=upper+1e-7 and price_ok
                        and value+cost<=cash):
                        if vwap_policy:
                            clip_buy += int(adjusted)
                            accepted_low += int(px<lower-1e-7)
                            accepted_high += int(px>upper+1e-7)
                            worst_over = max(worst_over,abs(px/(sig[3]/100.)-1))
                            max_weight = max(max_weight,value/nav)
                        stock,qty,entry,mark = j,float(take),d,px
                        clips += int(take<wanted)
                        part = 0
                        old = cash
                        cash -= value+cost
                        fees += cost
                        maxbuy = max(maxbuy,take/float(bar[4]))
                        over_buy += int(take>bar[4]*.01)
                        first = [stamp(d,k),m.codes[j],px,take,value/nav,cost]
                        fills.append([stamp(d,k),m.codes[j],'B',wanted,take,px,cost,int(bar[4]),cash])
                    else:
                        rejects += 1
                        below += int(px<lower-1e-7)
                        above += int(px>upper+1e-7)
                        quote_band += int(not (lower-1e-7<=o<=upper+1e-7))
                        small += int(take<minimum)
                        limit += int(o<=dn[d,j]+.001 or o>=up[d,j]-.001)
            if stock<0:
                if k>=1 or picks[d]<0:
                    break
                continue
            j = stock
            bar = tape[d,j,k]
            o,h,l,c = [int(x)/100. for x in bar[:4]]
            risk_cash,risk_qty = cash,qty
            if d>entry:
                vol = int(bar[4])
                take = qty if not cap or qty<=vol*.01 else min(int(qty//100),vol//10000)*100
                if vol<=0 or o<=dn[d,j]+.001 or take<=0:
                    delays += 1
                else:
                    if vwap_policy:
                        px,adjusted = avg_fill(bar)
                        clip_sell += int(adjusted)
                    else:
                        px = sum(map(int,bar[:4]))/400. if average else o
                    value = take*px
                    cost = fee(value,1)
                    risk_cash -= cost
                    cash += value-cost
                    fees += cost
                    maxsell = max(maxsell,take/vol)
                    over_sell += int(take>vol*.01)
                    fills.append([stamp(d,k),m.codes[j],'S',qty,take,px,cost,vol,cash])
                    qty -= take
                    part += 1
                    if qty==0:
                        splits += int(part>1)
                        logs.append(first+[stamp(d,k),px,take,cost,cash-old])
                        stock = -1
            if not full:
                risk_cash,risk_qty = cash,qty
            if risk_qty>0 and c>0:
                top,bottom = risk_cash+risk_qty*h,risk_cash+risk_qty*l
                wp,peak = max(wp,top),max(peak,top)
                dd[w] = min(dd[w],bottom/wp-1)
                worst = min(worst,bottom/peak-1)
            if c>0:
                mark = c
            if k==47 and close[i,j]>0:
                mark = float(close[i,j])
            nav = cash+qty*mark
            wp,peak = max(wp,nav),max(peak,nav)
            wc,cp = max(wc,nav),max(cp,nav)
            dd[w] = min(dd[w],nav/wp-1)
            cd[w] = min(cd[w],nav/wc-1)
            worst,cw = min(worst,nav/peak-1),min(cw,nav/cp-1)
            locked |= (dd[w] if lock_high else cd[w])<=-.035
        ret[w] = nav/ws-1
    assert abs(np.prod(1+ret)*100000-nav)<.0001,(nav,np.prod(1+ret)*100000)
    assert not cap or max(maxbuy,maxsell)<=.01+1.e-12
    assert len(logs)+int(stock>=0)==attempts-rejects
    assert len(logs)==0 or all(t[0][:10]<t[6][:10] for t in logs)
    balance = 100000.
    for t in fills:
        balance += (1 if t[2]=='S' else -1)*t[4]*t[5]-t[6]
        assert abs(balance-t[-1])<.001 and balance>=0
    metric = dict(budget=budget,ret=ret.mean(),dd=dd.mean(),closeDd=cd.mean(),worst=dd.min(),
                  mdd=worst,closeMdd=cw,total=nav/100000-1,trades=len(logs),open=int(stock>=0),
                  fees=fees,clipped=clips,split=splits,delays=delays,denied=rejects,
                  locked=locked_count,overlap=overlap,maxBuy=maxbuy,maxSell=maxsell,
                  buyOver=over_buy,sellOver=over_sell,below=below,above=above,openOutside=quote_band,
                  small=small,limit=limit)
    if vwap_policy:
        assert full and cap and lock_high and budget==.85
        if vwap_policy=='vwap_band':
            assert accepted_low+accepted_high==0
        assert abs(sum(t[-1] for t in logs)+100000.-cash)<1.e-6 and stock<0
        assert len(logs)+rejects+overlap+locked_count==int((picks>=0).sum())
        metric.update(price='VWAP',checkAverage=vwap_policy=='vwap_band',
                      avgClipBuy=clip_buy,avgClipSell=clip_sell,
                      filledBelow=accepted_low,filledAbove=accepted_high,
                      maxAbsFillGap=worst_over,maxWeight=max_weight)
    return metric,ret,cd,dd,logs,fills

def verify(base):
    # Only after rerunning the full account do we open the published ledger for comparison.
    _,ret,cd,dd,logs,_ = base
    with (SITE/'moon-risk-trades.csv').open(encoding='utf-8-sig') as f:
        published = list(csv.reader(f))[1:]
    assert len(published)==len(logs)==179,(len(published),len(logs))
    for a,b in zip(logs,published):
        assert a[:2]==b[:2] and a[6]==b[6]
        assert np.allclose(a[2:6]+a[7:],np.array(b[2:6]+b[7:],float),atol=1e-6,rtol=1e-10)
    expected = np.loadtxt(SITE/'moon-risk-weeks.csv',delimiter=',',skiprows=1,usecols=(1,2,5))
    error = abs(expected-np.column_stack([ret,cd,dd])).max()
    assert error<1e-7,error
    return float(error)

def main():
    picks,count = pick()
    base = walk(picks,.85,False,False,False,False)
    print('original',base[0],flush=True)
    err = verify(base)
    summary = dict(start=str(ds[start].date()),end=str(ds[-1].date()),weeks=len(base[1]),
                   days=len(ds)-start,matched=179,maxWeekError=err,signals=int((picks>=0).sum()),candidates=count,
                   baseline=base[0],scenarios={},budgets=[])
    with (HERE/'weeks.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['scenario','monday','ret','closeDd','highLowDd'])
        for w,values in enumerate(zip(*base[1:4])):
            writer.writerow(['baseline',np.datetime64('2024-01-01')+np.timedelta64(7*w,'D'),*values])
        for name,args in [('cap_only',(False,True,False,False)),('old_lock_high',(False,False,False,True)),
                          ('full_open',(False,False,True,True)),('full_open_cap',(False,True,True,True)),
                          ('ohlc4_no_cap',(True,False,True,True)),('cap_close_lock',(True,True,True,False)),
                          ('participation',(True,True,True,True))]:
            result = walk(picks,.85,*args)
            print(name,result[0],flush=True)
            summary['scenarios'][name]=result[0]
            for w,values in enumerate(zip(*result[1:4])):
                writer.writerow([name,np.datetime64('2024-01-01')+np.timedelta64(7*w,'D'),*values])
            if name in ('participation','cap_only'):
                filename = 'fills.csv' if name=='participation' else 'cap_only.csv'
                with (HERE/filename).open('w',encoding='utf-8-sig',newline='') as sink:
                    detail = csv.writer(sink)
                    detail.writerow(['bar_start','code','side','requested','filled','ohlc4','cost','volume','cash'])
                    detail.writerows(result[5])
    for p in range(81,90):
        summary['budgets'].append(walk(picks,p/100,True,True,True,True)[0])
    assert summary['budgets'][4]==summary['scenarios']['participation']
    for name in ('vwap_band','vwap_open'):
        trial = walk(picks,.85,False,True,True,True,vwap_policy=name)
        summary['scenarios'][name]=trial[0]
        print(name,trial[0],flush=True)
    summary['sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [
        Path(__file__),R4/'pred.npy',R4/'records.npy',R4/'training.json',R4/'learned.npy',R4/'pool.npz']}
    (HERE/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')

if __name__=='__main__':
    main()
