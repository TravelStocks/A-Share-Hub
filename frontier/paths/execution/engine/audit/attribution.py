"""Paired attribution of delayed execution on fixed 156-week account paths.

python -B audit/attribution.py --self-test    # synthetic inputs only, no I/O
python -B audit/attribution.py                # release/report.json -> attribution.json
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


RELEASE = Path(__file__).resolve().parents[1] / "release"
WEEKS, BLOCK, DRAWS, SEED = 156, 4, 20_000, 12012
SIDES = ("buy", "sell", "both", "reset")
METRICS = ("ret", "dd")
FORMULAS = {
    "total": "both - base",
    "buy": "((buy - base) + (both - sell)) / 2",
    "sell": "((sell - base) + (both - buy)) / 2",
    "interaction": "(both - sell) - (buy - base)",
    "reset": "reset - both",
}


def metadata():
    return {
        "schema": "execution-attribution/v1",
        "source": "report.json",
        "weeks": WEEKS,
        "units": "decimal",
        "metrics": {"ret": "周净收益", "dd": "周内最深回撤（非正）"},
        "scenarios": {
            "base": "原成交时点",
            "buy": "仅买入晚五分钟",
            "sell": "仅卖出晚五分钟",
            "both": "买卖均晚五分钟",
            "reset": "买卖均晚五分钟，买入前按最新一根收盘价和成交量复核",
        },
        "formulas": FORMULAS,
        "statistic": "逐周配对差值的算术平均，含空仓周。正值表示收益提高或回撤变浅。",
        "identity": "buy + sell = total",
        "interpretation": "买卖贡献各取两种改变顺序的平均边际差，已各含一半交互项。交互项不再叠加。复核改善量单独与双侧延迟比较。",
        "bootstrap": {
            "method": "paired_circular_block",
            "blockWeeks": BLOCK,
            "blocksPerDraw": WEEKS // BLOCK,
            "draws": DRAWS,
            "replacement": True,
            "sharedDraws": True,
            "seed": SEED,
            "generator": "PCG64",
            "confidence": 0.95,
            "quantiles": [0.025, 0.975],
            "interval": "pointwise_percentile",
            "interpolation": "linear",
        },
        "limits": "所有账户与情景共用抽样周次。固定历史路径上的逐项区间，未重跑策略、训练或选参，未校正多重比较。结果包含换仓机会变化，不能解释为未来盈利概率或单笔成交成本。",
    }


def read_series(obj, label):
    a = np.asarray(obj["weekly"])
    if a.shape != (WEEKS, 2) or a.dtype.kind not in "fiu" or not np.isfinite(a).all():
        raise ValueError(f"{label} requires {WEEKS} finite weekly [return, drawdown] pairs")
    if np.any(a[:, 1] > 1e-10):
        raise ValueError(f"{label} positive drawdown")
    return a.astype(np.float64, copy=False)


def contrasts(account, label):
    base = read_series(account, label)
    buy, sell, both, reset = (
        read_series(account["scenario"][s], f"{label}/{s}") for s in SIDES
    )
    total = both - base
    b = ((buy - base) + (both - sell)) / 2
    s = ((sell - base) + (both - buy)) / 2
    interaction = (both - sell) - (buy - base)
    np.testing.assert_allclose(b + s, total, atol=1e-14, rtol=1e-12)
    return np.stack((total, b, s, interaction, reset - both), axis=2)


def week_weights():
    """Draw 39 block starts per replicate, then unfold counts over the circle."""
    rng = np.random.Generator(np.random.PCG64(SEED))
    starts = rng.integers(0, WEEKS, size=(DRAWS, WEEKS // BLOCK))
    counts = np.zeros((DRAWS, WEEKS), dtype=np.uint8)
    np.add.at(counts, (np.arange(DRAWS)[:, None], starts), 1)
    unfolded = counts.copy()
    for step in range(1, BLOCK):
        unfolded += np.roll(counts, step, axis=1)
    if not (unfolded.sum(axis=1) == WEEKS).all():
        raise ArithmeticError("incomplete circular resample")
    return unfolded.astype(np.float64) / WEEKS


def summarize(account, label, weights):
    delta = contrasts(account, label)
    draws = (weights @ delta.reshape(WEEKS, -1)).reshape(DRAWS, *delta.shape[1:])
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0, method="linear")
    mean = delta.mean(axis=0)
    return {
        metric: {
            key: dict(mean=float(mean[i, j]), lo=float(lo[i, j]), hi=float(hi[i, j]))
            for j, key in enumerate(FORMULAS)
        } for i, metric in enumerate(METRICS)
    }


def analyze(report):
    if not report["models"]:
        raise ValueError("missing models")
    weights = week_weights()
    result = {"meta": metadata(), "models": {}}
    for model, data in report["models"].items():
        if not data["accounts"]:
            raise ValueError(f"{model} missing accounts")
        result["models"][model] = {"accounts": {
            mode: summarize(account, f"{model}/{mode}", weights)
            for mode, account in data["accounts"].items()
        }}
    return result


def self_test():
    # A known nonadditive two-factor example plus a varying week effect.
    base = np.tile([.012, -.025], (WEEKS, 1))
    weekly = np.linspace(-.001, .001, WEEKS)
    cases = {
        "buy": base + [-.003, -.001],
        "sell": base + [.001, -.002],
        "both": base + [-.006, -.001],
        "reset": base + [-.004, 0],
    }
    cases["reset"][:, 0] += weekly
    a = {"weekly": base.tolist(), "scenario": {
        k: {"weekly": v.tolist()} for k, v in cases.items()
    }}
    got = analyze({"models": {"test": {"accounts": {"x": a}}}})
    json.dumps(got, allow_nan=False)
    scores = got["models"]["test"]["accounts"]["x"]
    for metric, expected in (
        ("ret", [-.006, -.005, -.001, -.004, .002]),
        ("dd", [-.001, 0, -.001, .002, .001]),
    ):
        for key, value in zip(FORMULAS, expected):
            row = scores[metric][key]
            np.testing.assert_allclose(row["mean"], value, atol=1e-14)
            if (metric, key) != ("ret", "reset"):
                np.testing.assert_allclose([row["lo"], row["hi"]], value, atol=1e-14)
    # Independent direct indexing checks wraparound, pairing and quantiles.
    rng = np.random.Generator(np.random.PCG64(SEED))
    starts = rng.integers(0, WEEKS, size=(DRAWS, WEEKS // BLOCK))
    wrap = (starts[:, :, None] + np.arange(BLOCK)) % WEEKS
    direct = weekly[wrap].mean(axis=(1, 2)) + .002
    reset = scores["ret"]["reset"]
    np.testing.assert_allclose([reset["lo"], reset["hi"]],
                               np.quantile(direct, [.025, .975]), rtol=0, atol=1e-14)
    zero = {"weekly": base, "scenario": {s: {"weekly": base} for s in SIDES}}
    np.testing.assert_array_equal(contrasts(zero, "identical"), 0.)
    for bad in (base[:-1], np.full_like(base, np.nan), np.ones_like(base)):
        try:
            read_series({"weekly": bad}, "bad")
        except ValueError:
            continue
        raise AssertionError("invalid weekly data accepted")
    print("OK: paired attribution, 20,000 circular resamples, signs and validation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    raw = (RELEASE / "report.json").read_bytes()
    results = analyze(json.loads(raw.decode("utf-8-sig")))
    results["meta"]["sourceSha256"] = hashlib.sha256(raw).hexdigest()
    contents = json.dumps(results, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (RELEASE / "attribution.json").write_text(contents + "\n", encoding="utf-8")
    print("Accounts:", sum(len(m["accounts"]) for m in results["models"].values()))


if __name__ == "__main__":
    main()
