"""Independent, single-opportunity audit of R12. No hypothetical positions carry forward.

Use the round2 venv with STOCKDATA set. Only the original published trades update
the cash book. Each eligibility calculation is done before that bar's sales.
"""
import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent / 'round3'))
sys.dont_write_bytecode = True
import market as M
import numpy as np

SOURCE = HERE.parents[1] / 'outputs/A-Share-Hub/frontier/paths/execution'
TAGS = ('prior', 'size', 'high', 'resilient')
STATUS = {'无信号':'none', '开仓':'entries', '原仓未清':'blocked', '周内暂停':'paused',
          '未等到买点':'noTrigger', '停牌或开价触限':'limit', '开价超出价带':'band',
          '可成交不足一手或最低数量':'tooSmall', '现金不足':'cash'}
KINDS = ('sameIndustry', 'otherIndustry', 'unknownIndustry')
FIELDS = ('days','signals','confirmed','missed','confirmedMissed', *STATUS.values(),
          'sameStock','different', *KINDS, 'blockedPaused','differentPaused',
          'lotOnly','canOpen','bookable','canOpenSameIndustry','canOpenOtherIndustry',
          'canOpenUnknownIndustry','sameBarSale','earlierSale',
          'failSignal','failLimit','failBand','failVolume','failBudget','failPaused')
CLOCK = [f'{m//60:02d}:{m%60:02d}' for m in (*range(570,690,5),*range(780,900,5))]
BANDS = (.0025,.005,.0075,.01,.015,.02,.03,.05)
INDEX = {str(c): j for j,c in enumerate(M.codes)}


def near(x, y, tol=1e-6):
    assert math.isclose(float(x), float(y), abs_tol=tol, rel_tol=1e-12), (x,y)


def fee(value, sell=False):
    return max(5., value*.0003) + value*(.00101 + .0005*sell)


def vwap(bar):
    return max(int(bar[2])/100., min(int(bar[1])/100., 100.*int(bar[5])/max(1,int(bar[4]))))


def order(sig, bar, weight, spread, code, dn, up, cash, nav):
    """Retain the original quantity reserve and both independent participation caps.

    lotOK checks a minimum lot at the opening price. fullOK uses the original
    order quantity and bar VWAP. Neither includes the weekly pause here.
    """
    base, o = int(sig[3])/100., int(bar[0])/100.
    min_lot = 200 if code.startswith('68') else 100
    v0, v1 = int(sig[4]), int(bar[4])
    available = min(nav*weight, cash-6.)
    reserved = base*(1+spread)*1.00131
    wanted = max(0, int(min(available/reserved, v0*.01)/100)*100) if reserved > 0 else 0
    take = min(wanted, max(0,v1//10000)*100)
    value = take*vwap(bar)
    initial = o*min_lot
    minimum = initial+fee(initial)
    if base<=0 or v0<=0:
        reason = 'failSignal'
    elif v1<=0 or o<=dn+.001 or o>=up-.001:
        reason = 'failLimit'
    elif abs(o/base-1)>spread+1e-8:
        reason = 'failBand'
    elif min(v0,v1) < min_lot*100:
        reason = 'failVolume'
    elif take<min_lot or minimum>cash:
        reason = 'failBudget'
    else:
        reason = ''
    full = bool(reason in ('','failBudget') and take>=min_lot and value+fee(value)<=cash)
    return dict(open=o, signal=base, weight=weight, spread=spread, minLot=min_lot,
                minCash=round(minimum,4), signalVol=v0, executionVol=v1,
                submitted=wanted, capped=take, lotOK=not reason, fullOK=full, reason=reason)


def summarize(counts):
    row = {k:counts[k] for k in FIELDS}
    row['signals'] = row['days'] - row['none']
    row['confirmed'] = row['signals'] - row['noTrigger']
    row['missed'] = row['signals'] - row['entries']
    row['confirmedMissed'] = row['confirmed'] - row['entries']
    assert row['days'] == sum(row[k] for k in STATUS.values())
    assert row['confirmedMissed'] == sum(row[k] for k in ('blocked','paused','limit','band','tooSmall','cash'))
    assert row['blocked'] == row['sameStock']+row['different']
    assert row['different'] == sum(row[k] for k in KINDS)
    assert row['different'] == row['canOpen']+sum(v for k,v in row.items() if k.startswith('fail'))
    assert row['canOpen'] == sum(row['canOpen'+k[0].upper()+k[1:]] for k in KINDS)
    assert row['lotOnly'] == row['canOpen']+row['failPaused']
    return row


def audit(key, reference, days, offsets, market):
    tape, closes, factors, groups, down, up = market
    packet = json.loads((SOURCE / (key+'.json')).read_text(encoding='utf-8-sig'))
    events, orders = [], defaultdict(dict)
    with (SOURCE / (key+'-fills.csv')).open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            day, stamp = row['time'].split()
            slot = CLOCK.index(stamp)
            assert slot not in orders[day]
            orders[day][slot] = row
    cash = nav = peak = 1e5
    old_week = old_code = bought_day = None
    qty = mark = 0.
    year_totals = defaultdict(Counter)
    processed = 0
    for ix, (d, i, daily) in enumerate(zip(days, offsets, packet['daily'], strict=True)):
        week = date.fromisoformat(d).isocalendar()[:2]
        if old_week != week:
            old_week, peak, draw = week, nav, 0.
        if old_code:
            j = INDEX[old_code]
            adj = float(factors[i,j]/factors[i-1,j])
            assert adj>0 and math.isfinite(adj)
            qty *= adj
            mark /= adj
        stock, status = daily[5:7]
        obs = packet['observations'].get(str(ix))
        assert bool(stock) == bool(obs)
        at = obs['slot']+1 if obs else 0
        if not at:
            assert status == ('未等到买点' if stock else '无信号')
        n = year_totals[d[:4]]
        n['days'] += 1
        n[STATUS[status]] += 1
        earlier_sale = False
        fills = orders[d]
        for k in range(48):
            fill = fills.get(k)
            if at and k==at:
                # Snapshot after marking the confirmation bar and before any new
                # fill. A sale in the execution bar cannot finance this purchase.
                j = INDEX[stock]
                assert obs['at'] == CLOCK[k]
                sig, bar = tape[i-M.offset,j,k-1:k+1]
                near(sig[3]/100.,obs['px'])
                near(bar[0]/100.,obs['openingNext'])
                q = reference['quarters'][(int(d[:4])-2024)*4+(int(d[5:7])-1)//3]
                assert q['start'] <= d <= q['end']
                spread = BANDS[q['rule'][2]]
                trial = order(sig,bar,obs['weight'],spread,stock,float(down[i,j]),
                              float(up[i,j]),cash,nav)
                locked = draw<=-.035
                assert (status=='原仓未清') == bool(old_code), (key,d,status,old_code)
                if old_code:
                    assert qty>0 and bought_day<d
                    a, b = int(groups[i-1,INDEX[old_code]]), int(groups[i-1,j])
                    kind = ('sameStock' if stock==old_code else 'unknownIndustry' if min(a,b)<=0
                            else 'sameIndustry' if a==b else 'otherIndustry')
                    n[kind] += 1
                    n['blockedPaused'] += locked
                    n['earlierSale'] += earlier_sale
                    n['sameBarSale'] += int(fill is not None)
                    other = stock!=old_code
                    lot_only = other and trial['lotOK']
                    available = lot_only and not locked
                    bookable = other and trial['fullOK'] and not locked
                    failure = trial['reason'] or ('failPaused' if locked else '')
                    if other:
                        n['different'] += 1
                        n['differentPaused'] += locked
                        n['lotOnly'] += lot_only
                        n['canOpen'] += available
                        n['bookable'] += bookable
                        if available:
                            n['canOpen'+kind[0].upper()+kind[1:]] += 1
                        else:
                            n[failure] += 1
                    events.append(dict(date=d, at=CLOCK[k], held=old_code, candidate=stock,
                                       oldQty=round(qty,6), cash=round(cash,5), nav=round(nav,5),
                                       heldIndustry=a, candidateIndustry=b, kind=kind,
                                       weekDD=round(draw,9), locked=locked,
                                       earlierSale=earlier_sale, sameBarSale=bool(fill),
                                       lotOnly=lot_only, canOpen=available, bookable=bookable,
                                       blocker=failure if other else kind, **trial))
                else:
                    assert (status=='周内暂停') == locked, (d,status,draw)
                    assert (status=='开仓') == (trial['fullOK'] and not locked), (key,d,status,trial)
                    if status=='开仓':
                        assert fill and fill['side']=='B' and fill['code']==stock
                        near(fill['requested'],trial['submitted'])
                        near(fill['qty'],trial['capped'])
            if not fill and not old_code:
                continue
            code = fill['code'] if fill else old_code
            j = INDEX[code]
            bar = tape[i-M.offset,j,k]
            risk_qty, risk_cash = qty,cash
            if fill:
                processed += 1
                sell = fill['side']=='S'
                amount = float(fill['qty'])
                px = vwap(bar)
                near(px,fill['price'])
                value = px*amount
                costs = fee(value,sell)
                near(costs,fill['fee'])
                cash += (value if sell else -value)-costs
                near(cash,fill['cash'])
                if sell:
                    assert old_code==code and bought_day<d and amount<=qty+1e-6
                    risk_cash -= costs
                    qty -= amount
                    earlier_sale = True
                    if abs(qty)<1e-6:
                        qty, old_code = 0.,None
                else:
                    assert not old_code and k==at and status=='开仓'
                    old_code, bought_day, qty, mark = code,d,amount,px
                    risk_qty, risk_cash = qty,cash
            if bar[3]>0:
                peak = max(peak, risk_cash+risk_qty*int(bar[1])/100.)
                draw = min(draw,(risk_cash+risk_qty*int(bar[2])/100.)/peak-1)
                mark = int(bar[3])/100.
            if old_code and k==47 and closes[i,j]>0:
                mark = float(closes[i,j])
            nav = cash+qty*mark
            peak = max(peak,nav)
            draw = min(draw,nav/peak-1)
        near(cash,daily[1],.0000052)
        near(nav,daily[0],.0000052)
        near(draw,daily[2],1e-9)
        assert (old_code or '')==daily[3] and (draw<=-.035)==daily[4]
    assert processed == sum(map(len,orders.values()))
    total = summarize(sum(year_totals.values(),Counter()))
    assert total['signals']==reference['signals'] and total['confirmed']==reference['confirmed']
    assert total['entries']==reference['entries'] and total['blocked']==len(events)
    for state, field in STATUS.items():
        if field!='none':
            assert total[field]==reference['counts'].get(state,0)
    annual = {y:summarize(counts) for y,counts in year_totals.items()}
    assert all(sum(a[k] for a in annual.values())==v for k,v in total.items())
    return dict(total=total,annual=annual,events=events,checkedFills=processed)


def main():
    raw = (SOURCE/'report.json').read_bytes()
    report = json.loads(raw.decode('utf-8-sig'))
    days = report['days']
    offsets = M.dates.get_indexer(days)
    assert len(days)==723 and np.all(offsets>M.offset) and np.all(np.diff(offsets)==1)
    with np.load(M.path/'daily.npz') as d, np.load(M.path/'features.npz') as f:
        market = M.loadbars('r'),d['cl'],d['fac'],d['groups'],f['down'],f['up']
    meta = dict(first=days[0],last=days[-1],days=len(days),source='frontier/paths/execution',
                reportSHA256=hashlib.sha256(raw).hexdigest(),states=STATUS,
                scope='每个账户按日计数。未成交包括未等到买点，confirmedMissed 只含确认后未买入。原仓未清优先记账，blockedPaused 另计周内暂停重叠，不能重复扣减。',
                sector='上一个交易日的行业编号。同行、异行业及未知仅统计不同股票。编号非正计未知。',
                timing='逐根重建原账户。下单前一根结束时，按已成交现金、经除权调整的旧股和当时周回撤判断。更早的卖出计入现金，同根成交不提前入账。',
                lotOnly='原仓挡住的异股中，按确认价和原价带预留，预算不超过净值乘当日原仓位或现金减6元。开价未触限且在价带内，两根量各取1%整百股向下。按开价和费用可买至少100股，68开头为200股。此数暂不扣周暂停。',
                canOpen='lotOnly 再剔除当时已触发周内回撤3.5%暂停的日期。分行业小计只分这些日期。失败按信号、开价限制、价带、数量、预算、暂停顺序互斥计数。',
                bookable='改用原规则整笔下单量，经买入根1%成交量裁剪后以五分钟成交均价核算费用和余额，剔除暂停。',
                limits='单次可行性估算。成交根总量与均价需事后核对，无法在开价时预知。未模拟新增持仓、后续资金挤占、排队或未来收益。high 和 resilient 属全期事后选择。')
    models = {}
    for name in ('moon','bibabu','laiqu'):
        accounts = {}
        for tag in TAGS:
            key = name+'-'+tag
            reference = report['models'][name]['accounts'][tag]
            a = audit(key,reference,days,offsets,market)
            accounts[tag] = a
            print(key,a['total'],flush=True)
        for a in accounts.values():
            a['vsPrior'] = {k:v-accounts['prior']['total'][k] for k,v in a['total'].items()}
        models[name] = dict(accounts=accounts)
    (HERE/'release'/'blocked.json').write_text(
        json.dumps(dict(meta=meta,models=models),ensure_ascii=False,allow_nan=False,
                   separators=(',',':')),encoding='utf8')


if __name__=='__main__':
    main()
