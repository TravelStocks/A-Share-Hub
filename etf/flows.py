"""Archive ETF turnover split by reported trade direction, in CNY.

Only public Tencent quotes are polled. Directional *amounts* are estimates:
allocate turnover in proportion to outer/inner/unclassified lots. A daily
estimate and a sum over observable minute samples are different measures.
"""
import argparse
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import re
import time
from urllib.request import urlopen


BASE = Path(__file__).resolve().parent
CN = timezone(timedelta(hours=8))
SOURCE = '腾讯财经内外盘 · 按总手、外盘及内盘比例估算，分钟仅含相邻快照'
QUOTE = 'https://qt.gtimg.cn/q='


def split(total, buy, sell, amount):
    """Integer lot proportions. Allow one lot of independent rounding."""
    if any(type(n) is not int or n < 0 for n in (total, buy, sell)):
        raise ValueError('Invalid lot counts')
    if buy + sell > total + 1 or amount < 0 or (total == 0) != (amount == 0):
        raise ValueError('Inconsistent quote totals')
    if not total:
        if buy or sell:
            raise ValueError('Nonzero sides of an empty observation')
        return [0, 0, 0]
    denominator = max(total, buy + sell)
    cents = round(amount * 100)
    b = (cents * buy + denominator // 2) // denominator
    s = (cents * (buy + sell) + denominator // 2) // denominator - b
    return [b / 100, s / 100, (cents - b - s) / 100]


def parse(raw, codes, now):
    """Return {code: (Shanghai timestamp, total, outer, inner, CNY)}."""
    rows = {}
    for market, code, line in re.findall(r'v_(sh|sz)(\d{6})="([^"]*)"', raw):
        if code not in codes or market != ('sh' if code.startswith('5') else 'sz'):
            continue
        fields = line.split('~')
        if len(fields) <= 61 or fields[2] != code or fields[61].strip() != 'ETF':
            continue
        try:
            stamp = datetime.strptime(fields[30], '%Y%m%d%H%M%S').replace(tzinfo=CN)
            if stamp > now + timedelta(seconds=15) or now - stamp > timedelta(days=15):
                continue
            if stamp.strftime('%H%M') < '0930':
                continue
            total, outer, inner = map(int, fields[6:9])
            _, lots, amount = fields[35].split('/')
            if int(lots) != total or not total:
                continue
            money = float(amount)
            if abs(float(fields[57]) * 10000 - money) > 1:
                continue
            split(total, outer, inner, money)
            rows[code] = (stamp, total, outer, inner, money)
        except (ValueError, OverflowError):
            continue
    return rows


def minute(before, after):
    """Do not spread gaps, lunch, or arbitrary snapshots over clock minutes."""
    if not before or before[0].date() != after[0].date():
        return None
    a, b = before[0], after[0]
    if not 54 <= (b - a).total_seconds() <= 66:
        return None
    t = b + timedelta(seconds=30)
    hhmm = t.strftime('%H%M')
    if not ('0931' <= hhmm <= '1130' or '1301' <= hhmm <= '1500'):
        return None
    if any(8 < d.second < 52 for d in (a, b)):
        return None
    try:
        values = split(*(x - y for x, y in zip(after[1:], before[1:])))
    except (ValueError, OverflowError):
        return None
    return [hhmm, *values]


def save_index(directory):
    days = sorted((p.name[:10] for p in directory.glob('*.json.gz')
                   if re.fullmatch(r'\d{4}-\d{2}-\d{2}\.json\.gz', p.name)), reverse=True)
    if days:
        path = directory / 'index.json'
        payload = json.dumps({'days': days, 'latest': days[0]}, separators=(',', ':')) + '\n'
        if not path.exists() or path.read_text(encoding='utf8') != payload:
            tmp = path.with_suffix('.tmp')
            tmp.write_text(payload, encoding='utf8', newline='\n')
            tmp.replace(path)


def update(rows, previous, directory):
    """Keep earlier verified minutes and never regress an existing quote."""
    if not rows:
        raise ValueError('No dated ETF quotes')
    day = max(row[0] for row in rows.values()).date().isoformat()
    current = {k: r for k, r in rows.items() if r[0].date().isoformat() == day}
    if len(current) < 50:
        raise ValueError(f'Insufficient same-day coverage: {day}, {len(current)} funds')
    directory.mkdir(exist_ok=True)
    path = directory / (day + '.json.gz')
    prior = json.loads(gzip.decompress(path.read_bytes())) if path.exists() else None
    if prior and (prior['date'] != day or prior['source'] != SOURCE):
        # One-off independently attributed historical imports are read-only.
        save_index(directory)
        print('Keeping archived ETF sample', day)
        return
    funds = dict(prior['funds']) if prior else {}
    for code, row in current.items():
        old = funds.get(code)
        at = row[0].strftime('%H:%M:%S')
        if old and (old['at'] >= at or sum(old[k] for k in ('buy', 'sell', 'unknown')) > row[4] + .01):
            continue
        buy, sell, unknown = split(*row[1:])
        points = list(old['points']) if old else []
        sample = minute(previous.get(code), row)
        if sample and (not points or points[-1][0] < sample[0]):
            points.append(sample)
        funds[code] = dict(buy=buy, sell=sell, unknown=unknown, at=at, points=points)
    doc = dict(date=day, source=SOURCE, funds=funds)
    if doc != prior:
        payload = json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(gzip.compress(payload, mtime=0))
        tmp.replace(path)
    save_index(directory)
    print(day, max(f['at'] for f in funds.values()), len(funds), 'ETF quotes,',
          sum(len(f['points']) for f in funds.values()), 'minute observations')


def fetch(codes):
    names = ','.join(('sh' if code.startswith('5') else 'sz') + code for code in codes)
    with urlopen(QUOTE + names, timeout=12) as response:
        body = response.read(200000).decode('gbk', errors='replace')
    return parse(body, codes, datetime.now(CN))


def watch_end(now):
    if now.weekday() >= 5:
        return None
    for begin, end in ((9*60+15, 11*60+30), (12*60+45, 15*60)):
        if begin <= now.hour*60 + now.minute <= end:
            return now.replace(hour=end//60, minute=end%60, second=6, microsecond=0)
    return None


def run(watch):
    codes = [f['code'] for f in json.loads((BASE / 'funds.json').read_bytes())]
    if len(set(codes)) != 64 or len(codes) != 64 or not all(re.fullmatch(r'[15]\d{5}', c) for c in codes):
        raise ValueError('Invalid watch list')
    previous = {}
    stop = watch_end(datetime.now(CN)) if watch else None
    saved = False
    while True:
        now = datetime.now(CN)
        if stop and now < stop:
            # Allow publication lag on the closing quote and avoid busy polling.
            sample = now.replace(second=6, microsecond=0)
            if sample <= now:
                sample += timedelta(minutes=1)
            if sample.hour == 9 and sample.minute < 30:
                sample = sample.replace(minute=30)
            if sample.hour == 12:
                sample = sample.replace(hour=13, minute=0)
            time.sleep(max(0, (min(sample, stop) - now).total_seconds()))
        try:
            rows = fetch(codes)
            update(rows, previous, BASE / 'flows')
            previous = rows
            saved = True
        except (ValueError, OSError) as exc:
            if not stop:
                raise
            print('Skipped quote snapshot:', exc)
        if not stop or datetime.now(CN) >= stop:
            break
        if now.strftime('%H%M') > '0934' and previous and max(x[0] for x in previous.values()).date() < now.date():
            break
    if not saved:
        raise RuntimeError('No verified ETF source data')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--watch', action='store_true', help='Sample at minute boundaries until lunch or close')
    run(parser.parse_args().watch)
