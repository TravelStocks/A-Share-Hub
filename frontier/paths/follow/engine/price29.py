"""R29 execution-price counterfactuals. No signals or quotes are loaded on import.

run29 has the exact R26 signature (including kind and detail) and six outputs.
sim29 is a drop-in companion to flow27.sim27.  The three new kinds are based on
kind=0.  They never cancel a purchase based on a later price outside the band.
Quantity is still capped by realised five-minute participation: an opening
price is a sensitivity proxy, not a guarantee of a fill on the opening print.

Run python -B price29.py --selftest for a small synthetic check.
"""
from pathlib import Path
import ast
import os
import sys

import numpy as np
from numba import njit

__all__ = ["run29", "sim29", "BUY_OPEN", "BOTH_OPEN", "BUY_WORSE"]
BUY_OPEN, BOTH_OPEN, BUY_WORSE = 17, 18, 19
_WORK = Path(__file__).resolve().parents[1]


def _definition(path, name):
    """Extract only one function, excluding imports, data loads and decorators."""
    text = (_WORK / path).read_text(encoding="utf-8-sig")
    node, = (f for f in ast.parse(text).body if isinstance(f, ast.FunctionDef) and f.name == name)
    return ast.get_source_segment(text, node)


_BASE = _definition("round26/engine26.py", "run26")
_PRICE = _definition("round8/sim8.py", "px")
_COST = _definition("round8/sim8.py", "fee")


def _derive(text):
    # A guarded edit of just the two prices. All kind-dependent switches,
    # including allocation, timing, admissibility and volume, see kind 0.
    head = text.splitlines()[0]
    edits = (
        (head, head.replace("run26(", "run29(") + """
 proxy=kind if kind in (17,18,19) else 0
 if proxy:kind=0"""),
        ("base=sig[3]/100.;fill=px(b,kind)",
         "base=sig[3]/100.;fill=o if proxy==17 or proxy==18 else max(o,px(b,kind)) if proxy==19 else px(b,kind)"),
        ("maxSell=max(maxSell,sold/b[4]);fill=px(b,kind)",
         "maxSell=max(maxSell,sold/b[4]);fill=b[0]/100. if proxy==18 else px(b,kind)"),
    )
    for old, new in edits:
        if text.count(old) != 1:
            raise RuntimeError("R26 price anchor changed: " + old)
        text = text.replace(old, new, 1)
    return text


def _compile(source, name, jit):
    # Keep the source files read-only, even when numba caching is configured.
    env = {"np": np, "__name__": __name__, "__file__": __file__}
    for text, symbol in ((_PRICE, "px"), (_COST, "fee"), (source, name)):
        exec(compile(text, __file__, "exec"), env)
        if jit:
            env[symbol] = njit(cache=bool(os.environ.get("NUMBA_CACHE_DIR")))(env[symbol])
    return env[name]


_DERIVED = _derive(_BASE)
run29 = _compile(_DERIVED, "run29", True)


def sim29(z, p, ex, k=0, detail=False, lo=None, hi=None, orders=None):
    """Use the identical precommitted R27 plan or supply (cfg,protect,src,sel)."""
    if orders is None or lo is None or hi is None:
        if "flow27" not in sys.modules:
            sys.path.insert(0, str(_WORK / "round27"))
        from flow27 import assemble27, start, T
        if orders is None:
            orders = assemble27(z, p)
        if lo is None:
            lo = start
        if hi is None:
            hi = T
    cfg, protect, src, sel = orders
    return run29(lo, hi, cfg, np.ascontiguousarray(z[:, 4:6]), *ex, protect, k, detail,
                 src, sel, *p[0])


def _selftest():
    # No real data, training imports or input writes. The full variants are
    # compared against an unmodified, separately executed copy of the R26 body.
    import inspect
    base = _compile(_BASE, "run26", False)
    current = _compile(_DERIVED, "run29", False)
    assert inspect.signature(base) == inspect.signature(current)
    days = 7
    bars = np.empty((days, 1, 48, 6), dtype=np.int32)
    bars[:] = [1000, 1005, 995, 1000, 1000000, 100000]
    # Two openings within the band, one subsequent VWAP outside each side.
    bars[1, 0, 1] = [1006, 1030, 1002, 1020, 1000000, 102300]
    bars[2, 0, 0] = [1008, 1020, 1005, 1010, 100000, 10160]
    bars[3, 0, 1] = [996, 1002, 975, 990, 1000000, 98100]
    bars[4, 0, 0] = [995, 1010, 990, 1000, 1000000, 100200]
    # An opening outside the band must be rejected even if its VWAP is inside.
    bars[5, 0, 1] = [1024, 1028, 990, 1000, 1000000, 100000]
    ratio = np.ones((days, 1))
    close = ratio * 10.
    cfg = np.tile(np.array([0, 2, -1, -1, 0, 40, 2000], "i"), (days, 1))
    rule = np.tile(np.array([0, 5], "i"), (days, 1))
    src = np.zeros((1, days, 5), "i")
    picks = np.array([[-1, 1, -1, 3, -1, 5, -1]], "i")
    ids = np.zeros((days, 4), "i")
    ids[:, 0] = np.arange(days)
    before = (1, days, cfg, rule, ratio * 9.99, np.full((days, 45), .65),
              np.array([[0, 0, 0, 0, 0, 1, 0, 0]], "i"))
    after = (True, src, picks, ids, bars, ratio, np.array([100], "i"), close,
             ratio * 11., ratio * 9., np.arange(days, dtype="i") // 5, np.array([1.]),
             np.zeros(days, "i"), np.array([[1, 0, 0, 0]], "i"), np.arange(days, dtype="i"),
             ids[:, 1:2], np.array([.01]), np.zeros_like(ratio, dtype="i"), np.zeros(days))

    def execute(fn, k):
        return fn(*before, k, *after)

    def identical(a, b):
        assert len(a) == len(b) == 6
        for x, y in zip(a, b):
            np.testing.assert_array_equal(x, y)

    for k in range(17):
        identical(execute(base, k), execute(current, k))
    identical(execute(base, 5), execute(current, BOTH_OPEN))
    for k, first, second, sell, outside in (
        (0, 10.23, 9.81, 10.16, 2), (BUY_OPEN, 10.06, 9.96, 10.16, 0),
        (BOTH_OPEN, 10.06, 9.96, 10.08, 0), (BUY_WORSE, 10.23, 9.96, 10.16, 1),
    ):
        result = execute(current, k)
        stats, _, _, daily, fills, _ = result
        assert daily[4, 5] == 5 and stats[14] == outside and stats[13] == 1
        np.testing.assert_array_equal(fills[:, 6], [first, sell, 10., second, 9.95 if k == BOTH_OPEN else 10.02])
        assert fills[1, 5] == 1000 and fills[2, 5] == fills[0, 5]-1000
        cash = 100000.
        for order in fills:
            side = order[3]
            value = order[5]*order[6]
            fee = max(5., .0003*value) + value*(.00101 + .0005*side)
            cash += (2*side - 1)*value - fee
            np.testing.assert_allclose([fee, cash], order[7:9], rtol=1.e-13)
        assert np.isclose(cash, daily[-1, 0])
        if "--jit" in sys.argv[1:]:
            identical(result, execute(run29, k))
    # The accepted proxy price, not the original average, drives continuation.
    rule[1, 0] = 6
    close[1, 0] = 10.10
    assert execute(current, BUY_OPEN)[5][0, 14] == 1
    assert execute(current, BUY_WORSE)[5][0, 14] == 2
    print("R29 price self-test passed: R26 kinds 0..16 identical, 18 == R26 kind 5,"
          " band directions, failed opening, T+1 split, fees, cash and extension checked.")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["--selftest"], ["--selftest", "--jit"]):
        raise SystemExit("Usage: python -B price29.py --selftest [--jit]")
    _selftest()
