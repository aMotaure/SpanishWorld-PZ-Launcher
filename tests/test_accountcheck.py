from __future__ import annotations

from tests import _isolation  # noqa: F401

import io
import json
import os
import sys
import unittest
from unittest import mock
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import accountcheck, config  # noqa: E402


class Response:
    def __init__(self, value: dict):
        self.data = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit=-1):
        return self.data


class AccountCheckTest(unittest.TestCase):
    def test_solo_https(self) -> None:
        with mock.patch.object(accountcheck.urllib.request, "urlopen") as opening:
            self.assertIsNone(accountcheck.check("http://example.test/v1/cuenta", "Motta", "secreto"))
        opening.assert_not_called()

    def test_envia_json_y_devuelve_respuesta_valida(self) -> None:
        with mock.patch.object(accountcheck.urllib.request, "urlopen",
                               return_value=Response({"result": "ok", "hours": 12.5})) as opening:
            result = accountcheck.check("https://example.test/v1/cuenta", "Motta", "secreto", timeout=3)
        self.assertEqual(result, {"result": "ok", "hours": 12.5})
        request = opening.call_args.args[0]
        self.assertEqual(json.loads(request.data), {"username": "Motta", "hash": "secreto"})
        self.assertEqual(opening.call_args.kwargs["timeout"], 3)

    def test_nunca_lanza_y_no_registra_hash(self) -> None:
        secret = "hash-no-debe-aparecer"
        stream = io.StringIO()
        with mock.patch.object(accountcheck.urllib.request, "urlopen", side_effect=OSError(secret)), \
                mock.patch.object(sys, "stderr", stream):
            self.assertIsNone(accountcheck.check("https://example.test/v1/cuenta", "Motta", secret))
        self.assertNotIn(secret, stream.getvalue())

    def test_config_account_check_es_opcional_y_https(self) -> None:
        base = {"collection_id": "3834764202", "server": {"host": "example.test", "port": 16261},
                "zombiebuddy": {"workshop_ids": [], "files": ["zbNative.dll", "ZombieBuddy.jar"],
                                "launch_arg": "-agentlib:zbNative"}, "sequence": 1, "order_rules": {}}
        config.validate(base)
        config.validate({**base, "account_check": {"url": "https://auth.example.test/v1/cuenta"}})
        config.validate({**base, "account_check": {"from_status": True}})
        with self.assertRaises(config.ConfigError):
            config.validate({**base, "account_check": {"url": "http://auth.example.test/v1/cuenta"}})
        for invalid in ({"from_status": False}, {"from_status": True, "url": "https://auth.example/v1/cuenta"}):
            with self.assertRaises(config.ConfigError):
                config.validate({**base, "account_check": invalid})

    def test_429_es_no_concluyente(self) -> None:
        error = urllib.error.HTTPError("https://example.test/v1/cuenta", 429, "limit", {}, None)
        with mock.patch.object(accountcheck.urllib.request, "urlopen", side_effect=error):
            self.assertIsNone(accountcheck.check("https://example.test/v1/cuenta", "Motta", "secreto"))


if __name__ == "__main__":
    unittest.main()
