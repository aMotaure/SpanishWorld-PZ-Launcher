"""Pruebas del estado publico y del horario del servidor."""

from __future__ import annotations

from tests import _isolation  # noqa: F401

import datetime as dt
import base64
import json
import os
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import serverquery, serverstatus  # noqa: E402
from swl import trust  # noqa: E402
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402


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


def status_payload(**changes: object) -> dict:
    payload = {
        "schema": 1,
        "seq": 1764590000,
        "issued_at": "2026-12-01T10:00:00Z",
        "server": {"state": "up", "since": "2026-12-01T06:03:12Z", "players": 12,
                   "max_players": 64, "game_version": "42.22", "mod_count": 313,
                   "open": True, "last_wipe": None},
        "restart": {"next_at": "2026-12-01T11:00:00Z", "kind": "scheduled", "reason": None,
                    "schedule": {"tz": "Europe/Madrid", "hours": [0, 6, 12, 18]}},
        "maintenance": {"active": False, "until": None, "message": None},
        "mods": {"checked_at": "2026-12-01T10:00:00Z", "loaded_at": "2026-12-01T06:03:12Z",
                 "pending": [], "items": {"3834741758": [1764555000, 1764588000]}},
        "notices": [{"id": "n-1", "level": "info", "title": "Aviso", "body": "Todo bien",
                     "until": None, "link": "discord"}],
    }
    payload.update(changes)
    return payload


class SignedStatusTest(unittest.TestCase):
    def setUp(self) -> None:
        self.key = Ed25519PrivateKey.generate()
        pub = self.key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.pub = base64.b64encode(pub).decode()
        self.cfg = {"status": {"urls": [serverstatus.STATUS_URL], "keys": [self.pub], "max_age_s": 28800,
                               "schedule": {"tz": "Europe/Madrid", "hours": [0, 6, 12, 18]}},
                    "links": {"discord": "https://discord.gg/example"}}
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = os.path.join(self.tmp.name, "estado.json")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def envelope(self, payload: dict | None = None, domain: bytes = trust.STATUS_DOMAIN) -> bytes:
        raw = json.dumps(payload or status_payload(), ensure_ascii=False, separators=(",", ":")).encode()
        sig = base64.b64encode(self.key.sign(domain + raw)).decode()
        return json.dumps({"format": "sw-status/1", "key_id": "st1", "payload": raw.decode(), "sig": sig},
                          separators=(",", ":")).encode()

    def test_signature_and_domain(self) -> None:
        raw = json.dumps(status_payload(), separators=(",", ":")).encode()
        sig = base64.b64encode(self.key.sign(trust.STATUS_DOMAIN + raw)).decode()
        self.assertTrue(trust.verify_status(raw, sig, [self.pub]))
        wrong = base64.b64encode(self.key.sign(trust.SIGNATURE_DOMAIN + raw)).decode()
        self.assertFalse(trust.verify_status(raw, wrong, [self.pub]))
        other = Ed25519PrivateKey.generate().public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.assertFalse(trust.verify_status(raw, sig, [base64.b64encode(other).decode()]))

    def test_parse_rejects_bad_signature_size_schema_controls_and_link(self) -> None:
        with self.assertRaises(ValueError):
            serverstatus.parse(self.envelope(domain=trust.SIGNATURE_DOMAIN), self.cfg)
        with self.assertRaises(ValueError):
            serverstatus.parse(b"x" * (serverstatus.MAX_BYTES + 1), self.cfg)
        with self.assertRaises(ValueError):
            serverstatus.parse(self.envelope(status_payload(schema=2)), self.cfg)
        bad = status_payload()
        bad["notices"][0]["title"] = "mal\x01"
        with self.assertRaises(ValueError):
            serverstatus.parse(self.envelope(bad), self.cfg)

    def test_account_url_opcional_estricta_se_ignora_si_es_invalida(self) -> None:
        good = status_payload(account_url="https://abc-123.trycloudflare.com")
        self.assertEqual(serverstatus.parse(self.envelope(good), self.cfg).data["account_url"],
                         "https://abc-123.trycloudflare.com")
        for invalid in ("http://abc.trycloudflare.com", "https://ABC.trycloudflare.com",
                        "https://abc.trycloudflare.com/ruta", "https://abc.example.com"):
            parsed = serverstatus.parse(self.envelope(status_payload(account_url=invalid)), self.cfg)
            self.assertNotIn("account_url", parsed.data)
        bad = status_payload()
        bad["notices"][0]["link"] = "evil"
        with self.assertRaises(ValueError):
            serverstatus.parse(self.envelope(bad), self.cfg)

    def test_fetch_api_cache_and_rollback(self) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = self.envelope()
        with mock.patch.object(serverstatus, "cache_path", return_value=self.cache), \
                mock.patch.object(serverstatus.urllib.request, "urlopen", return_value=response) as opening:
            status, source = serverstatus.fetch(self.cfg)
        self.assertEqual((status.seq, source), (1764590000, "api"))
        self.assertEqual(opening.call_args.kwargs["timeout"], 4)
        older = status_payload(seq=1764589999)
        response.__enter__.return_value.read.return_value = self.envelope(older)
        with mock.patch.object(serverstatus, "cache_path", return_value=self.cache), \
                mock.patch.object(serverstatus.urllib.request, "urlopen", return_value=response):
            cached, source = serverstatus.fetch(self.cfg)
        self.assertEqual((cached.seq, source), (1764590000, "cache"))

    def test_fetch_never_raises(self) -> None:
        with mock.patch.object(serverstatus, "cache_path", return_value=self.cache), \
                mock.patch.object(serverstatus.urllib.request, "urlopen", side_effect=OSError("sin red")):
            self.assertEqual(serverstatus.fetch(self.cfg), (None, "local"))
            self.assertEqual(serverstatus.fetch_error(), "sin red")

    def test_success_clears_fetch_error(self) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = self.envelope()
        with mock.patch.object(serverstatus, "cache_path", return_value=self.cache), \
                mock.patch.object(serverstatus.urllib.request, "urlopen", side_effect=OSError("sin red")):
            serverstatus.fetch(self.cfg)
        with mock.patch.object(serverstatus, "cache_path", return_value=self.cache), \
                mock.patch.object(serverstatus.urllib.request, "urlopen", return_value=response):
            serverstatus.fetch(self.cfg)
        self.assertIsNone(serverstatus.fetch_error())

    def test_precheck(self) -> None:
        now = dt.datetime(2026, 12, 1, 10, 55, tzinfo=UTC)
        status = serverstatus.parse(self.envelope(), self.cfg)
        self.assertEqual(serverstatus.precheck(status, now)["error"], "restart_soon")
        status.data["maintenance"]["active"] = True
        self.assertEqual(serverstatus.precheck(status, now)["error"], "maintenance")
        status.data["maintenance"]["active"] = False
        status.data["restart"]["next_at"] = "2026-12-01T12:00:00Z"
        status.data["mods"]["pending"] = ["3834741758"]
        self.assertIsNone(serverstatus.precheck(status, now))


if __name__ == "__main__":
    unittest.main()
