"""Replay R31 reference nominations in a separate Python account with fixed exits.

No forecasts, alternative accounts or future signals enter the timing classifier.
Inputs are the published R31 reference selections and R18's read-only cleaned tape.
"""
import csv
import json
import os
from datetime import date
from functools import lru_cache
from pathlib import Path

for var in ('MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[var] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / 'round31' / 'release'
CACHE = ROOT.parent / 'round18' / 'clean' / 'cache'
OUT = ROOT / 'release'
MASTERS = dict(moon='乌江望月', bibabu='比巴卜作手', laiqu='来去由心')
METHODS = dict(reference='原方案', lost='曾收复均价后失守，跳过', half='高出均价 2% 及以上，减半',
               skip='高出均价 2% 及以上，跳过', dip='此前未低于均价至少 0.2%，跳过',
               open='此前低于开盘价且现已站上才买')
STATE = ['无信号', '开仓', '持仓已满', '周内停买', '无量或触限', '超出开价容差', '不足起买股数',
         '现金不足', '未到买点', '已有同股', '未过加仓条件', '暂停', '条件跳过']


def load(who):
    raw = json.loads((SOURCE / f'{who}.json').read_bytes())
    return raw['accounts']['reference'], raw['days'], raw['symbols']


class History:
    def __init__(self, n):
        with np.load(CACHE/'daily.npz') as z:
            self.close = z['cl'][-n:]
            f = z['fac'][-n-1:].astype('float64')
            self.factor = f[1:]/f[:-1]
        with np.load(CACHE/'features.npz') as z:
            self.up, self.dn = z['up'][-n:], z['down'][-n:]
        a = np.memmap(CACHE/'bars-all.i32', dtype='<i4', mode='r')
        a = a.reshape(-1, self.close.shape[1], 48, 6)
        self.start = len(a)-n
        self.raw = a[-n:]

    @lru_cache(maxsize=4096)
    def day(self, d, sid):
        return (self.raw[d, sid].tolist(), float(self.factor[d, sid]), float(self.close[d, sid]),
                float(self.up[d, sid]), float(self.dn[d, sid]))


def classify(prefix):
    # Fractions are compared by integer cross multiplication. Price in cents, amount in 100 CNY.
    opening = prefix[0][0]
    amount = volume = 0
    relation = []
    crossed = failed = dipped = under = False
    known = True
    for n, (op, hi, lo, close, qty, money) in enumerate(prefix):
        if not (money > 0 and qty > 0 and 0 < lo <= min(close,op) <= max(close,op) <= hi):
            known = False
        amount += int(money)*10000
        volume += int(qty)
        g = int(close)*volume
        if n < len(prefix)-1:
            crossed |= bool(relation and relation[-1] <= 0 and g > amount)
            failed |= crossed and g < amount
            dipped |= g*1000 <= 998*amount
            under |= close < opening
        relation.append(g-amount)
    good = known and len(prefix) > 1
    high = g*100 >= 102*amount
    changes = dict(reference=False, lost=failed, half=high, skip=high, dip=not dipped,
                   open=not (under and close > opening))
    return dict(eligible=good, close=close/100, opening=opening/100, vwap=amount/volume/100,
                distance=g/amount-1, crossed=crossed, failed=failed, dipped=dipped, under=under,
                changes={k: good and v for k,v in changes.items()})


def price(row):
    return min(row[1]/100, max(row[2]/100, row[5]*100/max(1, row[4])))


def fee(value, sell):
    return max(5., value*.0003)+value*(.00151 if sell else .00101)


def run(history, ref, periods, symbols, multiplier):
    # Holdings are inspected in ascending account slot order, with sales after the new order.
    cash = nav = peak = 100000.
    mdd = 0.
    held, bought, pnl = {}, {}, {}
    fills, daily, checks = [], [], []
    ret, dd = [0.]*156, [0.]*156
    base = history.start
    for i, (period, plan, pick, scale) in enumerate(zip(periods, ref['plan'], ref['selected'], multiplier, strict=True)):
        if i == 0 or period != periods[i-1]:
            initial = top = nav
            pause = False
        renew, horizon, budget, capacity, stop = plan[4:]
        trigger, sid, exit_mode = pick
        enter = trigger+1 if trigger >= 0 and scale > 0 else -1
        state = 0 if trigger < 0 else 12 if scale == 0 else -1
        quotes = {}
        for slot, pos in held.items():
            bars, adj, final, up, low = history.day(i, pos['sid'])
            pos['qty'] *= adj
            for col in ('mark', 'cost', 'high'):
                pos[col] /= adj
            quotes[slot] = bars, final, up, low
        for k in range(48):
            if not held and k > enter:
                break
            if k == enter:
                if len(held) >= capacity:
                    state = 2
                elif pause:
                    state = 3
                elif any(p['sid'] == sid for p in held.values()):
                    state = 9
                else:
                    bars, _, final, up, low = history.day(i, sid)
                    prior, row = bars[trigger], bars[k]
                    limit = min(.95, scale*budget/100)
                    spend = max(0., min(nav*limit, cash-6.))
                    reserve = prior[3]/100*1.01*(1.00031+.001)
                    wanted = 100*int(min(spend/reserve, prior[4]*.01)/100)
                    take = min(wanted, row[4]//10000*100)
                    op, px = row[0]/100, price(row)
                    cost = fee(take*px, False)
                    paid = take*px+cost
                    lot = 200 if symbols[str(sid)][0].startswith('68') else 100
                    if row[4] <= 0 or not low+.001 < op < up-.001:
                        state = 4
                    elif abs(op/(prior[3]/100)-1) > .01000001:
                        state = 5
                    elif take < lot:
                        state = 6
                    elif paid > cash:
                        state = 7
                    else:
                        assert renew in (0,1,6) and 0 <= exit_mode <= 3
                        state = 1
                        cash -= paid
                        slot = next(v for v in range(3) if v not in held)
                        due = (i+1)*48+(0,6,42,90)[exit_mode]
                        extra = int(bool(held))
                        held[slot] = dict(sid=sid, qty=take, mark=px, cost=px, high=0., origin=i,
                                          due=due, hard=(i+horizon)*48+42, renew=renew, extra=extra)
                        quotes[slot] = bars, final, up, low
                        bought[i] = (sid, k, take, px, paid)
                        pnl[i] = -paid
                        fills.append([base+i,k,sid,0,wanted,take,px,cost,cash,0,base+i,base*48+due,
                                      slot,extra,nav,limit,0,-1,base*48+due,0,0])
            if not held:
                continue
            t = i*48+k
            risk = cash
            hi = lo = assets = 0.
            for slot in sorted(held):
                p = held[slot]
                bars, final, up, low = quotes[slot]
                row = bars[k]
                high_px, low_px = (row[1]/100, row[2]/100) if row[3] else (p['mark'], p['mark'])
                hi += high_px*p['qty']
                lo += low_px*p['qty']
                birth, due = p['origin'], p['due']
                if t >= due and row[0]/100 > low+.001 and row[4] > 0:
                    assert i > birth
                    wanted = p['qty']
                    sell = wanted if wanted <= row[4]*.01 else min(int(wanted//100), row[4]//10000)*100.
                    if sell:
                        px = price(row)
                        gross = sell*px
                        cost = fee(gross, True)
                        cash += gross-cost
                        pnl[birth] += gross-cost
                        risk -= cost
                        p['qty'] -= sell
                        fills.append([base+i,k,p['sid'],1,wanted,sell,px,cost,cash,1+int(not p['qty']),base+birth,
                                      base*48+due,slot,p['extra'],nav,0,0,-1,base*48+due,0,0])
                        if not p['qty']:
                            del held[slot]
                            continue
                if row[3] > 0:
                    p['mark'] = row[3]/100
                if k==47 and final>0:
                    p['mark'] = final
                if i > birth or k == 47:
                    p['high'] = max(p['high'], p['mark'])
                if t+1 == due:
                    valid = min(row[3:]) > 0
                    keep = ((p['renew']==1 and p['mark'] >= up-.001) or
                            (p['renew']==6 and p['mark']>p['cost'] and p['mark']/p['high']>=.975))
                    why = 0 if not p['renew'] else 3 if due>=p['hard'] else 4 if not valid else 1 if keep else 2
                    if why == 1:
                        p['due'] = min(p['hard'], due+{0:6,6:36,42:6}[due%48])
                    checks.append([base+i,k,p['sid'],base+birth,p['renew'],base*48+due,base*48+p['due'],
                                   p['mark'],p['cost'],p['high'],up,why])
                assets += p['qty']*p['mark']
            top, peak = max(top, risk+hi), max(peak, risk+hi)
            dd[period] = min(dd[period], (risk+lo)/top-1)
            mdd = min(mdd, (risk+lo)/peak-1)
            nav = cash+assets
            top, peak = max(top, nav), max(peak, nav)
            dd[period] = min(dd[period], nav/top-1)
            mdd = min(mdd, nav/peak-1)
            if dd[period] <= -stop/10000:
                pause = True
        assert state >= 0 and cash >= 0
        ret[period] = nav/initial-1
        daily.append([nav,cash,dd[period],len(held),int(pause),state,enter])
    for p in held.values():
        pnl[p['origin']] += p['qty']*p['mark']
    assert abs(100000.+sum(pnl.values())-nav)<1.e-6
    stats = dict(entries=len(bought),count=len(bought)-len(held),open=len(held),ret=sum(ret)/156,dd=sum(dd)/156,
                 mdd=mdd,worst=min(dd),total=nav/1.e5-1,lastRet=sum(ret[-52:])/52,lastDD=sum(dd[-52:])/52,
                 end=nav,weekly=list(zip(ret,dd)),fees=sum(r[7] for r in fills),orders=len(fills))
    return dict(daily=daily, fills=fills, bought=bought, pnl=pnl, checks=checks, stats=stats)


def verify(ref, base):
    errors = {}
    def check(key, computed, expected, tol):
        u, v = np.array(computed), np.array(expected)
        assert u.shape == v.shape
        diff = float(np.max(np.abs(u-v), initial=0))
        assert diff <= tol, (key, diff)
        errors[key] = diff
    check('daily', base['daily'], np.asarray(ref['daily'])[:, [0,1,2,3,4,5,7]], 1.e-7)
    check('orders', base['fills'], ref['orders'], 1.e-7)
    check('reviews', base['checks'], np.asarray(ref['reviews'])[:,[0,1,2,3,4,5,6,7,8,11,12,14]], 1.e-7)
    check('weekly', base['stats']['weekly'], ref['weekly'], 1.e-12)
    for name in ('ret','dd','mdd','worst','total','lastRet','lastDD','count','open'):
        check(name, base['stats'][name], ref['stats'][name], 1.e-12)
    return dict(ok=True, days=len(base['daily']), orders=len(base['fills']), reviews=len(base['checks']),
                weeks=len(base['stats']['weekly']), maxError=errors)


def clock(k, close=True):
    m = 570+5*(k+int(close))+(90 if k>=24 else 0)
    return f'{m//60:02d}:{m%60:02d}'


HEAD = ['系统','条件代码','方案','信号日','信号收线','证券代码','简称','是否可观察','信号收价','开盘价',
        '当日累计均价','高于均价比例','此前曾收复均价','此前收复后失守','此前曾低于均价至少0.2%',
        '此前曾低于开盘价','是否改变原预算','原预算百分比','调整后预算百分比','原方案处理','本次处理',
        '实际买入区间起点','买入股数','成交均价','含费买入金额','该笔净损益含期末估值','当日收盘权益',
        '当日收盘现金','当周截至当日回撤','原定卖出计划','原定续持方式']


def diagnostics():
    specs = [([1000, 1000, 1000], False),([998,1001,999], False),([998,1001,999,1002], True)]
    for closes, joint in specs:
        items = [[1000,1200,900,p,100000,10000] for p in closes]
        assert classify(items)['failed'] == joint
    first = [1000,1200,900,1020,100000,10000]
    assert not any(classify([first])['changes'].values())
    assert classify([first, first])['changes']['half']
    assert classify([[1000,1200,900,998,100000,10000],first])['dipped']


def measure(h, who, data, periods, original, verified, rows):
    ref, days, names = data
    events = {}
    for i, (k, j, s) in enumerate(ref['selected']):
        if k < 0:
            continue
        price_list = h.raw[i,j,:k+1].tolist()
        ev = classify(price_list)
        assert ev['eligible'] == (k > 0)
        assert ev['close'] == ref['facts'][i][7]
        assert k <= 44 and s in (0,1,2,3)
        events[i] = ev
    n = len(days)
    early = sum(not v['eligible'] for v in events.values())
    assert len(events) == ref['flags']['signals']
    before = original['stats']
    draws = np.random.default_rng(32810+list(MASTERS).index(who)).integers(0,153,(5000,39,1))+np.arange(4)
    result = []
    for key, label in METHODS.items():
        scale = [1.]*n
        changed = [i for i,v in events.items() if v['changes'][key]]
        for i in changed:
            scale[i] = .5 if key=='half' else 0.
        sim = original if key=='reference' else run(h,ref,periods,names,scale)
        stats = dict(sim['stats'])
        new, old = set(sim['bought']), set(original['bought'])
        assert not {i for i in changed if scale[i]==0} & new
        for i,(j,k,qty,fill,paid) in sim['bought'].items():
            assert (j,k) == (ref['selected'][i][1],ref['selected'][i][0]+1)
        dif = np.array(stats['weekly'])[:,0] - np.array(before['weekly'])[:,0]
        interval = np.quantile(dif[draws].mean(axis=(1,2)), [.025,.975]).tolist()
        stats.update(key=key,label=label,changed=len(changed),eligible=len(events)-early,
                     changedEntries=len(old & set(changed)),added=len(new-old),removed=len(old-new),
                     delta=stats['ret']-before['ret'],deltaDD=stats['dd']-before['dd'],ci=interval,
                     addedDays=[days[i] for i in sorted(new-old)],removedDays=[days[i] for i in sorted(old-new)],
                     dates=[days[i] for i in changed],
                     parts=np.asarray(stats['weekly']).reshape(3,52,2).mean(axis=1).tolist())
        assert len(new) == len(old)+stats['added']-stats['removed']
        result.append(stats)
        for i,v in events.items():
            k,j,sale = ref['selected'][i]
            entry = sim['bought'].get(i)
            daily = sim['daily'][i]
            cost = entry[2:] if entry else [0, '', 0]
            answer = [MASTERS[who],key,label,days[i],clock(k),*names[str(j)],int(v['eligible']),
                      v['close'],v['opening'],v['vwap'],v['distance']]
            answer.extend(int(v[f]) if v['eligible'] else '' for f in ('crossed','failed','dipped','under'))
            answer.extend([int(scale[i]!=1),ref['plan'][i][6],ref['plan'][i][6]*scale[i],
                           STATE[original['daily'][i][5]],STATE[daily[5]],clock(entry[1],False) if entry else '',
                           *cost,sim['pnl'].get(i,''),*daily[:3],
                           ('次日09:30','次日10:00','次日14:30','第二日14:30')[sale],
                           {0:'不续持',1:'仍封涨停',6:'浮盈且回落有限'}[ref['plan'][i][4]]])
            assert len(answer)==len(HEAD)
            rows.append(answer)
        print(who,key,stats['changed'],stats['entries'],np.round(100*np.array([stats[w] for w in
              ('ret','dd','mdd','delta','lastRet')]+stats['ci']),4),flush=True)
    return dict(signals=len(events),early=early,verified=verified,rows=result)


def build():
    diagnostics()
    data = {who:load(who) for who in MASTERS}
    days = data['moon'][1]
    assert len(days)==723 and days[0]=='2024-01-02' and days[-1]=='2026-12-25'
    periods = [(date.fromisoformat(d)-date(2024,1,1)).days//7 for d in days]
    assert periods[-1]==155 and len(set(periods))==154
    hist = History(len(days))
    original, checks = {}, {}
    # Every reference must pass its entire audit before changing any budget.
    for who, (reference, dates, symbols) in data.items():
        assert days == dates
        original[who] = run(hist, reference, periods, symbols, [1.]*len(days))
        checks[who] = verify(reference, original[who])
        print(who, 'baseline', checks[who],flush=True)
    rows = []
    models = {who:measure(hist, who, item, periods, original[who], checks[who], rows)
              for who,item in data.items()}
    assert len(rows)==sum(r['signals'] for r in models.values())*len(METHODS)
    return dict(ok=True,models=models,methods=METHODS,first=days[0],last=days[-1],days=len(days),
                weeks=156,accounts=len(data)*len(METHODS),csvRows=len(rows)), rows


def publish():
    summary, rows = build()
    with (OUT/'pivot.csv').open('w', encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(HEAD)
        writer.writerows(rows)
    with (OUT/'pivot.csv').open(encoding='utf-8-sig',newline='') as f:
        check = list(csv.reader(f))
        assert check[0]==HEAD and len(check)==summary['csvRows']+1
        assert all(len(row)==len(HEAD) for row in check)
    (OUT/'pivot.json').write_text(json.dumps(summary,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
    print('passed',len(rows),'rows',len(HEAD),'columns',flush=True)


if __name__ == '__main__':
    publish()
