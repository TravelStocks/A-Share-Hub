"""Offline tests of the Top-50 capture, price and disclosure contracts."""
import contextlib
import copy
from datetime import date, timedelta
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dragon'))
import popularity
import prices
import seats
import sync


# The weekly break in this real exchange-week fixture checks trading-day offsets.
def weekdays():
    current = date(2026, 12, 25)
    sessions = []
    while len(sessions) < 80:
        if current.weekday() < 5 and not (date(2026, 10, 1) <= current <= date(2026, 10, 7)):
            sessions.append(current.isoformat())
        current -= timedelta(days=1)
    return sessions[::-1]


DATES = weekdays()
TODAY = DATES[-1]
CODES = [f'{i:06d}' for i in range(1, 51)]


def ranking(day=TODAY, codes=CODES):
    return dict(day=day, at='15:12', source='同花顺 A 股热股榜（近24小时）',
                rows=[dict(code=c, name='样本'+c, rank=i, themes=['测试'])
                      for i, c in enumerate(codes, 1)])


def candles(codes=CODES):
    return {c: {t: dict(o=i+99.5, c=i+100, amount=1_000_000) for i, t in enumerate(DATES)}
            for c in [sync.INDEX, *codes]}


def report():
    return dict(period=1, reason='换手率', close=8, pct=6.31, turnover=12.3,
                seats=[dict(id='123456', name='测试营业部', buy=10000, sell=None,
                            source='buy', external='discard this field')], ret={'1': 100})


def disclosures():
    return {t: {CODES[0]: report(), '300999': report()} for t in DATES}


class SyncContracts(unittest.TestCase):
    def test_check_pool_rejects_wrong_day_source_and_rank_corruption(self):
        raw = ranking()
        raw.pop('day')
        self.assertEqual(sync.check_pool(TODAY, raw), ranking())
        for data in [ranking(DATES[-2]), dict(raw, source='其他热榜'), dict(raw, at='26:00'),
                     ranking(codes=CODES[:-1]), ranking(codes=CODES[:-1] + [CODES[0]]),
                     dict(raw, rows=raw['rows'][::-1])]:
            with self.assertRaises(ValueError):
                sync.check_pool(TODAY, data)

    def test_next_open_close_and_prior_return_use_the_aligned_calendar(self):
        ix = DATES.index('2026-12-18')
        self.assertEqual(DATES[ix+1], '2026-12-21')
        prices_by_day = candles()[CODES[0]]
        prices_by_day[DATES[ix-6]]['c'] = 80
        prices_by_day[DATES[ix-1]]['c'] = 100
        prices_by_day[DATES[ix]].update(c=125, o=110)
        prices_by_day[DATES[ix+1]].update(c=130, o=120)
        prices_by_day[DATES[ix+3]]['c'] = 135
        prices_by_day[DATES[ix+5]]['c'] = 100
        observed = sync.features(prices_by_day, DATES, ix)
        self.assertEqual(observed, dict(today=25, gap=10, prior=25, amount=1_000_000,
                                        open=-4, one=4, three=8, five=-20))
        blinded = sync.features(prices_by_day, DATES[:ix+1], ix)
        self.assertFalse(set(blinded).intersection(sync.SLOTS))
        del prices_by_day[DATES[ix+1]]
        delayed = sync.features(prices_by_day, DATES, ix)
        self.assertNotIn('open', delayed)
        self.assertNotIn('one', delayed)
        self.assertEqual(delayed['three'], 8)

    def test_fixed_uses_fifty_and_sixty_without_future_quotes_or_other_stocks(self):
        pool = ranking(DATES[-3])
        book = disclosures()
        book[DATES[-4]] = {}
        doc = sync.fixed(pool, candles(), book)
        self.assertEqual(doc['latest'], pool['day'])
        self.assertEqual([d['date'] for d in doc['days']], DATES[-62:-2])
        self.assertEqual(doc['days'][-2]['boards'], {})
        last = doc['days'][-1]
        self.assertEqual(list(last['quotes']), CODES)
        self.assertEqual(list(last['boards']), [CODES[0]])
        self.assertFalse(set(last['quotes'][CODES[0]]).intersection(sync.SLOTS))
        self.assertFalse(set(last['market']).intersection(sync.SLOTS))
        board = last['boards'][CODES[0]]
        self.assertNotIn('ret', board)
        self.assertNotIn('external', board['seats'][0])
        self.assertIsNone(board['seats'][0]['sell'])

    def test_missing_disclosure_session_short_calendar_or_inadequate_quotes_rejected(self):
        book = disclosures()
        book.pop(DATES[-3])
        with self.assertRaises(ValueError):
            sync.fixed(ranking(), candles(), book)
        with self.assertRaises(ValueError):
            sync.fixed(ranking(DATES[64]), candles(), disclosures())
        with self.assertRaises(ValueError):
            sync.fixed(ranking(), candles(CODES[:46]), disclosures())
        bars = candles()
        for c in CODES[:8]:
            bars[c].pop(TODAY)
        with self.assertRaises(ValueError):
            sync.fixed(ranking(), bars, disclosures())

    def test_rolling_intersects_the_pool_and_disclosures_of_each_actual_day(self):
        book = disclosures()
        book.pop(DATES[-2])
        pool2 = ranking(TODAY, CODES[1:] + ['300999'])
        pools = {TODAY: pool2, DATES[-3]: ranking(DATES[-3]), DATES[-2]: ranking(DATES[-2]),
                 '2026-12-26': ranking('2026-12-26')}
        daily = sync.rebuild(pools, candles(CODES+['300999']), book)
        self.assertEqual([r['date'] for r in daily], [DATES[-3], TODAY])
        self.assertEqual(list(daily[0]['boards']), [CODES[0]])
        self.assertEqual(list(daily[1]['boards']), ['300999'])
        self.assertNotIn(CODES[0], daily[1]['quotes'])
        self.assertEqual(daily[0]['pool']['rows'][0]['code'], CODES[0])

    def test_transactional_history_extends_matured_returns_without_rewriting_known_values(self):
        bars, book = candles(), disclosures()
        early = DATES[-6]
        first = sync.fixed(ranking(early), bars, book)
        later = sync.fixed(ranking(), bars, book)
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            base = Path(tmp)
            sync.publish(first, bars, base=base)
            index = sync.read(base/'index.json')
            self.assertEqual(index['rolling'], [early])
            before = sync.read(base/(early+'.json'))
            self.assertNotIn('five', before['days'][-1]['quotes'][CODES[0]])
            sync.publish(later, bars, base=base)
            index = sync.read(base/'index.json')
            self.assertEqual(index['rolling'], [early, TODAY])
            self.assertEqual(sync.read(base/(early+'.json')), before)
            old = sync.load_daily(base, index)[0]
            self.assertEqual(old['pool'], first['pool'])
            self.assertIn('five', old['quotes'][CODES[0]])
            self.assertNotIn('five', sync.load_daily(base, index)[-1]['quotes'][CODES[0]])
            old_value = old['quotes'][CODES[0]]['one']
            bars[CODES[0]][DATES[-5]]['c'] *= 4
            sync.publish(later, bars, base=base)
            self.assertEqual(sync.load_daily(base, index)[0]['quotes'][CODES[0]]['one'], old_value)
            replacement = copy.deepcopy(later)
            replacement['pool']['at'] = '15:45'
            with self.assertRaises(ValueError):
                sync.publish(replacement, bars, base=base)
            self.assertEqual(sync.read(base/'index.json'), index)
            self.assertEqual(sync.read(base/(TODAY+'.json')), later)

    def test_non_trading_snapshot_does_not_become_historical_membership(self):
        bars = candles()
        doc = sync.fixed(ranking('2026-12-27'), bars, disclosures())
        self.assertEqual(doc['latest'], TODAY)
        self.assertEqual(sync.rolling(doc, [], bars), [])

    def test_capture_first_observation_frozen_no_weekend_or_intraday_copy(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'BASE', Path(tmp)), \
                patch.object(popularity, 'fetch') as capture, contextlib.redirect_stdout(io.StringIO()):
            day = date.fromisoformat(TODAY)
            sync.online('capture', day+timedelta(days=1))
            capture.assert_not_called()
            path = Path(tmp)/'pools'/(TODAY+'.json')
            capture.return_value = {TODAY: dict(ranking(), at='14:59')}
            with self.assertRaises(ValueError):
                sync.online('capture', day)
            self.assertFalse(path.exists())
            capture.return_value = {TODAY: ranking()}
            sync.online('capture', day)
            capture.reset_mock()
            sync.online('capture', day)
            capture.assert_not_called()
            self.assertEqual(sync.read(path), ranking())

    def test_probe_reads_all_three_sources_and_does_not_write_any_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'BASE', Path(tmp)), \
                patch.object(popularity, 'fetch', return_value={TODAY: ranking()}) as hot, \
                patch.object(prices, 'fetch', return_value=candles()) as quotes, \
                patch.object(seats, 'fetch', return_value={TODAY: {}}) as seats_api, \
                contextlib.redirect_stdout(io.StringIO()):
            index = Path(tmp)/'index.json'
            sync.store(index, dict(snapshots=[dict(day=TODAY,latest=TODAY)]))
            before = index.read_bytes()
            sync.online('probe', date.fromisoformat(TODAY))
            hot.assert_called_once_with(TODAY, TODAY)
            quotes.assert_called_once()
            seats_api.assert_called_once()
            self.assertEqual(set(Path(tmp).iterdir()), {index})
            self.assertEqual(before, index.read_bytes())

    def test_daily_successive_pools_do_not_change_previous_rank_or_add_new_member_retroactively(self):
        start = DATES[-2]
        bars, book = candles(CODES + ['300999']), disclosures()
        first = sync.fixed(ranking(start), bars, book)
        second = sync.fixed(ranking(TODAY, CODES[1:] + ['300999']), bars, book)
        daily = sync.rolling(first, [], bars)
        self.assertNotIn('one', daily[0]['quotes'][CODES[0]])
        daily = sync.rolling(second, daily, bars)
        self.assertEqual(daily[0]['pool'], first['pool'])
        self.assertEqual(daily[1]['pool'], second['pool'])
        self.assertIn('one', daily[0]['quotes'][CODES[0]])
        self.assertNotIn('300999', daily[0]['quotes'])
        self.assertNotIn(CODES[0], daily[1]['quotes'])
        self.assertEqual(set(daily[0]['boards']), {CODES[0]})
        self.assertEqual(set(daily[1]['boards']), {'300999'})

    def test_no_usable_market_session_cannot_publish_a_same_day_ranking(self):
        stale = candles()
        stale[sync.INDEX].pop(TODAY)
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'BASE', Path(tmp)), \
                patch.object(popularity, 'fetch', return_value={TODAY: ranking()}), \
                patch.object(prices, 'fetch', return_value=stale), \
                patch.object(seats, 'fetch') as seat_api, patch.object(sync, 'publish') as persist, \
                contextlib.redirect_stdout(io.StringIO()):
            sync.online('publish', date.fromisoformat(TODAY))
            seat_api.assert_not_called()
            persist.assert_not_called()

    def test_incomplete_second_publication_keeps_all_previously_verified_files(self):
        bars, book = candles(), disclosures()
        original = sync.fixed(ranking(), bars, book)
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            base = Path(tmp)
            sync.publish(original, bars, base=base)
            files = lambda: {p.name:p.read_bytes() for p in base.iterdir()}
            saved = files()
            missing_quotes = sync.fixed(ranking(), candles(CODES[1:]), book)
            fewer_reports = sync.fixed(ranking(), bars, {**book, TODAY:{}})
            missing_seats = copy.deepcopy(original)
            missing_seats['days'][0]['boards'][CODES[0]]['seats'] = []
            missing_side = copy.deepcopy(original)
            missing_side['days'][-1]['boards'][CODES[0]]['seats'][0]['buy'] = None
            for bad in [missing_quotes, fewer_reports, missing_seats, missing_side]:
                with self.assertRaises(ValueError):
                    sync.publish(bad, bars, base=base)
                self.assertEqual(files(), saved)
            improved = copy.deepcopy(original)
            improved['days'][-1]['boards'][CODES[0]]['seats'][0]['sell'] = 500
            sync.publish(improved, bars, base=base)
            current = sync.load_daily(base, sync.read(base/'index.json'))[-1]
            self.assertEqual(current['boards'][CODES[0]]['seats'][0]['sell'], 500)

    def test_recovery_prefers_real_capture_then_only_valid_dated_tables(self):
        begin, end = DATES[0], DATES[-1]
        local_day, remote_day, absent = DATES[-4:-1]
        local = ranking(local_day, CODES[1:] + ['300999'])
        historical = dict(ranking(remote_day), source='同花顺热榜转载', url='https://example.com/day')
        known = [{'date':t} for t in DATES[:-4]]
        calls = []
        def lookup(a, b, *, days):
            calls.append((a, b, days))
            return {remote_day:historical}
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(popularity, 'fetch', side_effect=lookup), \
                patch.object(seats, 'fetch', return_value=disclosures()) as read_book, \
                patch.object(prices, 'fetch', return_value={'300999':candles(['300999'])['300999']}) as extra, \
                contextlib.redirect_stdout(io.StringIO()):
            base = Path(tmp)
            sync.store(base/'pools'/(local_day+'.json'), local)
            got = sync.recover(DATES, known, candles(), begin, end, base)
            saved = {r['date']:r for r in got}
            self.assertEqual(set(saved), {local_day, remote_day})
            self.assertEqual(saved[local_day]['pool'], local)
            self.assertEqual(saved[remote_day]['pool'], historical)
            self.assertEqual(set(saved[local_day]['boards']), {'300999'})
            self.assertEqual(set(saved[remote_day]['boards']), {CODES[0]})
            self.assertCountEqual(calls, [(d, d, [d]) for d in [remote_day, absent]])
            extra.assert_called_once_with(['300999'], begin, end)
            self.assertEqual(read_book.call_count, 2)

    def test_recovery_skips_foreign_day_preclose_unverified_or_incomplete_sample(self):
        old = DATES[-2]
        known = [{'date':t} for t in DATES[:-2]]
        archive = dict(ranking(old), url='https://example.com/day')
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(popularity, 'fetch') as ranks, \
                patch.object(seats, 'fetch', return_value={}) as lookup, \
                patch.object(prices, 'fetch', return_value={}), contextlib.redirect_stdout(io.StringIO()):
            base = Path(tmp)
            for bad in [ranking(old), dict(archive, day=TODAY), dict(archive, at='14:59')]:
                ranks.return_value = {old:bad}
                self.assertEqual(sync.recover(DATES, known, candles(), DATES[0], TODAY, base), [])
            lookup.assert_not_called()
            ranks.return_value = {old:archive}
            self.assertEqual(sync.recover(DATES, known, candles(), DATES[0], TODAY, base), [])
            lookup.return_value = disclosures()
            self.assertEqual(sync.recover(DATES, known, candles(CODES[:46]), DATES[0], TODAY, base), [])
            ranks.side_effect = OSError('Network unavailable')
            self.assertEqual(sync.recover(DATES, known, candles(), DATES[0], TODAY, base), [])


class ScheduleTests(unittest.TestCase):
    def test_beijing_warmup_and_daily_run(self):
        for hour in (15,16,17,22):
            now=sync.datetime.fromisoformat(TODAY+'T%02d:00:00+08:00'%hour)
            with patch.object(prices,'fetch',return_value=candles()), patch.object(sync,'online') as run:
                sync.scheduled(now.astimezone(sync.timezone.utc))
                run.assert_called_once_with('publish',now.date(),release=now.replace(hour=17))

    def test_after_midnight_and_weekend_do_not_fetch_a_new_morning_pool(self):
        for instant in ('2026-12-26T01:30','2026-12-27T17:00','2026-12-28T07:21'):
            now=sync.datetime.fromisoformat(instant+'+08:00')
            with patch.object(prices,'fetch',return_value=candles()), patch.object(sync,'online') as run, \
                    patch.object(sync,'read',return_value={'rolling':[DATES[-2]]}) as index:
                sync.scheduled(now)
                run.assert_called_once_with('publish',date.fromisoformat(TODAY),release=None)
                index.return_value['rolling'].append(TODAY)
                sync.scheduled(now)
                self.assertEqual(run.call_count,1)

    def test_no_record_is_retried_but_a_confirmed_empty_intersection_is_valid(self):
        with patch.object(sync.time,'sleep') as wait, patch.object(seats,'fetch') as source:
            source.side_effect=[{}, OSError('late'), {TODAY:{}}]
            self.assertEqual(sync.current_disclosures(TODAY,CODES,3),{TODAY:{}})
            self.assertEqual(wait.call_count,2)
            source.side_effect=[{},{}]
            with self.assertRaises(ValueError):
                sync.current_disclosures(TODAY,CODES,2)

    def test_early_run_prepares_history_then_opens_today_only_at_seventeen(self):
        now=sync.datetime.fromisoformat(TODAY+'T16:45:00+08:00')
        sequence=[]
        def read_book(start,end,scope):
            sequence.append((start,end))
            return {day:disclosures()[day] for day in scope}
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync,'BASE',Path(tmp)), \
                patch.object(popularity,'fetch',return_value={TODAY:ranking()}), \
                patch.object(prices,'fetch',return_value=candles()), \
                patch.object(seats,'fetch',side_effect=read_book), \
                patch.object(sync,'recover',return_value=[]), \
                patch.object(sync,'now_cn',return_value=now), \
                patch.object(sync.time,'sleep',side_effect=sequence.append):
            sync.scheduled(now)
            self.assertEqual(sequence,[(DATES[-60],DATES[-2]),900,(TODAY,TODAY)])
            result=sync.read(Path(tmp)/'index.json')
            self.assertEqual(result['rolling'],[TODAY])
            self.assertIn(TODAY[:7]+'.json.gz',result['versions'])

    def test_cache_keys_change_only_when_archived_data_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            doc=sync.fixed(ranking(),candles(),disclosures())
            sync.publish(doc,candles(),base=base)
            first=sync.read(base/'index.json')
            sync.publish(doc,candles(),base=base)
            self.assertEqual(first,sync.read(base/'index.json'))
            doc['days'][-1]['boards'][CODES[0]]['seats'][0]['sell']=100
            sync.publish(doc,candles(),base=base)
            last=sync.read(base/'index.json')
            for key in (TODAY+'.json',TODAY[:7]+'.json.gz'):
                self.assertNotEqual(first['versions'][key],last['versions'][key])


if __name__ == '__main__':
    unittest.main()
