from tests import _isolation  # noqa: F401

import glob
import os
import re
import tempfile
import unittest

from swl import modorder, viewpoint
from swl.backup import BackupSession

STEAM = r"E:\SteamLibrary\steamapps\workshop\content\108600"


class ViewpointTests(unittest.TestCase):
    def test_dependencies_go_first(self):
        mods = viewpoint.resolve(["ViewpointLineOfSight", "ViewpointFences", "no_existe"])
        self.assertEqual(mods[0], "Viewpoint")
        self.assertLess(mods.index("ViewpointTrueBallistics"), mods.index("ViewpointLineOfSight"))
        self.assertLess(mods.index("PZVoxelStudioViewpoint"), mods.index("ViewpointFences"))
        self.assertNotIn("no_existe", mods)
        self.assertEqual(len(mods), len(set(mods)))

    def test_nothing_needs_the_server_to_define_items(self):
        self.assertNotIn("CamRecorder", [m.mod_id for m in viewpoint.CATALOG])

    def test_write_keeps_other_mods(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "default.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(modorder.render(["ZombieBuddy", "ModManager", "vpfix", "Otro"]))
            backup = BackupSession(os.path.join(tmp, "bk"))
            viewpoint.write(viewpoint.resolve(["DGVWindows3D"]), backup, path)
            self.assertEqual(modorder.read_current(path), ["ZombieBuddy", "ModManager", "Otro", "Viewpoint", "DGVWindows3D"])
            viewpoint.write([], backup, path)
            self.assertEqual(modorder.read_current(path), ["ZombieBuddy", "ModManager", "Otro"])

    @unittest.skipUnless(os.path.isdir(STEAM), "sin mods descargados")
    def test_catalog_matches_downloaded_mods(self):
        for mod in viewpoint.CATALOG:
            infos = glob.glob(os.path.join(STEAM, mod.workshop_id, "mods", "**", "mod.info"), recursive=True)
            if not infos:
                continue
            ids = set()
            for info in infos:
                with open(info, encoding="utf-8", errors="replace") as f:
                    ids.update(re.findall(r"(?m)^id=(.+?)\s*$", f.read()))
            self.assertIn(mod.mod_id, ids, mod.workshop_id)


if __name__ == "__main__":
    unittest.main()
