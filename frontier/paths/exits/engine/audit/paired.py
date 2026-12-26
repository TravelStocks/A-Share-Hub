"""Paired circular four-week block bootstrap for a fixed set of 156-week paths."""
import numpy as np


def paired(weekly, reference=0, seed=10010, draws=10000):
    """Return arithmetic weekly return contrasts in the input units and row order.

    The same 39 four-week blocks are sampled with replacement for every row of
    each draw, including weeks without trades. Marginal intervals are percentile
    intervals. The simultaneous band uses the 95th percentile of the largest
    absolute centered contrast in each draw, with no studentization. It covers
    the supplied comparisons only. The reference minus itself is exactly zero.

    Optimism: on each draw choose the highest-mean strategy among ALL supplied
    rows (reference included, first row wins exact ties). Record the winner's
    resampled advantage over the reference minus that SAME strategy's advantage
    over the reference in the original 156 weeks. Return the median of those
    signed differences. This is a conditional selection diagnostic, not an
    independent estimate of future returns or a correction for prior research.
    """
    a = np.asarray(weekly)
    if a.ndim != 2 or a.shape[0] == 0 or a.shape[1] != 156:
        raise ValueError("weekly must have shape (n, 156) with n >= 1")
    if a.dtype.kind not in "fiu" or not np.isfinite(a).all():
        raise ValueError("weekly must contain finite real numbers")
    for label, value in (("reference", reference), ("draws", draws), ("seed", seed)):
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
            raise ValueError(label + " must be an integer")
    if not 0 <= reference < len(a) or draws < 1 or seed < 0:
        raise ValueError("reference out of range, draws < 1 or seed < 0")
    a = a.astype(np.float64, copy=False)
    if not np.isfinite(a).all():
        raise ValueError("weekly values must fit in float64")
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, 156, size=(int(draws), 39)).astype(np.uint8)
    max_dev = np.zeros(draws)
    best = np.full(draws, -np.inf)
    optimism = np.zeros(draws)
    rows = []
    # Stream rows to avoid a (strategies, draws, 156) array. A single 10,000
    # by 39 temporary holds all sampled four-week means for the current row.
    for i, series in enumerate(a):
        diff = series - a[reference]
        delta = float(diff.mean())
        if np.all(diff == diff[0]):
            delta = float(diff[0])
            sample = np.full(draws, delta)
        else:
            circular = np.concatenate((diff, diff[:3]))
            blocks = np.convolve(circular, np.full(4, .25), mode="valid")
            sample = blocks[starts].mean(axis=1)
        err = sample - delta
        if not np.isfinite(err).all():
            raise ValueError("non-finite return contrast")
        np.maximum(max_dev, np.abs(err), out=max_dev)
        # Ranking by paired contrast is equivalent to ranking by weekly mean.
        win = sample > best
        best[win] = sample[win]
        optimism[win] = err[win]
        rows.append(dict(delta=delta, marginal=np.quantile(sample, [.025, .975]).tolist()))
    half = float(np.quantile(max_dev, .95))
    for i, row in enumerate(rows):
        width = 0. if i == reference else half
        row["joint"] = [row["delta"] - width, row["delta"] + width]
    return dict(half=half, optimism=float(np.median(optimism)), rows=rows)
