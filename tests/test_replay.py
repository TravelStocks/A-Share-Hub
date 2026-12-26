"""Offline regression tests for the prior-cohort minute archive builder."""
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

MONITOR = Path(__file__).resolve().parents[1] / 'monitor'
sys.path.insert(0, str(MONITOR))
import build_effects as effects
spec = importlib.util.spec_from_file_location('build_replay', MONITOR / 'build-replay.py')
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)

DAY, PRIOR = '2026-12-25', '2026-12-24'
ROW = dict(code='000001', name='甲', kind='up', prev=10, price=11, high=12, source='minute')
PRICES = [10] * 240 + [12, 11]


class ReplayTest(unittest.TestCase):
    def test_daily_only_rows_are_retried_and_upgraded_without_changing_endpoints(self):
        daily = {**ROW, 'source': 'daily', 'high': None}
        index = {'m': {DAY: {}, PRIOR: {'up': 1, 'broken': 0}},
                 'r': {DAY: {'prevDay': PRIOR}}}
        def data(kind, day):
            if kind == 'r':
                return {'session': {'prevDay': PRIOR, 'lines': {}}}
            return {'data': {'stocks': [ROW]}} if day == PRIOR else {}
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            path = out / (DAY + '.json')
            replay.write(path, dict(day=DAY, prevDay=PRIOR, stamp='1500', rows=[daily],
                                    counts={'up': 1, 'broken': 0}))
            src = effects.Archives.__new__(effects.Archives)
            src.index, src.read = index, data
            minute = effects.minute_prices(10, PRICES)
            with patch.object(effects, 'Archives', return_value=src):
                for candidate in (None, {**minute, 'price': 13}, {**minute, 'prev': 9}, minute):
                    with patch.object(effects, 'tencent', return_value=candidate) as feed:
                        effects.run(out)
                        feed.assert_called_once_with('000001', PRIOR, DAY, allow_daily=False)
                    row = json.loads(path.read_bytes())['rows'][0]
                    self.assertEqual(row, ROW if candidate == minute else daily)
                with patch.object(effects, 'tencent') as feed:
                    effects.run(out)
                    feed.assert_not_called()
                with patch.object(replay, 'load_prices', return_value={'000001': PRICES}):
                    replay.run(out)
                self.assertEqual(replay.prepare(out, DAY)[3], {'000001': PRICES})

    def test_time_axis_and_prices(self):
        ticks = replay.TICKS
        self.assertEqual(len(ticks), 242)
        self.assertEqual((ticks[0], ticks[120], ticks[121], ticks[-1]),
                         ('0930', '1130', '1300', '1500'))
        points = [(t[:2] + ':' + t[2:], p) for t, p in zip(ticks, PRICES)]
        self.assertEqual(replay.ordered(reversed(points)), PRICES)
        self.assertIsNone(replay.ordered(points + [('09:30', 8)]))
        self.assertIsNone(replay.valid_series(ROW, 10, replay.ordered(points[1:])))
        self.assertIsNone(replay.valid_series(ROW, 10, PRICES[:-1]))
        for field in ('prev', 'price', 'high'):
            self.assertIsNone(replay.valid_series({**ROW, field: 5}, 10, PRICES))
        self.assertEqual(replay.valid_series(ROW, 10, PRICES), PRICES)

    def test_fail_closed_on_wrong_resonance_day(self):
        for key, replacement in [('prevDay', DAY), ('day', PRIOR), ('stamp', '11:30')]:
            session = dict(day=DAY, prevDay=PRIOR, stamp='15:00')
            session[key] = replacement
            with patch.object(replay, 'get', return_value=dict(session=session)):
                with self.assertRaises(ValueError):
                    replay.load_prices(DAY, PRIOR, {'000001': ROW})

    def test_fallback_skips_wrong_day_market_and_tencent_prices(self):
        session = dict(day=DAY, prevDay=PRIOR, stamp='15:00', lines={})
        points = list(zip(replay.TICKS, PRICES))
        m = dict(day=PRIOR, code='000001', prev=10, points=points)
        market = dict(data=dict(day=DAY, stamp='1500'), minutes={'000001': m})
        t = dict(date='20261224', prec=10, data=[f'{a} {b}' for a,b in points])
        tencent = {'data': {'sz000001': {'data': [t]}}}
        for expected in ({}, {'000001': PRICES}):
            with patch.object(replay, 'get', side_effect=[dict(session=session), market, tencent]):
                self.assertEqual(replay.load_prices(DAY, PRIOR, {'000001': ROW}), expected)
            t['date'] = '20261225'
        m['day'] = DAY
        with patch.object(replay, 'get', side_effect=[dict(session=session), market]):
            self.assertEqual(replay.load_prices(DAY, PRIOR, {'000001': ROW}), {'000001': PRICES})

    def test_incremental_preserves_good_series_and_rejects_past_revisions(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = {'000001': PRICES}
            new = {**ROW, 'code': '000002'}
            daily = {**new, 'code': '000003', 'source': 'daily', 'high': None}
            bundle = dict(day=DAY, prevDay=PRIOR, stamp='1500', rows=[ROW, new, daily])
            path = root / ('replay-' + DAY + '.json')
            replay.write(root / 'index.json', [DAY])
            replay.write(root / (DAY + '.json'), bundle)
            replay.write(path, dict(day=DAY, prevDay=PRIOR, ticks=replay.TICKS, prices=previous))
            with patch.object(replay, 'load_prices', return_value={'000002': PRICES}) as fn:
                replay.run(root)
                replay.run(root)
                fn.assert_called_once_with(DAY, PRIOR, {'000002': new})
            self.assertEqual(json.loads(path.read_bytes())['prices'], {**previous, '000002': PRICES})
            self.assertEqual(json.loads((root / 'replay-days.json').read_bytes()), [DAY])
            old_bytes = path.read_bytes()
            bundle['rows'].pop(0)
            replay.write(root / (DAY + '.json'), bundle)
            with self.assertRaises(ValueError):
                replay.run(root)
            self.assertEqual(path.read_bytes(), old_bytes)

    def test_published_session(self):
        _, prior, rows, prices, missing = replay.prepare(MONITOR / 'impact-data', DAY)
        self.assertEqual(prior, PRIOR)
        self.assertEqual([len(rows), len(prices), len(missing)], [85, 85, 0])
        for kind, expected in [('up', -1.4280), ('broken', -3.6169)]:
            returns = [100 * (prices[c][-1] / row['prev'] - 1)
                       for c, row in rows.items() if row['kind'] == kind]
            self.assertAlmostEqual(sum(returns)/len(returns), expected, places=4)


if __name__ == '__main__':
    unittest.main()
