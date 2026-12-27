"""Leave-one-out industry measurements as of the first completed R3 candle.

Run from round16 using the same STOCKDATA as round3. Only R7 row identifiers,
R8/R9 row order, historical industry events and original price panels are read.
No prediction scores, outcome labels or trading rules are used.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(WORK / "round3"))
import market as M


LABELS = {
    "secN": "09:35 有效同行数",
    "secBreadth": "09:35 较昨收上涨的同行占比，平盘计入分母",
    "secRet": "09:35 同行相对昨收的等权平均涨跌幅",
    "secStrong": "09:35 较昨收上涨至少 2% 的同行占比",
    "secCash20": "同行今日首根成交额合计除以同组过去 20 个交易日首根成交额的日均合计",
    "secBreadthPrev": "昨日复权上涨同行占比，平盘计入分母",
    "secRet5": "截至昨收的同行五日复权收益等权均值",
    "secExcess5": "secRet5 减同期全市场等权五日收益，市场也剔除本股",
    "secMove": "09:35 同行相对各自开盘价的等权平均涨跌幅",
    "secVWAP": "09:35 收盘价严格高于首根成交均价的同行占比",
    "secBreadthDelta": "同一组同行 09:35 上涨占比减开盘上涨占比，两者均比较昨收",
    "secExcess": "secRet 减 09:35 全市场等权涨跌幅，市场也剔除本股",
    "secUpOpen": "09:35 收盘价高于各自开盘价的同行占比",
    "secCashN": "当前有效且此前 20 个交易日首根成交额齐全的同行数",
    "secNPrev": "可计算昨日涨跌的同行数",
    "secN5": "可计算五日累计收益的同行数",
}
MIN_PEERS = 4


def industry(groups):
    """Independently replay the original dated industry membership changes."""
    events = pd.read_csv(M.SOURCE / "raw/all-industry.csv", dtype=str, keep_default_na=False)
    codes = [""] + sorted(events.industry.unique().tolist())
    mapping = {code: i for i, code in enumerate(codes) if code}
    events["id"] = events.industry.map(mapping).fillna(0).astype(int)
    last = events.date.max()
    events["date"] = pd.to_datetime(events.date).clip(lower=M.dates[0])
    events = events.drop_duplicates(["date", "stock_code"], keep="last")
    events = events[events.stock_code.isin(M.codes)]
    day = M.dates.get_indexer(events.date)
    stock = M.codes.get_indexer(events.stock_code)
    assert min(day) >= 0 and max(mapping.values()) == groups.max()
    panel = np.full(groups.shape, -1, dtype=np.int16)
    panel[day, stock] = events.id
    for t in range(len(panel)):
        unknown = panel[t] < 0
        panel[t, unknown] = panel[t-1, unknown] if t else 0
    # Historical code 300114 is retired in the R3 data to avoid double counting.
    retired = M.codes.get_loc("300114")
    assert not groups[:, retired].any()
    panel[:, retired] = 0
    np.testing.assert_array_equal(groups, panel)
    return codes, last


def candidates():
    ids = np.memmap(WORK / "round7/build/ids.i32", mode="r", dtype="i4").reshape(-1, 4)
    rows = np.flatnonzero(ids[:, 1] == 0)
    # Reconstruct the ordering used by opening.source without loading labels.
    with np.load(WORK / "round8/build/memory.npz") as z:
        original = z["rows"]
        np.testing.assert_array_equal(rows, original[ids[original, 1] == 0])
    for name in ("capital", "peer"):
        with np.load(WORK / "round9/build" / (name + ".npz")) as z:
            np.testing.assert_array_equal(rows, z["rows"])
    d, _, j, _ = ids[rows].T
    assert np.all(np.diff(d) >= 0) and d.min() >= 20 and d.max() < M.D - M.offset
    return rows, d, j


def opening(d):
    # Mapping only the day's page range bounds the resident set on large tapes.
    shape = (M.N, 48, 6)
    tape = np.memmap(M.path / "bars-all.i32", mode="r", dtype="i4", shape=shape,
                     offset=int(d) * M.N * 48 * 6 * 4)
    return tape[:, 0].astype(np.float64)


def snapshot(js, g, prices, active, ex, candle, cash_history, verify):
    """Inputs stop at yesterday except ex-date flags and the opening print."""
    assert prices.shape == active.shape == (6, M.N)
    assert cash_history.shape == (20, M.N) and candle.shape == (M.N, 6)
    op, high, low, last, vol, money = candle.T
    # prices are daily closes on yesterday's common share basis, in cents.
    base = prices[-1]
    valid = ((g > 0) & active[-1] & ~ex & (vol > 0) & (money > 0)
             & (low > 0) & (low <= op) & (op <= high) & (low <= last) & (last <= high))
    with np.errstate(invalid="ignore", divide="ignore"):
        ret = last / base - 1.
        move = last / op - 1.
        prev = base / prices[-2] - 1.
        five = base / prices[0] - 1.
        vwap = np.clip(money * 10000. / vol, low, high)
    valid &= np.abs(ret) <= .21
    y = (g > 0) & active[-2:].all(axis=0) & (np.abs(prev) <= .21)
    old = (g > 0) & active.all(axis=0)
    normal = cash_history.mean(axis=0)
    covered = valid & (normal > 0)
    assert np.all(g[js] > 0) and np.all(valid[js])

    def total(mask, a):
        v = np.where(mask, a, 0.).astype(float)
        return np.bincount(g, weights=v)[g[js]] - v[js]

    def avg(mask, a, n):
        return np.divide(total(mask, a), n, out=np.full(len(js), np.nan), where=n >= MIN_PEERS)

    def market(mask, a):
        # Market reference uses the same eligible set minus the current stock.
        n = mask.sum() - mask[js].astype(int)
        return (a[mask].sum() - np.where(mask[js], a[js], 0.)) / np.maximum(n, 1)

    n, ny, n5, nc = [total(m, 1.) for m in (valid, y, old, covered)]
    mu = avg(valid, ret, n)
    mu5 = avg(old, five, n5)
    breadth = avg(valid, last > base, n)
    cash = np.divide(total(covered, money), total(covered, normal),
                     out=np.full(len(js), np.nan), where=nc >= MIN_PEERS)
    out = np.column_stack([
        n, breadth, mu, avg(valid, 100*last >= 102*base, n), cash,
        avg(y, prev > 0.0001, ny), mu5, mu5 - market(old, five),
        avg(valid, move, n), avg(valid, last > vwap, n), breadth - avg(valid, op > base, n),
        mu - market(valid, ret), avg(valid, last > op, n), nc, ny, n5])
    if verify:
        # Direct membership masks exclude the stock before any aggregation.
        for r in verify:
            other = np.arange(M.N) != js[r]
            same = other & (g == g[js[r]])
            a, b, c, e = [same & m for m in (valid, y, old, covered)]
            def mean(v, m):
                return v[m].mean() if m.sum() >= MIN_PEERS else np.nan
            direct = [
                a.sum(), mean(last > base, a), mean(ret, a), mean(100*last >= 102*base, a),
                money[e].sum() / cash_history[:, e].sum(axis=1).mean() if e.sum() >= MIN_PEERS else np.nan,
                mean(prev > .0001, b), mean(five, c), mean(five, c)-five[old & other].mean(),
                mean(move, a), mean(last > vwap, a), mean(last > base, a)-mean(op > base, a),
                mean(ret, a)-ret[valid & other].mean(), mean(last > op, a),
                e.sum(), b.sum(), c.sum()]
            np.testing.assert_allclose(out[r], direct, atol=1e-11, rtol=1e-10, equal_nan=True)
    return out


def main():
    rows, d, j = candidates()
    with np.load(M.path / "daily.npz") as z:
        g, cl, fac, st, vol = [z[k] for k in ("groups", "cl", "fac", "st", "vol")]
    codes, last = industry(g)
    assert g.shape == cl.shape == fac.shape == st.shape == vol.shape == (M.D, M.N)
    assert np.isfinite(fac).all() and (fac > 0).all()
    active = (cl > 0) & (vol > 0) & (st == 0)
    sector = g[M.offset+d-1, j]
    bounds = np.searchsorted(d, np.arange(M.D - M.offset + 1))
    history = np.full((20, M.N), np.nan)
    x = np.full((len(d), len(LABELS)), np.nan, dtype="f")
    tests = 0
    for day in range(int(d.max()) + 1):
        bar = opening(day)
        t = M.offset + day
        left, right = bounds[day:day+2]
        if right > left:
            js = j[left:right]
            # Corporate actions announced for the current session are used only
            # to exclude peers with changed reference prices, never as returns.
            ex = fac[t] != fac[t-1]
            prices = np.rint(cl[t-6:t].astype(float)*100.) * (fac[t-6:t] / fac[t-1])
            verify = [0, len(js)//2, len(js)-1] if day % 13 == 0 or day in (d[0], d[-1]) else []
            if verify:
                for ago in (1, 20):
                    hist = opening(day-ago)
                    np.testing.assert_array_equal(history[(day-ago) % 20],
                        np.where((hist[:, 4] > 0) & (hist[:, 5] > 0), hist[:, 5], np.nan))
            x[left:right] = snapshot(js, g[t-1], prices, active[t-6:t], ex, bar, history, verify)
            tests += len(verify)
        # This insertion always follows the measurement, including no-signal days.
        history[day % 20] = np.where((bar[:, 4] > 0) & (bar[:, 5] > 0), bar[:, 5], np.nan)
    assert np.isfinite(x).any(axis=0).all() and not np.isinf(x).any()
    assert np.all((sector > 0) & (sector < len(codes))) and np.all(x[:, 13] <= x[:, 0])
    for k in (1, 3, 5, 9, 12):
        assert np.nanmin(x[:, k]) >= 0 and np.nanmax(x[:, k]) <= 1
    ds = M.dates[M.offset:]
    summary = dict(
        rows=len(rows), days=len(np.unique(d)), start=str(ds[d[0]].date()), end=str(ds[d[-1]].date()),
        checks=tests, columns=len(LABELS), names=list(LABELS), labels=LABELS,
        finite={name:int(np.isfinite(x[:, k]).sum()) for k, name in enumerate(LABELS)},
        codes={str(i): code for i, code in enumerate(codes) if code}, industryThrough=last,
        afterIndustryHistory=int((ds[d] > pd.Timestamp(last)).sum()),
        industry="按昨日收盘的申万二级变更表冻结成员。内部编号对应 codes 的行业代码，只用于分组。变更记录截止日之后沿用最后已知状态，可能漏掉后续变更和新股。",
        market="同行及等权市场基准均剔除本股。市场限定有行业记录的沪深样本。涨跌、强度和宽度均用小数表示。除数量外，有效同行不足四只留空。",
        timing="截至 09:35 只用开盘首根、前一日及更早的行情，另按当日已生效的除权信息排除参考价变化。09:35 同行须昨天有量且非 ST，首根价量有效，涨跌幅绝对值不超过 21%。",
        history="昨日涨跌要求连续两天有量且非 ST，按复权涨幅超过万一计涨，绝对涨跌超过 21% 剔除。五日收益要求连续六个交易日都有量且非 ST，按昨收相对五个交易日前的复权收盘价计算，不依赖今日是否成交。",
        cash="成交放大只比较当前及此前 20 个交易日首根均有量额的同一批同行。首根均价由成交额除股数并限在高低价以内。底稿以百元存成交额，缺额可能已按价量估计，均价及放大倍数均为近似。",
        audit="按历史行业变更表复核分组，原编号 300114 按底稿排除。逐行核对第八、九轮候选顺序，抽样单独剔除本股重算全部列，另查成交额滚动窗口首尾。")
    np.savez(HERE/"build/sector.npz", rows=rows, x=x, names=np.array(list(LABELS)),
             sector=sector, codes=np.array(codes))
    (HERE/"release/sector.json").write_text(json.dumps(summary, ensure_ascii=False,
        allow_nan=False, indent=2) + "\n", encoding="utf-8")
    print(x.shape, summary["start"], summary["end"], "checks", tests, summary["finite"])


if __name__ == "__main__":
    main()
