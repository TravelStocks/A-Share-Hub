"""Describe pre-sale five-minute closing returns in the published R14 simulations.

Run from round15 with the round3 market data available. No strategy is run
or refitted. A closing observation never establishes an executable fill.
"""
from pathlib import Path
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from statistics import fmean, median

import numpy as np

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "round3"))
import market as market


INPUT = ROOT.parent / "round14" / "release"
OUTPUT = ROOT / "release" / "excursion.json"
BOOKS = ("size", "overlay", "stableMix", "top")
THRESHOLDS = (.03, .05, .08)
DAYS = [str(d.date()) for d in market.dates[market.offset:]]
DAY = {d: i for i, d in enumerate(DAYS)}
CODES = {str(c): j for j, c in enumerate(market.codes)}


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def when(t, *, close=False):
    d, k = divmod(t, 48)
    minute = 570 + 5*k + (90 if k >= 24 else 0) + (5 if close else 0)
    return f"{DAYS[d]} {minute//60:02}:{minute%60:02}"


def bar(s):
    hour, minute = map(int, s[11:].split(":"))
    k = (60*hour + minute - 570 - (90 if hour >= 13 else 0)) // 5
    t = 48*DAY[s[:10]] + k
    assert 0 <= k < 48 and when(t) == s
    return t


def check(value, expected):
    if not math.isclose(value, expected, rel_tol=1.e-10, abs_tol=1.e-7):
        raise ValueError(f"Does not reconcile: {value} vs {expected}")


def groups(path):
    """Use code + entry, never assume that consecutive cash flows are one trade."""
    result = defaultdict(list)
    cash = 100000.
    last = -1
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            t = bar(row["time"])
            assert t >= last and row["side"] in ("B", "S")
            last = t
            key = row["code"], row["entry"]
            assert (not result[key]) == (row["side"] == "B")
            for name in ("qty", "price", "fee", "cash"):
                row[name] = float(row[name])
            assert min(row["qty"], row["price"], row["fee"]) > 0.
            cash += (-1 if row["side"] == "B" else 1) * row["price"] * row["qty"] - row["fee"]
            check(cash, row["cash"])
            result[key].append(row)
    return result


def series(tape, factors, j, day, stop):
    """T+1 through the last completed bar before the first actual sale bar."""
    begin = 48 * (day + 1)
    times = np.arange(begin, stop)
    candles = tape[times // 48, j, times % 48]
    ok = (candles[:, 3] > 0) & (candles[:, 4] > 0)
    times = times[ok]
    raw = candles[ok, 3] / 100.
    adjusted = raw * factors[times // 48, j] / factors[day, j]
    assert (adjusted > 0).all() and np.isfinite(adjusted).all()
    return times, raw, adjusted


def evaluate(key, rows, trade, tape, factors):
    code, entry = key
    j, day = CODES[code], DAY[entry[:10]]
    buy, *sales = rows
    assert buy["time"] == entry and all(r["slot"] == buy["slot"] for r in rows)
    check(buy["price"], trade["px"])
    check(buy["qty"], trade["n"])
    fees = math.fsum(r["fee"] for r in rows)
    check(fees, trade["cost"])
    shares = buy["qty"]
    sold_equiv = proceeds = 0.
    for row, leg in zip(sales, trade["legs"], strict=True):
        sell_day = DAY[row["time"][:10]]
        assert sell_day > day and row["time"] == leg[0]
        for k, amount in zip(("qty", "price", "fee"), leg[1:], strict=True):
            check(row[k], amount)
        sold_equiv += row["qty"] * factors[day, j] / factors[sell_day, j]
        proceeds += row["qty"] * row["price"]
    if not trade["closed"]:
        assert rows[-1]["reason"] != "清仓" and sold_equiv < shares
        return None
    assert sales and sales[-1]["reason"] == "清仓"
    check(sold_equiv, shares)
    paid = shares * buy["price"]
    net = proceeds - paid - fees
    check(net, trade["net"])
    realized = net / (paid + buy["fee"])
    gross = proceeds / paid - 1
    stop = bar(sales[0]["time"])
    plan = bar(sales[0]["planned"])
    assert 48*(day+1) <= plan <= stop and trade["plan"] == sales[0]["planned"]
    times, raw, adjusted = series(tape, factors, j, day, stop)
    item = dict(code=code, entry=entry, buy=buy["price"], shares=shares, fees=fees, net=net,
                planned=trade["plan"], firstSale=sales[0]["time"], lastSale=sales[-1]["time"],
                sell=proceeds/shares, grossRet=gross, netRet=realized,
                legs=[[r["time"], r["qty"], r["price"]] for r in sales])
    # The early sensitivity requires the next trading bar to precede the plan.
    # A peak in the bar immediately before a sale can coincide with its start.
    def peak(n):
        if n == 0:
            return None
        i = int(adjusted[:n].argmax())
        t = int(times[i])
        change = adjusted[i] / buy["price"] - 1.
        assert 48*(day+1) <= t < stop
        return dict(peakAt=when(t, close=True), peakRaw=float(raw[i]), peakPrice=float(adjusted[i]),
                    peak=float(change), gap=float(change - realized), grossGap=float(change - gross),
                    bars=n, ahead=t+1 < plan, nextBar=when(t+1))
    item["observed"] = peak(len(times))
    item["early"] = peak(int(np.count_nonzero(times+1 < plan)))
    item["nextOpen"] = stop == 48*(day+1)
    return item


def mean(rows, key):
    return fmean(r[key] for r in rows) if rows else None


def bucket(rows, level):
    subset = [r for r in rows if r["peak"] >= level - 1.e-12]
    n = len(subset)
    losses = sum(r["net"] < 0 for r in subset)
    giveback = sum(r["gap"] >= .03 - 1.e-12 for r in subset)
    assert losses <= giveback <= n
    return dict(threshold=level, n=n, loss=losses, lossRate=losses/n if n else None,
                giveback=giveback, givebackRate=giveback/n if n else None,
                meanPeak=mean(subset, "peak"), meanNet=mean(subset, "netRet"),
                meanGap=mean(subset, "gap"), meanGrossGap=mean(subset, "grossGap"),
                medianGap=median(r["gap"] for r in subset) if n else None)


def summarize(closed, mode):
    measured = [{**item, **item[mode]} for item in closed if item[mode] is not None]
    result = dict(withWindow=len(measured), withoutWindow=len(closed)-len(measured),
                  meanPeak=mean(measured, "peak"), meanNet=mean(measured, "netRet"),
                  meanGap=mean(measured, "gap"), meanGrossGap=mean(measured, "grossGap"),
                  levels=[bucket(measured, level) for level in THRESHOLDS])
    if mode == "observed":
        # Explicitly select two contrasting illustrations, not a random sample.
        cases = [r for r in measured if r["peak"] >= .03 and r["ahead"]]
        examples = []
        for lost in (True, False):
            group = [r for r in cases if (r["net"] < 0) == lost]
            if group:
                ordered = sorted(group, key=lambda r: r["gap"])
                row = ordered[-1] if lost else ordered[(len(group)-1)//2]
                examples.append({k: v for k, v in row.items() if k not in ("observed", "early", "nextOpen")})
        result["examples"] = examples
    return result


def account(name, packet, tape, factors):
    source = INPUT / (name + "-fills.csv")
    fills = groups(source)
    trades = read(INPUT / (name + ".json"))["trades"]
    lookup = {(t["code"], t["entry"]): t for t in trades}
    assert len(lookup) == len(trades) and lookup.keys() == fills.keys()
    complete = []
    for key, rows in fills.items():
        result = evaluate(key, rows, lookup[key], tape, factors)
        if result is not None:
            complete.append(result)
    stats = packet["stats"]
    assert len(complete) == stats["count"] and len(fills)-len(complete) == stats["open"]
    assert len(fills) == packet["entries"]
    check(sum(v["cost"] for v in trades), stats["fees"])
    if not stats["open"]:
        check(sum(r["net"] for r in complete), 100000.*stats["total"])
    result = summarize(complete, "observed")
    early = summarize(complete, "early")
    assert early["withWindow"] <= result["withWindow"]
    assert all(a["n"] <= b["n"] for a, b in zip(early["levels"], result["levels"], strict=True))
    return dict(closed=len(complete), open=stats["open"], firstNextOpen=sum(t["nextOpen"] for t in complete),
                split=sum(len(t["legs"]) > 1 for t in complete), **result, early=early,
                sha256=hashlib.sha256(source.read_bytes()).hexdigest())


def main():
    report = read(INPUT / "report.json")
    dates = report["days"]
    assert DAYS[DAY[dates[0]]:DAY[dates[-1]]+1] == dates
    tape = market.loadbars("r")
    with np.load(market.path / "daily.npz") as archive:
        factors = archive["fac"][market.offset:]
    assert tape.shape[:2] == factors.shape and tape.shape[2:] == (48, 6)
    meta = dict(
        source="round14/release", start=dates[0], end=dates[-1],
        modes={book: report["modes"][book] for book in BOOKS},
        window="只统计已平仓持仓。买入次日09:35起，至首笔卖出所在五分钟区间之前，取有量有效收盘价最高值。包含紧邻成交区间的上一根，排除买入日、卖出根和其后分批。并列取最早。",
        early="另要求观察后下一根严格早于原计划卖出区间。主口径可能含无法提前退出或因原单受阻才观察到的价格。",
        limits="事后最高收线只能描述价格路径，不能视为可实现卖价、可挽回损失或实时策略信号。多账户可能含相同持仓，不能跨账户累加解释为独立样本。",
        denominator="withWindow 与 withoutWindow 划分已平仓笔数，firstNextOpen 是次日开盘即开始卖出的笔数。均值仅用有观察时点的持仓，逐笔等权。各档按达到门槛的 n 笔计算比例，门槛嵌套，亏损与回吐可重叠，分母为零时比例为空。",
        returns="各收益、差值及比例均用小数。峰值为复权至买入日的最高收线除以买入均价减一，未扣费。净收益率为全部模拟卖出回款减买入价款及双边费用后除以买入价款含费。gap 为峰值减净收益率，含交易费用，grossGap 改用未扣费卖出收益率。回吐按 gap 至少0.03统计，亏损按净损益为负统计。",
        example="每户在峰值至少3%且其后有提前决策空间的样本中，取转亏组回吐最大和非亏组回吐排序居中各一例，缺组略。entry、firstSale、lastSale 为成交区间开始，peakAt 为收线时间。peakRaw 为原价，peakPrice 与 sell 为买入日股数口径的峰值价与分批实际卖出均价。net 为净损益元，netRet 为净收益率。legs 按成交区间开始、实际股数、价格排列。")
    models = {}
    for model in ("moon", "bibabu", "laiqu"):
        selected = {}
        for book in BOOKS:
            name = model + "-" + book
            item = account(name, report["models"][model]["accounts"][book], tape, factors)
            selected[book] = item
            print(name, item["closed"], item["withoutWindow"], item["early"]["withWindow"],
                  [(z["n"], z["loss"], z["giveback"]) for z in item["levels"]], flush=True)
        models[model] = dict(accounts=selected)
    content = json.dumps(dict(meta=meta, models=models), ensure_ascii=False, allow_nan=False,
                         separators=(",", ":")).encode("utf-8")
    assert len(content) < 140000
    OUTPUT.write_bytes(content)
    print("bytes", len(content))


if __name__ == "__main__":
    main()
