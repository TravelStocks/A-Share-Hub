"""Recreate event snapshots from deliberately truncated tape. No ranking model or labels."""
import sys
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
R7 = HERE.parent
BUILD = R7 / "build"
sys.dont_write_bytecode = True
sys.path[:0] = [str(R7), str(R7.parent/"round3")]
import market as M
import moon, bibabu, laiqu

SLOTS = [0,1,2,3,5,8,11,17,22,29,38,44]
BOOKS = [moon,bibabu,laiqu]
TITLES = sum([b.TITLES for b in BOOKS],[])


def totals(group, valid, weight):
    buckets = np.zeros(int(group.max())+1)
    np.add.at(buckets,group[valid],weight[valid])
    return buckets[group]


def breadth(change, valid):
    return ((change>.0001)&valid).sum()/max(1,((abs(change)>.0001)&valid).sum())


def historical(p, ref_history, day, turn, morning):
    # p contains the preceding 21 sessions only. Status and adjustment factors
    # are the only current-day daily observations passed to this calculation.
    st, fac, g = p['st'], p['fac'], p['groups'][-1]
    today_st, today_fac, ref = morning
    growth = np.asarray(M.codes.str.startswith(('30','68')))
    upshift = np.where(growth,.2,.1)
    def cents(z):
        return np.floor(100*z+.50001)/100
    downshift = np.where((day<'2026-07-06') & (today_st==1) & ~growth,.05,upshift)
    close = p['cl']
    adjusted = (close*fac).astype('f')
    ref_check = cents(adjusted[-1]/today_fac)
    seen = np.isfinite(ref_check)
    assert np.array_equal(ref_check[seen],ref[seen])
    money = p['amt']/1.e8
    hi, lo = p['hi'], p['lo']
    limit = cents(ref_history*(1+upshift))
    hit = (hi>=limit-.001)&(st==0)
    sealed = (close>=limit-.001)&(st==0)
    change = close/ref_history-1
    prior = change[-1]
    old = (st[-2]==0)&(p['groups'][-2]>0)&(abs(prior)<=.21)
    idx = p["idx"][-20:,0]
    x = dict(main=~growth,growth=growth,ref=ref,up=cents(ref*(1+upshift)),
             down=cents(ref*(1-downshift)),prior=prior,amt=money[-1],turn=turn,
             limit=sealed[-1],hit=hit[-1],first=sealed[-1]&~sealed[-2],
             sealed5=sealed[-5:].sum(0).astype('f'),hit5=hit[-5:].sum(0).astype('f'),
             risk20=change[-20:].std(0,ddof=1).astype('f'),yLow=lo[-1],yHigh=hi[-1])
    for n in (3,5,10,20):
        x['r'+str(n)] = adjusted[-1]/adjusted[-1-n]-1
        if n>=5:
            x['ma'+str(n)] = adjusted[-n:].mean(0,dtype='d').astype('f')/fac[-1]
        if n in (5,20):
            x['adv'+str(n)] = money[-n:].mean(0,dtype='d').astype('f')
            x['high'+str(n)] = (hi[-n:]*fac[-n:]).max(0).astype('f')/fac[-1]
    x['low5'] = (lo[-5:]*fac[-5:]).min(0).astype('f')/fac[-1]
    good = (st[-1]==0)&(g>0)&np.isfinite(x['r5'])
    x['lead'] = (x['r5']-totals(g,good,x['r5'])/np.maximum(1,totals(g,good,good))).astype('f')
    prior_ok = (st[-1]==0)&(g>0)&(ref>0)
    active = (prior_ok & (today_st==0)&(today_fac==fac[-1]) & (close[-1]>=2) &
              (money[-1]>=.4)&(x['adv5']>=.5)&(p['vol']>0).all(0)&np.isfinite(x['r20']))
    return x,g,active,prior_ok,breadth(prior,old),idx[-1]/np.float32(idx.mean())-1


def reconstruct(context, bars, old_volume, first_breadth):
    const,g,active,broad,ybr,trend = context
    k = bars.shape[1]-1
    o,h,l,c = [bars[:,:,j]/100 for j in range(4)]
    vol, amt = bars[:,:,4],bars[:,:,5]
    op, last = o[:,0],c[:,-1]
    r,up,dn = const['ref'],const['up'],const['down']
    ret = last/r-1
    eligible = broad & (last>0)&(abs(ret)<=.21)
    assert (eligible&(abs(ret)>.0001)).sum()>=1500
    market = ret[eligible].mean()
    br = breadth(ret,eligible)
    high = np.maximum(op,h.max(1))
    low = np.where(l>0,l,np.inf).min(1)
    ph = np.maximum(op,h[:,:k].max(1)) if k else op
    pl = np.where(l[:,:k]>0,l[:,:k],np.inf).min(1) if k else op
    prev = c[:,k-1] if k else op
    locked = last>=up-.001
    winners = eligible & const['limit']
    num = (eligible&locked).sum()
    env = [br,market,br-ybr,trend,(eligible&(last<=dn+.001)).sum(),num,
           ret[winners].mean() if winners.any() else 0.,ret[eligible].std(),
           num/max(1,(eligible&(high>=up-.001)).sum()),br-first_breadth if k else 0.]
    def others(a):
        return totals(g,eligible,a)-a
    peers = others(eligible)
    n = np.maximum(1,peers)
    shares = vol.sum(1)
    value = amt.sum(1)
    cash = value/1.e6
    rv = shares/np.maximum(100,old_volume)
    pulse = vol[:,-1]/np.maximum(100,vol[:,max(0,k-5):k].mean(1)) if k else rv
    vw = np.clip(100.*value/np.maximum(1,shares),low,high)
    pvw = np.clip(100.*amt[:,:k].sum(1)/np.maximum(1,vol[:,:k].sum(1)),pl,ph) if k else op
    speed = last/(c[:,k-3] if k>=3 else op)-1
    x = dict(const,k=k,breadth=br,market=market,op=op,gap=op/r-1,high=high,low=low,last=last,
             prev=prev,priorHigh=ph,priorLow=pl,high10=h[:,:2].max(1),
             last3High=h[:,max(k-3,0):k].max(1) if k else op,
             last3Low=np.where(l[:,max(k-3,0):k]>0,l[:,max(k-3,0):k],np.inf).min(1) if k else op,
             barOpen=o[:,-1],barHigh=h[:,-1],barLow=l[:,-1],barCash=amt[:,-1]/1.e6,
             cash=cash,rv=rv,pulse=pulse,vwap=vw,prevVW=pvw,speed=speed,move=last/op-1,
             ret=ret,away=last/vw-1,bounce=last/low-1,fade=last/high-1,
             sectorR=others(ret)/n-market,sectorN=peers,sectorBreadth=others(ret>.0001)/n,
             strong=others(ret>=.02),boards=others(locked))
    valid = (active & eligible & (op>0)&(op>=dn-.001)&(op<=up+.001)&(peers>=4)&
             (cash>=.12)&(vol[:,-1]>0)&(last>=2)&(last>dn+.005)&(last<up-.005)&
             (abs(speed)<.25)&(prev>0)&np.isfinite(low)&(vw>0))
    scores = np.full((len(g),12),np.nan,'f')
    for m,book in enumerate(BOOKS):
        selected,grade = book.scan(x)
        allow = valid if m==0 else valid&x["main"]
        for j,signal in enumerate(selected):
            pick = signal&allow
            assert np.isfinite(grade[j,pick]).all()
            scores[pick,4*m+j] = grade[j,pick]
    risk = np.maximum(.01,x['risk20'])
    x.update(last=np.log(last),activity=np.log(rv),pulse=np.log(pulse),amt=np.log(cash),
        barShare=x['barCash']/cash,avg5=np.log(x['adv5']),expansion=x['adv5']/x['adv20'],
        proximity=(up-last)/r,range_=(high-low)/r,reversal=last/prev-1,
        sectorAdj=ret-market-x['sectorR'],inBar=last/o[:,-1]-1,breakout=last/ph-1,
        barpos=(last-l[:,-1])/np.maximum(.01,h[:,-1]-l[:,-1]),daypos=(last-low)/np.maximum(.01,high-low),
        rel5=last/x['ma5']-1,rel20=last/x['ma20']-1,prevDay=last/x['yHigh']-1,
        dist5=last/x['high5']-1,dist20=last/x['high20']-1,vel=x['move']/risk,gapZ=x['gap']/risk)
    return scores,np.array(env),x


def main():
    info = json.loads((BUILD/'names.json').read_text(encoding='utf8'))
    names = info['features']
    assert names[-12:]==TITLES and len(names)==70
    def read(file,dtype,n):
        return np.memmap(BUILD/file,dtype=dtype,mode='r').reshape(info['rows'],n)
    ids = read('ids.i32','i4',4)
    score = read('scores.f32','f4',12)
    frame = read('input.f32','f4',len(names))
    with np.load(BUILD/'state.npz') as state:
        env,counts = state['env'],state['count']
    code = ids[:,0]*12+ids[:,1]
    assert np.all(code[1:]>=code[:-1])
    assert np.all((code[1:]!=code[:-1]) | (ids[1:,2]>ids[:-1,2]))
    with np.load(M.path/'daily.npz') as archive:
        daily = {a:archive[a] for a in ['st','fac','amt','vol','groups','cl','hi','lo','idx']}
    with np.load(M.path/'features.npz') as f:
        refs = f['ref']
    with np.load(R7.parent/'round5/floatdata/float.npz') as fp:
        turn = fp['turnover']
    tape = M.loadbars('r')
    # Fixed calendar anchors, selected without regard to signals, labels or returns.
    seeds = [f"{y}-{m}" for y in range(2022,2027) for m in ("03-01","06-15","10-10","12-15")]
    seeds += ['2024-01-02','2024-10-08','2026-09-30','2026-12-11','2026-12-25']
    indices = sorted(set(M.dates.searchsorted(s) for s in seeds))
    report = dict(anchors=[],slots=SLOTS,observations=0,rows=0,snapshots=0,rankLists=0,
                  maxEnvError=0.,maxScoreError=0.,maxFeatureError=0.,features=names,
                  discrepancies=[],books=[m.__name__ for m in BOOKS])
    checks = np.zeros(12,int)
    for i in indices:
        d = i-M.offset
        day = str(M.dates[i].date())
        history = {key:data[i-21:i].copy() for key,data in daily.items()}
        ctx = historical(history,refs[i-21:i],day,turn[i-1],(daily['st'][i],daily['fac'][i],refs[i]))
        old = tape[d-20:d,:,:,4].sum(0,dtype=np.int64).cumsum(1)/20
        report['anchors'].append(day)
        opening = 0.
        for u,k in enumerate(SLOTS):
            prefix = tape[d,:,:k+1,:].copy()
            s,e,x = reconstruct(ctx,prefix,old[:,k],opening)
            if not u:
                opening = e[0]
            a,b = code.searchsorted([d*12+u,d*12+u+1])
            saved = ids[a:b]
            live = np.isfinite(s)
            picks = np.flatnonzero(live.any(1))
            mask = live[picks]
            flags = (mask * (1<<np.arange(12))).sum(1)
            checks += live.sum(0)
            report['snapshots'] += 1
            report['observations'] += len(live)
            report['rows'] += len(picks)
            def fail(msg):
                report['discrepancies'].append([day,k,msg])
            error = float(np.max(abs(env[d,u]-e)))
            report['maxEnvError'] = max(report['maxEnvError'],error)
            if not error<1.e-9: fail("state")
            if not np.array_equal(counts[d,u],live.sum(0)): fail("pattern counts")
            if not np.array_equal(saved[:,2],picks):
                fail("stock mismatch "+str(np.setxor1d(saved[:,2],picks)[:10]))
                continue
            if not np.array_equal(saved[:,3],flags): fail("mask")
            if not len(picks): continue
            expected = np.column_stack([x[z][picks] for z in names[:47]]+
                         [np.tile([k,*e],(len(picks),1)),mask]).astype('f')
            expected[~np.isfinite(expected)] = np.nan
            for label,left,right in [('Feature',expected,frame[a:b]),('Score',s[picks],score[a:b])]:
                bad = ~np.isclose(left,right,atol=2.e-7,rtol=1.e-6,equal_nan=True)
                if bad.any(): fail(label+" "+str(np.flatnonzero(bad.any(0))))
                field = 'max'+label+'Error'
                report[field] = max(report[field],float(np.nanmax(abs(left-right))))
            for j in range(12):
                def order(v):
                    idx = np.flatnonzero(np.isfinite(v))
                    return picks[idx[np.argsort(-v[idx],kind='stable')]]
                actual = order(score[a:b,j])
                if not np.array_equal(actual,order(s[picks,j])): fail("rank "+TITLES[j])
                report["rankLists"] += int(len(actual)>0)
    report.update(patterns=dict(zip(TITLES,checks.tolist())),passed=not report['discrepancies'])
    (HERE/'prefix.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
    print(report['snapshots'],report['rows'],report['rankLists'],len(report['discrepancies']),report['discrepancies'][:6])
    if not report['passed']: sys.exit(1)


if __name__=='__main__':
    with np.errstate(all='ignore'):
        main()
