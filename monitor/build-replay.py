"""Save validated minute prices for the prior close's up and broken pools.

Run after build_effects.py. Existing curves are immutable and missing codes
are retried while still inside the five-session feed. Use --all to backfill.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re

from build_effects import OUT, ROOT, TENCENT, TICKS, get, is_day, minute_prices, positive, write


def valid_series(row, base, series):
    """A curve must reproduce the exact quote used in the closing report."""
    quote = minute_prices(base, series)
    if quote and all(quote[key] == row.get(key) for key in ('prev', 'price', 'high')):
        return [positive(x) for x in series]
    return None


def ordered(points):
    values = {}
    for tick, value, *_ in points:
        key = tick.replace(':', '')
        if key in values and positive(values[key]) != positive(value):
            return None
        values[key] = value
    return [values.get(t) for t in TICKS]


def tencent(row, day):
    code = row['code']
    prefix = 'sh' if code.startswith('6') else 'sz' if code[0] in '03' else 'bj'
    symbol = prefix + code
    try:
        stock = get(TENCENT + 'day/query?code=' + symbol)['data'][symbol]
        for line in stock['data']:
            if line.get('date') == day.replace('-', ''):
                series = ordered(map(str.split, line['data']))
                return valid_series(row, line['prec'], series)
    except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError):
        pass
    return None


def load_prices(day, prior, rows):
    # The dated resonance archive has all prior limit-up names and a subset
    # of prior broken names. The market archive may cover additional symbols.
    session = get(ROOT + 'resonance/history/' + day + '.json.gz')['session']
    if (session.get('day'), session.get('prevDay'), session.get('stamp')) != (day, prior, '15:00'):
        raise ValueError(f'{day} mismatched resonance session')
    found = {}
    for code, row in rows.items():
        line = session.get('lines', {}).get(code) or {}
        series = valid_series(row, line.get('base'), line.get('p'))
        if series:
            found[code] = series
    if len(found) == len(rows):
        return found

    market = get(ROOT + 'history/' + day + '.json.gz')
    if market['data'].get('day') != day or market['data'].get('stamp') != '1500':
        raise ValueError(f'{day} mismatched market session')
    for code in rows.keys() - found.keys():
        m = market.get('minutes', {}).get(code) or {}
        if m.get('day') == day and m.get('code') == code:
            series = valid_series(rows[code], m.get('prev'), ordered(m['points']))
            if series:
                found[code] = series
    missing = sorted(rows.keys() - found.keys())
    with ThreadPoolExecutor(5) as pool:
        for code, series in zip(missing, pool.map(lambda c: tencent(rows[c], day), missing)):
            if series:
                found[code] = series
    return found


def prepare(out, day):
    if not is_day(day):
        raise ValueError('Invalid day')
    bundle = json.loads((out / (day + '.json')).read_bytes())
    prior = bundle.get('prevDay')
    if (bundle.get('day') != day or bundle.get('stamp') != '1500' or
            not is_day(prior) or prior >= day):
        raise ValueError(f'{day} invalid closing report')
    rows = {}
    for row in bundle['rows']:
        code = row['code']
        if (not re.fullmatch(r'\d{6}', code) or code in rows or row['kind'] not in ('up', 'broken') or
                row.get('st') or re.match(r'^\*?ST', row.get('name', ''), re.I)):
            raise ValueError(f'{day} invalid prior cohort member')
        rows[code] = row

    path = out / ('replay-' + day + '.json')
    previous = {}
    if path.exists():
        current = json.loads(path.read_bytes())
        if (current['day'] != day or current['prevDay'] != prior or current['ticks'] != TICKS or
                not isinstance(current['prices'], dict)):
            raise ValueError(f'{day} refusing to change existing replay identity')
        previous = current['prices']
        for code, values in previous.items():
            row = rows.get(code)
            if not row or not valid_series(row, row['prev'], values):
                raise ValueError(f'{day} refusing to overwrite or drop {code}')

    # A daily bar gives no evidence for intermediate prices or peaks.
    wanted = {c: r for c, r in rows.items() if c not in previous and r.get('source') == 'minute'}
    return path, prior, rows, previous, wanted


def run(out=OUT, backfill=False):
    days = sorted(json.loads((out / 'index.json').read_bytes()), reverse=True)
    saved = {p.name[7:-5] for p in out.glob('replay-????-??-??.json') if is_day(p.name[7:-5])}
    older_jobs = 0
    for day in days:
        if not backfill and day in saved and day not in days[:5]:
            continue
        path, prior, rows, previous, wanted = prepare(out, day)
        if not wanted:
            continue
        # Never let repeated gaps in newer sessions starve a newly upgraded
        # daily-only quote before it rolls out of the five-day minute feed.
        if not backfill and day not in days[:5]:
            if older_jobs >= 2:
                break
            older_jobs += 1
        additions = load_prices(day, prior, wanted)
        if additions:
            prices = dict(sorted({**previous, **additions}.items()))
            write(path, dict(day=day, prevDay=prior, ticks=TICKS, prices=prices))
            saved.add(day)
        print(day, len(previous) + len(additions), '/', len(rows), 'complete curves,',
              len(additions), 'added')
    write(out / 'replay-days.json', sorted(saved, reverse=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=OUT)
    parser.add_argument('--all', action='store_true')
    args = parser.parse_args()
    run(args.out, args.all)
