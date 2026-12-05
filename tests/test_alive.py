import os
import subprocess
import sys
import unittest

from swl import gamewatch


@unittest.skipUnless(os.name == "nt", "solo Windows")
class AliveTest(unittest.TestCase):
    def test_proceso_vivo_y_terminado(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.assertTrue(gamewatch._alive(child.pid))
        child.kill()
        child.wait()
        self.assertFalse(gamewatch._alive(child.pid))
