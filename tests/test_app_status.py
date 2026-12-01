"""Integracion del estado firmado con el motor del launcher."""

from __future__ import annotations

import datetime as dt
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app  # noqa: E402
from swl import serverstatus  # noqa: E402


class Watch:
    _force = False

    def __init__(self) -> None:
        self.state = {}

    def _set(self, **values: object) -> None:
        self.state.update(values)


def api_with_status(data: dict | None) -> app.Api:
    api = app.Api.__new__(app.Api)
    api._cfg = {"server": {"name": "Spanish World", "host": "example", "port": 16261},
                "status": {"max_age_s": 28800, "schedule": {"tz": "Europe/Madrid", "hours": [0, 6, 12, 18]}}}
    api._status = serverstatus.Status(data, dt.datetime.now(dt.timezone.utc)) if data else None
    api._status_source = "api" if data else "local"
    api._start_watch = mock.Mock()
    return api


def payload() -> dict:
    now = dt.datetime.now(dt.timezone.utc)
    stamp = lambda value: value.isoformat().replace("+00:00", "Z")
    return {"schema": 1, "seq": 1, "issued_at": stamp(now),
            "server": {"state": "maintenance", "since": stamp(now - dt.timedelta(hours=2)),
                       "players": 0, "max_players": 64, "game_version": "42.22", "mod_count": 313,
                       "open": True, "last_wipe": None},
            "restart": {"next_at": stamp(now + dt.timedelta(hours=1)), "kind": "scheduled", "reason": None,
                        "schedule": {"tz": "Europe/Madrid", "hours": [0, 6, 12, 18]}},
            "maintenance": {"active": True, "until": None, "message": "Actualizando"},
            "mods": {"checked_at": stamp(now), "loaded_at": stamp(now - dt.timedelta(hours=2)),
                     "pending": [], "items": {"10": [100, 200]}}, "notices": []}


class PlayStatusTest(unittest.TestCase):
    @mock.patch.object(app.system_info, "commit_free_gb", return_value=30)
    @mock.patch.object(app.account, "load_settings", return_value={"username": "Motta", "remember": True})
    @mock.patch.object(app.account, "get_pwd_hash", return_value="hash")
    @mock.patch.object(app.steam, "is_game_running", return_value=False)
    def test_maintenance_blocks_and_ignore_continues(self, _running, _hash, _settings, _free) -> None:
        api = api_with_status(payload())
        self.assertEqual(api.play()["error"], "maintenance")
        with mock.patch.object(app.account, "write_game_account"), \
                mock.patch.object(app.modorder, "ensure_mod", return_value=False), \
                mock.patch.object(app.launch, "disable_focus_pause", return_value=False), \
                mock.patch.object(app.launch, "write_ticket"), \
                mock.patch.object(app.launch, "wipe_ticket_later"):
            self.assertTrue(api.play(ignore_status=True)["ok"])


class FreshnessStatusTest(unittest.TestCase):
    def test_client_ahead_of_loaded_server_is_blocked(self) -> None:
        data = payload()
        data["maintenance"]["active"] = False
        data["mods"]["pending"] = ["10"]
        api = api_with_status(data)
        with mock.patch("swl.freshness.installed_times", return_value={"10": 200}), \
                mock.patch("swl.freshness.workshop_updated") as workshop:
            self.assertEqual(api._wait_fresh(Watch(), ["10"], [], None), "server_updating")
            workshop.assert_not_called()

    def test_loaded_version_is_enough_when_workshop_is_ahead(self) -> None:
        data = payload()
        data["maintenance"]["active"] = False
        data["mods"]["pending"] = ["10"]
        api = api_with_status(data)
        with mock.patch("swl.freshness.installed_times", return_value={"10": 100}), \
                mock.patch("swl.freshness.workshop_updated") as workshop:
            self.assertIsNone(api._wait_fresh(Watch(), ["10"], [], None))
            workshop.assert_not_called()

    def test_without_status_uses_legacy_workshop_check(self) -> None:
        api = api_with_status(None)
        with mock.patch("swl.freshness.workshop_updated", return_value={"10": 100}) as workshop, \
                mock.patch("swl.freshness.installed_times", return_value={"10": 100}):
            self.assertIsNone(api._wait_fresh(Watch(), ["10"], [], None))
            workshop.assert_called_once_with(["10"])


if __name__ == "__main__":
    unittest.main()
