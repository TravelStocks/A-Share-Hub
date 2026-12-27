"""Cross-check the R30 extreme-trade audit with its released statements.

Read only R30's precommitted daily nominations and the existing R18 history.
This conditional audit is not an independent test of the forecasts or ranking.
Run from the project with work/round2/env/Scripts/python.exe -B work/round31/probe31.py.
"""
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from statistics import median
import csv
import json
import math
import os

for _key in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[_key] = "1"
import numpy as np

HOME = Path(__file__).resolve().parent
DATA = HOME.parent / "round30/release"
CACHE = HOME.parent / "round18/clean/cache"
TALLY = Counter()
ERR = Counter()


def read(name):
    return json.loads((DATA / (name + ".json")).read_bytes())


def groups(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        records = csv.reader(stream)
        next(records)
        for key, batch in groupby(records, lambda r: tuple(r[:2])):
            if name == "stress" and key[1].startswith("全期达标组 "):
                continue
            yield key, list(batch)


def near(name, actual, expected, tolerance=1.e-7):
    error = abs(actual - expected)
    if error > ERR[name]:
        ERR[name] = error
    assert error <= tolerance, (name, actual, expected, error)


def match(name, actual, expected, tolerance=1.e-10):
    a = np.asarray(actual, dtype=float)
    b = np.asarray(expected, dtype=float)
    assert a.shape == b.shape
    near(name, float(np.max(abs(a - b), initial=0)), 0, tolerance)


def read_fills(rows, days, book, names, start):
    """Group by entry date and code. Do not compare entry quantity with final sale quantity after splits."""
    index = {day: d for d, day in enumerate(days)}
    pending, closed, cash, balances = {}, [], 100000., {}
    for row, orig in zip(rows, book["orders"], strict=True):
        _, _, stamp, code, name, side, want, qty, price, fee, balance, owner, _, nav = row
        want, qty, price, fee, balance, nav = map(float, (want, qty, price, fee, balance, nav))
        d, birth = index[stamp[:10]], index[owner]
        assert int(orig[0]) == start+d and int(orig[10]) == start+birth
        assert names[str(int(orig[2]))] == [code, name]
        assert int(orig[3]) == int(side == "卖出")
        assert [want, qty, price, fee, balance, nav] == orig[4:9] + [orig[14]]
        assert qty > 0 and qty <= want and nav > 0
        cashflow = (1 if side == "卖出" else -1)*qty*price - fee
        cash += cashflow
        near("cash", cash, balance, 1.e-6)
        balances[d] = cash
        key = (birth, code)
        if side == "买入":
            assert d == birth and key not in pending
            pending[key] = [nav, cashflow]
        else:
            assert side == "卖出" and birth < d and key in pending
            pending[key][1] += cashflow
            assert (qty == want) == (orig[9] == 2)
            if qty == want:
                before, pnl = pending.pop(key)
                closed.append([birth, code, name, pnl, pnl/before, d])
    assert len(closed) == book["stats"]["count"]
    assert len(pending) == book["stats"]["open"]
    TALLY.update(fills=len(rows), closed=len(closed), open=len(pending))
    return sorted(closed, key=lambda row: (-row[4], row[0])), balances


def read_statement(daily, weekly, book, days, weeks, balances, fridays):
    """Cross-foot the 156 end-of-week balances and drawdowns, including closures."""
    last, cash = 100000., 100000.
    end = {}
    for d, (line, stmt) in enumerate(zip(daily, book["daily"], strict=True)):
        assert line[2] == days[d] and list(map(float, line[3:8])) == stmt[:5]
        cash = balances.get(d, cash)
        near("statementCash", cash, stmt[1], 1.e-6)
        near("statementEquity", cash + sum(stmt[13::3]), stmt[0], 1.e-6)
        if d and weeks[d-1] == weeks[d]:
            assert stmt[2] <= book["daily"][d-1][2]
        end[weeks[d]] = stmt[0], stmt[2]
    path = []
    for n, (line, stmt) in enumerate(zip(weekly, book["weekly"], strict=True)):
        assert int(line[2]) == n+1 and fridays[n] == line[3] and list(map(float, line[4:])) == stmt
        equity, dd = end.get(n, (last, 0.))
        path.append([equity/last - 1, dd])
        last = equity
    assert len(path) == 156 and len(end) == 154
    match("statementWeekly", path, book["weekly"])
    TALLY.update(days=len(daily), weeks=len(weekly))
    return np.asarray(path)


class History:
    def __init__(self, n):
        self.n = n
        with np.load(CACHE / "daily.npz") as daily:
            self.close = daily["cl"][-n:]
            factor = daily["fac"][-n-1:].astype(float)
            self.ratio = factor[1:] / factor[:-1]
        with np.load(CACHE / "features.npz") as features:
            self.up = features["up"][-n:]
            self.dn = features["down"][-n:]
        self.raw = np.memmap(CACHE / "bars-all.i32", dtype="<i4", mode="r").reshape(
            -1, self.close.shape[1], 48, 6)[-n:]

    @lru_cache(maxsize=2800)
    def day(self, i, j):
        return (self.raw[i, j].tolist(), float(self.ratio[i, j]), float(self.close[i, j]),
                float(self.up[i, j])-.001, float(self.dn[i, j])+.001)


def price(quote):
    return min(quote[1]/100, max(quote[2]/100, quote[5]*100/max(1, quote[4])))


def fee(gross, sale):
    return max(gross*.0003, 5.) + gross*(.00151 if sale else .00101)


def replay(hist, book, weeks, symbols, skip):
    """Rebuild subsequent cash, round lots, limits, renewed exits and weekly risk stops."""
    cash = nav = high = 100000.
    mdd = 0.
    count = 0
    held = {}
    ret, draw = [0.]*156, [0.]*156
    daily_nav = []
    planned = set()
    for i, (w, row, pick) in enumerate(zip(weeks, book["plan"], book["selected"], strict=True)):
        if not i or w != weeks[i-1]:
            base = top = nav
            paused = False
        rule, horizon, budget, slots, freeze = row[4:]
        due = {}
        for slot, pos in held.items():
            quotes, adj, close, up, down = hist.day(i, pos[0])
            due[slot] = (quotes, close, up, down)
            pos[1] *= adj
            pos[2] /= adj
            pos[3] /= adj
            pos[4] /= adj
        at, sid, sale = pick
        execute = at+1 if at >= 0 and i not in skip else -1
        for k in range(48):
            if not held and k > execute:
                break
            if k == execute and not paused and len(held) < slots and all(p[0] != sid for p in held.values()):
                quotes, _, close, up, down = hist.day(i, sid)
                recent, trade = quotes[at], quotes[k]
                base_price = recent[3]/100
                gross_limit = base_price*1.01*(1.00031+.001)
                max_cash = max(0., min(nav*min(.95, budget/100), cash-6.))
                want = int(min(max_cash/gross_limit, recent[4]*.01)/100)*100
                shares = min(want, trade[4]//10000*100)
                min_shares = 200 if symbols[str(sid)][0].startswith("68") else 100
                op = trade[0]/100.
                if shares >= min_shares and down < op < up and abs(op/base_price-1) <= .01000001:
                    fill = price(trade)
                    paid = shares*fill + fee(shares*fill, False)
                    if paid <= cash:
                        cash -= paid
                        slot = next(x for x in range(3) if x not in held)
                        assert rule in (0,1,6)
                        deadline = 48*(i+horizon)+42
                        held[slot] = [sid, shares, fill, fill, 0., (i+1)*48+(0,6,42,90)[sale], i, rule, deadline]
                        due[slot] = (quotes, close, up, down)
                        planned.add(i)
            if not held:
                continue
            now = i*48+k
            risk_cash = cash
            max_marks = min_marks = market_value = 0.
            for slot in sorted(held):
                pos = held[slot]
                j, qty, mark, buy_px, peak, when, birth, style, deadline = pos
                quotes, close, up, down = due[slot]
                tick = quotes[k]
                max_marks += qty*(tick[1]/100 if tick[3] else mark)
                min_marks += qty*(tick[2]/100 if tick[3] else mark)
                if now >= when and tick[0]/100 > down and tick[4] > 0:
                    assert i > birth
                    sold = qty if qty <= tick[4]*.01 else 100*min(int(qty//100), tick[4]//10000)
                    if sold:
                        gross = sold*price(tick)
                        cost = fee(gross, True)
                        risk_cash -= cost
                        cash += gross - cost
                        qty -= sold
                        if not qty:
                            count += 1
                            del held[slot]
                            continue
                if tick[3] > 0:
                    mark = tick[3]/100
                if k == 47 and close > 0:
                    mark = close
                if i != birth or k == 47:
                    peak = max(peak, mark)
                if now+1 == when and when < deadline and style and min(tick[3:]) > 0:
                    if (style == 1 and mark >= up) or (style == 6 and mark > buy_px and mark/peak-1 >= -.025):
                        when = min(deadline, when+{0:6,6:36,42:6}[when%48])
                pos[1], pos[2], pos[4], pos[5] = qty, mark, peak, when
                market_value += qty*mark
            nav = cash+market_value
            top, high = max(top, risk_cash+max_marks), max(high, risk_cash+max_marks)
            draw[w] = min(draw[w], (risk_cash+min_marks)/top-1)
            mdd = min(mdd, (risk_cash+min_marks)/high-1)
            top, high = max(top, nav), max(high, nav)
            draw[w] = min(draw[w], nav/top-1)
            mdd = min(mdd, nav/high-1)
            if draw[w] <= -freeze/10000:
                paused = True
        ret[w] = nav/base-1
        daily_nav.append((nav, cash))
    assert not planned.intersection(skip)
    if not skip:
        match("rawPath", daily_nav, [d[:2] for d in book["daily"]], 1.e-6)
        match("rawWeeks", list(zip(ret, draw)), book["weekly"])
    stats = [sum(ret)/156, sum(draw)/156, mdd, nav/1.e5-1, count, min(draw),
             sum(ret[-52:])/52, sum(draw[-52:])/52]
    return stats, planned


def validate(hist, name, a, pack, tables, source, dates, weeks, fridays, start):
    days, weekly, fills, stress = tables
    tickers = pack["symbols"]
    closed, balances = read_fills(fills, dates, a, tickers, start)
    path = read_statement(days, weekly, a, dates, weeks, balances, fridays)
    for got, old in zip(closed[:5]+[closed[-1]], source["top"]+source["bottom"], strict=True):
        assert got[:3] == old[:3] and got[5] == old[5]
        near("pnl", got[3], old[3], 1.e-6)
        near("pct", got[4], old[4], 1.e-10)
    assert closed[4][4] > 0 > closed[-1][4]
    TALLY["top5"] += 5
    blocks = [[], closed[:1], closed[:3], closed[:5], [closed[-1]]]
    results = []
    new, lost = [], []
    for k, (remove, check, row) in enumerate(zip(blocks, source["stats"], stress, strict=True)):
        skip = {v[0] for v in remove}
        assert row[3] == "、".join(f"{dates[b]} {c} {n}" for b,c,n,*_ in remove)
        assert list(map(float, row[4:])) == check
        actual, traded = replay(hist, a, weeks, tickers, skip)
        match("replay", actual, check, 1.e-9)
        results.append(actual[0])
        if k == 0:
            entries = traded
            assert entries == {dates.index(x[11]) for x in fills if x[5] == "买入"}
        else:
            new.append(len(traded - entries))
            lost.append(len((entries-skip)-traded))
        TALLY["replays"] += 1
    slices = path.reshape(3, 52, 2).mean(1)
    positive = [r[4] for r in closed if r[4] > 0]
    w5 = sum(positive[:5])/sum(positive)
    w1 = positive[0]/sum(positive)
    top_idx = closed[0][0]
    if new[2] or lost[2]:
        TALLY["changedAfterFive"] += 1
    TALLY["qualifiedAll52"] += int(((slices[:,0] >= .018) & (slices[:,1] >= -.03)).all())
    record = dict(top=[dates[top_idx], *closed[0][1:3]], positive=len(positive),
                  share=[round(w1,7), round(w5,7)],
                  period=np.round(slices,8).tolist(), mean=np.round(results,8).tolist(),
                  added=new[2], lost=lost[2])
    return record


def describe(accounts):
    a = list(accounts.values())
    x = np.asarray([r["period"] for r in a])
    y = np.asarray([r["mean"] for r in a])
    return dict(n=len(a), positive3=int((x[:,:,0].min(1) > 0).sum()),
                pass3=int(((x[:,:,0].min(1) >= .018) & (x[:,:,1].min(1) >= -.03)).sum()),
                shareMedian=np.round(np.median([r["share"] for r in a], axis=0),6).tolist(),
                median=np.round(np.median(y, axis=0),8).tolist(),
                positive=(y > 0).sum(0).tolist(),
                positive3After5=int(((x[:,:,0].min(1) > 0) & (y[:,3] > 0)).sum()),
                passPayAfter5=int((y[:,3] >= .018).sum()),
                changedAfter5=sum(bool(r["added"] or r["lost"]) for r in a))


def main():
    meta, stress = read("summary"), read("stress")
    assert meta["stress"] == stress
    base = date(2024,1,1)
    fridays = [str(base+timedelta(days=i*7+4)) for i in range(156)]
    assert fridays == meta["fridays"]
    report = dict(source="R30", labels=stress["labels"], models={}, notes=[
        "在已发布的原信号、卖出计划和预算条件下，以本地五分钟价格独立重放。不评价原信号是否具有未来预测力。",
        "按开仓日与股票匹配全部分批卖出，扣费用后净损益除以买入前权益。仅完整平仓交易参加排序。未平仓头寸仍按日估值。",
        "share 表示最大一笔和前五笔正贡献占全部正贡献之和的比例。各笔分母不同，该比例仅衡量盈利集中程度。",
        "period 按同一账户连续三个 52 周区段列出周均净收益与周均回撤，含休市周。mean 按 labels 顺序列出每个去除实验的全期周均净收益。",
        "added 与 lost 分别是跳过原前五笔后，新出现和额外失去的开仓日期数。现金、持仓、周内暂停状态均重新计算。",
        "positive3After5 同时要求原账户三个区段均盈利，且跳过前五笔后全期仍盈利。passPayAfter5 仅统计去除后全期周均收益达标数。",
        "各账户重复使用历史股票与日期。去除实验依据事后表现确定开仓日期，不能用于实盘择时。"], spans=[[fridays[n], fridays[n+51]] for n in (0,52,104)])
    hist = History(723)
    batches = [groups(v) for v in ("daily","weekly","fills","stress")]
    for who, person in zip(meta["names"], meta["people"], strict=True):
        pack = read(who)
        dates = pack["days"]
        assert len(dates) == 723 and dates == sorted(set(dates))
        weeks = [(date.fromisoformat(d)-base).days//7 for d in dates]
        data = {}
        for tag, a in pack["accounts"].items():
            tables = []
            for batch in batches:
                (p, n), rows = next(batch)
                assert (p,n) == (person,meta["modes"][tag]), (p,n,person,tag)
                tables.append(rows)
            try:
                data[tag] = validate(hist, tag, a, pack, tables, stress["models"][who]["tests"][tag],
                                     dates, weeks, fridays, meta["start"])
            except Exception as exc:
                raise AssertionError((who, tag, str(exc))) from exc
            TALLY["accounts"] += 1
        assert len(data) == 97
        hist.day.cache_clear()
        summary = describe(data)
        ex_post = set(meta["post"])
        subset = describe({t:v for t,v in data.items() if t not in ex_post})
        report["models"][who] = dict(summary=summary, excludingPost=subset, accounts=data)
        print(who, summary, flush=True)
        del pack
    assert all(next(b,None) is None for b in batches)
    assert (TALLY["accounts"],TALLY["days"],TALLY["weeks"],TALLY["fills"],TALLY["closed"],TALLY["open"]) == (291,210393,45396,113976,43507,10)
    assert TALLY["replays"] == 1455
    report["totals"] = dict(TALLY)
    report["maxError"] = dict(ERR)
    out = HOME / "release/concentration.json"
    raw = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",",":"))
    out.write_text(raw,encoding="utf8")
    assert json.loads(out.read_bytes()) == report
    print(dict(TALLY), dict(ERR), out.stat().st_size, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use Python without -O")
    main()
