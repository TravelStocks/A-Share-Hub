import json
from datetime import datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dragon'))
import popularity as pop


def quote():
    rows = [{"order": i, "name": f"股票{i}", "code": f"{i:06d}", "analyse": "not published",
             "tag": {"concept_tag": ["机器人", "人工智能", "机器人", 0]}} for i in range(1, 101)]
    return {"status_code": 0, "data": {"stock_list": rows}}


def table():
    header = '<title>2026年12月25日（周五）同花顺热股TOP100</title>'
    header += '"datePublished": "2026-12-25 15:15:00" 下表为当日<span>同花顺</span>人气热股榜前 100 名'
    header += '<table><thead>排名股票涨跌幅题材标签人气暗盘资金</thead>'
    data = ''.join(f'<tr><td>{i}</td><td><span>股票{i}</span>（{i:06d}）</td><td>0.00%</td>'
                   '<td>人形<span>机器人</span>、人工智能</td><td>排名数字以外文本</td><td>其他资金数据</td></tr>'
                   for i in range(1, 101))
    return (header + data + '</table>').encode()


class Popularity(unittest.TestCase):
    now = datetime(2026, 12, 27, 14, 33, 8, tzinfo=pop.CN)

    def test_live_rank_and_themes(self):
        data = pop._live(json.dumps(quote()), format_datetime(self.now), self.now)
        self.assertEqual(data['at'], '14:33')
        self.assertEqual(len(data['rows']), 50)
        self.assertEqual(data['rows'][0], dict(name='股票1', rank=1, code='000001',
                                                themes=['机器人', '人工智能']))
        self.assertEqual(data['rows'][-1]['rank'], 50)

    def test_missing_duplicate_or_partial_live_data_is_not_a_pool(self):
        for key, bad in [('code', '000002'), ('order', 2), ('code', '001'), ('order', '1')]:
            payload = quote()
            payload['data']['stock_list'][0][key] = bad
            with self.assertRaises(ValueError):
                pop._live(json.dumps(payload), format_datetime(self.now), self.now)
        with self.assertRaises(ValueError):
            pop._live('{"status_code":1}', format_datetime(self.now), self.now)

    def test_input_time_must_be_recent_and_same_china_date(self):
        for lag in [timedelta(hours=1), timedelta(seconds=-60)]:
            with self.assertRaises(ValueError):
                pop._live(json.dumps(quote()), format_datetime(self.now - lag), self.now)
        now = self.now.replace(hour=0, minute=0)
        with self.assertRaises(ValueError):
            pop._live(json.dumps(quote()), format_datetime(now - timedelta(seconds=20)), now)

    def test_dated_table_publication_and_not_money_order(self):
        item = pop._archived(table(), '2026-12-25')
        self.assertEqual(item['at'], '15:15')
        self.assertIn('20261225-hot', item['url'])
        self.assertEqual(len(item['rows']), 50)
        self.assertEqual(item['rows'][1], dict(code='000002', name='股票2', rank=2,
                                               themes=['人形机器人', '人工智能']))

    def test_invalid_table_declared_missing_day_and_wrong_attribution(self):
        with self.assertRaises(ValueError):
            pop._archived(table(), '2026-12-24')
        for value, replace in [('同花顺', '其他'), ('15:15:00', '14:59:59'), ('100 名', '暂未获取成功'),
                               ('000100', '000001'), ('<td>2</td>', '<td>8</td>')]:
            with self.assertRaises(ValueError):
                pop._archived(table().replace(value.encode(), replace.encode()), '2026-12-25')

    def test_existing_days_and_missing_historical_dates_never_use_live_api(self):
        with patch.object(pop, 'datetime', wraps=datetime) as clock, patch.object(pop, '_read') as read:
            clock.now.return_value = self.now
            read.return_value = table(), ''
            dates = ['2026-12-23', '2026-12-25', '2026-12-26']
            found = pop.fetch('2026-12-23', '2026-12-26', days=dates, known=['2026-12-23'])
            self.assertEqual(list(found), ['2026-12-25'])
            read.assert_called_once_with(pop.ARCHIVE.format('20261225'))


if __name__ == '__main__':
    unittest.main()
