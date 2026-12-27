"""Offline regressions using small examples of the published Eastmoney schema."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dragon"))
import seats


DAY = "2026-12-25"
CODE = "600000"


def summary(report=42, reason="日换手率达到20%", buy=800.34, sell=700.17):
    return {"TRADE_DATE": DAY + " 00:00:00", "SECURITY_CODE": CODE,
            "TRADE_ID": report, "EXPLANATION": reason,
            "SECURITY_TYPE_CODE": "058001001", "SECURITY_NAME_ABBR": "示例",
            "BILLBOARD_BUY_AMT": buy, "BILLBOARD_SELL_AMT": sell,
            "CLOSE_PRICE": 5, "CHANGE_RATE": -2, "D1_CLOSE_ADJCHRATE": 3}


def detail(code, buy, sell, title="样本营业部"):
    return {"TRADE_DATE": DAY + " 00:00:00", "TRADE_ID": "42", "SECURITY_CODE": CODE,
            "OPERATEDEPT_CODE": code, "OPERATEDEPT_NAME": title, "BUY": buy, "SELL": sell}


def one_page(*rows):
    return {"count": len(rows), "pages": 1, "data": list(rows)}


class TestSeats(unittest.TestCase):
    def test_distinct_periods_and_duplicate_daily_reasons(self):
        rows = [summary(), summary(43, "日振幅达到15%"),
                summary(41, "连续三个交易日内上涨20%", 10000)]
        selected, period, reason = seats._select(rows, {DAY: {CODE}})[DAY][CODE]
        self.assertEqual((selected["TRADE_ID"], period), (42, 1))
        self.assertEqual(set(reason.split("；")), {"日振幅达到15%", "日换手率达到20%"})
        self.assertEqual(seats._period("连续3个交易日内累计达到30%"), 3)
        self.assertEqual(seats._period("有价格涨跌幅限制的连续10个交易日内累计上涨"), 10)
        self.assertEqual(seats._period("严重异常期间日收盘价格涨幅偏离值累计达到100%"), 0)
        self.assertEqual(seats._period("单只标的证券的当日融资买入数量"), 0)
        self.assertEqual(seats._period(None), 0)

    def test_sh_only_supplied_side_and_both_sides(self):
        buy = [detail("1", 600.12, None), detail("2", 200.22, None)]
        sell = [detail("3", None, 400), detail("1", None, 300.17)]
        result = seats._seat_list(summary(), buy, sell)
        self.assertEqual([(r["buy"], r["sell"], r["source"]) for r in result],
                         [(600.12, 300.17, "both"), (None, 400, "sell"),
                          (200.22, None, "buy")])

    def test_cross_list_entries_count_once_but_repeated_institutions_remain(self):
        a = detail("0", 100.01, 20, "机构专用")
        b = detail("0", 40, 90, "机构专用")
        c = detail("2", 560.32, 570.17)
        rows = seats._seat_list(summary(), [a, a, c], [a, b, c])
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]["buy"], rows[0]["sell"]), (560.32, 570.17))
        self.assertEqual((rows[1]["buy"], rows[1]["sell"]), (240.02, 130))

    def test_partial_and_wrong_date_cannot_become_zero_amounts(self):
        with self.assertRaisesRegex(ValueError, "totals"):
            seats._seat_list(summary(), [detail("1", 800.34, None)], [])
        with self.assertRaisesRegex(ValueError, "identity"):
            seats._seat_list(summary(), [dict(detail("1", 800.34, 700.17),
                                              TRADE_DATE="2026-12-24")], [])

    def test_published_days_outside_scope_and_empty_dates(self):
        other = "2026-12-24"
        new = dict(summary(49), TRADE_DATE=other, SECURITY_CODE="000001")
        excluded = dict(summary(47), SECURITY_TYPE_CODE="060")
        self.assertEqual(seats._select([new, excluded], {DAY: {CODE}}), {})
        with patch.object(seats, "_query", return_value=one_page(new)):
            self.assertEqual(seats.fetch(other, DAY, {other: {CODE}, DAY: {CODE}}),
                             {other: {}})

    def test_query_both_sides_and_associate_by_trade_id(self):
        def query(name, where, page=1):
            if name == seats._SUMMARY:
                return one_page(summary())
            self.assertIn('"42"', where)
            return one_page(detail("123", 800.34, 700.17))
        with patch.object(seats, "_query", side_effect=query):
            item = seats.fetch(DAY, DAY, {DAY: {CODE}})[DAY][CODE]
        self.assertEqual(item["seats"], [{"name": "样本营业部", "id": "123",
                                         "buy": 800.34, "sell": 700.17,
                                         "source": "both"}])
        self.assertEqual(item["ret"]["1"], 3)
        self.assertIsNone(item["ret"]["5"])

    def test_summary_pagination_must_be_consistent(self):
        doc = dict(one_page(summary()), count=2, pages=2)
        with patch.object(seats, "_query", return_value=doc):
            with self.assertRaisesRegex(ValueError, "partial"):
                seats.fetch(DAY, DAY, {})


if __name__ == "__main__":
    unittest.main()
