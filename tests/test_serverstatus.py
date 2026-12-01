"""Pruebas del estado publico y del horario del servidor."""

from __future__ import annotations

import datetime as dt
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import serverquery, serverstatus  # noqa: E402


UTC = dt.timezone.utc


class RestartScheduleTest(unittest.TestCase):
    def test_dst_start(self) -> None:
        now = dt.datetime(2026, 3, 29, 0, 30, tzinfo=UTC)
        self.assertEqual(serverstatus.madrid_offset(now), dt.timedelta(hours=1))
        self.assertEqual(serverstatus.next_restart(now, [0, 6, 12, 18]),
                         dt.datetime(2026, 3, 29, 4, 0, tzinfo=UTC))

    def test_dst_end(self) -> None:
        before = dt.datetime(2026, 10, 25, 0, 30, tzinfo=UTC)
        after = dt.datetime(2026, 10, 25, 1, 30, tzinfo=UTC)
        self.assertEqual(serverstatus.madrid_offset(before), dt.timedelta(hours=2))
        self.assertEqual(serverstatus.madrid_offset(after), dt.timedelta(hours=1))
        self.assertEqual(serverstatus.next_restart(before, [0, 6, 12, 18]),
                         dt.datetime(2026, 10, 25, 5, 0, tzinfo=UTC))
        self.assertEqual(serverstatus.next_restart(after, [0, 6, 12, 18]),
                         dt.datetime(2026, 10, 25, 5, 0, tzinfo=UTC))

    def test_new_year_midnight(self) -> None:
        now = dt.datetime(2026, 12, 31, 23, 59, tzinfo=UTC)
        self.assertEqual(serverstatus.next_restart(now, [0, 6, 12, 18]),
                         dt.datetime(2027, 1, 1, 5, 0, tzinfo=UTC))


class RulesPacketTest(unittest.TestCase):
    def test_example_packet(self) -> None:
        pairs = (("version", "42.22"), ("open", "1"), ("mod_count", "313"))
        body = b"".join(k.encode() + b"\0" + v.encode() + b"\0" for k, v in pairs)
        packet = b"\xff\xff\xff\xffE" + struct.pack("<H", len(pairs)) + body
        self.assertEqual(serverquery._parse_rules(packet), dict(pairs))


if __name__ == "__main__":
    unittest.main()
