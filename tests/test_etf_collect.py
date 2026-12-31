"""Offline regression checks for the independent 64-fund ETF minute archive."""
import contextlib
import gzip
import importlib.util
import io
import json
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]/'etf'
spec = importlib.util.spec_from_file_location('etf_collect', ROOT/'collect.py')
etf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(etf)
DAY = '2026-12-25'
CODES = ['510300', '159915', '510050']


def raw():
    return [f'{stamp} 2 {i} {200*i}' for i, stamp in enumerate(etf.TIMES, 1)]


def quote(code, day='20261225'):
    return {'code': 0, 'data': {etf.symbol(code): {'data': [
        {'date': day, 'prec': '2', 'data': raw()}]}}}


class ETFMinutes(unittest.TestCase):
    def test_grid_and_per_minute_units(self):
        lines = raw()
        lines.insert(121, '1300 2 121 24200')
        lines.append('1530 2 250 50000')
        ticks = etf.points(lines)
        self.assertEqual(len(ticks), 241)
        self.assertEqual(ticks[0], ['0930', 2, 1, 200])
        self.assertEqual(ticks[120], ['1130', 2, 1, 200])
        self.assertEqual(ticks[121], ['1301', 2, 1, 200])
        self.assertEqual(ticks[-1], ['1500', 2, 1, 200])
        lines[0] = '0930 2 1 199.99'
        self.assertEqual(etf.points(lines)[1][-1], 200.01)

    def test_reject_gaps_and_corrupt_quantities(self):
        lines = raw()
        for bad in [lines[:-1], lines+lines[-1:], lines[1:],
                    lines[:1]+['0931 2 0 0']+lines[2:],
                    lines[:1]+['0931 2 2 9999']+lines[2:]]:
            with self.assertRaises(ValueError):
                etf.points(bad)

    def test_only_small_closing_adjustments_with_unchanged_lots_are_separated(self):
        lines = raw()
        lines[-1] = '1500 2 240 47980.45'
        adjustments = {}
        self.assertEqual(etf.points(lines, adjustments)[-1], ['1500', 2, 0, 0])
        self.assertEqual(adjustments, {'closingCorrection': -19.55})
        for last in ('1500 2 240 47600', '1500 2 241 47980.45'):
            lines[-1] = last
            with self.assertRaises(ValueError):
                etf.points(lines)

    def test_no_duplicate_or_future_session(self):
        doc = quote(CODES[0])
        day = date.fromisoformat(DAY)
        self.assertEqual(etf.unpack(doc, CODES[0], day, {DAY}), ({DAY}, {}))
        self.assertEqual(etf.unpack(doc, CODES[0], date(2026, 12, 24), set()), (set(), {}))
        doc['data'][etf.symbol(CODES[0])]['data'] *= 2
        with self.assertRaises(ValueError):
            etf.unpack(doc, CODES[0], day, set())

    def test_no_partial_publication_or_historical_replacement(self):
        now = datetime(2026, 12, 25, 15, 6, tzinfo=etf.CN)

        def valid(code, cutoff, existing):
            return etf.unpack(quote(code), code, cutoff, existing)

        def incomplete(code, cutoff, existing):
            if code == CODES[0]:
                raise OSError('offline')
            return valid(code, cutoff, existing)

        with TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            dst = Path(folder)
            with self.assertRaises(RuntimeError):
                etf.collect(CODES, dst, now, incomplete)
            with self.assertRaises(RuntimeError):
                etf.collect(CODES, dst, now.replace(minute=2), valid)
            self.assertEqual(list(dst.iterdir()), [])
            self.assertEqual(etf.collect(CODES, dst, now, valid), [DAY])
            index = json.loads((dst/'index.json').read_text(encoding='utf8'))
            self.assertEqual(index['days'], [DAY])
            archive = json.loads(gzip.decompress((dst/(DAY+'.json.gz')).read_bytes()))
            self.assertEqual(set(archive['funds']), set(CODES))
            saved = {p: p.read_bytes() for p in dst.iterdir()}
            self.assertEqual(etf.collect(CODES, dst, now, valid), [])
            self.assertEqual({p: p.read_bytes() for p in dst.iterdir()}, saved)

    def test_retained_baseline_and_64_complete_sample(self):
        codes = etf.universe()
        index = json.loads((ROOT/'data/index.json').read_text(encoding='utf8'))
        self.assertEqual(index['days'], sorted(set(index['days']), reverse=True))
        start = index['calendar'].index(DAY)
        days = index['calendar'][start:start+5]
        self.assertEqual(days, [f'2026-12-{d}' for d in range(25, 20, -1)])
        for day in days:
            self.assertIn(day, index['days'])
            data = json.loads(gzip.decompress((ROOT/'data'/(day+'.json.gz')).read_bytes()))
            self.assertEqual(data['date'], day)
            self.assertEqual(set(data['funds']), set(codes))
            for row in data['funds'].values():
                self.assertGreater(row['prev'], 0)
                self.assertEqual([p[0] for p in row['points']], etf.TIMES)
                self.assertTrue(all(len(p)==4 and min(p[1:])>=0 for p in row['points']))
            if day == DAY:
                self.assertEqual(data['funds']['510300']['points'][1], ['0931',4.002,143835,57510892])
                self.assertEqual(data['funds']['510300']['prev'], 4.006)


if __name__ == '__main__':
    unittest.main()
