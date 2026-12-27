"""Paired diagnostics. Run python -B check/paired21.py after both reports exist.

--check-r20 uses only historical accounts in memory and never writes a result.
"""
import argparse
from datetime import date
import json
import os
from pathlib import Path

for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = ("moon", "bibabu", "laiqu")
ALTERNATIVES = ("fresh", "repeat", "streak", "returning", "dip", "rise",
                "noSequence", "shape", "market")
PAIRS = [(1, "walk", "walk", "R20.walk"), (2, "fixed", "fixed", "legacy"),
         *((3, name, name, "fixed") for name in ALTERNATIVES),
         (4, "walk3", "walk", "walk3")]
WEEKS, SEED, DRAWS = 156, 210021, 10000
BLOCKS = (4, 8, 13)
EPS = 1e-12


def calendar(now, old):
    if now["days"] != old["days"]:
        raise ValueError("R20 and R21 calendars differ")
    days = [date.fromisoformat(d) for d in old["days"]]
    if len(days) != 723 or days != sorted(set(days)) or any(d.weekday() >= 5 for d in days):
        raise ValueError("invalid trading dates")
    weeks = np.array([(d-date(2024, 1, 1)).days//7 for d in days])
    if weeks[0] != 0 or weeks[-1] != WEEKS-1:
        raise ValueError("invalid week alignment")
    empty = np.setdiff1d(np.arange(WEEKS), weeks)
    spans = []
    for start in range(0, WEEKS, 52):
        i, j = np.searchsorted(weeks, [start, start+52])
        spans.append((days[i].isoformat(), days[j-1].isoformat()))
    return empty, spans


def series(account, empty):
    x = np.asarray(account["weekly"])
    if x.shape != (WEEKS, 2) or x.dtype.kind not in "fiu" or not np.isfinite(x).all():
        raise ValueError("expected 156 finite weekly [return, drawdown] pairs")
    x = x.astype(np.float64)
    if (x[:, 0] <= -1).any() or (x[:, 1] > 0).any() or np.any(x[empty] != 0):
        raise ValueError("invalid return, drawdown sign or holiday week")
    stats = account.get("stats", {})
    for j, field in enumerate(("ret", "dd")):
        if field in stats:
            np.testing.assert_allclose(x[:, j].mean(), stats[field], rtol=0, atol=EPS)
    return x


def resample(delta, length):
    """Sample all contrasts on the same clock. The last 8-week block uses 4 weeks.

    delta is (156 weeks, 72 contrasts). The same random week counts weight every
    column, retaining serial dependence inside blocks and contemporaneous
    dependence among accounts. A common unstudentized max-error band protects
    the listed family for this block length. Block lengths are sensitivity
    checks and not additional independent observations.
    """
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([SEED, length])))
    blocks = (WEEKS + length - 1)//length
    draws = np.empty((DRAWS, delta.shape[1]))
    for i in range(0, DRAWS, 500):
        n = min(500, DRAWS-i)
        start = rng.integers(WEEKS, size=(n, blocks))
        indices = (start[:, :, None] + np.arange(length)) % WEEKS
        indices = indices.reshape(n, -1)[:, :WEEKS]
        # Multiplicities avoid creating a (10000,156,72) temporary.
        counts = np.bincount((indices + WEEKS*np.arange(n)[:, None]).ravel(),
                             minlength=n*WEEKS).reshape(n, WEEKS)
        draws[i:i+n] = (counts @ delta)/WEEKS
        if i == 0:
            np.testing.assert_allclose(draws[:5], delta[indices[:5]].mean(1),
                                       rtol=0, atol=1e-14)
    center = delta.mean(0)
    error = np.abs(draws-center).max(1)
    half = float(np.quantile(error, .95, method="higher"))
    marginal = np.quantile(draws, [.025, .975], axis=0).T
    joint = np.column_stack([center-half, center+half])
    if np.count_nonzero(error <= half) < .95*DRAWS:
        raise AssertionError("simultaneous empirical coverage below 95%")
    return half, marginal, joint


def build(now, old):
    empty, spans = calendar(now, old)
    rows, contrasts = [], []
    for system in SYSTEMS:
        current = now["models"][system]["accounts"]
        previous = old["models"][system]["accounts"]
        for group, key, left, right in PAIRS:
            control = previous["walk"] if right == "R20.walk" else current[right]
            diff = series(current[left], empty)-series(control, empty)
            rows.append((system, key, group, left, right))
            contrasts.append(diff)
    delta = np.column_stack(contrasts)
    results = {str(k): resample(delta, k) for k in BLOCKS}
    models = {s: {} for s in SYSTEMS}
    for i, (system, key, group, left, right) in enumerate(rows):
        diff = contrasts[i]
        annual = []
        for (start, end), piece in zip(spans, np.split(diff, 3)):
            r, dd = piece.mean(0).tolist()
            annual.append(dict(start=start, end=end, ret=r, dd=dd))
        item = dict(group=group, left=left, right=right, annual=annual, weekly=diff.tolist())
        for j, field in enumerate(("ret", "dd")):
            values = diff[:, j]
            blocks = {k: dict(marginal=m[2*i+j].tolist(), joint=u[2*i+j].tolist())
                      for k, (_, m, u) in results.items()}
            wins, losses = int((values>EPS).sum()), int((values < -EPS).sum())
            # Summarize all three lengths so the narrowest band is never selected.
            sign = 1 if all(v["joint"][0] > 0 for v in blocks.values()) else (
                -1 if all(v["joint"][1] < 0 for v in blocks.values()) else 0)
            item[field] = dict(delta=float(values.mean()), wins=wins, losses=losses,
                               ties=WEEKS-wins-losses, blocks=blocks, direction=sign)
        models[system][key] = item
    meta = dict(seed=SEED, draws=DRAWS, blocks=list(BLOCKS), weeks=WEEKS,
                emptyWeeks=empty.tolist(), pairs=len(rows), family=delta.shape[1],
                confidence=.95, tolerance=EPS, half={k:v[0] for k,v in results.items()},
                notes=[
                    "同周左侧减右侧，保留空仓和整周休市。收益及周内最深回撤均用小数，正差分别表示收益更高和回撤更浅。绝对差不超过 1e-12 计平，均值计算不截断。",
                    "从 2024-01-01 周一起连续 156 周。annual 为每 52 周的算术周均差，起止日期为该段首末交易日，跨年周整体归入同段。",
                    "每个块长独立从 156 个起点等概率有放回抽取相邻周，尾部循环至开头，拼至 156 周后截断。各账户和两项指标共用同一组周次。",
                    "marginal 为单项均值差重抽样分布的 2.5% 至 97.5% 分位数。joint 用样本差加减每次 72 项最大绝对中心偏差的第 95 百分位，按每种块长分别校正。",
                    "direction 为 1 表示三种联合区间均高于零，-1 表示均低于零，其他为 0。块长只用于敏感性观察，未对历次策略搜索作校正。",
                    "这是给定已选账户的历史波动诊断。未重新训练或重选参数，区间无法证明样本外收益。"
                ])
    return dict(meta=meta, models=models)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_previous(old):
    # Names below are temporary fixtures. No historical fixture is exported.
    aliases = dict(walk="walk", walk3="selective", fixed="positive", legacy="allDays",
                   fresh="pad", repeat="strict", streak="lower", returning="carry",
                   dip="exit0", rise="exit1", noSequence="noMarket", shape="form", market="market")
    now = dict(days=old["days"], models={})
    for s in SYSTEMS:
        accounts = old["models"][s]["accounts"]
        now["models"][s] = dict(accounts={k:accounts[v] for k,v in aliases.items()})
    result = build(now, old)
    if result != build(now, old):
        raise AssertionError("bootstrap is not deterministic")
    json.dumps(result, allow_nan=False)
    for system, values in result["models"].items():
        original = old["models"][system]["accounts"]
        for key, item in values.items():
            left = original[aliases[item["left"]]]["stats"]
            right = original[aliases[item["right"].split(".")[-1]]]["stats"]
            for field in ("ret", "dd"):
                metric = item[field]
                np.testing.assert_allclose(metric["delta"], left[field]-right[field], atol=EPS, rtol=0)
                np.testing.assert_allclose(metric["delta"], np.mean([a[field] for a in item["annual"]]),
                                           atol=EPS, rtol=0)
                if key == "walk" and (metric["ties"] != WEEKS or
                                      any(v["marginal"] != [0,0] for v in metric["blocks"].values())):
                    raise AssertionError("identical paths should have zero paired differences")
    print("R20 fixtures only, no output written:", result["meta"]["pairs"],
          "pairs,", result["meta"]["draws"], "draws per length, deterministic")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-r20", action="store_true", help="in-memory historical smoke test only")
    args = parser.parse_args()
    old = read(ROOT.parent / "round20/release/report.json")
    if args.check_r20:
        check_previous(old)
    else:
        report = build(read(ROOT / "release/report.json"), old)
        output = ROOT / "release/paired.json"
        output.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False,
                                     separators=(",",":"))+"\n", encoding="utf-8")
        print(output, report["meta"]["half"])
