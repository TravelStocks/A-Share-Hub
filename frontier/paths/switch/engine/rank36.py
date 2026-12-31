"""Independent R36 nomination, ranking and account switch checks.

Rebuild every time-window nomination using groupwise maxima and suffix minima.
Switch accounts start afresh and follow the original timing and sizing plans.
No rank, trader, execution engine, or fitted model code from R36 is imported.
"""
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
from functools import lru_cache
import os,sys,json
sys.dont_write_bytecode=True
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
root=Path(__file__).resolve().parent
build=root/'build'
pub=root/'release'
prior=root.parent/'round35'
sys.path.insert(0,str(prior))
from verify35 import calendar,allowed,np,read
from audit36 import ledger
from audit26 import DUE,Holding,pricing,costs,extend
starts=(0,1,2,5,8,11,17,24,35)
shape=(10,9,9,20)
keys=int(np.prod(shape))
models=('moon','bibabu','laiqu')


# Roll forward the R26 independent ledger without asking for orders or stats
# from an alternative book. Preserve fee, mark, stop and carry handling.
def funding(s,cfg,selected):
    n = int(s.weeks[s.end-1]) + 1
    weekly = np.zeros((n, 2))
    ledger = np.zeros((s.end - s.first, 20))
    ledger[:, 11::3] = -1
    pos, orders, checks = {}, [], []
    cnt = Counter()
    cash = value = peak = week_peak = monday = 100000.
    fees = max_weight = max_buy = max_sell = mdd = 0.
    exposure = []
    for d in range(s.first, s.end):
        week = s.weeks[d]
        if d == s.first or week != s.weeks[d - 1]:
            monday = week_peak = value
            blocked = False
        for p in pos.values():
            factor = float(s.ratio[d, p.sid])
            assert factor > 0
            p.shares *= factor
            p.mark /= factor
            p.cost /= factor
            p.level /= factor
            p.high /= factor
            cnt["adjustments"] += int(factor != 1)
        ix, u, symbol, sale = map(int, selected[d])
        exists = ix >= 0
        at = u + 1 if exists else -1
        status = 11 if cfg.budget[d] == 0 else 0
        before = proposed = -1
        available = 0.
        for k in range(48):
            if not pos and k > at:
                break
            t = d*48 + k
            if k == at:
                cnt["signals"] += 1
                before, available = len(pos), cash
                proposed = min(.95, cfg.budget[d] / 100.)
                if before >= cfg.cap[d]:
                    status = 2
                elif blocked:
                    status = 3
                elif any(p.sid == symbol for p in pos.values()):
                    status = 9
                else:
                    assert 0 <= u <= 44 and sale in DUE
                    raw_day = s.bars(d, symbol)
                    bar, ref = raw_day[k], raw_day[u]
                    assert ref[3] > 0 and ref[4] > 0
                    px = pricing(bar)
                    base = ref[3] / 100.
                    ceiling = base * 1.01 * (1.00031 + .001)
                    budget = max(0., min(value*proposed, cash - 6.))
                    want = int(min(budget / ceiling, ref[4] * .01) / 100) * 100
                    take = min(want, bar[4] // 10000 * 100)
                    cost = costs(px * take, 0)
                    op = bar[0] / 100.
                    if bar[4] <= 0 or not s.down[d, symbol] + .001 < op < s.up[d, symbol] - .001:
                        status = 4
                    elif abs(op / base - 1) > .01000001:
                        status = 5
                    elif take < s.lot[symbol]:
                        status = 6
                    elif px * take + cost > cash:
                        status = 7
                    else:
                        status = 1
                        slot = next(z for z in range(3) if z not in pos)
                        sell = (d+1)*48 + sale
                        debit = px * take + cost
                        cash -= debit
                        assert cash >= 0 and take % 100 == 0 and take <= min(ref[4], bar[4]) * .01
                        fees += cost
                        max_weight = max(max_weight, px * take / value)
                        max_buy = max(max_buy, take / bar[4])
                        extra = int(before > 0)
                        pos[slot] = Holding(symbol, d, take, px, px, float(s.hi[d-1, symbol]),
                                            sell, -debit, extra)
                        cnt["extra"] += extra
                        cnt["peakNames"] = max(cnt["peakNames"], len(pos))
                        cnt["gap"] += int(abs(px / base - 1) > .01000001)
                        cnt["entries"] += 1
                        cnt["noon"] += int(k == 24)
                        orders.append([d, k, symbol, 0, want, take, px, cost, cash, 0, d, sell,
                                       slot, extra, value, proposed, 0, -1, sell, 0, 0])
                cnt["busy"] += int(status == 2)
                cnt["duplicate"] += int(status == 9)
                cnt["denied"] += int(4 <= status <= 7)
            if not pos:
                continue
            # All shares are exposed over the bar, including today's purchase and
            # any shares sold. Same-bar sale proceeds cannot fund that purchase.
            reserve = cash
            top = bottom = assets = 0.
            for z in sorted(pos):
                p = pos[z]
                j = p.sid
                raw_day = s.bars(d, j)
                bar = raw_day[k]
                op, high, low, close, volume, _ = bar
                top += p.shares * (high / 100. if close else p.mark)
                bottom += p.shares * (low / 100. if close else p.mark)
                if t >= p.due and op / 100. > s.down[d, j] + .001 and volume:
                    assert d > p.owner
                    want = p.shares
                    take = want if want <= .01 * volume else min(int(want // 100), volume // 10000)*100
                    if take:
                        px = pricing(bar)
                        fee = costs(px*take, 1)
                        reserve -= fee
                        cash += px*take - fee
                        assert cash >= -1e-7 and take <= volume*.01
                        p.pnl += px*take - fee
                        p.sales += 1
                        p.shares -= take
                        fees += fee
                        max_sell = max(max_sell, take / volume)
                        orders.append([d, k, j, 1, want, take, px, fee, cash, 1 if p.shares else 2,
                                       p.owner, p.due, z, p.carry, value, 0., 0, -1, p.due, 0, 0])
                        if not p.shares:
                            cnt["count"] += 1
                            cnt["wins"] += int(p.pnl > 0)
                            cnt["split"] += int(p.sales > 1)
                            cnt["carryEntries"] += p.carry
                            cnt["carryWins"] += p.carry * int(p.pnl > 0)
                            del pos[z]
                            continue
                if close > 0:
                    p.mark = close / 100.
                if k == 47 and s.close[d, j] > 0:
                    p.mark = float(s.close[d, j])
                if d > p.owner or k == 47:
                    p.high = max(p.high, p.mark)
                if t + 1 == p.due:
                    decision = extend(p, d, k, raw_day, s, int(cfg.rule[p.owner]), int(cfg.horizon[p.owner]))
                    p.due = decision[6]
                    checks.append(decision)
                assets += p.shares * p.mark
            value = cash + assets
            for best, worst in ((reserve+top, reserve+bottom), (value, value)):
                week_peak = max(week_peak, best)
                peak = max(peak, best)
                weekly[week, 1] = min(weekly[week, 1], worst / week_peak - 1.)
                mdd = min(mdd, worst / peak - 1.)
            if weekly[week, 1] <= -cfg.pause[d] / 10000.:
                blocked = True
        row = ledger[d - s.first]
        row[:11] = (value, cash, weekly[week, 1], len(pos), int(blocked), status, ix, at, before,
                    proposed, available)
        for slot, p in pos.items():
            row[11+3*slot:14+3*slot] = (p.sid, p.shares, p.shares*p.mark)
        assert abs(cash + sum(row[13::3]) - value) < 1e-6
        weekly[week, 0] = value / monday - 1.
        exposure.append(1 - cash / value)
        cnt["overlap"] += int(len(pos) > 1)

    ret,dd=weekly.T
    assert cnt['entries']==cnt['count']+len(pos)
    return ret, np.array([ret.mean(),dd.mean(),mdd,value/1e5-1,cnt['count'],dd.min(),
                          ret[-52:].mean(),dd[-52:].mean()]),cnt['entries']


def switch_book(a,s,z,x):
    orders=np.array(a['daily'],float)[:,6].astype(int)
    plans=np.array(a['plan'],int)
    params=np.zeros((s.end,6),int)
    params[s.first:]=plans[:,3:9]
    due,rule,horizon,budget,cap,pause=params.T
    cfg=SimpleNamespace(rule=rule,horizon=horizon,budget=budget,cap=cap,pause=pause)
    idx=np.flatnonzero(orders>=0)+s.first
    active=orders[orders>=0]
    source=active//2
    dates,clock,j,mask=z[source].T
    assert np.array_equal(idx,dates)
    p=x[source,64].astype(int)
    higher=x[source,65]>x[source,6]+np.float32(1e-7)
    still=s.tape[idx,p,clock,3]<np.rint(s.up[idx,p]*100)
    transfer=active%2
    assert np.all((transfer==0)|(higher&still))
    # Lists of daily instructions contain -1 for no order, zero for
    # the initial candidate and one for the contemporaneous peer.
    actions=[transfer,np.zeros_like(active),np.ones_like(active),
             (higher&still).astype(int),np.where(still,transfer,-1),
             np.where(higher&still,1,-1),np.where(transfer,-1,0),
             np.where(transfer,1,-1),np.full_like(active,-1)]
    totals=Counter()
    largest=0.
    scenario=np.array(a['scenario'][0])
    assert len(a['switches'])==9
    used={}
    for c,(kind,out) in enumerate(zip(actions,a['switches'])):
        use=kind>=0
        assert int(use.sum())==out['signals']
        assert int((kind==1).sum())==out['swaps']
        q=np.full((s.end,4),-1,int)
        q[idx[use]]=np.column_stack([source[use]*2+kind[use],clock[use],
                                     np.where(kind[use],p[use],j[use]),np.array(DUE)[due[idx[use]]]])
        key=kind.tobytes()
        if key not in used:
            used[key]=funding(s,cfg,q)
        week,stats,buys=used[key]
        assert buys==out['entries'] and 0<=buys<=out['signals']
        actual=np.array(out['weekly'])
        assert actual.shape==(156,) and len(out['stats'])==8
        np.testing.assert_allclose(actual,week,atol=1e-11,rtol=0)
        np.testing.assert_allclose(out['stats'],stats,atol=1e-9,rtol=0)
        if c==0:
            np.testing.assert_allclose(scenario,stats,atol=1e-9,rtol=0)
            assert np.array_equal(week,np.array(a['weekly'])[:,0])
        if c==8:assert not week.any() and not stats.any()
        largest=max(largest,float(np.max(np.abs(week-actual))))
        totals.update(switches=1,switchWeeks=len(week),switchSignals=out['signals'],
                      switchEntries=buys,switchSwaps=out['swaps'])
    totals.update(distinctWithinAccount=len(used))
    return dict(**totals,maxSwitchError=largest)


def all_switches():
    s=ledger.raw()
    s.bars=lru_cache(maxsize=4096)(lambda d,j:s.tape[d,j].tolist())
    s.market=np.ascontiguousarray(np.load(root.parent/'round34/build/state.npy',mmap_mode='r')[:,:,0,4,None])
    z=np.memmap(prior/'build/rows.bin',dtype='i4',mode='r').reshape(-1,4)
    x=np.memmap(prior/'build/feats.bin',dtype='f4',mode='r').reshape(len(z),96)
    checks={}
    for who in models:
        a=read(pub/f'{who}.json')
        result=checks[who]={}
        for i,(name,item) in enumerate(a['accounts'].items()):
            try:
                result[name]=switch_book(item,s,z,x)
            except Exception as error:
                raise AssertionError((who,name)) from error
            if (i+1)%16==0:print('switches',who,i+1,flush=True)
        del a
        s.bars.cache_clear()
    return checks


def rerank(m,x,v,pred,prior_pred):
    """Rebuild 20 comparisons with explicit eligibility and side flags.

    Maintain saved float32 rounding when computing means, thresholds and ties.
    Zero or negative values below are vetoed by the bar-wise maximum.
    """
    n=len(pred)
    value=np.full((n,20),-1.,np.float32)
    peer=np.zeros((n,20),bool)
    eligible=(x[:,65]>x[:,6]+np.float32(1e-7))&(v[:,14]==0)
    own_prior=np.mean(prior_pred[:,8:10],axis=1)
    own_raw,other_raw,gain_raw,own_d,other_d,gain_d,other_w,gain_w,risk_a,risk_b,fill=pred.T
    est_a=np.mean(pred[:,[0,3]],axis=1)
    est_b=np.mean(pred[:,[1,4,6]],axis=1)
    gain=np.mean(pred[:,[2,5,7]],axis=1)
    correction=(gain-(est_b-est_a))/4
    a,b=est_a-correction,est_b+correction
    value[:,0]=own_prior
    value[:,1]=own_prior
    peer[:,1]=eligible
    value[eligible,2]=own_prior[eligible]
    peer[:,2]=eligible
    value[:,3]=est_a
    value[eligible,4]=est_b[eligible]
    peer[:,4]=eligible

    def compare(i,original,alternate,when=True,margin=0.):
        switch=eligible & when & (alternate>original+margin)
        value[:,i]=original
        value[switch,i]=alternate[switch]
        peer[:,i]=switch

    compare(5,own_raw,other_raw)
    compare(6,own_d,other_d)
    compare(7,a,b)
    compare(8,est_a,est_b,gain>0)
    compare(9,a,b,margin=.003)
    compare(10,a,b,(v[:,24].astype(int)&(1<<m))!=0)
    compare(11,a,b,(v[:,7]>=0)&(v[:,4]>=0)&(x[:,65]<.08))
    compare(12,a,b)
    reject=np.minimum(np.minimum(a,b),np.minimum(est_a,est_b))<=0
    value[reject,12]=-1.
    compare(13,a-.04*(risk_a-.2).clip(min=0),b-.04*(risk_b-.2).clip(min=0))
    compare(14,np.minimum(own_d,a)-.003,np.minimum(other_d,b)-.003)
    compare(15,a,b,fill>=.90)
    compare(16,a,b,(np.minimum(np.minimum(gain_raw,gain_d),gain_w)>0)&(v[:,7]>0))
    peer[:,17]=eligible&(est_a<=0)&(b>0)
    value[:,17]=np.where(peer[:,17],b,a)
    c=(gain_w-other_w+own_d)/4
    compare(18,own_d-c,other_w+c)
    peer[:,19]=eligible&(gain>.003)&(b>0)
    value[peer[:,19],19]=gain[peer[:,19]]
    assert np.all(~peer|eligible[:,None])
    return value,peer


def pool(m, z, x, pred, state, cuts, sel, coverage):
    """Find group maxima, break ties by row number, then take suffix minima over time."""
    t, start23, start = map(int, (cuts[-1], cuts[0], cuts[4]))
    assert sel.shape == (keys, t) and (sel[:, :start23] == -1).all()
    assert np.issubdtype(sel.dtype, np.signedinteger)
    encoded = z[:, 3]
    modes = (encoded>>(10*m))&1023
    active = (modes > 0) & (z[:, 0] >= start)
    assert int(active.sum()) == coverage["counts"][m]
    assert len(np.unique(z[active, 0])) == coverage["dates"][m]
    raw=np.array([np.count_nonzero(modes&(1<<i)) for i in range(10)])
    samples=dict(total=int((modes>0).sum()),byMode=raw.tolist())
    allowed_now = allowed(m, state)[start23:]
    result = dict(keys=keys, days=t-start23, cells=keys*(t-start23), rawChecks=samples,
                  periods=[], events=int(active.sum()), ties=0, signals=0, evaluationSignals=0)
    tape = sel.reshape(*shape, t)
    sentinel = len(z)*2
    for mode in range(10):
        rows = np.flatnonzero((modes & (1 << mode) > 0) & (z[:, 0] >= start23)).astype(np.int32)
        d, k, j = z[rows, :3].T
        # Every event type can be recorded at most once per stock/day/model.
        u = d.astype(np.int64)*10000 + j
        assert np.unique(u).size == len(u)
        slots = (d-start23)*45 + k
        length = (t-start23)*45
        leaders = np.full((length, shape[-1]), sentinel, dtype="i4")
        tie_count = 0
        for r in range(shape[-1]):
            values=pred[0][rows,r]
            assert values.dtype == np.float32 and np.isfinite(values).all()
            maxima = np.zeros(length, np.float32)
            np.maximum.at(maxima, slots, values)
            best = (values > 0) & (values == maxima[slots])
            np.minimum.at(leaders[:, r], slots[best], (2*rows[best]+pred[1][rows[best],r]))
            tie_count += int(best.sum()-np.count_nonzero(maxima))
        # Stored candidate IDs increase with day, bar, then symbol. A suffix
        # minimum over permitted bars therefore takes the first eligible bar.
        possible = leaders.reshape(t-start23, 45, 1, shape[-1])
        suffix = np.full((t-start23, 9, shape[-1]), sentinel, "i4")
        signals = period_signals = checked = 0
        for k0 in range(44, -1, -1):
            np.minimum(suffix, possible[:, k0], where=allowed_now[:, k0, :, None], out=suffix)
            if k0 not in starts:
                continue
            begin = starts.index(k0)
            saved = tape[mode, begin, :, :, start23:].transpose(2, 0, 1)
            actual = np.where(suffix == sentinel, -1, suffix)
            if not np.array_equal(actual, saved):
                day, gate, rank = np.argwhere(actual != saved)[0]
                loc = (day, gate, rank)
                raise AssertionError((models[m], mode, begin, int(gate), int(rank),
                                      int(day+start23), saved[loc], actual[loc]))
            checked += actual.size
            signals += int((actual != -1).sum())
            period_signals += int((actual[start-start23:] != -1).sum())
        result["periods"].append(dict(mode=mode, rows=len(rows), equalTop=tie_count, cells=checked,
                                      signals=signals, evaluationSignals=period_signals))
        result["signals"] += signals
        result["evaluationSignals"] += period_signals
        result["ties"] += tie_count
    assert sum(p["cells"] for p in result["periods"]) == result["cells"]
    return result




def schedule(mode,tm,gate,rank,sale=1,review=0,budget=45):
    key=int(np.ravel_multi_index((mode,tm,gate,rank),shape))
    return [mode,tm,gate,sale,review,5,budget,2,300,starts[tm],key,rank]


def check_key(plan):
    assert len(plan)==12 and all(int(v)==v for v in plan)
    mode,tm,g,sale,r,days,size,cap,pause,first,key,rank=plan
    if not size:
        assert key==-1
        return -1
    assert 0<=sale<4 and r in (0,1,3,6) and size in (25,45,65,85,95)
    assert plan==schedule(mode,tm,g,rank,sale,r,size)
    return key


def walk(m,dates,cuts,sel,pack):
    history=read(build/f'walk{m}.json')
    assert pack['walk']==history and len(history)==len(cuts)-5
    tags=['aggressive','balanced','robust']+['walk'+str(j) for j in range(10)]
    modes,tm,g,r=np.indices(shape).reshape(4,-1)
    searched=np.isin(tm,[0,1,2,5,7,8])&np.isin(g,[0,2,5,6,8])
    days=0
    for item,lo,hi in zip(history,cuts[4:-1],cuts[5:]):
        pre=max(cuts[0],lo-360)
        assert item==read(build/f'train{m}-{lo}.json')
        assert item['first']==str(dates[pre]) and item['last']==str(dates[lo-1])
        assert item['start']==str(dates[lo]) and item['end']==str(dates[hi-1])
        assert item['begin']==lo-cuts[4] and item['stop']==hi-cuts[4]
        assert item['last']<item['start'] and set(item['results'])==set(tags)
        cap=max(12,round(.08*int(lo-pre)))
        qualified=searched&((sel[:,pre:lo]>=0).sum(1)>=cap)
        assert item['cut']==cap and item['tested']==qualified.sum()*36
        assert 0<=item['safe']<=item['reviewed']<=item['eligible']<=item['tested']
        for tag,decision in item['results'].items():
            plans=pack['accounts'][tag]['plan'][item['begin']:item['stop']]
            if decision is None:
                assert all(p[6]==0 for p in plans)
            else:
                p=decision['plan']
                k=check_key(p)
                assert k>=0 and qualified[k] and p[4] in (0,1,6) and p[6]<=65
                assert not tag.startswith('walk') or p[0]==int(tag[-1])
                assert all(v==p for v in plans)
                assert decision['base'][3]>=cap and decision['base'][1]>=-.03
                if tag=='robust':
                    assert decision['worst']>=-.03 and decision['minN']>=max(6,.6*cap)
                    assert min(decision['omit'][1][0],decision['omit'][2][0],decision['queue'][1][0])>0.
            days+=len(plans)
    assert days==len(tags)*723
    return dict(quarters=len(history),matchedDays=days)


def static(m, pack):
    tables=read(build/f'static{m}.json')
    assert tables==pack['static']
    size=keys*4*4*5
    check={}
    for scope,minimum in [('front',48),('full',72)]:
        mat=np.load(build/f'{scope}{m}.npy',mmap_mode='r')
        assert mat.shape==(size,10) and np.isfinite(mat).all()
        rows=tables[scope]
        passed=(mat[:,1]>=-.03)&(mat[:,3]>=minimum)
        assert len(rows)==11
        for mode,row in enumerate(rows,start=-1):
            which=slice(None) if mode<0 else slice(mode*size//10,(mode+1)*size//10)
            valid=np.flatnonzero(passed[which])+(which.start or 0)
            assert row['mode']==mode and row['eligible']==len(valid)
            assert row['all']==passed[which].size and row['hits']==int((mat[valid,0]>=.018).sum())
            best=row['train']
            if not len(valid):
                assert best is None
            else:
                winner=valid[np.argmax(mat[valid,0])]
                p=best['plan']
                key,b,r,size_id=np.unravel_index(winner,(keys,4,4,5))
                assert check_key(p)==key and p[3]==b and p[4]==(0,1,3,6)[r] and p[6]==(25,45,65,85,95)[size_id]
                np.testing.assert_allclose(mat[winner],best['base'],atol=1e-10,rtol=0)
                if scope=='front':
                    assert row['hold']['plan']==p
            if scope=='full':
                tag='highest' if mode<0 else 'top'+str(mode)
                plans=pack['accounts'][tag]['plan']
                assert all(v==best['plan'] for v in plans) if best else all(v[6]==0 for v in plans)
        check[scope]={field:rows[0][field] for field in ('all','eligible','hits')}
    return check



def nominations(m,z,x,v,y,old,check,dates,cuts,sel,pack,s,switches):
    start=int(cuts[4])
    assert pack['days']==list(map(str,dates[start:]))
    signals,side=check
    bars=z[:,0]*45+z[:,1]
    width=np.searchsorted(bars,np.arange(len(dates)*45+1))
    mask=(z[:,3]>>(10*m))&1023
    for event,detail in pack['facts'].items():
        t=int(event)
        i=t//2
        d,k,j,_=z[i]
        other=int(x[i,64])
        stock=other if t%2 else j
        assert detail[5]==j and detail[2]==mask[i] and mask[i]
        assert np.array_equal(detail[0],np.round(x[i].astype(float),9))
        assert np.array_equal(detail[1],y[i]) and np.array_equal(detail[6],v[i])
        assert np.array_equal(detail[7],old[i,8:])
        assert np.array_equal(detail[3],s.tape[d,stock,k+1])
        assert detail[4]==s.up[d,stock]
        assert np.array_equal(detail[8],s.tape[d,j,k+1])
        assert np.array_equal(detail[9],s.tape[d,other,k+1])
    tags=['aggressive','balanced','robust','highest']+[f'{g}{j}' for g in ('walk','top') for j in range(10)]
    for group,rank in enumerate((0,1,7,10)):
        for j in range(10):
            tag=f'g{group}m{j}'
            tags.append(tag)
            assert all(p==schedule(j,0,0,rank) for p in pack['accounts'][tag]['plan'])
    assert set(pack['accounts'])==set(tags)==set(switches)
    records=set()
    report={}
    baseline=sel[schedule(1,0,0,0)[10],start:]
    for tag,a in pack['accounts'].items():
        assert len(a['plan'])==len(a['daily'])==len(a['selected'])==len(a['members'])==len(dates)-start
        orders={int(o[0]):o for o in a['orders'] if not o[3]}
        stats=Counter(accounts=1,accountDays=len(a['plan']),signals=0,entries=0,swaps=0,
                      selfSignals=0,peerSignals=0,selfEntries=0,peerEntries=0,
                      declined=0,topThree=0,paused=0,eligible=0)
        for i,p in enumerate(a['plan']):
            k=check_key(p)
            d=i+start
            selected=int(sel[k,d]) if k>=0 else -1
            status,stored,bar=a['daily'][i][5:8]
            assert selected==stored and (status==1)==(d in orders)
            detail=a['members'][i]
            if selected<0:
                assert status==(0 if k>=0 else 11) and bar==-1
                assert a['selected'][i]==[-1]*3 and not detail
                stats['paused']+=int(k<0)
                continue
            key=selected//2
            day,slot,own,_=map(int,z[key])
            peer=int(x[key,64])
            use_peer=bool(selected%2)
            stock=peer if use_peer else own
            rank=p[11]
            assert day==d and slot>=p[9] and bar==slot+1
            assert a['selected'][i]==[slot,stock,p[3]]
            assert side[key,rank]==use_peer and signals[key,rank]>0
            if status==1:assert orders[d][1:3]==[slot+1,stock]
            pos=d*45+slot
            left,right=width[pos:pos+2]
            offered=np.flatnonzero(mask[left:right]&(1<<p[0]))+left
            viable=offered[signals[offered,rank]>0]
            top=viable[np.argsort(-signals[viable,rank],kind='stable')][:3]
            assert top[0]==key and detail[:2]==[len(offered),len(viable)]
            assert len(detail[2])==len(top)
            for q,line in zip(top,detail[2]):
                want=[int(z[q,2]),int(x[q,64]),int(side[q,rank]),float(signals[q,rank]),
                      float(x[q,6]),float(x[q,65]),float(v[q,14])]
                assert line==want,(tag,int(q),line,want)
            stats['eligible']+=len(viable)
            stats['topThree']+=len(top)
            stats['signals']+=1
            stats['swaps']+=int(use_peer)
            stats['entries']+=int(status==1)
            stats['declined']+=int(status!=1)
            label='peer' if use_peer else 'self'
            stats[label+'Signals']+=1
            stats[label+'Entries']+=int(status==1)
            records.add(str(selected))
        assert len(orders)==stats['entries']==a['flags']['entries']
        assert stats['signals']==a['flags']['signals']
        assert a['switches'][0]['swaps']==stats['swaps']
        actual=np.array(a['daily'])[:,6]
        flags=a['flags']
        assert flags['swaps']==np.count_nonzero((actual>=0)&(baseline>=0)&(actual!=baseline))
        assert flags['added']==np.count_nonzero((actual>=0)&(baseline<0))
        assert flags['skipped']==np.count_nonzero((actual<0)&(baseline>=0))
        report[tag]=dict(**stats,**switches[tag])
    assert records==set(pack['facts'])
    return report


def validate(switches):
    dates,cuts=calendar()
    s=ledger.raw()
    summary=read(prior/'release/events.json')
    network=np.load(root.parent/'round34/build/state.npy',mmap_mode='r')
    z=np.memmap(prior/'build/rows.bin','i4',mode='r').reshape(-1,4)
    x=np.memmap(prior/'build/feats.bin','f4',mode='r').reshape(-1,96)
    pred=np.load(build/'pred.npy',mmap_mode='r')
    old=np.load(prior/'build/pred.npy',mmap_mode='r')
    v=np.load(build/'v.npy',mmap_mode='r')
    report=dict(ok=True,smoke=False,first=str(dates[cuts[4]]),last=str(dates[-1]),days=int(len(dates)-cuts[4]),
                models={},notes=[
                '独立按 20 个筛选条件核对正分、方向及同刻最高分。从每个最早观察点向后取首个符合环境和正分条件的时刻。分数相同时按原候选顺序。',
                'cells 与 nominations 为从 2023 年起各组筛选参数和交易日的总格数与有效提名，含训练期间。accountDays 与 signals 只统计 2024 年起展示的账户。',
                'swaps 只记录实际提名改为同组股的次数。原账户 flags.swaps 比较与固定基准的提名差异，口径不同。',
                '每个主账户使用相同触发时间、卖点和资金参数重算九种交易选择。逐根核对次根成交约束、旧仓卖出和周内停买，将周净收益、成交开仓数和八项指标与导出对照。单一账户内完全相同的指令复用同一次计算。',
                '仅核对保存的预测结果、每日选择和组合演算。季度拟合边界另见 verify.json，未重新训练模型。'])
    total=Counter()
    for m,who in enumerate(models):
        sel=np.load(build/f'sel{m}.npy',mmap_mode='r')
        check=rerank(m,x,v,pred,old)
        verified=pool(m,z,x,check,network,cuts,sel,summary)
        print('daily grids',who,verified['cells'],verified['signals'],flush=True)
        pack=read(pub/f'{who}.json')
        accounts=nominations(m,z,x,v,pred,old,check,dates,cuts,sel,pack,s,switches[who])
        frozen=static(m,pack)
        quarterly=walk(m,dates,cuts,sel,pack)
        counts=Counter(cells=verified['cells'],nominations=verified['signals'],ties=verified['ties'])
        for record in accounts.values():
            counts.update({k:v for k,v in record.items() if k!='maxSwitchError'})
        err=max(r['maxSwitchError'] for r in accounts.values())
        report['models'][who]=dict(totals=dict(counts),maxSwitchError=err,accounts=accounts,
                                   pool=verified,static=frozen,walk=quarterly)
        total.update(counts)
        print('ranks',who,dict(counts),flush=True)
        del check,pack
    report['totals']=dict(total)
    report['maxSwitchError']=max(v['maxSwitchError'] for v in report['models'].values())
    output=pub/'rank.json'
    tmp=output.with_suffix('.pending')
    tmp.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
    tmp.replace(output)
    print('all checks passed',dict(total),flush=True)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions must be enabled')
    validate(all_switches())
