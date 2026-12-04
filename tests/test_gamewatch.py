from tests import _isolation  # noqa: F401

import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import gamewatch  # noqa: E402


def log(*lines: str) -> io.StringIO:
    return io.StringIO("".join(f"[01-12-26 10:20:15.968] LOG  : General f:0 st:0> {x}.\n" for x in lines))


class WaitModsCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.w = gamewatch.LaunchWatch()

    def test_ready(self) -> None:
        f = log("ConnectToServerState: WorkshopConfirm GetItemState()=Subscribed|Installed ID=1",
                "ConnectToServerState: item state CheckItemState -> Ready ID=1")
        self.assertEqual(self.w._wait_mods_check(f), "ok")

    def test_version_mismatch(self) -> None:
        f = log("ConnectToServerState: item state CheckItemState -> Fail ID=3834741758", "Disconnecting,", "Disconnected,")
        self.assertEqual(self.w._wait_mods_check(f), "version")

    def test_no_cede_la_pantalla_hasta_que_vuelve_a_pintar(self) -> None:
        reload = log("Loading Mods", "Cargando Lua")
        with mock.patch.object(gamewatch, "RELOAD_TIMEOUT_S", 0.7):
            start = gamewatch.time.time()
            self.assertEqual(self.w._wait_paint(reload, None, None), "ok")
            self.assertGreaterEqual(gamewatch.time.time() - start, 0.6)
        painted = log("[SWScreen] diag img=media/ui/SWScreen/carga/carga_01.png tex=ok ready=true")
        start = gamewatch.time.time()
        self.assertEqual(self.w._wait_paint(painted, None, None), "ok")
        self.assertLess(gamewatch.time.time() - start, 0.5)

    def test_la_barra_avanza_durante_la_recarga(self) -> None:
        seen = []
        real = self.w._set
        self.w._set = lambda **kw: (seen.append(kw.get("percent")), real(**kw))
        steps = log("loading ZombieBuddy", "AnimSets: recorrer carpetas", "AnimSets: checksum en 1 ms")
        with mock.patch.object(gamewatch, "RELOAD_TIMEOUT_S", 0.7):
            self.w._wait_paint(steps, None, None)
        got = [p for p in seen if p is not None]
        self.assertEqual(got, sorted(got))
        self.assertGreaterEqual(got[-1], 88)

    def test_linea_viva_con_lo_que_carga(self) -> None:
        self.assertEqual(gamewatch._item_of("LOG : Mod f:0> loading \damnlib."), {"key": "mod", "name": "damnlib"})
        self.assertEqual(gamewatch._item_of("LOG : General f:0> texturepack: loading Tiles2x.floor."),
                         {"key": "textures", "name": "Tiles2x.floor"})
        self.assertIsNone(gamewatch._item_of("LOG : General f:0> otra cosa."))

    def test_disconnected(self) -> None:
        self.assertEqual(self.w._wait_mods_check(log("LOGGED INTO : 6734 millisecond", "Disconnected,")), "disconnected")

    def test_snapshot_keeps_next_restart(self) -> None:
        self.w._set(next_restart_at="2026-12-01T12:00:00Z")
        self.assertEqual(self.w.snapshot()["next_restart_at"], "2026-12-01T12:00:00Z")

    def test_steam_stuck(self) -> None:
        f = log("ConnectToServerState: WorkshopConfirm GetItemState()=Subscribed|Installed ID=1")
        with mock.patch.object(gamewatch, "STEAM_STUCK_S", 0.5):
            self.assertEqual(self.w._wait_mods_check(f), "steam_stuck")


if __name__ == "__main__":
    unittest.main()
