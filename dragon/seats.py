"""Read the public Eastmoney LHB tables and reconcile the two sides in yuan.

The rank universe is supplied by the caller for each day. No previous-day
seat, today's constituents or estimated amount are substituted for a gap.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
import math
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

SOURCE = "https://data.eastmoney.com/stock/tradedetail.html"
_API = "https://datacenter-web.eastmoney.com/api/data/v1/get"
_SUMMARY = "RPT_DAILYBILLBOARD_DETAILSNEW"
_DETAIL = "RPT_BILLBOARD_DAILYDETAILS"
_COLUMNS = ("TRADE_DATE,TRADE_ID,SECURITY_CODE,OPERATEDEPT_CODE,"
            "OPERATEDEPT_NAME,BUY,SELL")
_HORIZONS = (1, 2, 5, 10, 20)
_SUMMARY_FIELDS = ("TRADE_DATE,SECURITY_CODE,TRADE_ID,SECURITY_TYPE_CODE,"
                   "SECURITY_NAME_ABBR,CLOSE_PRICE,CHANGE_RATE,TURNOVERRATE,"
                   "BILLBOARD_BUY_AMT,BILLBOARD_SELL_AMT,EXPLANATION,"
                   + ",".join(f"D{n}_CLOSE_ADJCHRATE" for n in _HORIZONS))


def _query(report, where, page=1):
    params = dict(reportName=report, filter=where, pageNumber=page, pageSize=500,
                  columns=_SUMMARY_FIELDS if report == _SUMMARY else _COLUMNS,
                  sortColumns="TRADE_DATE,TRADE_ID", sortTypes="-1,-1",
                  source="WEB", client="WEB")
    for attempt in range(3):
        try:
            with urlopen(_API + "?" + urlencode(params), timeout=15) as response:
                doc = json.load(response)
            break
        except (URLError, TimeoutError, ValueError) as exc:
            if attempt == 2 or isinstance(exc, HTTPError) and exc.code < 500:
                raise
            time.sleep(1 + attempt)
    data = doc.get("result")
    if not doc.get("success") or not isinstance(data, dict):
        if doc.get("code") == 9201 and doc.get("message") == "返回数据为空":
            return {"count": 0, "pages": 0, "data": []}
        raise ValueError(f"Eastmoney {report}: {doc.get('message')}")
    if not isinstance(data.get("data"), list):
        raise ValueError(f"Missing Eastmoney {report} page")
    return data


def _day(row):
    return row["TRADE_DATE"][:10]


def _summary(start, end):
    if date.fromisoformat(start) > date.fromisoformat(end):
        raise ValueError("Unordered report dates")
    where = f"(TRADE_DATE>='{start}')(TRADE_DATE<='{end}')"
    first = _query(_SUMMARY, where)
    rows = first["data"][:]
    for page in range(2, first["pages"] + 1):
        rows.extend(_query(_SUMMARY, where, page)["data"])
    # Ties in the date sort must not silently move rows between pages.
    if len(rows) != first["count"] or len({str(r["TRADE_ID"]) for r in rows}) != len(rows):
        raise ValueError("Unstable or partial billboard pages")
    if any(not start <= _day(r) <= end for r in rows):
        raise ValueError("Billboard date filter mismatch")
    return rows


def _period(reason):
    """Single day, explicitly multi-day, or an indeterminate aggregate (0)."""
    if not reason:
        return 0
    match = re.search(r"连续(\d+|三|十|三十)个?交易日", reason)
    if match:
        s = match[1]
        return int(s) if s.isdigit() else {"三": 3, "十": 10, "三十": 30}[s]
    if any(key in reason for key in ("严重异常", "累计", "连续", "期间", "融资买入", "融券卖出")):
        return 0
    return 1 if "日" in reason or reason in ("退市整理期", "无价格涨跌幅限制的证券") else 0


def _select(rows, scope):
    """Pick one daily disclosure per stock. Same-day repeated reasons are labels."""
    picked = defaultdict(lambda: defaultdict(list))
    for row in rows:
        day, code = _day(row), row["SECURITY_CODE"]
        if row.get("SECURITY_TYPE_CODE") != "058001001":
            continue  # Exclude convertible bonds and B shares.
        if scope is not None and day not in scope:
            continue
        stocks = picked[day]  # A real publication date may have no matched stock.
        if scope is None or code in scope[day]:
            stocks[code].append(row)
    result = {}
    for day, stocks in picked.items():
        result[day] = {}
        for code, records in stocks.items():
            def priority(row):
                period = _period(row["EXPLANATION"])
                gross = (row.get("BILLBOARD_BUY_AMT") or 0) + (row.get("BILLBOARD_SELL_AMT") or 0)
                return (period or 999, -gross, str(row["TRADE_ID"]))
            primary = min(records, key=priority)
            period = _period(primary["EXPLANATION"])
            reasons = sorted({r["EXPLANATION"] for r in records
                              if r.get("EXPLANATION") and _period(r["EXPLANATION"]) == period})
            result[day][code] = (primary, period, "；".join(reasons))
    return result

def _fetch_side(side, ids):
    # At most five disclosures per side and the API caps output at 500 rows.
    if not ids or any(not re.fullmatch(r"\d+", s) for s in ids):
        raise ValueError("Unusable disclosure ID")
    where = "(TRADE_ID in (" + ",".join('"' + i + '"' for i in ids) + "))"
    result = _query(_DETAIL + side, where)
    rows = result["data"]
    if len(rows) != result["count"] or any(str(r["TRADE_ID"]) not in ids for r in rows):
        raise ValueError(f"Partial or mismatched {side} disclosure batch")
    return rows


def _cents(amount):
    if amount is None:
        return None
    if type(amount) not in (float, int) or not math.isfinite(amount) or amount < 0:
        raise ValueError("Invalid seat amount")
    return round(amount * 100)


def _seat_list(row, buys, sells):
    def fingerprint(r):
        if (_day(r), r["SECURITY_CODE"], str(r["TRADE_ID"])) != (
                _day(row), row["SECURITY_CODE"], str(row["TRADE_ID"])):
            raise ValueError("Seat identity mismatch")
        name = (r.get("OPERATEDEPT_NAME") or "").strip()
        code = r.get("OPERATEDEPT_CODE")
        if not name:
            raise ValueError("Missing seat name")
        return (str(code) if code is not None else "", name, _cents(r["BUY"]), _cents(r["SELL"]))

    # SZ/BJ publish both amounts on each list. Identical entries in the buy
    # and sell tables are one disclosure. Some categories (e.g. 机构专用)
    # legitimately have multiple rows, so retain multiplicity within one side.
    # SH publishes one amount per list and null on the unreported side.
    left, right = Counter(map(fingerprint, buys)), Counter(map(fingerprint, sells))
    combined = {}
    for item, copies in (left | right).items():
        code, name, buy, sell = item
        rec = combined.setdefault((code, name), {"id": code, "name": name,
                                                 "buy": None, "sell": None})
        for key, value in (("buy", buy), ("sell", sell)):
            if value is not None:
                rec[key] = (rec[key] or 0) + copies * value
        side = "both" if item in left and item in right else "buy" if item in left else "sell"
        rec["source"] = side if rec.get("source", side) == side else "both"
    for key in ("buy", "sell"):
        amount = row[f"BILLBOARD_{key.upper()}_AMT"]
        reported = sum(r[key] or 0 for r in combined.values())
        if abs((_cents(amount) or 0) - reported) > 1:
            raise ValueError(f"Seat totals mismatch: {_day(row)} {row['SECURITY_CODE']} {key}")
        for r in combined.values():
            if r[key] is not None:
                r[key] /= 100
    return sorted(combined.values(), key=lambda r: (-((r["buy"] or 0) + (r["sell"] or 0)), r["name"]))


def _assemble(selected, buy, sell):
    result = {}
    for day, stocks in selected.items():
        result[day] = {}
        for code, (row, period, reason) in stocks.items():
            serial = str(row["TRADE_ID"])
            # Longer exceptional-movement reports may contain investor classes
            # instead of seat records and cannot be counted as any day's trades.
            seats = (_seat_list(row, buy.get(serial, []), sell.get(serial, []))
                     if period in (1, 3) else [])
            result[day][code] = {
                "name": row["SECURITY_NAME_ABBR"], "period": period,
                "reason": reason, "seats": seats, "close": row["CLOSE_PRICE"],
                "pct": row["CHANGE_RATE"], "turnover": row.get("TURNOVERRATE"),
                "ret": {str(n): row.get(f"D{n}_CLOSE_ADJCHRATE") for n in _HORIZONS},
            }
    return result


def fetch(start, end, scope):
    """Return published A-share reports in inclusive ISO range for scope[day].

    A missing day means publication was not established. An empty mapping
    means a publication was seen but none of the selected codes matched.
    Summary returns, if present, are percentage points. Restrict their display
    by the as-of trading date. Missing buy/sell amounts remain None.
    """
    selected = _select(_summary(start, end), scope)
    ids = [str(r["TRADE_ID"]) for stocks in selected.values()
           for r, period, _ in stocks.values() if period in (1, 3)]
    tables = {"BUY": defaultdict(list), "SELL": defaultdict(list)}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i in range(0, len(ids), 90):
            jobs = {s: pool.submit(_fetch_side, s, ids[i:i + 90]) for s in tables}
            for s, job in jobs.items():
                for rec in job.result():
                    tables[s][str(rec["TRADE_ID"])].append(rec)
    return _assemble(selected, tables["BUY"], tables["SELL"])
