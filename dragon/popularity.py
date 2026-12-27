"""Same-day THS A-share popularity and verified, dated THS daily rank tables.

The public rolling 24 h endpoint ignores historical date parameters. Its HTTP
response time is the observation time, not an exchange close timestamp. Dated
rank tables use the article publication time; they cannot prove when THS
updated its ranking. The two variants are explicitly attributed on each day.
"""
import html
import json
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
from urllib.request import urlopen

CN = timezone(timedelta(hours=8))
LIVE_URL = "https://eq.10jqka.com.cn/open/api/hot_list/v1/hot_stock/a/day/data.txt"
THS_PAGE = "https://eq.10jqka.com.cn/frontend/thsTopRank/index.html"
ARCHIVE = "https://www.qiangzhige.com/news/anpan-summary-{}-hot.html"
FIRST_TABLE = date(2026, 9, 3)


def _day(value):
    d = date.fromisoformat(value)
    if value != d.isoformat():
        raise ValueError("Expected ISO day")
    return d


def _ranked(rows, expected=100):
    """Require the entire source order, before taking the leading fifty."""
    if len(rows) != expected or [r["rank"] for r in rows] != list(range(1, expected + 1)):
        raise ValueError("Incomplete or unordered THS ranking")
    if len({r["code"] for r in rows}) != expected:
        raise ValueError("Duplicate THS security code")
    return rows[:50]


def _entry(rank, code, name, tags):
    if (type(rank) is not int or not isinstance(code, str)
            or not re.fullmatch(r"(?:00[0-3]|30[01]|60[0135]|68[89]|[48]\d{2}|92\d)\d{3}", code)
            or not isinstance(name, str) or not name.strip() or len(name) > 32):
        raise ValueError("Invalid THS rank, code or name")
    labels = []
    for tag in tags if isinstance(tags, list) else []:
        if isinstance(tag, str) and 0 < len(tag.strip()) <= 40 and tag.strip() not in ("-", "—"):
            labels.append(tag.strip())
    return {"code": code, "name": name.strip(), "rank": rank, "themes": list(dict.fromkeys(labels))}


def _live(payload, server_date, now):
    ts = parsedate_to_datetime(server_date or "")
    if ts.tzinfo is None or not -30 <= (now - ts).total_seconds() <= 240:
        raise ValueError("Stale THS response")
    ts = ts.astimezone(CN)
    if ts.date() != now.astimezone(CN).date():
        raise ValueError("THS response belongs to a different day")
    body = json.loads(payload)
    raw = body.get("data", {}).get("stock_list") if isinstance(body.get("data"), dict) else None
    if body.get("status_code") != 0 or not isinstance(raw, list):
        raise ValueError("Missing THS daily ranking")
    rows = []
    for r in raw:
        if not isinstance(r, dict):
            raise ValueError("Invalid THS stock row")
        tags = r.get("tag")
        tags = tags.get("concept_tag") if isinstance(tags, dict) else []
        rows.append(_entry(r.get("order"), r.get("code"), r.get("name"), tags))
    return {"source": "同花顺 A 股热股榜（近24小时）", "url": THS_PAGE,
            "at": ts.strftime("%H:%M"), "rows": _ranked(rows)}


def _text(value):
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip()


def _archived(payload, day):
    d = _day(day)
    s = payload.decode("utf-8")
    publication = re.search(r'"datePublished"\s*:\s*"([^"]+)"', s)
    title = re.search(r"<title>(.*?)</title>", s, re.S)
    claim = "下表为当日同花顺人气热股榜前100名"
    compact = re.sub(r"\s+", "", _text(s))
    if (not publication or not title or not title[1].startswith(f"{d.year}年{d.month}月{d.day}日")
            or "同花顺热股TOP100" not in title[1] or claim not in compact
            or "暂未获取成功" in compact):
        raise ValueError("Missing attribution or the day's THS ranking")
    ts = datetime.strptime(publication[1], "%Y-%m-%d %H:%M:%S")
    if ts.date() != d or ts.hour < 15:
        raise ValueError("Incorrect date or pre-close article")
    tables = [t for t in re.findall(r"<table\b[^>]*>(.*?)</table>", s, re.S)
              if "排名股票涨跌幅题材标签人气暗盘资金" in re.sub(r"\s+", "", _text(t))]
    if len(tables) != 1:
        raise ValueError("Ambiguous THS ranking table")
    rows = []
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tables[0], re.S):
        cells = [_text(v) for v in re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S)]
        if not cells:
            continue
        if len(cells) != 6 or not cells[0].isdecimal():
            raise ValueError("Unexpected THS ranking columns")
        security = re.fullmatch(r"(.+?)\s*（(\d{6})）", cells[1])
        if not security:
            raise ValueError("Missing code in THS rank table")
        rows.append(_entry(int(cells[0]), security[2], security[1], cells[3].split("、")))
    return {"source": "同花顺热股榜（强直哥每日复盘转载）",
            "url": ARCHIVE.format(day.replace("-", "")), "at": ts.strftime("%H:%M"),
            "rows": _ranked(rows)}

def _read(url):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=10) as r:
                content = r.read(1_000_001)
                if len(content) > 1_000_000:
                    raise ValueError("Unexpected THS response size")
                return content, r.headers.get("Date")
        except OSError as exc:
            if attempt == 2 or isinstance(exc, HTTPError) and exc.code < 500:
                raise
            time.sleep(1 + attempt)


def fetch(start, end, *, days=None, known=()):
    """Return only verified days. Supply exchange days and existing keys for backfill.

    Call fetch(today, today) to capture only the live pool. Never accept a
    current ranking for a past trading day, even on weekends and holidays.
    """
    begin, last = _day(start), _day(end)
    if begin > last:
        raise ValueError("Reversed THS date range")
    today = datetime.now(CN).date()
    if days is None:
        begin = max(FIRST_TABLE, begin)
        limit = min(last, today)
        dates = (begin + timedelta(days=n) for n in range((limit - begin).days + 1))
    else:
        dates = sorted({_day(s) for s in days})
    found, skip = {}, set(known)
    throttle = False
    for current in dates:
        day = current.isoformat()
        if day in skip or current > today or not begin <= current <= last:
            continue
        if current == today:
            payload, observed = _read(LIVE_URL)
            now = datetime.now(CN)
            if now.date() != today:
                raise ValueError("Snapshot request crossed midnight")
            found[day] = _live(payload, observed, now)
            continue
        if current < FIRST_TABLE or current.weekday() >= 5:
            continue
        if throttle:
            time.sleep(.65)
        throttle = True
        try:
            payload, _ = _read(ARCHIVE.format(day.replace("-", "")))
            found[day] = _archived(payload, day)
        except HTTPError as exc:
            if exc.code != 404:
                raise
            print("No THS rank publication", day, file=sys.stderr)
        except ValueError as exc:
            print("Skipped invalid daily THS table", day, exc, file=sys.stderr)
    return found
