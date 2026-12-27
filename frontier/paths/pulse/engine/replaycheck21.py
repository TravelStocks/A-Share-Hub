"""Audit all clean clocks from bounded five-minute prefixes, without outcomes.

Run python -B replaycheck21.py from round21 with STOCKDATA and earlier snapshots.
The old audit supplies an independent feature reconstruction, while the three
strategy definitions and the market calendar come from the cleaned snapshot.
"""
from pathlib import Path
from collections import Counter
from io import BytesIO
from zipfile import ZipFile
import json
import os
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
CLEAN = PARENT / "round18/clean"
sys.dont_write_bytecode = True
os.environ["NUMBA_CACHE_DIR"] = str(HERE/"build/numba-replaycheck")
for v in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS",
          "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[v] = "1"
sys.path[:0] = [str(CLEAN/"round3"), str(CLEAN/"round7"), str(PARENT/"round7/audit")]
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import market as M
import moon, bibabu, laiqu
import prefix as P

assert P.M.path == CLEAN/"cache"
assert all(Path(m.__file__).parent == CLEAN/"round7" for m in P.BOOKS)
assert Path(P.__file__).resolve() == PARENT/"round7/audit/prefix.py"
pa.set_cpu_count(1)
pa.set_io_thread_count(1)
DS = M.dates[M.offset:]
START = int(DS.searchsorted("2024-01-01"))
BAR = np.array([0, 1, 2, 3, 5, 8, 11, 17, 22, 29, 38, 44])
EXTRA = [i for i in range(12) if i not in (0, 10, 11)]
assert list(BAR) == P.SLOTS


def time_string(k):
    t = 575 + 5*k + 90*(k >= 24)
    return f"{t//60:02d}:{t%60:02d}"


def session(d):
    shape = (M.N, 48, 6)
    return np.memmap(M.path/"bars-all.i32", dtype="i4", mode="r", shape=shape,
                     offset=int(d)*M.N*48*6*4)


def raw():
    with np.load(M.path/"daily.npz") as f:
        day = {k:f[k] for k in ("st","fac","groups","cl","op","lo","hi","idx","amt","vol")}
    with np.load(M.path/"features.npz") as f:
        ref = f["ref"]
    with np.load(PARENT/"round5/floatdata/float.npz") as f:
        turn = f["turnover"]
    folder = CLEAN/"build"
    meta = json.loads((folder/"names.json").read_text(encoding="utf-8-sig"))
    names = meta["features"]
    assert len(names) == 70 and names[-12:] == P.TITLES
    def table(file, dtype, n):
        return np.memmap(folder/file, mode="r", dtype=dtype).reshape(meta["rows"], n)
    ids = table("ids.i32", "i4", 4)
    frame = table("input.f32", "f4", len(names))
    scores = table("scores.f32", "f4", 12)
    with np.load(folder/"state.npz") as z:
        env, counts = z["env"], z["count"]
    clock = ids[:, 0]*12+ids[:, 1]
    assert np.all(np.diff(clock) >= 0)
    assert np.all((clock[1:] != clock[:-1]) | (ids[1:, 2] > ids[:-1, 2]))
    assert np.array_equal(frame[:, names.index("bar")], BAR[ids[:, 1]])
    assert (clock[-1] // 12) == len(DS)-1
    bounds = np.searchsorted(clock, np.arange(len(DS)*12+1))
    return day, ref, turn, ids, frame, scores, env, counts, bounds, names


def add_coverage(stats, day, i, tape, has):
    daily = day["vol"][i] > 0
    time_count = has.sum(1)
    partial = daily & (time_count > 0) & (time_count < 48)
    missing = daily & (time_count == 0)
    diff = np.abs(day["vol"][i].astype(float) - tape[:, :, 4].sum(1))
    agreement = diff <= np.maximum(100., day["vol"][i]*.0001)
    row = dict(days=1, dailyPositive=int(daily.sum()), intradayPositive=int((time_count>0).sum()),
               intradayWithoutDaily=int((~daily & (time_count>0)).sum()),
               intradayFull=int((time_count==48).sum()), bars=int(time_count.sum()),
               dailyFull=int((daily & (time_count==48)).sum()), partial=int(partial.sum()),
               partialVolumeMatches=int((partial & agreement).sum()),
               noBars=int(missing.sum()), missingSlots=int((48-time_count[daily]).sum()),
               partialSlots=int((48-time_count[partial]).sum()),
               dailyWithSTUnknown=int((daily & ~np.isfinite(day["st"][i])).sum()),
               dailyWithIndustryUnknown=int((daily & (day["groups"][i-1]==0)).sum()))
    stats.update(row)
    return row, np.flatnonzero(partial | missing)


def replay():
    day, ref, turn, ids, frame, scores, env, counts, bounds, names = raw()
    summary, yearly = Counter(), {}
    bytime = [Counter() for _ in BAR]
    pattern = np.zeros(12, dtype=np.int64)
    gaps, calendar, bad = {}, [], []
    maxima = np.zeros(70)
    state_error = grade_error = 0.
    # Only previous days enter the volume normalizer. Push today after all clocks.
    volumes = np.empty((20, M.N, 12), dtype=np.int64)
    seeds = set(DS.searchsorted(f"{y}-{m:02d}-01") for y in (2022,2023) for m in (3,6,9,12))
    lower = int(min(seeds))
    assert lower >= 20
    basis = np.full(M.N, np.nan, dtype="f4")
    def advance(t):
        seen = np.isfinite(day["cl"][t])
        basis[seen] = day["cl"][t,seen]*day["fac"][t,seen]
    for t in range(M.offset+lower-21):
        advance(t)
    for d in range(lower-20, len(DS)):
        advance(M.offset+d-1)
        now = session(d)
        if d < START and d not in seeds:
            volumes[d%20] = np.cumsum(now[:, :, 4], axis=1, dtype=np.int64)[:, BAR]
            continue
        i = M.offset+d
        stamp = str(DS[d].date())
        past = {key:v[i-21:i].copy() for key, v in day.items()}
        # Latest usable reference is derived from an earlier close and the
        # effective adjustment factor only. Check suspension carry-forward too.
        computed = np.floor(basis/day["fac"][i]*100+.50001)/100.
        np.testing.assert_array_equal(computed, ref[i])
        ctx = P.historical(past, ref[i-21:i], stamp, turn[i-1],
                           (day["st"][i], day["fac"][i], computed))
        averages = volumes.mean(0)
        opened = 0.
        for u, k in enumerate(BAR):
            # Copy the prefix to ensure later tape values are inaccessible.
            part = now[:, :k+1].copy()
            grade, market, fields = P.reconstruct(ctx, part, averages[:, u], opened)
            if not u:
                opened = market[0]
            a, b = bounds[d*12+u:d*12+u+2]
            bits = np.isfinite(grade)
            pick = np.flatnonzero(bits.any(1))
            flags = bits[pick].astype(np.int32) @ (1 << np.arange(12))
            def fail(msg):
                bad.append([stamp, time_string(k), msg])
            if not np.array_equal(pick, ids[a:b, 2]):
                fail("candidate membership")
                continue
            if not np.array_equal(flags, ids[a:b, 3]):
                fail("pattern bits")
            if not np.array_equal(counts[d,u], bits.sum(0)):
                fail("pattern counts")
            err = np.max(abs(market-env[d,u]))
            state_error = max(state_error, float(err))
            if err > 1.e-9:
                fail("market state")
            expected = np.column_stack([fields[key][pick] for key in names[:47]]
                + [np.tile(np.r_[k, market], (len(pick), 1)), bits[pick]]).astype("f4")
            expected[~np.isfinite(expected)] = np.nan
            got = frame[a:b]
            delta = np.abs(got-expected)
            maxima = np.maximum(maxima, np.nan_to_num(delta, nan=0.).max(0, initial=0.))
            grade_error = max(grade_error, float(np.nan_to_num(abs(grade[pick]-scores[a:b])).max(initial=0.)))
            mismatch = ~np.isclose(got, expected, equal_nan=True, rtol=1.e-6, atol=2.e-7)
            if mismatch.any():
                fail([names[q] for q in np.flatnonzero(mismatch.any(0))])
            if not np.allclose(grade[pick], scores[a:b], equal_nan=True, rtol=1.e-6, atol=2.e-7):
                fail("score")
            if d >= START:
                pattern += bits.sum(0)
                sub = part[pick]
                missing = (sub[:, :, 4] <= 0).any(1)
                v = bytime[u]
                v.update(snapshots=1, rows=len(pick), noCandidate=int(len(pick)==0),
                         partialPrefix=int(missing.sum()), prefixGaps=int((sub[:, :, 4]<=0).sum()),
                         incompleteVolumeHistory=int((volumes[:, pick, u] == 0).any(0).sum()),
                         candidatesMissingST=int((~np.isfinite(day["st"][i,pick])).sum()))
        volumes[d%20] = np.cumsum(now[:, :, 4], axis=1, dtype=np.int64)[:, BAR]
        if d >= START:
            has = (now[:, :, 3]>0) & (now[:, :, 4]>0)
            row, holes = add_coverage(summary, day, i, now, has)
            yearly.setdefault(stamp[:4], Counter()).update(row)
            gaps[stamp.replace("-", "")] = (d, holes, has[holes].copy())
            calendar.append([stamp, row["bars"], row["dailyPositive"], row["dailyFull"],
                             row["partial"], row["noBars"], row["missingSlots"]])
        if (d-START)%60 == 0:
            print(stamp, "snapshots", sum(v["snapshots"] for v in bytime), "failures", bad[:2], flush=True)
    assert len(calendar) == len(DS)-START
    assert summary["dailyPositive"] == summary["dailyFull"]+summary["partial"]+summary["noBars"]
    assert summary["missingSlots"] == summary["partialSlots"]+48*summary["noBars"]
    result = dict(
        start=calendar[0][0], end=calendar[-1][0], days=len(calendar), features=len(names),
        coverage=summary, annual=yearly, dailyColumns=["date","bars","dailyPositive","dailyFull","partial","noBars","missingSlots"],
        daily=calendar, clocks=[dict(slot=u, bar=int(k), time=time_string(k), additional=u in EXTRA, **bytime[u]) for u,k in enumerate(BAR)],
        snapshots=sum(v["snapshots"] for v in bytime), rows=sum(v["rows"] for v in bytime),
        additionalRows=sum(bytime[u]["rows"] for u in EXTRA), warmupSamples=[str(DS[x].date()) for x in sorted(seeds)],
        maxFeatureError=float(maxima.max()), maxStateError=state_error, maxScoreError=grade_error,
        columnErrors=dict(zip(names, maxima.tolist())), patterns=dict(zip(P.TITLES, pattern.tolist())),
        failures=len(bad), examples=bad[:15], passed=not bad)
    return result, gaps, day


def alternate(gaps, day):
    """Check cached vendor records, without changing the canonical tape."""
    sources, examples = {}, []
    for year in (2024, 2025, 2026):
        path = M.SOURCE/"raw"/f"{year}.zip"
        if not path.is_file():
            sources[str(year)] = dict(available=False)
            continue
        counts = Counter()
        with ZipFile(path) as z:
            files = sorted(name for name in z.namelist() if name[:8] in gaps)
            for name in files:
                ymd = name[:8]
                d, js, known = gaps[ymd]
                counts["days"] += 1
                if not len(js):
                    continue
                symbols = [str(M.codes[j]) for j in js]
                if "302132" in symbols and ymd < "20250217":
                    symbols[symbols.index("302132")] = "300114"
                names = [c+(".SH" if c[0]=="6" else ".SZ") for c in symbols]
                table = pq.read_table(BytesIO(z.read(name)), use_threads=False,
                    columns="code trade_time open high low close vol amount".split())
                wanted = pa.array(names, type=table["code"].type)
                table = table.filter(pc.is_in(table["code"], value_set=wanted))
                counts["stockDays"] += len(js)
                counts["gaps"] += int((~known).sum())
                if not len(table):
                    continue
                ids = pc.index_in(table["code"], value_set=wanted).to_numpy()
                tm = table["trade_time"].to_numpy().astype("datetime64[m]").astype(int)
                assert (tm//1440 == np.datetime64(str(DS[d].date()), "D").astype(int)).all()
                minute = tm%1440
                k = M.ticks(minute)
                values = np.column_stack([table[s].to_numpy() for s in ("open","high","low","close","vol","amount")]).astype(float)
                ok = ((values.min(1) > 0) & np.isfinite(values).all(1) & (minute%5==0)
                      & (values[:,1] >= np.maximum(values[:,0],values[:,3]))
                      & (values[:,2] <= np.minimum(values[:,0],values[:,3])))
                active = ok & (k>=0) & (k<48)
                buf = np.zeros((len(js),48,6))
                buf[ids[active],k[active]] = values[active]
                auction = ok & (minute == 570)
                auction_vol = np.bincount(ids[auction], weights=values[auction,4], minlength=len(js))
                available = buf[:,:,4]>0
                fills = available & ~known
                counts["withSource"] += int(available.any(1).sum())
                counts["alternateRows"] += int(fills.sum())
                counts["withAlternate"] += int(fills.any(1).sum())
                counts["separateOpen"] += int((auction_vol>0).sum())
                if not fills.any():
                    continue
                # Strict replacement screen. Compare the whole backup day to
                # actual daily OHLC and volume, then verify common bars as well.
                i = d+M.offset
                overlap = known & available
                src = session(d)[js]
                agree = (~overlap | (np.abs(buf[:,:,3]-src[:,:,3]/100.)<.0051)).all(1)
                daily = day["vol"][i,js].astype(float)
                volume = buf[:,:,4].sum(1)
                delta = np.minimum(abs(daily-volume),abs(daily-volume-auction_vol))
                quantity = delta <= np.maximum(100.,daily*.0001)
                full = available.all(1)
                prices = ((abs(buf[:,0,0]-day["op"][i,js])<.0051)
                          & (abs(buf[:,-1,3]-day["cl"][i,js])<.0051)
                          & (abs(buf[:,:,1].max(1)-day["hi"][i,js])<.0051)
                          & (abs(buf[:,:,2].min(1)-day["lo"][i,js])<.0051))
                passed = full & prices & quantity & agree
                counts["completeDays"] += int(full.sum())
                counts["consistentDays"] += int(passed.sum())
                counts["consistentRows"] += int(fills[passed].sum())
                counts["consistentExtraRows"] += int(fills[passed][:,BAR[EXTRA]].sum())
                counts["overlapMismatch"] += int((~agree & fills.any(1)).sum())
                for z0 in np.flatnonzero(passed)[:2]:
                    if len(examples) < 10:
                        examples.append([str(DS[d].date()), str(M.codes[js[z0]]), int(fills[z0].sum())])
        sources[str(year)] = dict(available=True, start=files[0][:8], end=files[-1][:8], **counts)
        print("backup", year, counts, flush=True)
    return dict(years=sources, examples=examples,
        origin="dddok/a-share-data-20261214，快照 cb030929d004a22e03b3045c8f2f959f0a143759。仅读本地已有的年度五分钟压缩包，复核库存边界。",
        screen="按代码与收线时点匹配，不把09:30单列记录并入09:35。alternateRows 为缺段中另有正量价的根数。consistentRows 要求备份全天48根均有效、日开高低收及所有重叠根收价在半分钱附近一致、日总量含或不含单列开盘量差不超过百股与万分之一的较大值。",
        warning="通过该筛查仅说明值得逐日复核，未核实供应商拼接、成交口径及原始发布时间。原始快照已含历史补充，双方未必独立。未改动或填补行情，不能用日线或邻近成交价推造缺失五分钟线。")


def main():
    result, gaps, day = replay()
    result["backup"] = alternate(gaps, day)
    result["notes"] = [
        "前缀重建逐根截到信号当时，上一轮的三个时点之外另有九个时点。仅首根至当前根可见。昨收前的21个交易日提供日线历史，量比以此前20个交易日同刻累计成交股数为基准。已补的旧行情一并保留。",
        "复用第七轮独立重算函数，调用第十八轮清洗副本的三个形态定义，按顺序对照候选、位掩码、各形态计数、原始得分、70列特征和市场记录。浮点特征容差为绝对2e−7加相对1e−6。不能证明策略定义本身正确。",
        "当前日仅额外使用当日ST和复权因子，须假定其开盘前可知。参照价由最近历史收盘价与生效因子重建。行业取前日归属，同行计数、涨幅、宽度、强股与封板数剔除本股，市场均值含本股。行业历史更新与状态记录可能滞后。",
        "日覆盖以日线成交量为正的股票日计，分时覆盖以有成交量及收价的根计。两种股票日分母可能不同。有缺段不等于数据丢失，可能无交易或停牌。partialVolumeMatches 为非完整股票日的分时汇总量与日量差不超过百股与万分之一较大值。",
        "partialPrefix 是当根或更早有空缺的候选行数。累计量和部分形态窗口保留了缺段，可能把缺测当作零量。历史窗口全空的交易日也可能压低量比基准。此处只审计记录与时点，未更改筛选、训练或撮合。"]
    (HERE/"release/replaycheck.json").write_text(json.dumps(result, ensure_ascii=False,
        allow_nan=False, separators=(",", ":")), encoding="utf-8")
    print(result["coverage"], result["examples"], result["maxFeatureError"], flush=True)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    with np.errstate(all="ignore"):
        main()
