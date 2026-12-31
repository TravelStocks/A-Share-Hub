"""Archive closed Tencent ETF minutes. Only the fixed public universe is fetched.

The first 14 sessions were seeded from the public ETF monitor's Tencent
price/volume records. All subsequent updates read Tencent directly. Daily
points are [HHMM, CNY per unit, lots traded, CNY turnover] for that minute.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import gzip
import json
import math
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
CN = timezone(timedelta(hours=8))
ENDPOINT = 'https://web.ifzq.gtimg.cn/appstock/app/day/query?code='
TIMES = [f'{m//60:02d}{m%60:02d}' for m in [*range(570, 691), *range(781, 901)]]
SOURCE = '腾讯财经 · ETF 五日分时'


def universe(path=ROOT/'funds.json'):
    names = json.loads(path.read_text(encoding='utf8'))
    codes = [row['code'] for row in names]
    if len(codes) != 64 or len(set(codes)) != len(codes) or any(
            not re.fullmatch('[15][0-9]{5}', c) for c in codes):
        raise ValueError('Expected the 64 distinct ETF codes')
    return codes


def symbol(code):
    if not re.fullmatch('[15][0-9]{5}', code):
        raise ValueError('Bad ETF code')
    return ('sh' if code[0] == '5' else 'sz') + code


def points(lines, corrections=None):
    """Convert cumulative lots and turnover, validating grid and monotonicity."""
    prev_lots = prev_cents = 0
    result = []
    for row in lines:
        t, price, volume, amount, *_ = row.split()
        if not re.fullmatch(r'(?:[01]\d|2[0-3])[0-5]\d', t):
            raise ValueError('Invalid ETF minute')
        # 13:00 repeats the morning close. Do not include post-close trades.
        if t < '0930' or t > '1500' or '1130' < t <= '1300':
            continue
        if len(result) >= len(TIMES) or t != TIMES[len(result)]:
            raise ValueError('Missing or duplicate minute')
        p, v = float(price), int(volume)
        cents = Decimal(amount)*100
        if not cents.is_finite() or cents != int(cents) or not math.isfinite(p) or p < 0:
            raise ValueError('Invalid ETF price or cents')
        cents = int(cents)
        lots, yuan = v-prev_lots, (cents-prev_cents)/100
        # Some final quotes revise earlier cumulative turnover by less than
        # one lot despite unchanged volume. No trades occurred in that minute.
        # Retain a signed vendor adjustment separately, outside the trade tape.
        if t == '1500' and not lots and yuan and abs(yuan) < p*100:
            if corrections is not None:
                corrections['closingCorrection'] = yuan
            yuan = 0
        if (lots < 0 or yuan < 0 or (not p and (v or cents))
                or abs(yuan-p*lots*100) > max(yuan*.30, p*200)):
            raise ValueError('Turnover does not match price and lots')
        result.append([t, p, lots, yuan])
        prev_lots, prev_cents = v, cents
    if len(result) != len(TIMES) or not prev_lots:
        raise ValueError('Incomplete or inactive trading session')
    return result


def unpack(doc, code, cutoff, existing):
    if doc.get('code') != 0:
        raise ValueError('Tencent data unavailable')
    rows = doc['data'][symbol(code)]['data']
    if not isinstance(rows, list) or not rows:
        raise ValueError('Empty Tencent result')
    calendar, valid = set(), {}
    for item in rows:
        raw = item['date']
        if not re.fullmatch(r'\d{8}', raw):
            raise ValueError('Unexpected date')
        day = date.fromisoformat(raw[:4]+'-'+raw[4:6]+'-'+raw[6:])
        if day.weekday() >= 5 or day.isoformat() in calendar:
            raise ValueError('Invalid trading calendar')
        if day > cutoff:
            continue
        key = day.isoformat()
        calendar.add(key)
        if key in existing:
            continue
        try:
            prev = float(item['prec'])
            if not math.isfinite(prev) or prev <= 0:
                raise ValueError('Missing previous close')
            adjustments = {}
            tape = points(item['data'], adjustments)
            valid[key] = {'prev': prev, 'points': tape, **adjustments}
        except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError) as exc:
            print(f'Ignoring {code} {key} ({type(exc).__name__})')
    return calendar, valid


def request(code, cutoff, existing):
    req = Request(ENDPOINT+symbol(code), headers={'User-Agent': 'Mozilla/5.0'})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=12) as response:
                raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ValueError('Unexpected Tencent response size')
            return unpack(json.loads(raw), code, cutoff, existing)
        except (OSError, ValueError, KeyError, TypeError):
            if attempt == 2:
                raise
            time.sleep(1+attempt)


def store(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',', ':'))+'\n').encode()
    if path.suffix == '.gz':
        raw = gzip.compress(raw, mtime=0)
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(raw)
    tmp.replace(path)


def collect(codes, dest, now, fetch=request):
    now = now.astimezone(CN)
    # A partial final minute cannot become a permanent archive.
    cutoff = now.date()-timedelta(days=int((now.hour, now.minute) < (15, 5)))
    index = dest/'index.json'
    prior = json.loads(index.read_text(encoding='utf8')) if index.exists() else {}
    known = set(prior.get('days', []))
    existing = {day for day in known if (dest/(day+'.json.gz')).is_file()}
    dates = Counter()
    rows = defaultdict(dict)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch, c, cutoff, existing): c for c in codes}
        for job in as_completed(futures):
            code = futures[job]
            try:
                calendar, funds = job.result()
            except Exception as exc:
                print(f'::warning::ETF {code} unavailable ({type(exc).__name__})')
                continue
            dates.update(calendar)
            for day, series in funds.items():
                rows[day][code] = series
    confirmed = {d for d, count in dates.items() if count > len(codes)//2}
    if not confirmed:
        raise RuntimeError('No confirmed ETF trading calendar')
    calendar = set(prior.get('calendar', known)) | confirmed
    added, incomplete = [], []
    for day in sorted(confirmed-existing):
        if set(rows[day]) != set(codes):
            print(f'::warning::{day} only {len(rows[day])}/{len(codes)} verified, no partial archive')
            incomplete.append(day)
            continue
        dest.mkdir(parents=True, exist_ok=True)
        path = dest/(day+'.json.gz')
        doc = {'date': day, 'funds': dict(sorted(rows[day].items())), 'source': SOURCE}
        if any(row.get('closingCorrection') for row in rows[day].values()):
            doc['note'] = '末分钟手数未变时，单列不足一手的累计成交额修订，closingCorrection 单位为元。'
        store(path, doc)
        added.append(day)
        print('Saved', day, len(codes), 'ETFs with', len(TIMES), 'points each')
    if added or (prior and calendar != set(prior.get('calendar', []))):
        result = {'days': sorted(known | set(added), reverse=True),
                  'calendar': sorted(calendar, reverse=True),
                  'updatedAt': datetime.now(CN).isoformat(timespec='seconds')}
        store(index, result)
    if incomplete and not added:
        raise RuntimeError('Session unavailable, retained the previous complete archive')
    print('Confirmed sessions', sorted(confirmed), 'new complete files', len(added))
    return added


if __name__ == '__main__':
    collect(universe(), ROOT/'data', datetime.now(CN))
