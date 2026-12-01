"""Entorno de escritura aislado para las pruebas."""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile


ROOT = tempfile.mkdtemp(prefix="swlauncher-tests-")
os.environ["LOCALAPPDATA"] = ROOT
os.environ["SWL_TEST_LOCALAPPDATA"] = ROOT
atexit.register(shutil.rmtree, ROOT, True)
