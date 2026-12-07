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

    def test_viewpoint_goes_right_after_zombiebuddy(self):
        order = modorder.merged(["ModManager", "ZombieBuddy", "KI5"], ["Otro", "DGVWindows3D", "Viewpoint"])
        self.assertEqual(order[:2], ["ZombieBuddy", "Viewpoint"])
        self.assertEqual(sorted(order), sorted(["ZombieBuddy", "Viewpoint", "ModManager", "KI5", "Otro", "DGVWindows3D"]))
        self.assertEqual(modorder.merged(["ModManager", "ZombieBuddy"], []), ["ModManager", "ZombieBuddy"])

    def test_fix_order_of_existing_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "default.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(modorder.render(["ZombieBuddy", "Otro", "Viewpoint"]))
            backup = BackupSession(os.path.join(tmp, "bk"))
            self.assertTrue(modorder.fix_viewpoint_order(backup, path))
            self.assertEqual(modorder.read_current(path), ["ZombieBuddy", "Viewpoint", "Otro"])
            self.assertFalse(modorder.fix_viewpoint_order(backup, path))

    def test_write_keeps_other_mods(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "default.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(modorder.render(["ZombieBuddy", "ModManager", "vpfix", "Otro"]))
            backup = BackupSession(os.path.join(tmp, "bk"))
            viewpoint.write(viewpoint.resolve(["DGVWindows3D"]), backup, path)
            self.assertEqual(modorder.read_current(path), ["ZombieBuddy", "Viewpoint", "ModManager", "Otro", "DGVWindows3D"])
            viewpoint.write([], backup, path)
            self.assertEqual(modorder.read_current(path), ["ZombieBuddy", "ModManager", "Otro"])

    def test_local_mod_info_counts_as_downloaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = os.path.join(tmp, "Zomboid", "mods", "QolLocal")
            os.makedirs(local)
            with open(os.path.join(local, "mod.info"), "w", encoding="utf-8") as f:
                f.write("name=QOL local\nid=ProjectViewpointQOL\n")
            self.assertNotIn("3811256204", viewpoint.missing([], ["ProjectViewpointQOL"], os.path.join(tmp, "Zomboid", "mods")))
            row = next(m for m in viewpoint.state([], local_root=os.path.join(tmp, "Zomboid", "mods"))
                       if m["id"] == "ProjectViewpointQOL")
            self.assertTrue(row["downloaded"])

    def test_downloaded_mod_folders_are_parsed_by_workshop_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "steamapps", "workshop", "content", "108600", "3811256204", "mods", "QolLocal")
            os.makedirs(folder)
            with open(os.path.join(folder, "mod.info"), "w", encoding="utf-8") as f:
                f.write("id=ProjectViewpointQOL\n")
            found = viewpoint.downloaded_mod_folders(tmp, ["3811256204", "missing"])
            self.assertEqual(found, {"3811256204": [folder]})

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
