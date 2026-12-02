import json
import os
import tempfile
import unittest
from pathlib import Path

from swl import approvals
from swl.backup import BackupSession


class DecisionTest(unittest.TestCase):
    def test_pregunta_solo_los_no_decididos_y_guarda_la_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["LOCALAPPDATA"] = tmp
            jar = Path(tmp) / "x.jar"
            jar.write_bytes(b"abc")
            (Path(tmp) / "mod.info").write_text("id=Mod\nname=Mi Mod\nauthor=Ana\n", encoding="utf-8")
            entry = approvals.JarEntry("Mod", "123", "h" * 64, str(jar))
            path = str(Path(tmp) / "mod_approvals.json")
            plan = approvals.plan([entry], {}, path)
            self.assertEqual(approvals.undecided(plan, path), [entry])
            self.assertEqual(approvals.info(entry)["name"], "Mi Mod")
            approvals.decide(entry, False, BackupSession(), path)
            self.assertEqual(approvals.undecided(approvals.plan([entry], {}, path), path), [])
            self.assertFalse(json.loads(Path(path).read_text(encoding="utf-8"))["mods"][0]["decision"])


if __name__ == "__main__":
    unittest.main()
