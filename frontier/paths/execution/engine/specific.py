"""One extra confirmation per style. The 09:35 names and their order are immutable.

Run after signals.py and round10/peers.py. Output is an int8 vector aligned
with rows in each *-times.npz. 0 is the opening bar, k is a completed bar
index, and -1 means no confirmation by 14:30. Execution belongs to fill.py.

These are research proxies. Wujiang's engine.mjs uses a finer recovery
trace. The other inspirations are bibabu-trading-lab/plan.js (watchPlan)
and Laiquyouxin-Plan/app.js (entry rules), not verified live orders.
"""
import numpy as np

from signals import names, old, work12


def prefix(bars):
    """Quotes are in cents, amounts in hundreds of yuan, volumes in shares."""
    op, hi, lo, close, volume, amount = np.moveaxis(bars, -1, 0)
    valid = (op > 0) & (hi >= lo) & (lo > 0) & (close > 0) & (volume > 0) & (amount > 0)
    valid = np.logical_and.accumulate(valid, axis=-1)
    cash = np.cumsum(amount, axis=-1, dtype=np.float64) * 100.
    shares = np.cumsum(volume, axis=-1, dtype=np.float64)
    vw = np.clip(cash / np.maximum(1., shares),
                 np.minimum.accumulate(lo, axis=-1) / 100.,
                 np.maximum.accumulate(hi, axis=-1) / 100.)
    return close / 100., vw, valid


def first(m, bars, reference, upper, sealed, peers=None, peer_ref=None, peer_low=None, exists=None):
    """Vectorized first confirmation for [events, available bars, 6] input."""
    c, w, valid = prefix(bars)
    n = c.shape[1]
    k = np.arange(n)
    ok = np.zeros_like(valid)
    if m == 0:
        # Freeze the opening anchor. Both closes must be in the original band.
        strong = sealed | (c[:, 0] >= 1.06 * reference - 1.e-9)
        anchor = np.where(strong, .65 * w[:, 0] + .35 * c[:, 0], w[:, 0])[:, None]
        inside = (c >= .996 * anchor - 1.e-9) & (c <= 1.006 * anchor + 1.e-9)
        ok[:, 2:] = (inside[:, 1:-1] & inside[:, 2:] & (c[:, 2:] > c[:, 1:-1])
                     & (upper[:, None] > 1.005 * c[:, 2:] + 1.e-9))
    elif m == 1:
        # A distinct pullback bar must precede a volume-backed closing break.
        hi = bars[:, :1, 1] / 100.
        vol = bars[:, :, 4]
        hold = ((bars[:, 1:-1, 2] / 100. <= c[:, :-2])
                & (c[:, 1:-1] >= reference[:, None]) & (c[:, 1:-1] >= w[:, 1:-1])
                & (c[:, 1:-1] <= hi))
        ok[:, 2:] = hold & (vol[:, 2:] > vol[:, 1:-1]) & (c[:, 2:] > hi)
        ok[:, 25:26] = False  # The pullback must also follow its comparison bar without a gap.
    elif m == 2:
        # Never credit two different peers for the two consecutive observations.
        pc, pw, pv = prefix(peers)
        present = exists[:, :, None]
        support = present & pv & (pc >= pw) & (pc >= .995 * peer_ref[:, :, None] - 1.e-9)
        repeated = (support[:, :, :-1] & support[:, :, 1:]).any(axis=1)
        intact = (present & (pc >= peer_low[:, :, None] - 1.e-7)).any(axis=1)
        observed = (~present | pv).all(axis=1)
        ok[:, 1:] = repeated & intact[:, 1:] & observed[:, 1:] & (c[:, 1:] > c[:, :-1])
    else:
        raise ValueError(m)
    # 11:30 and 13:05 cannot be consecutive observations. VWAP is cumulative all day.
    ok &= valid & (c >= w) & (c < upper[:, None] - .005) & (k != 24) & (k <= 41)
    return np.where(ok.any(axis=1), ok.argmax(axis=1), -1).astype(np.int8)


def build():
    ids = old.read()[0]
    tape = old.loadbars("r")
    with np.load(old.path / "features.npz") as f:
        ref, up, sealed = f["ref"], f["up"], f["lmt"]
    with np.load(old.path / "daily.npz") as f:
        fac = f["fac"]
    with np.load(work12.parents[1] / "round10/build/peers.npz") as f:
        watch, levels = f["peers"], f["levels"]
    for m, name in enumerate(names):
        with np.load(work12 / (name + "-times.npz")) as f:
            rows = f["rows"]
        d, u, j, flags = ids[rows].T
        h = d + old.offset
        assert (u == 0).all() and (h >= 5).all() and len(rows) == len(np.unique(rows))
        assert (((flags >> (4*m)) & 15) > 0).all()
        bars = tape[d, j, :42, :]
        previous = np.round(ref[h, j].astype(float), 2)
        upper = np.round(up[h, j].astype(float), 2)
        prior_boards = np.logical_or.reduce([sealed[h-r, j] for r in range(1, 6)])
        assert (previous > 0).all() and (upper > 0).all()
        refs = {}
        if m == 2:
            p = watch[d, j]
            live = p >= 0
            assert not (p == j[:, None]).any()
            # A slot removed for self-reference stays empty, with no replacement.
            peers = np.zeros((len(d), 2, 42, 6), dtype=tape.dtype)
            price = np.zeros_like(p, dtype=float)
            low = np.zeros_like(price)
            i, a = np.nonzero(live)
            q = p[i, a]
            peers[i, a] = tape[d[i], q, :42, :]
            price[i, a] = np.round(ref[h[i], q].astype(float), 2)
            before = fac[h[i]-1, q].astype(float)
            today = fac[h[i], q].astype(float)
            low[i, a] = np.round(levels[d[i], j[i], a] / before, 2) * before / today
            assert np.isfinite(low[live]).all() and (low[live] > 0).all() and (price[live] > 0).all()
            refs = dict(peers=peers, peer_ref=price, peer_low=low, exists=live)

        def truncated(stop):
            windows = {k: v[:, :, :stop] if k == "peers" else v for k, v in refs.items()}
            return first(m, bars[:, :stop], previous, upper, prior_boards, **windows)

        result = truncated(42)
        assert result.shape == rows.shape and result.dtype == np.int8
        assert ((result == -1) | ((result > 0) & (result <= 41))).all()
        # Remove every future bar and rerun all rows for each shorter prefix.
        for stop in range(1, 42):
            np.testing.assert_array_equal(truncated(stop), np.where(result < stop, result, -1))
        target = work12 / (name + "-specific.npy")
        np.save(target, result, allow_pickle=False)
        np.testing.assert_array_equal(np.load(target), result)
        print(name, len(rows), "confirmed", (result >= 1).sum(),
              "prefix checks", len(rows) * 41, flush=True)


if __name__ == "__main__":
    build()
