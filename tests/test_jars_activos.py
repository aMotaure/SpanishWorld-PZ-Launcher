import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from swl import approvals, viewpoint  # noqa: E402


def mod(root: str, mod_id: str) -> None:
    base = os.path.join(root, "mods", mod_id)
    os.makedirs(base)
    Path(base, "mod.info").write_text(f"id={mod_id}\njavaJarFile=x.jar\n")
    Path(base, "x.jar").write_text(root)


class JarActivos(unittest.TestCase):
    def test_solo_los_activos_y_gana_la_copia_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            item = os.path.join(tmp, "steamapps", "workshop", "content", "108600", "123456")
            local = os.path.join(tmp, "zomboid")
            mod(item, "A")
            mod(item, "B")
            mod(local, "A")
            self.assertEqual(approvals.active_jars([tmp], [], [], local), [])
            jars = approvals.active_jars([tmp], ["A"], [], local)
            self.assertEqual([(j.mod_id, j.workshop_id) for j in jars], [("A", "")])
            jars = approvals.active_jars([tmp], ["B"], [], local)
            self.assertEqual([(j.mod_id, j.workshop_id) for j in jars], [("B", "123456")])

    def test_viewpoint_solo_si_lo_tiene_o_lo_pide_el_servidor(self):
        jars = [approvals.JarEntry(m, "1", "h", "p") for m in ("Viewpoint", "ViewpointAdvancedMovement", "ViewDoctor")]
        ids = [j.mod_id for j in viewpoint.only_needed(jars, {"Viewpoint"}, [])]
        self.assertEqual(ids, ["Viewpoint", "ViewDoctor"])
        self.assertEqual(len(viewpoint.only_needed(jars, set(), ["Viewpoint", "ViewpointAdvancedMovement"])), 3)


if __name__ == "__main__":
    unittest.main()
