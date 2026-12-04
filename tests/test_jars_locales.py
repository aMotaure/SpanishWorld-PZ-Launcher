import json
import os
import tempfile
import unittest

from swl import approvals
from swl.backup import BackupSession


def _mod(root: str, mod_id: str, data: bytes) -> None:
    base = os.path.join(root, "mods", mod_id, "42")
    os.makedirs(base)
    with open(os.path.join(base, "mod.info"), "w", encoding="utf-8") as f:
        f.write(f"id={mod_id}\njavaJarFile=x.jar\n")
    with open(os.path.join(base, "x.jar"), "wb") as f:
        f.write(data)


class JarsLocales(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.steam = os.path.join(self.tmp, "steam")
        self.zomboid = os.path.join(self.tmp, "Zomboid")
        _mod(self.steam, "A", b"steam-a")
        _mod(self.steam, "B", b"steam-b")
        self.jars = approvals.collect_jars({"111": self.steam}, set())

    def test_la_copia_local_sustituye_a_la_de_steam(self):
        _mod(os.path.join(self.zomboid, "Workshop", "Pack", "Contents"), "A", b"local-a")
        _mod(os.path.join(self.zomboid, "Workshop", "Pack", "Contents"), "Ajeno", b"otro")
        out = {j.mod_id: j for j in approvals.prefer_local(self.jars, self.zomboid)}
        self.assertEqual(sorted(out), ["A", "B"])
        self.assertEqual(out["A"].workshop_id, "")
        self.assertIn("Workshop", out["A"].jar_path)
        self.assertEqual(out["B"].workshop_id, "111")

    def test_sin_copias_locales_no_cambia(self):
        self.assertEqual(approvals.prefer_local(self.jars, self.zomboid), self.jars)

    def test_decision_local_sin_id_de_taller(self):
        _mod(self.zomboid, "A", b"local-a")
        jar = [j for j in approvals.prefer_local(self.jars, self.zomboid) if j.mod_id == "A"][0]
        path = os.path.join(self.tmp, "ap.json")
        approvals.decide(jar, True, BackupSession(os.path.join(self.tmp, "bk")), path)
        with open(path, encoding="utf-8") as f:
            entry = json.load(f)["mods"][0]
        self.assertNotIn("workshop_id", entry)
        self.assertEqual(approvals.info(jar)["url"], "")


if __name__ == "__main__":
    unittest.main()
