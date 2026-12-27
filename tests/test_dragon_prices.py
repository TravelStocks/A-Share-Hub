"""Deterministic Tencent payload/return-window checks, no remote calls."""
from datetime import datetime
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dragon import prices


DAY = '2026-12-25'
BEFORE = '2026-12-24'
START = '2026-12-23'
AFTER = '2026-12-28'
SYMBOL = 'sz002104'


def bar(day, opening='13.43', close='13.43', vol='1558926.00', amount='207267.92'):
    return [day, opening, close, '13.43', '12.78', vol, {}, '25.66', amount, '']


def payload(rows, key='qfqday', sym=SYMBOL, stamp='20261225150400'):
    qt = [None] * 31
    qt[2], qt[3], qt[30] = sym[2:], '13.43', stamp
    return {'code': 0, 'data': {sym: {key: rows, 'qt': {sym: qt}}}}


class DailyPriceTest(unittest.TestCase):
    def test_security_exchange_and_independent_index(self):
        for raw, expected in (('002104', SYMBOL), ('300015', 'sz300015'),
                              ('600519', 'sh600519'), ('688825', 'sh688825'),
                              ('920819', 'bj920819'), ('sh000300', 'sh000300'),
                              ('000300', 'sz000300')):
            self.assertEqual(prices._symbol(raw), expected)
        for bad in ('123456', 'sz002104', '1234', None, '002104,day'):
            with self.assertRaises(ValueError):
                prices._symbol(bad)

    def test_quote_window_preserves_calendar_gaps_and_turnover(self):
        stock = payload([bar('2026-12-22'), bar(START), bar(DAY), bar(AFTER)])
        calendar = payload([bar(START), bar(BEFORE), bar(DAY)], 'day', prices.INDEX)
        with patch.object(prices, '_request', side_effect=lambda u: calendar if prices.INDEX in u else stock) as get:
            with patch.object(prices, 'datetime') as now:
                now.now.return_value = datetime(2026, 12, 28, 16, tzinfo=prices.SHANGHAI)
                out = prices.fetch(['002104', '002104', prices.INDEX], START, DAY)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(list(out[prices.INDEX]), [START, BEFORE, DAY])
        self.assertEqual(list(out['002104']), [START, DAY])
        self.assertEqual(out['002104'][DAY], {'o': 13.43, 'c': 13.43, 'amount': 2072679200.0})
        self.assertTrue(all(x.args[0].endswith(',qfq') for x in get.call_args_list))

    def test_adjusted_price_retained_on_ex_dividend_date(self):
        row = bar(DAY)
        row[6] = {'FHcontent': '10派1元'}
        src = payload([row])
        src['data'][SYMBOL]['day'] = [bar(DAY, close='12.90')]
        data = prices._parse(src, SYMBOL, START, DAY, AFTER)
        self.assertEqual(data[DAY]['c'], 13.43)
        with self.assertRaises(KeyError):
            prices._parse(payload([row], 'day'), SYMBOL, START, DAY, AFTER)

    def test_ipo_without_adjustment_requires_identical_action_free_series(self):
        entry = bar(DAY)
        def get(rows, verify):
            with patch.object(prices, '_request', side_effect=[payload(rows, 'day'), payload(verify, 'day')]):
                out = prices._read_adjusted(prices.SOURCES[0], SYMBOL, 'test,qfq')
                return out['data'][SYMBOL].get('qfqday')
        self.assertEqual(get([entry], [entry]), [entry])
        self.assertIsNone(get([entry], [bar(DAY, close='12.90')]))
        entry[6] = {'cqr': DAY}
        self.assertIsNone(get([entry], [entry]))

    def test_primary_outage_uses_backup_without_fabricating_amounts(self):
        with patch.object(prices, '_request', side_effect=[OSError(), payload([bar(DAY)[:6]])]):
            out = prices._pull(SYMBOL, START, DAY, AFTER)
        self.assertIsNone(out[DAY]['amount'])
        self.assertEqual(out[DAY]['o'], 13.43)

    def test_close_gate_ignores_partial_bars_and_conflicts(self):
        for stamp in ['20261225145959', '20261224153000', '']:
            self.assertEqual(prices._parse(payload([bar(DAY)], stamp=stamp), SYMBOL, START, DAY, DAY), {})
        rows = [bar(DAY, vol=0), bar(START, close='15'), bar(BEFORE, opening='NaN')]
        self.assertEqual(prices._parse(payload(rows), SYMBOL, START, DAY, DAY), {})
        conflict = [bar(DAY), bar(DAY, opening='13.35'), bar(DAY)]
        self.assertEqual(prices._parse(payload(conflict), SYMBOL, START, DAY, DAY), {})
        wrong = payload([bar(DAY)])
        wrong['data'][SYMBOL]['qt'][SYMBOL][2] = '600519'
        with self.assertRaises(ValueError):
            prices._parse(wrong, SYMBOL, START, DAY, DAY)

    def test_do_not_request_intraday_or_future_dates(self):
        with patch.object(prices, 'datetime') as now, patch.object(prices, '_request') as get:
            now.now.return_value = datetime(2026, 12, 25, 14, 59, tzinfo=prices.SHANGHAI)
            self.assertEqual(prices.fetch(['002104'], DAY, AFTER), {'002104': {}})
            get.assert_not_called()
        with self.assertRaises(ValueError):
            prices.fetch([], DAY, START)
        with self.assertRaises(ValueError):
            prices.fetch([], '2026-12-32', DAY)


if __name__ == '__main__':
    unittest.main()
