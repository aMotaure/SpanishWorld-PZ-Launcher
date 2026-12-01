"""Pruebas de seguridad: firma, anti-rollback, validacion y DPAPI (no tocan el PC)."""

from __future__ import annotations

from tests import _isolation  # noqa: F401

import base64
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from swl import config, dpapi, trust  # noqa: E402


def _keypair() -> tuple[Ed25519PrivateKey, str]:
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return k, base64.b64encode(pub).decode()


def _sign(k: Ed25519PrivateKey, data: bytes) -> str:
    return base64.b64encode(k.sign(trust.SIGNATURE_DOMAIN + data)).decode()


class SecurityTest(unittest.TestCase):
    def setUp(self) -> None:
        with open(config.bundled_path(), "rb") as f:
            self.bundled_bytes = f.read()
        self.base = json.loads(self.bundled_bytes)

    def test_bundled_signature_is_valid(self) -> None:
        cfg = config.load_bundled()
        self.assertEqual(cfg["collection_id"], self.base["collection_id"])

    def test_tampered_bundled_is_rejected(self) -> None:
        with open(config.bundled_path() + ".sig", encoding="ascii") as f:
            sig = f.read()
        evil = self.bundled_bytes.replace(b"spanishworld.ddns.net", b"evil.example.net")
        self.assertFalse(trust.verify(evil, sig))

    def test_signature_from_other_key_is_rejected(self) -> None:
        k, _pub = _keypair()
        self.assertFalse(trust.verify(self.bundled_bytes, _sign(k, self.bundled_bytes)))

    def test_domain_separation(self) -> None:
        k, pub = _keypair()
        raw = base64.b64encode(k.sign(self.bundled_bytes)).decode()  # firma sin dominio
        with mock.patch.object(trust, "PUBLIC_KEYS", (pub,)):
            self.assertFalse(trust.verify(self.bundled_bytes, raw))
            self.assertTrue(trust.verify(self.bundled_bytes, _sign(k, self.bundled_bytes)))

    def _remote(self, k: Ed25519PrivateKey, cfg: dict) -> dict[str, bytes]:
        data = (json.dumps(cfg) + "\n").encode()
        return {"cfg": data, "sig": _sign(k, data).encode()}

    def _load_with_remote(self, pub: str, k: Ed25519PrivateKey, remote_cfg: dict, last_seen: int) -> tuple[dict, str]:
        r = self._remote(k, remote_cfg)
        bundled = dict(self.base)

        def fake_fetch(url: str) -> bytes:
            return r["sig"] if url.endswith(".sig") else r["cfg"]

        with mock.patch.object(trust, "PUBLIC_KEYS", (pub,)), \
                mock.patch.object(config, "load_bundled", return_value=bundled), \
                mock.patch.object(config, "_fetch", side_effect=fake_fetch):
            return config.load(last_seen=last_seen)

    def test_remote_newer_is_accepted_and_rollback_rejected(self) -> None:
        k, pub = _keypair()
        newer = dict(self.base, sequence=self.base["sequence"] + 5, season="X")
        cfg, origin = self._load_with_remote(pub, k, newer, last_seen=0)
        self.assertEqual((origin, cfg["season"]), ("remota", "X"))
        older = dict(self.base, sequence=self.base["sequence"] + 2, season="VIEJA")
        cfg, origin = self._load_with_remote(pub, k, older, last_seen=self.base["sequence"] + 5)
        self.assertEqual(origin, "incluida")

    def test_remote_with_bad_fields_is_rejected(self) -> None:
        k, pub = _keypair()
        for bad in (dict(self.base, sequence=99, server={"host": "evil host;rm", "port": 16261}),
                    dict(self.base, sequence=99, collection_id="../../x"),
                    dict(self.base, sequence=99, zombiebuddy=dict(self.base["zombiebuddy"], files=["evil.dll"])),
                    dict(self.base, sequence=99, links={"discord": "javascript:alert(1)"})):
            _cfg, origin = self._load_with_remote(pub, k, bad, last_seen=0)
            self.assertEqual(origin, "incluida")

    def test_remote_url_must_be_github_raw(self) -> None:
        with self.assertRaises(config.ConfigError):
            config._fetch("https://evil.example/launcher_config.json")

    def test_optional_status_block_and_steam_id(self) -> None:
        _key, pub = _keypair()
        good = dict(self.base)
        good["server"] = dict(good["server"], steam_id=123456789)
        good["status"] = {"urls": ["https://raw.githubusercontent.com/aMotaure/SpanishWorld-PZ-Status/live/pz-status.json"],
                          "keys": [pub], "max_age_s": 28800,
                          "schedule": {"tz": "Europe/Madrid", "hours": [0, 6, 12, 18]}}
        config.validate(good)
        for status in (
            dict(good["status"], urls=["https://evil.example/status.json"]),
            dict(good["status"], keys=[pub] * 4),
            dict(good["status"], keys=["no-es-base64"]),
            dict(good["status"], max_age_s="28800"),
            dict(good["status"], schedule={"tz": "UTC", "hours": [0]}),
            dict(good["status"], schedule={"tz": "Europe/Madrid", "hours": [24]}),
        ):
            bad = dict(good, status=status)
            with self.assertRaises(config.ConfigError):
                config.validate(bad)

    def test_dpapi_roundtrip_and_tamper(self) -> None:
        tok = dpapi.protect(b"secreto")
        self.assertNotIn("secreto", tok)
        self.assertEqual(dpapi.unprotect(tok), b"secreto")
        raw = bytearray(base64.b64decode(tok))
        raw[-5] ^= 0xFF
        with self.assertRaises(OSError):
            dpapi.unprotect(base64.b64encode(bytes(raw)).decode())


if __name__ == "__main__":
    unittest.main()


class ServerIdentityTest(unittest.TestCase):
    def test_anonymous_ids_are_not_pinned(self) -> None:
        from swl import serverquery
        self.assertFalse(serverquery.persistent_id(90298571265445908))   # anonimo (tipo 4), cambia al reiniciar
        self.assertFalse(serverquery.persistent_id(90298581982116884))
        self.assertTrue(serverquery.persistent_id((1 << 56) | (3 << 52) | 12345))  # persistente (tipo 3)
        self.assertFalse(serverquery.persistent_id(None))
