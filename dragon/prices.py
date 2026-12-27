"""Daily Tencent prices for the popularity / Dragon Tiger overlap.

Equity OHLC are forward-adjusted (qfq). Use a single pull for both sides of
each return: a later corporate action can rebase the entire series. Use the
HS300 index dates to choose sessions, never the next available stock bar.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
import gzip
from http.client import HTTPException
import json
from math import isclose, isfinite
import re
import sys
from time import sleep
from urllib.request import Request, urlopen

INDEX = 'sh000300'
SHANGHAI = timezone(timedelta(hours=8))
SOURCES = (
    'https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param=',
    'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=',
)
_CODE = re.compile(r'(?:00[0-3]|30[01]|60[0135]|68[89]|[48][0-9]{2}|92[0-9])[0-9]{3}')


def _symbol(code):
    if code == INDEX:
        return INDEX
    if not isinstance(code, str) or not _CODE.fullmatch(code):
        raise ValueError(f'Invalid A-share code {code!r}')
    return ('sh' if code[0] == '6' else 'sz' if code[0] in '03' else 'bj') + code


def _date(day):
    if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
        raise ValueError(f'Invalid trading day {day!r}')
    return date.fromisoformat(day)


def _positive(v):
    try:
        n = float(v)
    except (ValueError, TypeError, OverflowError):
        return None
    return n if not isinstance(v, bool) and isfinite(n) and n > 0 else None


def _request(url):
    with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=9) as response:
        raw = response.read(8 * 1024 * 1024)
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    return json.loads(raw)


def _read_adjusted(source, symbol, params):
    doc = _request(source + params)
    if symbol == INDEX or source != SOURCES[0]:
        return doc
    stock = doc['data'][symbol]
    if 'qfqday' in stock or not stock.get('day'):
        return doc
    # Some recent IPOs have no corporate actions. In that case Tencent
    # returns 'day' to both adjustment requests. Require matching bars
    # AND explicit empty action markers before accepting the shared series.
    rows = stock['day']
    if all(isinstance(row, list) and len(row) > 8 and row[6] == {} for row in rows):
        check = _request(source + params.removesuffix('qfq') + 'hfq')
        other = check['data'][symbol]
        if (check.get('code') == 0 and 'hfqday' not in other and other.get('day') == rows
                and other['qt'][symbol][2] == symbol[2:]):
            stock['qfqday'] = rows
    return doc


def _parse(doc, symbol, start, end, today):
    if not isinstance(doc, dict) or doc.get('code') != 0:
        raise ValueError('Bad Tencent response')
    stock = doc['data'][symbol]
    qt = stock.get('qt', {}).get(symbol, [])
    if qt and (not isinstance(qt, list) or len(qt) <= 2 or qt[2] != symbol[2:]):
        raise ValueError('Quote security mismatch')
    # Plain 'day' is appropriate only for the index. Never silently mix
    # unadjusted equity prices into a qfq observation window.
    rows = stock['day' if symbol == INDEX else 'qfqday']
    if not isinstance(rows, list):
        raise ValueError('Malformed daily prices')
    out = {}
    conflicts = set()
    for row in rows:
        if not isinstance(row, list) or len(row) < 6:
            continue
        day = row[0]
        if not isinstance(day, str) or not start <= day <= end or day in conflicts:
            continue
        try:
            _date(day)
        except ValueError:
            continue
        opening, close, high, low, volume = map(_positive, row[1:6])
        if not all((opening, close, high, low, volume)):
            continue
        if high < max(opening, close) or low > min(opening, close):
            continue
        if day == today:
            stamp = str(qt[30]) if len(qt) > 30 else ''
            if not (re.fullmatch(r'[0-9]{14}', stamp) and stamp[:8] == today.replace('-', '')
                    and stamp[8:] >= '150000' and isclose(_positive(qt[3]) or 0, close, abs_tol=.001)):
                continue
        # newfqkline quotes turnover in 10,000 CNY. fqkline omits it.
        turnover = _positive(row[8]) if len(row) > 8 else None
        item = dict(o=opening, c=close,
                    amount=round(turnover * 10000, 2) if turnover and isfinite(turnover * 10000) else None)
        if day in out and out[day] != item:
            del out[day]
            conflicts.add(day)
        else:
            out[day] = item
    return dict(sorted(out.items()))


def _pull(symbol, start, end, today):
    # Request up to one calendar year at a time. Tencent can return "count"
    # records ending on "end" even when that predates "start". Filter locally.
    first, last = _date(start), _date(end)
    out = {}
    while first <= last:
        bound = min(last, first + timedelta(days=365))
        a, b = first.isoformat(), bound.isoformat()
        params = f'{symbol},day,{a},{b},{(bound-first).days+1},qfq'
        for attempt, source in enumerate((SOURCES[0], SOURCES[1], SOURCES[0])):
            try:
                rows = _parse(_read_adjusted(source, symbol, params), symbol, a, b, today)
                if rows:
                    out.update(rows)
                    break
            except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, IndexError, EOFError):
                if attempt == 1:
                    sleep(.4)
        else:
            print(f'No verified daily prices: {symbol}, {a} to {b}', file=sys.stderr)
        first = bound + timedelta(days=1)
    return out


def fetch(codes, start, end):
    """Map requested codes to ISO trading dates and {o, c, amount in CNY}.

    Dates are inclusive. Include 'sh000300' to obtain the trading calendar.
    No partial live bars, no suspension fill, no unpublished future returns.
    A failed symbol has an empty map and missing individual dates stay absent.
    """
    if _date(start) > _date(end):
        raise ValueError('Start must not be after end')
    symbols = {code: _symbol(code) for code in codes}
    if not symbols:
        return {}
    now = datetime.now(SHANGHAI)
    through = now.date() if now.time() >= time(15) else now.date() - timedelta(days=1)
    end = min(end, through.isoformat())
    if start > end:
        return {code: {} for code in symbols}
    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks = {code: pool.submit(_pull, symbol, start, end, now.date().isoformat())
                 for code, symbol in symbols.items()}
        return {code: future.result() for code, future in tasks.items()}
