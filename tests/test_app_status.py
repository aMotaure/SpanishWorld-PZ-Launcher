"""Integracion del estado firmado con el motor del launcher."""

from __future__ import annotations

from tests import _isolation  # noqa: F401

import datetime as dt
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app  # noqa: E402
from swl import accountcheck  # noqa: E402
from swl import serverstatus  # noqa: E402


class Watch:
    _force = False

    def __init__(self) -> None:
        self.state = {}

    def _set(self, **values: object) -> None:
        self.state.update(values)


def setUpModule() -> None:
    # play() no debe tocar la carpeta real del juego durante las pruebas.
    guard = mock.patch.object(app.Api, "_enable_diagnostics")
    guard.start()
    unittest.addModuleCleanup(guard.stop)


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

    @mock.patch.object(app.system_info, "commit_free_gb", return_value=30)
    @mock.patch.object(app.account, "load_settings", return_value={"username": "Motta", "remember": True})
    @mock.patch.object(app.account, "get_pwd_hash", return_value="hash")
    def test_account_check_bloquea_password_y_confirma_no_user(self, _hash, _settings, _free) -> None:
        api = api_with_status(None)
        api._cfg["account_check"] = {"url": "https://auth.example/v1/cuenta"}
        with mock.patch.object(accountcheck, "check", return_value={"result": "bad_password"}):
            self.assertEqual(api.play()["error"], "bad_password")
        with mock.patch.object(accountcheck, "check", return_value={"result": "no_user"}):
            self.assertEqual(api.play()["error"], "no_user")
        with mock.patch.object(accountcheck, "check", return_value={"result": "no_user"}), \
                mock.patch.object(app.steam, "is_game_running", return_value=False), \
                mock.patch.object(app.account, "write_game_account"), \
                mock.patch.object(app.modorder, "ensure_mod", return_value=False), \
                mock.patch.object(app.launch, "disable_focus_pause", return_value=False), \
                mock.patch.object(app.launch, "write_ticket"), \
                mock.patch.object(app.launch, "wipe_ticket_later"):
            self.assertTrue(api.play(confirm_no_user=True)["ok"])

    @mock.patch.object(app.account, "load_settings", return_value={"username": "Motta"})
    @mock.patch.object(app.account, "get_pwd_hash", return_value="hash")
    def test_check_account_falla_abierto(self, _hash, _settings) -> None:
        api = api_with_status(None)
        self.assertIsNone(api.check_account())
        api._cfg["account_check"] = {"url": "https://auth.example/v1/cuenta"}
        with mock.patch.object(accountcheck, "check", return_value={"result": "ok", "hours": 3.0}):
            self.assertEqual(api.check_account(), {"result": "ok", "hours": 3.0})

    @mock.patch.object(app.account, "load_settings", return_value={"username": "Motta"})
    @mock.patch.object(app.account, "get_pwd_hash", return_value="hash")
    def test_check_account_desde_estado_solo_si_sigue_vigente(self, _hash, _settings) -> None:
        data = payload()
        data["account_url"] = "https://abc.trycloudflare.com"
        api = api_with_status(data)
        api._cfg["account_check"] = {"from_status": True}
        with mock.patch.object(accountcheck, "check", return_value={"result": "ok", "hours": 3.0}) as checking:
            self.assertEqual(api.check_account(), {"result": "ok", "hours": 3.0})
        checking.assert_called_once_with("https://abc.trycloudflare.com/v1/cuenta", "Motta", "hash")
        api._status.data["issued_at"] = "2020-01-01T00:00:00Z"
        with mock.patch.object(accountcheck, "check") as checking:
            self.assertIsNone(api.check_account())
            checking.assert_not_called()


class StatusRefreshTest(unittest.TestCase):
    def test_log_is_inside_test_localappdata(self) -> None:
        root = os.environ.get("SWL_TEST_LOCALAPPDATA")
        self.assertTrue(root)
        self.assertEqual(os.path.commonpath([app.log_path(), root]), root)

    def test_refresh_logs_only_when_failure_reason_changes(self) -> None:
        api = api_with_status(None)
        api._lock = mock.MagicMock()
        api._status_failure = None
        with mock.patch.object(serverstatus, "fetch", return_value=(None, "local")), \
                mock.patch.object(serverstatus, "fetch_error", side_effect=["sin red", "sin red", "firma invalida"]), \
                mock.patch.object(app, "write_log") as logging:
            api._refresh_status()
            api._refresh_status()
            api._refresh_status()
        self.assertEqual([call.args[0] for call in logging.call_args_list],
                         ["estado: sin red", "estado: firma invalida"])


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
