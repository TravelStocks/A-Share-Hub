"""Audit the R3 tape's OHLC4 amount fallback for the 2024–26 evaluation.

Run with STOCKDATA set and the R2 Python environment. The R3 warm-up
period is deliberately unmarked. False outside the audited dates does
not certify observed turnover. The flag is retrospective and cannot be
used to choose an order before the execution bar has completed.
"""
import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'round3'))
import numpy as np
import pyarrow.parquet as pq
import market as M


DAYS = M.dates[M.offset:]
START = DAYS.searchsorted('2024-01-01')
CUT = M.cut - M.offset
PRICES = ['open', 'high', 'low', 'close', 'volume', 'amount']
OUTPUT = ROOT / 'build' / 'imputed.npy'
NUMBERS = DAYS.to_numpy(dtype='datetime64[D]').astype(int)
DAY_INDEX = np.full(NUMBERS[-1]+1, -1, np.int32)
DAY_INDEX[NUMBERS] = np.arange(len(DAYS))


def check(tape, flags, counters, codes, when, values, source):
    """Compare actual cache fields, including its exact rounding order."""
    late = source == 'dec'
    extra = source == 'supplement'
    minutes = when.astype('datetime64[m]').astype(int)
    day = minutes // 1440
    d = np.where((day >= 0) & (day < len(DAY_INDEX)),
                 DAY_INDEX[day.clip(0, len(DAY_INDEX)-1)], -1)
    k = M.ticks(minutes % 1440)
    sym = M.lookup[codes.astype(int)]
    # R2 maps the old ticker to the surviving series before the name change.
    pre = (codes.astype(int) == 300114) & (d < DAYS.searchsorted('2025-02-17'))
    sym[pre] = M.codes.get_loc('302132')
    valid = ((d >= (CUT if late else START)) & (d < (len(DAYS) if late else CUT))
             & (sym >= 0) & (k >= 0) & (k < 48) & (minutes % 5 == 0)
             & (values[:, 4] > 0) & (values[:, :4].min(axis=1) > 0)
             & np.isfinite(values[:, :5]).all(axis=1))
    if late:
        # prepare.py removes non-finite December records before applying OHLC4.
        valid &= np.isfinite(values[:, 5])
    missing = ~np.isfinite(values[:, 5]) | (values[:, 5] <= 0)
    counters['valid'] += int(valid.sum())
    counters['bad_amount'] += int((valid & missing).sum())
    sel = valid if extra else valid & missing
    if not sel.any():
        return
    d, sym, k = d[sel], sym[sel], k[sel]
    a = values[sel].astype(np.float64)
    if extra:
        # restore.py / prepare.py supplemental streams supply their own amounts.
        assert not missing[sel].any(), 'New supplemental gap: review ingestion'
    else:
        a[:, 5] = a[:, :4].mean(axis=1) * a[:, 4]
    a[:, :4] = np.rint(a[:, :4] * 100)
    a[:, 5] = np.rint(a[:, 5] / 100)
    cached = tape[d, sym, k]
    same = (cached == a.astype(np.int32)).all(axis=1) & (cached[:, 4] > 0)
    counters['matched'] += int(same.sum())
    counters['no_cache'] += int((cached[:, 4] <= 0).sum())
    counters['different'] += int(((cached[:, 4] > 0) & ~same).sum())
    keys = (d[same], sym[same], k[same])
    counters['already_marked'] += int(flags[keys].sum())
    flags[keys] = not extra


def annual(tape, flags, year):
    pf = pq.ParquetFile(M.b / f'5min_clean_year={year}_part-0.parquet')
    stats = Counter()
    # Read every amount, including potential NaNs not counted in parquet
    # null statistics. Only decode price/volume fields for affected groups.
    for group in range(pf.num_row_groups):
        opts = dict(row_groups=[group], batch_size=65536, use_threads=False)
        for batch in pf.iter_batches(columns=['amount'], **opts):
            amount = batch.column(0).to_numpy(zero_copy_only=False)
            if (~np.isfinite(amount) | (amount <= 0)).any():
                break
        else:
            continue
        for batch in pf.iter_batches(columns=['stock_code', 'datetime', *PRICES], **opts):
            amt = batch.column('amount').to_numpy(zero_copy_only=False)
            mask = ~np.isfinite(amt) | (amt <= 0)
            if not mask.any():
                continue
            vals = np.column_stack([batch.column(k).to_numpy(zero_copy_only=False)[mask]
                                    for k in PRICES])
            codes = batch.column('stock_code').cast('int32').to_numpy()[mask]
            when = batch.column('datetime').to_numpy()[mask]
            check(tape, flags, stats, codes, when, vals, 'annual')
    print(year, 'raw_rows', pf.metadata.num_rows, 'gap_rows', dict(stats), flush=True)


def supplements(tape, flags):
    extra = M.SOURCE / 'laiqu' / 'extra'
    raw = M.SOURCE / 'raw'
    paths = [*sorted(extra.glob('minutes*.parquet')), raw/'additional.parquet', raw/'ipo.parquet']
    for path in paths:
        stats = Counter()
        for batch in pq.ParquetFile(path).iter_batches(batch_size=65536, use_threads=False):
            vals = np.column_stack([batch.column(k).to_numpy(zero_copy_only=False).astype(float)
                                    for k in PRICES])
            if path.parent == raw:
                with np.errstate(divide='ignore', invalid='ignore'):
                    ratio = vals[:, 5] / (vals[:, 4] * vals[:, 3])
                vals[(ratio > .008) & (ratio < .02), 4] /= 100.
            check(tape, flags, stats, batch.column('stock_code').cast('int32').to_numpy(),
                  batch.column('datetime').to_numpy(), vals, 'supplement')
        print(path.name, dict(stats), flush=True)
    # R2 replaced the whole December tail, including the original amount field.
    totals = {}
    for path in (raw/'dec').glob('*.gz'):
        if path.stem in ('sh000001', 'sh000300'):
            continue
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            vendor, rows = json.load(stream)
        stats = totals.setdefault(vendor, Counter())
        stats['files'] += 1
        if rows:
            when = np.array([row[0] for row in rows], dtype='datetime64[m]')
            vals = np.array([row[1:] for row in rows], dtype=float)
            check(tape, flags, stats, np.full(len(rows), int(path.stem[2:])), when, vals, 'dec')
    print('December', {v: dict(s) for v, s in totals.items()}, flush=True)


def reconcile(flags):
    fills = sorted((ROOT.parent/'round9'/'release').glob('*-fills.csv'))
    total, hits = Counter(), Counter()
    for path in fills:
        with path.open(encoding='utf-8-sig', newline='') as stream:
            for row in csv.DictReader(stream):
                time = row['time']
                # R9 exports bar START times, whereas the tape uses bar END times.
                minute = int(time[11:13]) * 60 + int(time[14:16])
                k = M.ticks(minute + 5)
                assert 0 <= k < 48 and minute % 5 == 0
                flag = flags[DAYS.get_loc(time[:10]), M.codes.get_loc(row['code']), k]
                total[row['side']] += 1
                hits[row['side']] += int(flag)
    print('R9 accounts', len(fills), 'fills', dict(total), 'imputed', dict(hits), flush=True)
    assert len(fills) == 51 and total == {'B': 6541, 'S': 11247}
    assert hits == {'B': 26, 'S': 28}


def main():
    flags = np.zeros((len(DAYS), M.N, 48), dtype=np.bool_)
    tape = M.loadbars('r')
    assert tape.shape[:-1] == flags.shape
    for year in (2024, 2025, 2026):
        annual(tape, flags, year)
    supplements(tape, flags)
    reconcile(flags)
    assert not flags[:START].any()
    total = int(np.count_nonzero(flags))
    print('shape', flags.shape, 'marked', total, 'stock-days', int(flags.any(axis=2).sum()))
    OUTPUT.parent.mkdir(exist_ok=True)
    np.save(OUTPUT, flags, allow_pickle=False)
    saved = np.load(OUTPUT, mmap_mode='r', allow_pickle=False)
    assert saved.dtype == np.bool_ and saved.shape == flags.shape
    assert not saved.flags.writeable and np.count_nonzero(saved) == total


if __name__ == '__main__':
    main()
