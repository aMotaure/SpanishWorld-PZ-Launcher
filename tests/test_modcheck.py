from tests import _isolation  # noqa: F401

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import modcheck  # noqa: E402


def make_mod(root: str, wid: str, mid: str, info: str = "", vdir: str | None = "42", files: dict | None = None) -> None:
    base = os.path.join(root, wid, "mods", mid)
    d = os.path.join(base, vdir) if vdir else base
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "mod.info"), "w", encoding="utf-8") as f:
        f.write(f"name={mid}\nid={mid}\n{info}")
    for rel, text in (files or {}).items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)


class ModCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_version_dir_and_common(self) -> None:
        make_mod(self.root, "1", "A", vdir="42.13")
        make_mod(self.root, "2", "B", vdir="common")
        make_mod(self.root, "3", "C", vdir="43")  # version de otro juego: no vale
        infos = modcheck.scan([self.root])
        self.assertEqual(set(infos), {"A", "B"})
        self.assertEqual(infos["A"].workshop_id, "1")

    def test_require_moves_dependency_first_and_keeps_rest(self) -> None:
        make_mod(self.root, "1", "Panel")
        make_mod(self.root, "2", "Misiones", "require=\\Panel\n")
        make_mod(self.root, "3", "X")
        infos = modcheck.scan([self.root])
        order, cycle = modcheck.sort(["X", "Misiones", "Panel"], infos, modcheck.Rules())
        self.assertEqual(order, ["X", "Panel", "Misiones"])
        self.assertEqual(cycle, [])
        self.assertEqual(len(modcheck.order_problems(["Misiones", "Panel"], infos, modcheck.Rules())), 1)

    def test_load_after_before_and_chain(self) -> None:
        make_mod(self.root, "1", "A", "loadModAfter=B\n")
        make_mod(self.root, "2", "B")
        make_mod(self.root, "3", "C", "loadModBefore=A\n")
        infos = modcheck.scan([self.root])
        order, _ = modcheck.sort(["A", "B", "C", "D", "E"], infos, modcheck.Rules(chains=[["E", "D"]]))
        self.assertLess(order.index("B"), order.index("A"))
        self.assertLess(order.index("C"), order.index("A"))
        self.assertLess(order.index("E"), order.index("D"))

    def test_cycle_reported_not_lost(self) -> None:
        make_mod(self.root, "1", "A", "require=B\n")
        make_mod(self.root, "2", "B", "require=A\n")
        infos = modcheck.scan([self.root])
        order, cycle = modcheck.sort(["A", "B", "C"], infos, modcheck.Rules())
        self.assertEqual(sorted(order), ["A", "B", "C"])
        self.assertEqual(sorted(cycle), ["A", "B"])

    def test_problems(self) -> None:
        make_mod(self.root, "1", "A", "require=Falta\nincompatible=B\n")
        make_mod(self.root, "2", "B")
        make_mod(self.root, "3", "Viejo", "versionMax=42.5\n")
        infos = modcheck.scan([self.root])
        kinds = sorted(i.kind for i in modcheck.problems(["A", "B", "Viejo", "NoBajado"], infos, (42, 13, 0)))
        self.assertEqual(kinds, ["dependencia", "falta", "incompatible", "version"])

    def test_overlaps_ignore_identical_and_translations(self) -> None:
        make_mod(self.root, "1", "A", files={"media/textures/body.png": "a", "media/textures/same.png": "x",
                                             "media/lua/shared/Translate/ES/UI_ES.txt": "1",
                                             "media/lua/client/a.lua": "function Foo()\nend\n"})
        make_mod(self.root, "2", "B", files={"media/textures/body.png": "bb", "media/textures/same.png": "x",
                                             "media/lua/shared/Translate/ES/UI_ES.txt": "2",
                                             "media/lua/client/b.lua": "function Foo()\nend\n"})
        infos = modcheck.scan([self.root])
        files, lua = modcheck.overlaps(["A", "B"], infos)
        self.assertEqual(len(files), 1)
        self.assertIn("gana B", files[0].detail)
        self.assertEqual(len(lua), 1)
        self.assertEqual(modcheck.overlap_summary(files), [(("A", "B"), 1, "B")])

    def test_player_extra_incompatible_is_dropped(self) -> None:
        from swl import modorder

        make_mod(self.root, "1", "NeckBody", "incompatible=\\NeckGoth\n")
        make_mod(self.root, "1", "NeckGoth", "incompatible=\\NeckBody\n")
        make_mod(self.root, "2", "MioPropio")
        make_mod(self.root, "3", "Otro", "incompatible=MioPropio2\n")
        make_mod(self.root, "4", "MioPropio2")
        infos = modcheck.scan([self.root])
        server = ["NeckBody", "Otro"]
        drop = modorder.conflicting_extras(server, ["NeckGoth", "MioPropio", "MioPropio2"], infos)
        self.assertEqual(drop, ["NeckGoth", "MioPropio2"])
        self.assertEqual(modorder.merged(server, ["NeckGoth", "MioPropio"], drop), ["NeckBody", "Otro", "MioPropio"])

    def test_menu_list_keeps_java_chain_extras_and_deps(self) -> None:
        from swl import modorder

        make_mod(self.root, "1", "JavaMod", "require=Lib\n")
        make_mod(self.root, "2", "Lib")
        make_mod(self.root, "3", "Pesado")
        make_mod(self.root, "4", "Cuerpo")
        infos = modcheck.scan([self.root])
        cfg = {"menu_mods": ["Pantalla"], "approved_jars": {"JavaMod": {}}, "order_rules": {"chains": [["Cuerpo"]]}}
        order = ["Lib", "Pesado", "JavaMod", "Pantalla", "Cuerpo"]
        self.assertEqual(modorder.menu_list(order, cfg, infos), ["Lib", "JavaMod", "Pantalla", "Cuerpo"])

    def test_local_dir_wins_over_workshop(self) -> None:
        make_mod(self.root, "1", "A", "require=Viejo\n")
        local = os.path.join(self.root, "local")
        os.makedirs(os.path.join(local, "A", "42"))
        with open(os.path.join(local, "A", "42", "mod.info"), "w", encoding="utf-8") as f:
            f.write("id=A\n")
        infos = modcheck.scan([self.root], [local])
        self.assertEqual(infos["A"].require, [])


if __name__ == "__main__":
    unittest.main()
