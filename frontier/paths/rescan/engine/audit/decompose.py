"""Replay the 2**3 fixed-stock paths and attribute R12 size minus prior.

Run with the round2 venv, PYTHONPATH=work/round3 and STOCKDATA set to the
market data root. No tuning, re-ranking or relabelling occurs here.
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'round12'))
import hashlib
from itertools import permutations
import json
import os

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('NUMBA_CACHE_DIR', str(ROOT / 'build' / 'decomp'))
sys.dont_write_bytecode = True
from evidence import (T, asday, corpus12, names, np, profiles, scenario, simulate,
                      sizeplan, start, stats, weights)

PUBLISHED = ROOT.parents[1] / 'outputs/A-Share-Hub/frontier/paths/execution'
KEYS = ('timing', 'band', 'size')
COLUMNS = (1, 2, 4)
PRIOR = (0, 3, 2)
N_WEEKS, BLOCK, DRAWS, SEED = 156, 4, 10_000, 13013
close = lambda a, b: np.testing.assert_allclose(a, b, rtol=1e-11, atol=1e-12)


def shapley(x):
    """x[mask, week, metric]. Each factor gets its mean marginal over 6 orders."""
    out = np.zeros((3, *x.shape[1:]), dtype=float)
    for order in permutations(range(3)):
        mask = 0
        for i in order:
            expanded = mask | (1 << i)
            out[i] += (x[expanded] - x[mask]) / 6
            mask = expanded
    close(out.sum(axis=0), x[7] - x[0])
    # Independent check via inclusion-exclusion: split every interaction equally.
    dividends = x.copy()
    for i in range(3):
        for m in range(8):
            if m & (1 << i):
                dividends[m] -= dividends[m ^ (1 << i)]
    for i in range(3):
        close(out[i], sum(dividends[m] / m.bit_count()
                          for m in range(1, 8) if m & (1 << i)))
    return out


def intervals(x, starts):
    """The same 39 block starts per draw apply to every path, factor and metric.

    Each path is already simulated in date order. Resampling weekly results
    quantifies uncertainty conditional on those selected paths. It neither
    re-fits the quarterly selector nor claims prospective or causal effects.
    """
    assert x.shape == (8, N_WEEKS, 2)
    effects = np.concatenate(((x[7] - x[0])[None], shapley(x)))
    centers = effects.mean(axis=1)
    close(centers[0], centers[1:].sum(axis=0))
    blocks = sum(np.roll(effects, -k, axis=1) for k in range(BLOCK)) / BLOCK
    draws = np.empty((DRAWS, 4, 2))
    for lo in range(0, DRAWS, 256):
        idx = starts[lo:lo+256]
        draws[lo:lo+len(idx)] = blocks[:, idx, :].mean(axis=2).transpose(1, 0, 2)
    close(draws[:, 0], draws[:, 1:].sum(axis=1))
    bounds = np.quantile(draws, [.025, .975], axis=0)
    return [dict(ret=float(ret), dd=float(dd), ret95=bounds[:, i, 0].tolist(),
                 dd95=bounds[:, i, 1].tolist()) for i, (ret, dd) in enumerate(centers)]


def verify_endpoint(name, tag, cfg, data, raw, reference):
    """Check the published path, including non-traded names and cash/equity."""
    account = reference['models'][name]['accounts'][tag]
    checks = dict(maxStatsError=0., maxWeeklyError=0., scenarios=[])
    for label, kind in scenario.items():
        if not kind:
            sample = account
            x, wr, dd, days, orders = raw
        else:
            sample = account['scenario'][label]
            x, wr, dd, _, _ = simulate(start, T, cfg, kind, False, *data)
            checks['scenarios'].append(label)
        s = stats(x)
        assert set(s) == set(sample['stats'])
        diff = [abs(s[k] - sample['stats'][k]) for k in s]
        for k in s:
            close(s[k], sample['stats'][k])
        weekly = np.column_stack([wr, dd])
        close(weekly, sample['weekly'])
        checks['maxStatsError'] = float(max(checks['maxStatsError'], *diff))
        checks['maxWeeklyError'] = max(checks['maxWeeklyError'],
                                       float(np.max(abs(weekly - sample['weekly']))))
    packet = json.loads((PUBLISHED / f'{name}-{tag}.json').read_text(encoding='utf-8-sig'))
    assert len(packet['daily']) == T-start
    rounded = np.array([d[:3] for d in packet['daily']])
    np.testing.assert_allclose(days[:, :2], rounded[:, :2], atol=.0000051, rtol=0)
    close(days[:, 2], rounded[:, 2])
    np.testing.assert_array_equal(days[:, 4], [d[4] for d in packet['daily']])
    buys = orders[orders[:, 3] == 0]
    assert len(buys) == account['entries'] == len(packet['trades'])
    for order, trade in zip(buys, packet['trades'], strict=True):
        d = int(order[0])
        assert d-start == trade['day'] and int(order[1]) == trade['slot'] + 1
        close(order[5:7], [trade['size'], trade['price']])
        close(weights[cfg[d, 4]], trade['weight'])
    # Verify weights on all signal days, even if the buy could not be executed.
    observed = packet['observations']
    signal_days = np.flatnonzero(data[0][0, start:T] >= 0)
    assert sorted(map(int, observed)) == signal_days.tolist()
    for day in signal_days:
        close(observed[str(day)]['weight'], weights[cfg[day+start, 4]])
    checks.update(daily=len(days), signals=len(observed), entries=len(buys))
    return checks


def model(m, reference, starts):
    name = names[m]
    data, keys = corpus12(m)
    traces, _, _ = profiles(m, keys)
    fitted = sizeplan(traces['size'], data)
    assert len(traces['size']) == 12
    for q in traces['size']:
        assert q['first'] <= q['cutoff'] < q['start'] <= q['end']
    # Fixed pool 0 and exit 0 throughout. Only the confirmation clock, admissible
    # opening gap and budget are toggled. None of the fitted quarters is paused.
    assert np.all(fitted[start:T, [0, 3]] == 0)
    base = fitted.copy()
    base[:, COLUMNS] = PRIOR
    np.testing.assert_array_equal(base[start:T], sizeplan(traces['prior'], data)[start:T])
    rows, checks, paths = [], {}, []
    for mask in range(8):
        cfg = base.copy()
        active = []
        for i, col in enumerate(COLUMNS):
            if mask & (1 << i):
                cfg[:, col] = fitted[:, col]
                active.append(KEYS[i])
        np.testing.assert_array_equal(cfg[:, [0, 3]], fitted[:, [0, 3]])
        if mask == 7:
            np.testing.assert_array_equal(cfg, fitted)
        raw = simulate(start, T, cfg, 0, True, *data)
        x, wr, dd, daily, orders = raw
        weekly = np.column_stack((wr, dd))
        assert np.isfinite(weekly).all() and weekly.shape == (N_WEEKS, 2)
        s = stats(x)
        close(weekly.mean(axis=0), [s['ret'], s['dd']])
        close(np.prod(1 + wr), 1 + s['total'])
        close(daily[-1, 0], 1e5 * (1 + s['total']))
        assert s['weeks'] == N_WEEKS and np.min(daily[:, 1]) >= 0
        assert len(orders[orders[:, 3] == 0]) == s['count'] + s['open']
        if mask in (0, 7):
            tag = 'prior' if mask == 0 else 'size'
            checks[tag] = verify_endpoint(name, tag, cfg, data, raw, reference)
        rows.append(dict(mask=mask, active=active, stats=s, weekly=weekly.tolist()))
        paths.append(weekly)
    delta, *effects = intervals(np.stack(paths), starts)
    for metric in ('ret', 'dd'):
        close(rows[7]['stats'][metric] - rows[0]['stats'][metric], delta[metric])
    result = dict(rows=rows, delta=delta, shapley=dict(zip(KEYS, effects, strict=True)), checks=checks)
    print(name, json.dumps({k: result[k] for k in ('delta', 'shapley', 'checks')}), flush=True)
    return result


def main():
    source = (PUBLISHED / 'report.json').read_bytes()
    reference = json.loads(source.decode('utf-8-sig'))
    assert [asday(d) for d in range(start, T)] == reference['days']
    assert N_WEEKS % BLOCK == 0
    starts = np.random.default_rng(SEED).integers(0, N_WEEKS, size=(DRAWS, N_WEEKS // BLOCK))
    method = dict(
        source='frontier/paths/execution/report.json',
        reportSHA256=hashlib.sha256(source).hexdigest(),
        first=asday(start), last=asday(T-1), days=T-start, weeks=N_WEEKS,
        bits=dict(timing=1, band=2, size=4), prior=0, size=7,
        weekly=['ret', 'dd'], unit='fraction', draws=DRAWS, block=BLOCK, seed=SEED,
        scope='固定第十二轮原排序每日候选和预测卖点。零号组合首根后下单，开价偏离上限 1%，预算 50%。七号组合采用逐季选定的买点、价带和每日分档预算。八条路径各自重算持仓、现金和周暂停。',
        attribution='每周取三项开关六种加入顺序的平均边际变化，再平均全部自然周，包含空仓周。正收益差表示收益增加，正回撤差表示回撤收窄。价带同时影响开价筛选及买入数量的资金预留。',
        interval='四周循环分块配对重抽样，每次抽取 39 块，各模型和路径共用周索引。区间为单项 95% 百分位区间，未作多重比较校正。固定已选参数和模拟路径，不重新训练，仅描述样本内差异。')
    result = dict(method=method, models={name: model(m, reference, starts)
                                         for m, name in enumerate(names)})
    out = ROOT / 'release' / 'decomposition.json'
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':'),
                              allow_nan=False, default=lambda x: x.item()), encoding='utf8')


if __name__ == '__main__':
    main()
