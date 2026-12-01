"""Pruebas sobre un arbol falso (no tocan el PC). Ejecutar: python -m unittest discover tests"""

from __future__ import annotations

from tests import _isolation  # noqa: F401

import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import approvals, config, modorder, ram, steam, zombiebuddy  # noqa: E402
from swl.backup import BackupSession  # noqa: E402

GAME_JSON = {
    "mainClass": "zombie/gameStates/MainScreenState",
    "classpath": [".", "projectzomboid.jar"],
    "vmArgs": ["-Djava.awt.headless=true", "-Xms2048m", "-Xmx12288m", "-Dzomboid.steam=1"],
    "windows": {"10.0.17134": {"vmArgs": ["-XX:+UseShenandoahGC"]}},
}
BAT = "@echo off\r\nSET _JAVA_OPTIONS=-Xmx3g\r\njre64\\bin\\java.exe %*\r\n"


def make_jar(path: str, version: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/MANIFEST.MF", f"Manifest-Version: 1.0\nImplementation-Version: {version}\n")


class Tree(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.lib = os.path.join(t, "lib")
        self.game = os.path.join(self.lib, "steamapps", "common", "ProjectZomboid")
        os.makedirs(self.game)
        with open(os.path.join(self.game, "ProjectZomboid64.json"), "w", encoding="utf-8") as f:
            json.dump(GAME_JSON, f)
        with open(os.path.join(self.game, "ProjectZomboid64.bat"), "wb") as f:
            f.write(BAT.encode())
        ws = os.path.join(self.lib, "steamapps", "workshop", "content", "108600")
        zb_libs = os.path.join(ws, "3619862853", "mods", "ZombieBuddy", "libs")
        make_jar(os.path.join(zb_libs, "ZombieBuddy.jar"), "2.3.4")
        with open(os.path.join(zb_libs, "zbNative.dll"), "wb") as f:
            f.write(b"dll")
        mod42 = os.path.join(ws, "111", "mods", "Foo", "42")
        os.makedirs(mod42)
        with open(os.path.join(mod42, "mod.info"), "w") as f:
            f.write("id=Foo\njavaJarFile=media/java/Foo.jar\n")
        make_jar(os.path.join(mod42, "media", "java", "Foo.jar"), "1")
        common = os.path.join(ws, "222", "mods", "Bar", "common")
        os.makedirs(common)
        with open(os.path.join(common, "mod.info"), "w") as f:
            f.write("id=Bar\njavaJarFile=media/java/Bar.jar\n")
        make_jar(os.path.join(ws, "222", "mods", "Bar", "42", "media", "java", "Bar.jar"), "1")
        self.ws = ws
        self.cfg = config.load_bundled()
        self.bk = BackupSession(os.path.join(t, "bk"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def read_json(self) -> dict:
        with open(os.path.join(self.game, "ProjectZomboid64.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_zb_then_ram_idempotent(self) -> None:
        ch = zombiebuddy.install(self.game, [self.lib], self.cfg, self.bk)
        self.assertEqual(len(ch), 4)
        self.assertEqual(zombiebuddy.install(self.game, [self.lib], self.cfg, self.bk), [])
        self.assertTrue(ram.apply(self.game, 4, 8, self.bk))
        self.assertFalse(ram.apply(self.game, 4, 8, self.bk))
        d = self.read_json()
        self.assertEqual(d["vmArgs"], ["-agentlib:zbNative", "-Djava.awt.headless=true", "-Xms4096m",
                                       "-Xmx8192m", "-Dzomboid.steam=1"])
        self.assertEqual(d["windows"], GAME_JSON["windows"])
        st = zombiebuddy.status(self.game, [self.lib], self.cfg)
        self.assertTrue(st.installed)
        self.assertEqual(st.installed_version, "2.3.4")
        with open(os.path.join(self.game, "ProjectZomboid64.bat"), "rb") as f:
            bat = f.read().decode()
        self.assertIn("SET _JAVA_OPTIONS=-agentlib:zbNative -Xmx3g\r\n", bat)
        self.assertEqual(bat.count("zbNative"), 1)
        self.assertTrue(os.listdir(self.bk.dir))

    def test_bat_without_java_options(self) -> None:
        text, changed = zombiebuddy.patch_bat_text("@echo off\njava %*\n", "-agentlib:zbNative")
        self.assertTrue(changed)
        self.assertTrue(text.startswith("SET _JAVA_OPTIONS=-agentlib:zbNative\n"))

    def test_ram_recommend(self) -> None:
        self.assertEqual(ram.recommend(8, self.cfg).xmx_gb, 4)
        self.assertEqual(ram.recommend(12, self.cfg).xmx_gb, 6)
        self.assertTrue(ram.recommend(12, self.cfg).low_ram_warning)
        self.assertEqual(ram.recommend(16, self.cfg).xmx_gb, 8)
        self.assertEqual(ram.recommend(24, self.cfg).xmx_gb, 10)
        self.assertEqual(ram.recommend(32, self.cfg).xmx_gb, 12)
        self.assertEqual(ram.recommend(64, self.cfg).xmx_gb, 12)
        p = ram.recommend(16, self.cfg)
        self.assertIsNotNone(ram.validate(8, 4, p))
        self.assertIsNotNone(ram.validate(4, 11, p))
        self.assertIsNone(ram.validate(4, 10, p))

    def test_approvals(self) -> None:
        dirs = {"111": os.path.join(self.ws, "111"), "222": os.path.join(self.ws, "222"),
                "3619862853": os.path.join(self.ws, "3619862853")}
        jars = approvals.collect_jars(dirs, {"3619862853"})
        self.assertEqual([j.mod_id for j in jars], ["Foo", "Bar"])
        path = os.path.join(self.tmp.name, "zb", "mod_approvals.json")
        allow = {j.mod_id: {"workshop_id": j.workshop_id, "sha256": [j.jar_hash]} for j in jars}
        bad = approvals.plan(jars, {"Foo": allow["Foo"]}, path)
        self.assertEqual([j.mod_id for j in bad.unverified], ["Bar"])
        self.assertEqual([j.mod_id for j in bad.to_add], ["Foo"])
        p = approvals.plan(jars, allow, path)
        self.assertEqual(len(p.to_add), 2)
        self.assertEqual(approvals.apply(p, self.bk, False, path), 2)
        p2 = approvals.plan(jars, allow, path)
        self.assertEqual((len(p2.to_add), p2.already), (0, 2))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["mods"][0]["decision"] = False
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        p3 = approvals.plan(jars, allow, path)
        self.assertEqual(len(p3.denied), 1)
        self.assertEqual(approvals.apply(p3, self.bk, True, path), 1)
        self.assertEqual(approvals.plan(jars, allow, path).already, 2)
        self.assertEqual(data["formatVersion"], 2)
        self.assertIsInstance(data["mods"][0]["workshop_id"], int)

    def test_modorder(self) -> None:
        path = os.path.join(self.tmp.name, "mods", "default.txt")
        mods = ["\\ZombieBuddy", "ModManager", "ModManager", " Foo "]
        self.assertTrue(modorder.write(mods, self.bk, path))
        self.assertFalse(modorder.write(mods, self.bk, path))
        self.assertEqual(modorder.read_current(path), ["ZombieBuddy", "ModManager", "Foo"])
        self.assertTrue(modorder.matches(mods, path))
        with open(path, "w", encoding="utf-8") as f:
            f.write(modorder.render(["MiModCliente", "Foo", "OtroExtra"]))
        self.assertTrue(modorder.write(mods, self.bk, path))
        self.assertEqual(modorder.read_current(path),
                         ["ZombieBuddy", "ModManager", "Foo", "MiModCliente", "OtroExtra"])
        self.assertFalse(modorder.write(mods, self.bk, path))

    def test_workshop_status(self) -> None:
        acf = os.path.join(self.lib, "steamapps", "workshop", "appworkshop_108600.acf")
        with open(acf, "w") as f:
            f.write('"AppWorkshop"\n{\n\t"WorkshopItemsInstalled"\n\t{\n'
                    '\t\t"111"\n\t\t{\n\t\t\t"manifest"\t\t"5"\n\t\t}\n'
                    '\t\t"222"\n\t\t{\n\t\t\t"manifest"\t\t"5"\n\t\t}\n\t}\n'
                    '\t"WorkshopItemDetails"\n\t{\n\t\t"222"\n\t\t{\n\t\t\t"latest_manifest"\t\t"6"\n\t\t}\n\t}\n}\n')
        st = steam.workshop_status([self.lib], ["111", "222", "333"])
        self.assertEqual({k: v.state for k, v in st.items()}, {"111": "ok", "222": "updating", "333": "missing"})


if __name__ == "__main__":
    unittest.main()
