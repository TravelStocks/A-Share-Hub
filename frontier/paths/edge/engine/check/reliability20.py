"""Calibration of ex-ante first choices against standalone, uncapped R20 labels.

Run python -B check/reliability20.py from round20. Each rule is evaluated
separately. Observations are signals and do not form a self-financing account.
"""
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parents[1]
BUILD = HERE / "build"
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(BUILD / "numba-rel")
os.environ["NUMBA_NUM_THREADS"] = "2"
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(HERE))
import numpy as np
from walk20 import T, start, ds, date, names, route, slots, plans, prep20, inputs20


TAGS = ("positive", "clock0", "clock1", "clock2", "market", "lower", "noMarket",
        "exit0", "exit1", "exit2", "exit3", "form", "consensus")
WEIGHT = np.array([.55, .30, .15])
CUTS = np.array([-20., 0., 15., 40., 80.])/10000
YEARS = ds.year.to_numpy()


def select(tag, data):
    """Rebuild each time's top choice and select the earliest eligible slot."""
    plan = list(plans[tag])
    plan[5] = 0
    tm, pool, r, h, gate = plan[:5]
    winner, passed = data["winner"], data["passed"]
    score, chosen = data["forecasts"], data["chosen"]
    d, u = data["ids"][:, :2].T
    k = np.searchsorted(slots, u)
    assert np.array_equal(np.asarray(slots)[k], u)
    # Rebuild ties in original row order, not ticker order after a re-sort.
    which = np.flatnonzero(data["ok"][:, pool] & (d >= start))
    seq = 3*d[which] + k[which]
    value = data["order"][which, r, h]
    assert np.isfinite(value).all()
    best = np.full(T*3, -np.inf)
    np.maximum.at(best, seq, value)
    won = value == best[seq]
    top = np.full(T*3, len(d), dtype="i")
    np.minimum.at(top, seq[won], which[won])
    top[top == len(d)] = -1
    top = top.reshape(T, 3)
    np.testing.assert_array_equal(top[start:], winner[start:, :, pool, r, h])
    eligible = (top >= 0) & passed[:, :, gate] & route[tm].astype(bool)
    days = np.flatnonzero(eligible.any(axis=1))
    clock = np.argmax(eligible[days], axis=1)
    rows = top[days, clock]
    assert (days >= start).all() and np.array_equal(d[rows], days) and np.array_equal(k[rows], clock)
    if h == 4:
        horizon = np.argmax(score[rows, r, :4] / np.sqrt([1., 1., 2., 4.]), axis=1)
        np.testing.assert_array_equal(horizon, chosen[rows, r])
    else:
        horizon = np.full(len(rows), h)
    pred = score[rows, r, horizon]
    np.testing.assert_array_equal(pred, score[rows, r, h])
    assert np.isfinite(pred).all()
    # Compare to the actual pre-order selector. No label was used above.
    _, _, src, picked = prep20.py_func(start, T, np.array([plan], "i"),
                                        winner, score, chosen, passed, route)
    np.testing.assert_array_equal(np.flatnonzero(picked[0] >= 0), days)
    np.testing.assert_array_equal(picked[0, days], rows)
    np.testing.assert_array_equal(src[0, days, 3], horizon)
    return days, data["ix"][rows], pred, horizon


def mean(x):
    return float(np.mean(x)) if len(x) else None


def evaluate(chosen, labels):
    days, ix, pred, horizon = chosen
    ids, y, fees, filled = labels
    np.testing.assert_array_equal(days, ids[ix, 0])
    mature = days + 7 < T
    valid = np.isfinite(y[ix]).all(axis=(1, 2))
    keep = mature & valid
    target, h, forecast = ix[keep], horizon[keep], pred[keep]
    years = YEARS[days[keep]]
    net = y[target, :, h]
    costs = fees[target, :, h]
    size = filled[target, :]
    assert net.shape == (len(target), 3)
    assert np.isfinite(costs).all() and np.isfinite(size).all()
    assert (net[size == 0] == 0).all() and (costs[size == 0] == 0).all()
    actual, error = net @ WEIGHT, net @ WEIGHT - forecast
    tier = np.searchsorted(CUTS, forecast, side="left")

    def summary(mask):
        def simple(a):
            return dict(n=int(a.sum()), pred=mean(forecast[a]), actual=mean(actual[a]), error=mean(error[a]))
        annual = {str(yr):simple(mask & (years == yr)) for yr in np.unique(YEARS[start:])}
        annual_values = [p["actual"] for p in annual.values() if p["n"] > 0]
        return dict(**simple(mask), normal=mean(net[mask, 0]), win=mean(net[mask, 0] > 0),
                    fees=mean(costs[mask] @ WEIGHT), filled=mean(size[mask] @ WEIGHT),
                    normalFees=mean(costs[mask, 0]), normalFilled=mean(size[mask, 0]),
                    fillRate=mean(size[mask, 0] > 0), annual=annual, yearMean=mean(annual_values))

    groups = [summary(tier == i) for i in range(6)]
    all_rows = summary(np.ones(len(target), dtype=bool))
    pos, neg = summary(forecast > 0.), summary(forecast <= 0.)
    n = len(target)
    assert all_rows["n"] == sum(g["n"] for g in groups) == pos["n"]+neg["n"] == n
    assert neg["n"] == groups[0]["n"] + groups[1]["n"]
    assert n > 0 and np.isclose(sum(g["n"]*(g["actual"] or 0.) for g in groups), actual.sum())
    assert np.isclose(all_rows["error"], all_rows["actual"] - all_rows["pred"])
    return dict(picked=len(ix), late=int((~mature).sum()), incomplete=int((mature & ~valid).sum()),
                horizons=np.bincount(h, minlength=4).tolist(), all=all_rows,
                positive=pos, nonpositive=neg, bins=groups, mae=mean(np.abs(error)),
                rmse=float(np.sqrt(np.mean(error**2))),
                ece=sum(g["n"]*abs(g["error"] or 0.) for g in groups) / n)


def main():
    assert date(start) == "2024-01-02" and date(T-1) == "2026-12-25"
    assert np.array_equal(np.searchsorted(CUTS, CUTS, side="left"), np.arange(5))
    with np.load(BUILD/"labels.npz") as a:
        labels = tuple(a[f] for f in ("ids", "y", "fees", "filled"))
    with np.load(HERE.parent/"round19/build/stock.npz") as s:
        np.testing.assert_array_equal(labels[0], s["ids"])
    models = {}
    for m, name in enumerate(names):
        with np.load(BUILD/f"policy{m}.npz") as a:
            data = {f:a[f] for f in ("ix", "ids", "winner", "forecasts", "chosen", "passed", "order", "ok")}
        np.testing.assert_array_equal(data["ids"], labels[0][data["ix"]])
        np.testing.assert_array_equal(inputs20(m), data["passed"])
        models[name] = {tag:evaluate(select(tag, data), labels) for tag in TAGS}
        info = models[name]["positive"]
        print(name, info["picked"], info["all"]["n"], info["positive"]["n"],
              info["positive"]["actual"], info["nonpositive"]["actual"], flush=True)
        del data
    meta = dict(
        start=date(start), end=date(T-1), lastMature=date(T-8), days=T-start, tags=list(TAGS),
        budget=45000, kinds=[0, 3, 15], weights=WEIGHT.tolist(), cutsBp=[-20, 0, 15, 40, 80],
        labels=["≤−20", "(−20, 0]", "(0, 15]", "(15, 40]", "(40, 80]", ">80"],
        selection="各规则只关闭净分门槛。按时间取每个交易日首次通过环境且有候选的时点首选。自适应期限按原折算分比较，分档用选中期限未折算的预测分。若结果未成熟，不改选其他时点或股票。",
        sample="picked 为原始首选日数，late 为距样本末不足七个后续交易日，incomplete 为其余日中三情境四期限存在未平仓的日数，均剔除。horizons 为有效样本次日开盘、次日尾盘、第二日尾盘、第四日尾盘的数量。",
        units="分档单位为基点，1基点等于0.0001，其他均值和比例均为小数。pred 为预测均值，actual 为常规、买卖各晚一根、双晚并双倍滑点按55%、30%、15%加权的未截尾模拟净表现，normal 为常规净均值，win 为常规净盈利笔数占比，含未买入的零收益样本。",
        costs="fees 和 filled 是同权重的费用及买入金额除以45000元后的均值，normalFees 和 normalFilled 是常规情境相应均值。费用含滑点并已计入净结果。fillRate 是常规买到的比例。annual 按信号日归年，yearMean 等权平均有样本的年度实绩，actual 按信号等权。",
        errors="error 为实绩减预测。mae 与 rmse 为逐条加权实绩和预测的平均绝对误差与均方根误差。ece 为六档误差绝对值按各档样本数加权的均值，空档留空。",
        limits="固定预算、每条信号单独重置，忽略资金占用、同期持仓及周内停买。各规则可能反复评价相同信号，不能合并为独立样本，也不能当成账户收益或实盘业绩。")
    (HERE/"release/reliability.json").write_text(json.dumps(dict(meta=meta, models=models),
        ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
