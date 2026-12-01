from tests import _isolation  # noqa: F401

import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import support  # noqa: E402


def touch(path: str, age_s: float) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("x")
    t = time.time() - age_s
    os.utime(path, (t, t))


class SupportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = mock.patch.dict(os.environ, {"USERPROFILE": self.tmp.name, "HOME": self.tmp.name})
        self.home.start()
        self.z = os.path.join(self.tmp.name, "Zomboid")

    def tearDown(self) -> None:
        self.home.stop()
        self.tmp.cleanup()

    def test_newest_logs_and_only_recent_crash(self) -> None:
        touch(os.path.join(self.z, "console.txt"), 60)
        touch(os.path.join(self.z, "Logs", "2026-12-01_01-53_DebugLog.txt"), 60)
        touch(os.path.join(self.z, "Logs", "logs_old", "2026-11-30_10-00_DebugLog.txt"), 86400)
        touch(os.path.join(self.z, "hs_err_pid1.log"), 86400)
        files = support.candidate_files(None)
        self.assertIn("2026-12-01_01-53_DebugLog.txt", files)
        self.assertNotIn("hs_err_pid1.log", files)
        touch(os.path.join(self.z, "hs_err_pid2.log"), 90)
        self.assertIn("hs_err_pid2.log", support.candidate_files(None))

    def test_package_in_profile_with_dates(self) -> None:
        touch(os.path.join(self.z, "console.txt"), 60)
        folder, copied = support.build_package(None, "informe")
        self.assertTrue(folder.startswith(os.path.join(self.tmp.name, "SpanishWorld Launcher", "Soporte")))
        self.assertIn("console.txt", copied)
        with open(os.path.join(folder, "informe_launcher.txt"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("console.txt: ", text)
        self.assertTrue(text.rstrip().endswith("informe"))
        self.assertTrue(os.path.isfile(folder + ".zip"))


if __name__ == "__main__":
    unittest.main()
