"""Collect next-session returns for the previous close's non-ST up/broken pools.

Run with Python 3.10+ after the radar's close archives are available. The
default checks up to two missing dates plus daily-only quotes in the latest
five trading sessions. Use --all for a backfill.
All dates come from the archived trading sessions, independent of runner time.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import lru_cache
import gzip
import json
import math
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

ROOT = 'https://travelstocks.github.io/A-Share-Market-Radar/'
TENCENT = 'https://web.ifzq.gtimg.cn/appstock/app/'
OUT = Path(__file__).resolve().parent / 'impact-data'
TICKS = [f'{m//60:02d}{m%60:02d}' for m in (*range(570, 691), *range(780, 901))]
KINDS = ('up', 'broken')


def is_day(s):
    try:
        return date.fromisoformat(s).isoformat() == s
    except (ValueError, TypeError):
        return False


def positive(v):
    try:
        x = float(v)
        return x if math.isfinite(x) and x > 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def get(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0'}), timeout=7) as r:
                data = r.read(16 * 1024 * 1024)
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
    return json.loads(data)


def minute_prices(base, values):
    """Only report a minute high when the entire regular session is present."""
    prev = positive(base)
    if not prev or not isinstance(values, list) or len(values) != len(TICKS):
        return None
    prices = [positive(x) for x in values]
    if None in prices:
        return None
    return dict(prev=prev, price=prices[-1], high=max(prices), source='minute')


def tencent(code, prev_day, day, *, allow_daily=True):
    sym = ('sh' if code.startswith('6') else 'sz' if code[0] in '03' else 'bj') + code
    errors = (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError)
    try:
        stock = get(TENCENT + 'day/query?code=' + sym)['data'][sym]
        for s in stock['data']:
            if s.get('date') != day.replace('-', ''):
                continue
            pts = {t:p for t, p, *_ in map(str.split, s['data'])}
            quote = minute_prices(s.get('prec'), [pts.get(t) for t in TICKS])
            if quote:
                return quote
    except errors:
        pass
    if not allow_daily:
        return None
    try:
        # A two-day adjusted bar pair supports close-to-close returns only.
        url = TENCENT + f'fqkline/get?param={sym},day,{prev_day},{day},10,qfq'
        source = get(url)['data'][sym]
        bars = source['qfqday']
        pair = [(t, positive(close)) for t, _, close, *_ in bars if prev_day <= t <= day]
        if [t for t, _ in pair] == [prev_day, day] and all(v for _, v in pair):
            return dict(prev=pair[0][1], price=pair[1][1], high=None, source='daily')
    except errors:
        pass
    return None


class Archives:
    def __init__(self):
        self.index = {}
        for k, route in [('m', 'history/'), ('r', 'resonance/history/')]:
            rows = get(ROOT + route + 'index.json')
            self.index[k] = {r['day']:r for r in rows if is_day(r['day'])}

    @lru_cache(maxsize=4)
    def read(self, k, day):
        if not is_day(day):
            raise ValueError('invalid trading date')
        route = 'history/' if k == 'm' else 'resonance/history/'
        data = get(ROOT + route + day + '.json.gz')
        x = data['session'] if k == 'r' else data['data']
        if x.get('day') != day or x.get('stamp') not in ('15:00','1500'):
            raise ValueError(f'{day} invalid closing archive')
        return data

    def build(self, day, old):
        session = self.read('r', day)['session']
        prior = session.get('prevDay')
        if not is_day(prior) or not prior < day or self.index['r'][day].get('prevDay') != prior:
            raise ValueError(f'{day} missing or inconsistent previous trading day')
        if old and old.get('prevDay') != prior:
            raise ValueError(f'{day} previous day changed; manual review required')
        current = self.read('m', day)
        previous = self.read('m', prior) if prior in self.index['m'] else None
        if previous:
            source = previous['data']['stocks']
        else:
            source = [dict(s, kind='up') for s in session.get('yest', []) if s.get('sealed')]
        counts, members = {}, {}
        for kind in KINDS:
            pool = [s for s in source if s.get('kind') == kind and not s.get('st') and
                    not re.match(r'^\*?ST', s['name'], re.I)]
            expected = (self.index['m'][prior].get(kind) if previous else
                        self.index['r'][day].get('yest') if kind == 'up' else None)
            if expected is None or len(pool) != expected:
                counts[kind] = None
                continue
            counts[kind] = len(pool)
            for s in pool:
                c = s['code']
                if not re.fullmatch(r'\d{6}', c) or c in members:
                    raise ValueError(f'{day} invalid or duplicate pool code')
                tags = s.get('tags') or []
                members[c] = dict(code=c, name=s['name'], kind=kind, group=s.get('group') or
                                  (tags[0] if tags else '未分类'), boards=int(s.get('boards') or 0))
        if not any(n is not None for n in counts.values()):
            raise ValueError(f'{day} no verified previous pool')
        old_rows = {r['code']:r for r in old.get('rows', [])}
        if any(c not in members or members[c]['kind'] != row['kind'] for c,row in old_rows.items()):
            raise ValueError(f'{day} refusing membership loss')
        if any(old.get('counts',{}).get(k) is not None and counts[k] is None for k in KINDS):
            raise ValueError(f'{day} refusing coverage loss')

        def with_quote(s):
            code = s['code']
            original = old_rows.get(code)
            stored = original and positive(original.get('price')) and positive(original.get('prev'))
            if stored and original.get('source') != 'daily':
                return original
            line = session.get('lines', {}).get(code) or {}
            quote = minute_prices(line.get('base'), line.get('p'))
            m = current.get('minutes', {}).get(code) or {}
            if not quote and m.get('day') == day and m.get('code') == code:
                pts = dict(m['points'])
                quote = minute_prices(m.get('prev'), [pts.get(t[:2]+':'+t[2:]) for t in TICKS])
            if not quote:
                quote = tencent(code, prior, day, allow_daily=not stored)
            if stored:
                # An adjusted daily bar can have a different price basis.
                # Only upgrade when both endpoints reproduce the old report.
                if not quote or quote['source'] != 'minute' or any(
                        quote[k] != positive(original[k]) for k in ('price', 'prev')):
                    return original
                return {**original, **quote}
            return {**s, **(quote or dict(prev=None, price=None, high=None, source=None))}

        with ThreadPoolExecutor(5) as pool:
            rows = list(pool.map(with_quote, members.values()))
        return dict(day=day, prevDay=prior, stamp='1500', rows=rows, counts=counts)


def write(path, data):
    raw = (json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if not path.exists() or path.read_bytes() != raw:
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(raw)
        tmp.replace(path)


def run(out, backfill=False):
    out.mkdir(parents=True, exist_ok=True)
    src = Archives()
    existing = {}
    for f in out.glob('????-??-??.json'):
        if is_day(f.stem):
            item = json.loads(f.read_bytes())
            if item['day'] != f.stem or item['stamp'] != '1500':
                raise ValueError(f'invalid stored date in {f}')
            existing[f.stem] = item
    needed, upgrades = [], []
    days = sorted(src.index['m'].keys() & src.index['r'].keys(), reverse=True)
    for day in days:
        item = existing.get(day)
        if (not item or item['counts']['up'] is None or
                (item['counts']['broken'] is None and item['prevDay'] in src.index['m']) or
                any(not positive(r['prev']) or not positive(r['price']) for r in item['rows'])):
            needed.append(day)
        elif (backfill or day in days[:5]) and any(r.get('source') == 'daily' for r in item['rows']):
            upgrades.append(day)
    for day in (needed if backfill else needed[:2]) + upgrades:
        item = src.build(day, existing.get(day, {}))
        write(out / (day + '.json'), item)
        existing[day] = item
        n = sum(r['price'] is not None for r in item['rows'])
        print(day, item['counts'], f"{n}/{len(item['rows'])} valid quotes")
    write(out / 'index.json', sorted(existing, reverse=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=OUT)
    parser.add_argument('--all', action='store_true', help='Backfill every missing trading date')
    args = parser.parse_args()
    run(args.out, args.all)
