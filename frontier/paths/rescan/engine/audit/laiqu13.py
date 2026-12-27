"""A small, uncalibrated test of two documented Laiquyouxin V3.2 setups.

Run python -B audit/laiqu13.py from round13 after building the R3 tapes,
R10 frozen peer list and R12 execution module. No model or forward labels.
"""
from pathlib import Path
import os
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
os.environ["NUMBA_CACHE_DIR"] = str(ROOT / "build" / "laiqu13-numba")
sys.path.insert(0, str(ROOT))
from research import old, np, start, T, codes, asday, stamp, simulate, stats, save


MAIN = np.asarray(codes.str.startswith(("00", "60")))
FIRST, FIXED, LAST = 6, 11, 22  # bar end 10:05, 10:30, 11:25
GROUPS = {
    "narrow1030": ("前三行业各三股 · 10:30", True, True),
    "narrowFirst": ("前三行业各三股 · 早盘首次", True, False),
    "wide1030": ("不限行业与个股名额 · 10:30", False, True),
    "wideFirst": ("不限行业与个股名额 · 早盘首次", False, False),
}
STAGES = ("pool", "patternA", "patternB", "pattern", "market", "peers")
STATES = ["无信号", "开仓", "原仓未清", "周内暂停", "停牌或开价触限", "超出价带", "数量不足", "现金不足"]


def load():
    with np.load(old.path / "daily.npz") as z:
        x = {key: z[key] for key in ("cl", "lo", "vol", "amt", "st", "fac", "idx", "groups")}
    with np.load(old.path / "features.npz") as z:
        x.update({key: z[key] for key in ("vwap", "high5", "ma5", "env", "change", "ref", "up", "down")})
    with np.load(ROOT.parent / "round10/build/peers.npz") as z:
        x["peers"] = z["peers"]
    return x, old.loadbars("r")


def shortlist(x, d):
    """Use prior days plus today's preopen ST and corporate action status."""
    i = d + old.offset
    y = i - 1
    g = x["groups"][y]
    cl, vw, lo = x["cl"][y], x["vwap"][y], x["lo"][y]
    cash = x["amt"][y]
    avg = x["amt"][i-3:i].mean(axis=0)
    price = x["cl"][y-3] * x["fac"][y-3]
    r = np.divide(cl * x["fac"][y], price, out=np.full(len(cl), np.nan), where=price > 0) - 1.
    valid = (MAIN & (g > 0) & (x["st"][y] == 0) & (x["st"][i] == 0)
             & (x["fac"][i] == x["fac"][y]) & np.isfinite(r) & (vw > 0)
             & (x["vol"][i-21:i] > 0).all(axis=0))
    stocks = np.flatnonzero(valid)
    def grouped(values):
        return np.bincount(g[stocks], values[stocks], minlength=int(g.max())+1)
    count = grouped(np.ones(len(g)))
    average = grouped(r) / np.maximum(1, count)
    breadth = grouped((x["change"][y] > 0) & (cl >= vw)) / np.maximum(1, count)
    strong = ((count >= 10) & (average > x["idx"][y, 0] / x["idx"][y-3, 0] - 1)
              & (breadth >= .35))
    order = stocks[np.lexsort((stocks, -avg[stocks], g[stocks]))]
    within = np.arange(len(order)) - np.repeat((count.cumsum() - count).astype(int), count.astype(int))
    allowed = ((r >= average[g]) & (r <= .12) & (cl >= x["ma5"][y]) & (cl >= x["lo"][y-1])
               & (cl <= 1.03 * vw) & (cash >= 5e8))
    ix = order[strong[g[order]] & (within < np.ceil(count[g[order]] * .20)) & allowed[order]]
    sectors = np.unique(g[ix])
    best = sectors[np.argsort(-average[sectors], kind="stable")[:3]]
    narrow = np.zeros(len(ix), bool)
    for sector in best:
        narrow[np.flatnonzero(g[ix] == sector)[:3]] = True
    assert narrow.sum() <= 9
    return valid, ix, narrow


def flow(bars):
    """Cumulative prefixes, never filling gaps from a later observation."""
    ok = np.logical_and.accumulate((bars.min(axis=2) > 0), axis=1)
    amount = bars[:, :, 5].cumsum(axis=1, dtype=np.float64)
    return ok, amount


def scan_day(x, d, bars, past, universe):
    """Evaluate all complete prefixes independently. Columns are k=6..last."""
    valid, ix, narrow = universe
    i = d + old.offset
    y = i - 1
    g = x["groups"][y]
    ok, amount = flow(bars)
    c = bars[:, :, 3] / 100.
    vol = bars[:, :, 4].astype(float)
    w = amount * 100 / np.maximum(1., vol.cumsum(axis=1))
    w = np.clip(w, np.minimum.accumulate(bars[:, :, 2], axis=1) / 100.,
                np.maximum.accumulate(bars[:, :, 1], axis=1) / 100.)
    ref = np.round(x["ref"][i].astype(float), 2)
    ret = c / np.maximum(.01, ref[:, None]) - 1.
    high5 = x["high5"][y, ix].astype(float)
    yesterday = x["vwap"][y, ix]
    refs = x["peers"][d, ix]
    assert not (refs == ix[:, None]).any()
    live = refs >= 0
    q = np.maximum(refs, 0)
    # R10 removes the candidate if it is the sector's fixed capacity name.
    core = (~live[:, 1]) & live[:, 0]
    floor = (np.round(x["lo"][y, q].astype(float), 2)
             * x["fac"][y, q].astype(float) / x["fac"][i, q])
    observations = []
    for k in range(FIRST, bars.shape[1]):
        market = valid & ok[:, k] & (ref > 0)
        same = market & past[0][:, k]
        n = max(1, int(market.sum()))
        breadth = (ret[market, k] > .0001).sum() / n
        change = ret[market, k].sum() / n
        enough = n >= 36 and same.sum() >= 36
        active = amount[same, k].sum() >= past[1][same, k].sum()
        points = int(change >= 0) + int(breadth >= .50) + int(active)
        accept = enough and change > -.015 and breadth >= .30
        # Filter on the just-completed bar only, never on next-bar availability.
        price = c[ix, k]
        trade = (ok[ix, k] & (price >= w[ix, k]) & (price > x["down"][i, ix] + .005)
                 & (price < x["up"][i, ix] - .005))
        low = bars[ix, k-1, 2] / 100.
        a = (trade & (low >= .99 * yesterday) & (low <= 1.01 * yesterday)
             & (vol[ix, k-1] < vol[ix, k-6:k-1].mean(axis=1))
             & (price > bars[ix, k-1, 1] / 100.) & (price > yesterday))
        b = (trade & (high5 > 0) & (c[ix, :k].max(axis=1) <= high5 + 1.e-5)
             & (price > high5 + 1.e-5) & (vol[ix, k] >= 1.3 * vol[ix, k-5:k].mean(axis=1)))
        pass_a = a & accept & (points >= 2) & (x["env"][y, 1] >= 0)
        pass_b = b & accept & (points == 3)
        external = (live & ok[q, k] & (c[q, k] >= w[q, k])
                    & (c[q, k] >= .995 * ref[q] - 1.e-9)).any(axis=1)
        intact = (live & (c[q, k] >= floor - 1.e-7)).any(axis=1)
        confirm = external & intact & ((~live) | ok[q, k]).all(axis=1)
        passed = (pass_a | pass_b) & confirm
        # Exclude the candidate from its intraday industry comparison.
        ng = int(g.max()) + 1
        number = np.bincount(g[market], minlength=ng)[g[ix]] - 1
        total = np.bincount(g[market], ret[market, k], minlength=ng)[g[ix]] - ret[ix, k]
        relative = ret[ix, k] - total / np.maximum(1, number)
        order = np.lexsort((ix, -amount[ix, k], -relative, ~core))
        masks = np.stack([np.ones(len(ix), bool), a, b, a | b, pass_a | pass_b, passed])
        observations.append((k, points, masks, order, pass_a, pass_b))
    return observations


def account(diary, x, tape):
    """Use the R12 engine with a fresh event row per calendar day."""
    picks = np.full((1, T), -1, dtype=np.int32)
    ids = np.zeros((T, 4), np.int32)
    triggers = np.full((T, 1), -1, np.int8)
    for day, k, j, _, _ in diary:
        assert picks[0, day] == -1 and FIRST <= k <= LAST and MAIN[j]
        picks[0, day] = day
        ids[day] = [day, 0, j, 0]
        triggers[day, 0] = k
    offset = old.offset
    ratio = x["fac"][offset:] / x["fac"][offset-1:-1]
    empty = np.empty((1, 1))
    # Fixed date: the engine starts counting offsets at D+1 09:30.
    sale = 2 * 48 + 42
    values, returns, drawdown, daily, fills = simulate(
        start, T, np.zeros((1, 5), np.int32), 0, True, picks, ids, tape, ratio,
        np.full(len(codes), 100, np.int32), x["cl"][offset:], x["up"][offset:],
        x["down"][offset:], old.weeks, np.arange(48), np.array([.20]),
        np.full(T, -1, np.int8), np.array([[1, sale, sale, 0]], np.int32),
        empty, empty, np.arange(T, dtype=np.int32), triggers, np.array([.005]))
    assert np.min(daily[:, 1]) >= 0 and np.max(values[16:18]) <= .010000001
    np.testing.assert_allclose(np.prod(1. + returns), daily[-1, 0] / 1e5, atol=1.e-10, rtol=0.)
    assert np.count_nonzero(daily[:, 5]) == len(diary)
    for row in fills:
        d, k, j, side = map(int, row[:4])
        entered = int(row[10])
        assert j == ids[entered, 2]
        if side:
            assert d*48+k >= (entered+3)*48 + 42
        else:
            assert entered == d and k == triggers[d, 0] + 1
            assert abs(tape[d, j, k, 0] / tape[d, j, k-1, 3] - 1) <= .00500001
    entries = int((daily[:, 5] == 1).sum())
    assert entries == int(values[6] + values[11]) == (fills[:, 3] == 0).sum()
    decisions = [[asday(d), stamp(k+1), str(codes[j]), mode, points, STATES[int(daily[d-start, 5])]]
                 for d, k, j, mode, points in diary]
    return dict(signals=len(diary), entries=entries, stats=stats(values),
                weekly=np.column_stack((returns, drawdown)).tolist(), decisions=decisions)


def main():
    x, tape = load()
    assert start >= 5 and stamp(FIRST+1) == "10:05" and stamp(FIXED+1) == "10:30"
    assert stamp(LAST+1) == "11:25" and stamp(42) == "14:30"
    diary = {s: [] for s in GROUPS}
    coverage = {s: {stage: dict(days=0, stocks=0) for stage in STAGES} for s in GROUPS}
    history = [flow(tape[t, :, :LAST+1]) for t in range(start-5, start)]
    checked = 0
    for d in range(start, T):
        bars = tape[d, :, :LAST+1]
        past = (np.logical_and.reduce([v[0] for v in history]), np.mean([v[1] for v in history], axis=0))
        history = history[1:] + [flow(bars)]
        universe = shortlist(x, d)
        _, ix, narrow = universe
        if len(ix) == 0:
            continue
        observations = scan_day(x, d, bars, past, universe)
        if (d - start) % 23 == 0:
            for cut in (FIRST, FIXED, LAST-1):
                partial = scan_day(x, d, bars[:, :cut+1], past, universe)
                for actual, expected in zip(partial, observations[:len(partial)], strict=True):
                    for left, right in zip(actual, expected, strict=True):
                        np.testing.assert_array_equal(left, right)
                checked += len(partial)
        for tag, (_, limited, fixed) in GROUPS.items():
            include = narrow if limited else np.ones(len(ix), bool)
            seen = np.zeros((len(STAGES), len(ix)), bool)
            selected = False
            for k, points, masks, order, a, b in observations:
                if fixed and k != FIXED:
                    continue
                seen |= masks & include
                winners = order[(masks[-1] & include)[order]]
                if len(winners) and not selected:
                    j = winners[0]
                    mode = ("A" if a[j] else "") + ("B" if b[j] else "")
                    diary[tag].append((d, k, int(ix[j]), mode, points))
                    selected = True
            for stage, row in zip(STAGES, seen, strict=True):
                coverage[tag][stage]["days"] += int(row.any())
                coverage[tag][stage]["stocks"] += int(row.sum())
    accounts = {}
    for tag, (title, _, _) in GROUPS.items():
        cov = coverage[tag]
        assert cov["peers"]["days"] == len(diary[tag])
        for unit in ("days", "stocks"):
            assert cov["pool"][unit] >= cov["pattern"][unit] >= cov["market"][unit] >= cov["peers"][unit]
        a = account(diary[tag], x, tape)
        accounts[tag] = dict(title=title, coverage=cov, **a)
        print(tag, list(z["days"] for z in cov.values()), a["entries"],
              [a["stats"][key] for key in ("ret", "dd", "mdd", "count")], flush=True)
    for tag in ("narrow", "wide"):
        fixed = {row[0] for row in diary[tag+"1030"]}
        first = {row[0] for row in diary[tag+"First"]}
        assert fixed <= first
    for tag in ("1030", "First"):
        assert {v[0] for v in diary["narrow"+tag]} <= {v[0] for v in diary["wide"+tag]}
    meta = dict(
        title="来去由心 V3.2 线索的四组补充模拟", start=asday(start), end=asday(T-1),
        days=T-start, weeks=int(old.weeks[T-1]-old.weeks[start]+1), prefixChecks=checked,
        source="https://github.com/TravelStocks/Laiquyouxin-Plan/blob/8ff979245d8dab10e662083ea8a7809571bed2cd/app.js#L205-L209",
        coverage="days 为有候选的交易日数，stocks 为去重股票日。先统计全窗口覆盖，实际决策只用最早合格时点。A 和 B 可重合。",
        stages=dict(pool="行业和个股池", patternA="缩量回踩", patternB="首次放量突破",
                    pattern="A 或 B", market="通过市场代理", peers="通过行业参照"),
        decisionFields=["date", "barEnd", "code", "pattern", "marketScore", "execution"],
        weeklyFields=["ret", "dd"], units="收益和回撤用小数，空仓周及整周休市计入。",
        pool="主板非风险警示，近21日有量，排除复权切换。行业至少10股，三日均涨跑赢沪深300，昨日上涨且站上均价至少35%。三日均额行业前20%，昨额至少5亿元，三日涨幅不低于行业且不超12%，昨收不低于五日线和再前一日低点，不高于昨均价的103%。窄池按行业三日涨幅取前三，每行业按三日均额取前三股。",
        timing="10:30 单次或 10:05 至 11:25 每五分钟第一批合格股。A 前根低点在昨均价上下1%内且量低于此前五根均量，本根收过昨均价与前根高点。B 当日首次收过截至昨日的五日高点，量至少此前五根均量的1.3倍。两者均须守住当日累计均价且未触及收盘价涨跌停限制。",
        market="主板有效股等权涨幅非负、上涨占比至少50%、同刻累计成交额不低于此前五日匹配样本均值，各1分。等权跌幅达到1.5%或上涨不足30%暂停。A 至少2分且沪深300昨收不低于20日线，B 须3分。",
        peer="使用第十轮昨行业冻结的领涨与容量股，剔除自身不递补。保留参照均有完整行情，至少一只未破复权昨低，至少一只不低于自身累计均价和前收参考价的99.5%。优先容量核心，再比剔除本股后的同行相对强度、累计成交额和代码。",
        execution="第十二轮基准引擎，初始10万元，单股20%预算，开价相对信号收价偏离不超±0.5%，下一根按成交均价模拟，买卖限量1%。买入后第三个交易日14:30开始卖，受限则延后。每日一只，未成交不换股。",
        limits="独立近似实验。动态主板集合和等权行情替代固定股票池、48股样本与ETF代理。昨均价代理回踩关键位。未还原原信号区间、只许向上偏离的买价带、失效位、盈亏比、风险定仓、双持仓及动态退出。未调参，无独立留出期。")
    path = ROOT / "release" / "laiqu-reference.json"
    save(path, dict(meta=meta, accounts=accounts))
    assert path.stat().st_size < 180_000
    print("prefix checks", checked, "bytes", path.stat().st_size)


if __name__ == "__main__":
    main()
