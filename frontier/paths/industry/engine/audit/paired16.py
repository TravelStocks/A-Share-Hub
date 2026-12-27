"""Compare R16 with the matched R15 account, using only published paths.

Run python -B audit/paired16.py from round16. The --self-test option
uses R15 as an unchanged control in memory and writes nothing.
"""
import argparse
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / "round15"
sys.path.insert(0, str(OLD / "audit"))
import stability as S

SCENES = ("normal", "buy", "sell", "both", "reset")
EPS = 1e-10
TARGET, LIMIT = .018, -.03
ARCHIVED_LIMIT = -.04


def require(ok, message):
    if not ok:
        raise ValueError(message)


def quarter(day):
    return f"{day.year}Q{1+(day.month-1)//3}"


def checked(key, account, slots, source_limit):
    """Verify the original breach count at the threshold used to export it."""
    stats = account["stats"].copy()
    recorded = stats.pop("breaches")
    wr, dd = S.checked(key, dict(stats=stats, weekly=account["weekly"]), slots)
    require(recorded == int((dd < source_limit).sum()), f"{key}: breach count at {source_limit}")
    return wr, dd


def describe(wr, dd, idx, years, fridays):
    """Use the R16 thresholds on both sides, independent of archival statistics."""
    returns = wr[idx].mean(axis=1)
    risks = dd[idx].mean(axis=1)
    hit, safe = returns >= TARGET, risks >= LIMIT
    return dict(weeks=len(wr), ret=float(wr.mean()), dd=float(dd.mean()),
                worst=float(wr.min()), worstFriday=fridays[int(wr.argmin())].isoformat(),
                worstDD=float(dd.min()), minusFive=float(np.sort(wr)[:-5].mean()),
                annual=S.annual(wr, years), annualDD=S.annual(dd, years),
                hits=int((wr >= TARGET).sum()), breaches=int((dd < LIMIT).sum()),
                met=bool(wr.mean() >= TARGET and dd.mean() >= LIMIT),
                hitRate=float(hit.mean()), ddRate=float(safe.mean()), jointRate=float((hit & safe).mean()),
                ci95=S.interval(returns), dd95=S.interval(risks))


def validate_path(key, daily, account, days, slots, source_limit):
    data = daily["daily"]
    wr, dd = checked(key, account, slots, source_limit)
    err, risk_err = S.reconcile(key, data, slots, wr, dd)
    opened = {i: row for i, row in enumerate(data) if row[5] == 1}
    for day, row in zip(days, data, strict=True):
        state, code, route = row[5], row[6], row[10]
        require(route in (0, 1) and isinstance(code, str)
                and bool(code) == (state not in (0, 11))
                and (not code or len(code) == 6 and code.isdigit()), f"{key} {day}: state/code/route")
        if code:
            require(row[13] and (row[13][0] > "09:35" if route else row[13][0] == "09:35"),
                    f"{key} {day}: candidate time")
    for field, n in (("entries", len(opened)), ("signals", sum(bool(v[6]) for v in data)),
                     ("supplement", sum(v[10] for v in data if v[6])),
                     ("lateBuys", sum(v[10] for v in opened.values()))):
        if field in account:
            require(account[field] == n, f"{key}: {field} count")
    require(len(opened) == account["stats"]["count"] + account["stats"]["open"], f"{key}: entries")
    if "trades" in daily:
        trades = daily["trades"]
        require(len(trades) == len(opened), f"{key}: trade count")
        for (i, row), trade in zip(opened.items(), trades, strict=True):
            require(trade["code"] == row[6] and trade["day"] == i and trade["route"] == row[10]
                    and trade["entry"] == days[i] + " " + row[7], f"{key} {days[i]}: trade mismatch")
    return wr, dd, err, risk_err


def compare(key, days, old, new):
    """Separate opportunity changes from actual entries, including downstream effects."""
    fields = ("oldSignals newSignals late changed replaced omitted added lateChanged "
              "oldEntries newEntries entryChanged entryReplaced entryRetimed entryAdded "
              "entryLost sameSignalEntryChanged lateEntryChanged").split()
    flags = {f: np.zeros(len(days), dtype=bool) for f in fields}
    for i, (day, a, b, c) in enumerate(zip(days, old["daily"], new["daily"], new["compare"], strict=True)):
        x, y, route, state = c[:4]
        label = f"{key} {day}"
        require(x == a[6] and y == b[6] and state == a[5], label + ": code or original state")
        require(route in (0, 1) and (not x or a[10] == route) and (not y or b[10] == route),
                label + ": route mismatch")
        require(x or not y, label + ": candidate added without an original")
        if route and x:
            require(x == y and a[13][0] == b[13][0] and a[7] == b[7],
                    label + ": intraday supplement changed")
        before, after = a[5] == 1, b[5] == 1
        change = before != after or before and (x != y or a[7] != b[7])
        record = dict(
            oldSignals=bool(x), newSignals=bool(y), late=bool(route and x),
            changed=x != y, replaced=bool(x and y and x != y), omitted=bool(x and not y),
            added=bool(y and not x), lateChanged=bool(route and x != y),
            oldEntries=before, newEntries=after, entryChanged=change,
            entryReplaced=before and after and x != y, entryRetimed=before and after and x == y and a[7] != b[7],
            entryAdded=after and not before, entryLost=before and not after,
            sameSignalEntryChanged=x == y and change, lateEntryChanged=bool(route and change))
        for f in fields:
            flags[f][i] = record[f]
    counts = {f: int(v.sum()) for f, v in flags.items()}
    require(counts["changed"] == counts["replaced"] + counts["omitted"] and
            counts["entryChanged"] == sum(counts[k] for k in
                ("entryReplaced", "entryRetimed", "entryAdded", "entryLost")), key + ": accounting")
    return counts, flags


def slices(key, daily, old, days, fridays, wr, dd, ref, refdd, flags):
    """Actual quarter-end returns use daily boundaries, weekly means use Fridays."""
    daily_q = np.array([quarter(date.fromisoformat(day)) for day in days])
    weekly_q = np.array([quarter(day) for day in fridays])
    nav = np.r_[S.INITIAL, [row[0] for row in daily["daily"]]]
    control = np.r_[S.INITIAL, [row[0] for row in old["daily"]]]
    qs = []
    for q in np.unique(daily_q):
        first, end = np.flatnonzero(daily_q == q)[[0, -1]]
        weeks = weekly_q == q
        sel = slice(first, end + 1)
        ret = float(nav[end+1] / nav[first] - 1)
        base = float(control[end+1] / control[first] - 1)
        qs.append(dict(
            quarter=str(q), start=days[first], end=days[end], weeks=int(weeks.sum()),
            total=ret, baseTotal=base, deltaTotal=ret-base,
            ret=float(wr[weeks].mean()), baseRet=float(ref[weeks].mean()),
            dd=float(dd[weeks].mean()), baseDD=float(refdd[weeks].mean()),
            delta=float((wr[weeks]-ref[weeks]).mean()), deltaDD=float((dd[weeks]-refdd[weeks]).mean()),
            **{f:int(flags[f][sel].sum()) for f in
               ("changed", "omitted", "oldEntries", "newEntries", "entryChanged")}))
    require(len(qs) == 12 and sum(x["weeks"] for x in qs) == len(fridays), key + ": expected 12 quarters")
    for col, series in (("total", nav), ("baseTotal", control)):
        require(np.isclose(np.prod([1+x[col] for x in qs]), series[-1]/S.INITIAL, atol=1e-10, rtol=1e-10),
                key + ": quarterly compounding")
    up = sum(q["deltaTotal"] > EPS for q in qs)
    down = sum(q["deltaTotal"] < -EPS for q in qs)
    return dict(quarters=qs, qUp=up, qDown=down, qFlat=len(qs)-up-down,
                qDDUp=sum(q["deltaDD"] > EPS for q in qs),
                qDDDown=sum(q["deltaDD"] < -EPS for q in qs),
                qBoth=sum(q["deltaTotal"] > EPS and q["deltaDD"] > EPS for q in qs),
                qMeanUp=sum(q["delta"] > EPS for q in qs),
                qPositive=sum(q["total"] > EPS for q in qs),
                qNegative=sum(q["total"] < -EPS for q in qs),
                qTurnPositive=sum(q["baseTotal"] < -EPS and q["total"] > EPS for q in qs),
                qTurnNegative=sum(q["baseTotal"] > EPS and q["total"] < -EPS for q in qs))


def scenes(account, base):
    def pair(tag):
        a, b = [p["stats"] if tag == "normal" else p["scenario"][tag] for p in (account, base)]
        return dict(name=tag, ret=a["ret"], dd=a["dd"], baseRet=b["ret"], baseDD=b["dd"],
                    delta=a["ret"]-b["ret"], deltaDD=a["dd"]-b["dd"],
                    met=a["ret"] >= TARGET and a["dd"] >= LIMIT,
                    baseMet=b["ret"] >= TARGET and b["dd"] >= LIMIT)
    tests = [pair(k) for k in SCENES]
    worst = min(tests, key=lambda x:x["ret"])
    return dict(scenario=tests, minimum=worst["ret"], weakest=worst["name"],
                minimumDD=min(v["dd"] for v in tests), baseMinimum=min(v["baseRet"] for v in tests),
                metAll=all(v["met"] for v in tests), metCount=sum(v["met"] for v in tests),
                baseMetAll=all(v["baseMet"] for v in tests),
                ten=pair("ten") if "ten" in account["scenario"] else None)


def analyze(self_test=False):
    old_folder = OLD / "release"
    folder = ROOT / "release"
    previous = S.read(old_folder / "report.json")
    report = previous if self_test else S.read(folder / "report.json")
    days = report["days"]
    require(days == previous["days"], "R15 and R16 dates differ")
    slots, fridays = S.calendar(days)
    years = np.array([d.year for d in fridays])
    idx = S.block_indices(len(fridays))
    results = {}
    for model, section in report["models"].items():
        for tag, a in section["accounts"].items():
            key = f"{model}-{tag}"
            src = tag if self_test else a["from15"]
            oldkey = f"{model}-{src}"
            ref = previous["models"][model]["accounts"][src]
            old = S.read(old_folder / (oldkey + ".json"))
            if self_test:
                daily = dict(old, compare=[[r[6], r[6], r[10], r[5]] for r in old["daily"]])
                exported = ref
            else:
                daily = S.read(folder / (key + ".json"))
                exported = a["base"]
            base, base_dd, e0, r0 = validate_path(oldkey, old, ref, days, slots, ARCHIVED_LIMIT)
            wr, dd, e1, r1 = validate_path(key, daily, a, days, slots, ARCHIVED_LIMIT if self_test else LIMIT)
            archived = checked(key + "/base", exported, slots, ARCHIVED_LIMIT)
            np.testing.assert_allclose(archived, (base, base_dd), atol=EPS, rtol=EPS, err_msg=key)
            counts, flags = compare(key, days, old, daily)
            periods = slices(key, daily, old, days, fridays, wr, dd, base, base_dd, flags)
            diff, risk = wr-base, dd-base_dd
            paired = diff[idx].mean(axis=1)
            paired_dd = risk[idx].mean(axis=1)
            result = dict(
                from15=src, **counts, **periods, **scenes(a, ref),
                **describe(wr, dd, idx, years, fridays),
                base=describe(base, base_dd, idx, years, fridays),
                delta=float(diff.mean()), delta95=S.interval(paired), positiveRate=float((paired > 0).mean()),
                deltaDD=float(risk.mean()), deltaDD95=S.interval(paired_dd),
                ddPositiveRate=float((paired_dd > 0).mean()), annualDelta=S.annual(diff, years),
                annualDeltaDD=S.annual(risk, years), maxWeeklyError=max(e0, e1), maxDDError=max(r0, r1))
            if self_test:
                require(result["delta95"] == result["deltaDD95"] == [0., 0.] and not counts["changed"]
                        and not counts["entryChanged"] and result["qFlat"] == 12
                        and result["breaches"] == result["base"]["breaches"] == int((dd < -.03).sum())
                        and result["jointRate"] == result["base"]["jointRate"], key + ": self-test")
            results[key] = result
    require(bool(results), "No accounts")
    meta = dict(
        start=days[0], end=days[-1], days=len(days), weeks=len(fridays), accounts=len(results),
        initial=S.INITIAL, closedWeeks=len(fridays)-len(set(slots)), seed=S.SEED, draws=S.DRAWS,
        blockWeeks=S.BLOCK, target=TARGET, ddLimit=LIMIT, scenes=list(SCENES),
        thresholds="新旧账户均按周均收益至少 1.8%、周均回撤不低于 −3% 评估。breaches 统计周内回撤严格低于 −3% 的周数。仅检查上轮原始记录与随附对照的历史计数时使用旧阈值 −4%。",
        annualWeeks={str(y):int((years == y).sum()) for y in np.unique(years)},
        pairing="以 from15 指向的上轮账户原始逐日记录为基准。两轮交易日须相同，对照周表须与上轮相符。比较表逐日核对新旧候选及原状态，禁止无票新增和改动盘中补选。收益、回撤、差额和比例均用小数。",
        picks="changed 是更换 replaced 与剔除 omitted 的合计。late 只计有票的补选。entryChanged 按真实模拟开仓代码或时间变化计日，含仅新开、仅旧开、同日不同股和同股改时，不含仅数量差。原候选未变时，资金与持仓变化也可能影响开仓。",
        weeksMethod="独立用日末权益计算自然周收益，以每日累计回撤核周内最深值，不复算盘中价格。整周休市计零。周均按周五归年归季。minusFive 为去收益最高五周的其余周均，worst 是最差单周收益。",
        quarters="按季度首个交易日前一收盘至季末实际权益算 total，首季用初始资金。qUp、qDown 按季度累计收益较对照改善或变差计数，qDDUp 是周均回撤改善季数，qBoth 是两者均改善，qMeanUp 是周均收益改善。跨季周整体归周五，周均与实际季度口径可有差别。",
        stress="基准、仅买晚、仅卖晚、双晚、双晚重估共五种。minimum 为最低周均收益，minimumDD 为最深周均回撤。metAll 要求五种均同时达标。十分钟延迟 ten 单列。",
        uncertainties="各账户同一组连续四周循环区块，有放回配对抽样。ci95 和 dd95 为周均收益与回撤的95%百分位区间。差值均为新减旧，正值代表改善。delta95 及 deltaDD95 为差值区间。positiveRate 与 ddPositiveRate 为抽样均值差严格为正的比例。hitRate、ddRate、jointRate 是收益、回撤和同时达标比例。未重新选参或校正多重比较，抽样比例不能解释为未来概率。")
    return dict(meta=meta, accounts=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="Read only R15 and never save output")
    args = parser.parse_args()
    result = analyze(args.self_test)
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if not args.self_test:
        (ROOT/"release/paired.json").write_text(text, encoding="utf-8")
    rows = result["accounts"]
    print("accounts", len(rows), "weeks", result["meta"]["weeks"], "max weekly error",
          max(v["maxWeeklyError"] for v in rows.values()), "max DD error", max(v["maxDDError"] for v in rows.values()))


if __name__ == "__main__":
    main()
