"""Contract checks for directional ETF turnover. No network or local clock."""
from datetime import datetime, timedelta
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'etf'))
import flows

NOW = datetime(2026, 12, 31, 10, 1, 2, tzinfo=flows.CN)


def snapshot(at, n=64):
    return {str(510300+i): (at, 100, 42, 47, 40000) for i in range(n)}


def quote(code='510300', amount='40000', stamp='20261231100102', market='sh', kind='ETF'):
    row = [''] * 63
    row[2] = code
    row[6:9] = ['100', '42', '47']
    row[30] = stamp
    row[35] = '4/100/' + amount
    row[57] = '4'
    row[61] = kind
    return 'v_' + market + code + '="' + '~'.join(row) + '";'


class DirectionalTest(unittest.TestCase):
    def test_archive_catalog(self):
        directory = Path(__file__).resolve().parents[1] / 'etf'
        current = {f['code'] for f in json.loads((directory/'funds.json').read_bytes())}
        rows = json.loads((directory/'catalog.json').read_bytes())
        self.assertEqual(len(set(r[0] for r in rows)), len(rows))
        self.assertTrue(current <= set(r[0] for r in rows))
        for code, name, venue in rows:
            self.assertEqual(venue, 'SH' if code.startswith('5') else 'SZ')
            self.assertTrue(name)

    def test_cents_preserved_and_inconsistent_volume_rejected(self):
        self.assertEqual(flows.split(100, 42, 47, 40000), [16800, 18800, 4400])
        self.assertEqual(flows.split(100, 0, 0, 40000), [0, 0, 40000])
        self.assertEqual(flows.split(0, 0, 0, 0), [0, 0, 0])
        self.assertAlmostEqual(sum(flows.split(100, 52, 49, 0.25)), 0.25)
        for args in [(100, 52, 50, 2), (100, -1, 20, 3), (0, 0, 0, 1),
                     (100, 0, 0, -1), (100, None, 1, 1)]:
            with self.assertRaises(ValueError):
                flows.split(*args)

    def test_only_verified_quotes(self):
        ok = quote() + quote('159915', market='sz')
        self.assertEqual(set(flows.parse(ok, ['510300', '159915'], NOW)), {'510300', '159915'})
        self.assertEqual(flows.parse(ok, ['510300'], NOW)['510300'], (NOW, 100, 42, 47, 40000))
        for bad in [quote(kind='A'), quote(amount='3'), quote(stamp='20270101100102'),
                    quote(market='sz'), quote(stamp='20261231091800'), 'bad response']:
            self.assertEqual(flows.parse(bad, ['510300'], NOW), {})

    def test_no_invented_minutes_when_quotes_are_apart_or_out_of_order(self):
        original = (NOW, 100, 42, 47, 40000)
        following = (NOW+timedelta(minutes=1), 200, 102, 82, 80000)
        self.assertEqual(flows.minute(original, following), ['1002', 24000, 14000, 2000])
        self.assertIsNone(flows.minute(following, original))
        for offset in [15, 45, 70, 120, 24*3600]:
            self.assertIsNone(flows.minute(original, (NOW+timedelta(seconds=offset), *following[1:])))
        self.assertIsNone(flows.minute(original, (following[0], 101, 51, 50, 40500)))
        self.assertIsNone(flows.minute(None, following))

    def test_same_file_is_monotone_and_missing_funds_do_not_become_zero(self):
        rows = snapshot(NOW)
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            flows.update(rows, {}, directory)
            path = directory / '2026-12-31.json.gz'
            saved = path.read_bytes()
            self.assertEqual(json.loads((directory/'index.json').read_bytes()),
                             {'days':['2026-12-31'], 'latest':'2026-12-31'})
            flows.update(snapshot(NOW-timedelta(minutes=1)), {}, directory)
            self.assertEqual(path.read_bytes(), saved)
            with self.assertRaises(ValueError):
                flows.update(snapshot(NOW, 3), {}, directory)
            self.assertEqual(path.read_bytes(), saved)
            later = {key: (value[0]+timedelta(minutes=1), 200, 102, 82, 80000)
                     for key, value in snapshot(NOW, 60).items()}
            flows.update(later, rows, directory)
            funds = json.loads(gzip.decompress(path.read_bytes()))['funds']
            self.assertEqual(funds['510300']['points'], [['1002', 24000, 14000, 2000]])
            self.assertEqual(funds['510363']['at'], '10:01:02')
            self.assertEqual(funds['510363']['points'], [])

    def test_monitor_stops_at_lunch_or_close_and_skips_non_session_periods(self):
        self.assertEqual(flows.watch_end(NOW).strftime('%H%M'), '1130')
        self.assertEqual(flows.watch_end(NOW.replace(hour=12,minute=47)).strftime('%H%M'), '1500')
        for time in (NOW.replace(hour=12), NOW.replace(hour=16), NOW-timedelta(days=4)):
            self.assertIsNone(flows.watch_end(time))


if __name__ == '__main__':
    unittest.main()
