from tests import _isolation  # noqa: F401

import datetime
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import freshness  # noqa: E402


def utc(ts: int) -> datetime.datetime:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).replace(tzinfo=None)


class FreshnessTest(unittest.TestCase):
    def test_page_date_winter(self) -> None:  # PST: UTC-8
        now = datetime.datetime(2026, 12, 1, 12)
        self.assertEqual(utc(freshness.parse_page_date("1 Dec @ 2:40am", now)), datetime.datetime(2026, 12, 1, 10, 40))

    def test_page_date_summer_and_year(self) -> None:  # PDT: UTC-7
        self.assertEqual(utc(freshness.parse_page_date("4 Jul, 2025 @ 1:05pm")), datetime.datetime(2025, 7, 4, 20, 5))

    def test_page_date_new_year(self) -> None:
        now = datetime.datetime(2027, 1, 1, 9)
        self.assertEqual(utc(freshness.parse_page_date("31 Dec @ 11:00pm", now)).year, 2027)

    def test_bad_date(self) -> None:
        self.assertIsNone(freshness.parse_page_date("ayer"))

    def test_outdated(self) -> None:
        with mock.patch.object(freshness, "workshop_updated", return_value={"1": 2000, "2": 1000, "3": 5000}), \
                mock.patch.object(freshness, "installed_times", return_value={"1": 2000, "2": 1100, "3": 1000}):
            self.assertEqual(freshness.outdated(["1", "2", "3", "4"], []), ["3"])


if __name__ == "__main__":
    unittest.main()
