import json
import os
import tempfile
import unittest
import zipfile
from unittest import mock

from swl import diag, support


class Diagnostico(unittest.TestCase):
    def test_parametros_una_vez_y_rotacion(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "ProjectZomboid64.json"), "w", encoding="utf-8") as f:
                json.dump({"mainClass": "x", "vmArgs": ["-Xms4096m"], "windows": {
                    "10.0.17134": {"vmArgs": ["-XX:+UseZGC"]}, "6.1": {"vmArgs": ["-XX:+UseG1GC"]}}}, f)
            self.assertTrue(diag.apply(d, mock.Mock()))
            open(os.path.join(d, diag.JFR), "w").close()
            self.assertFalse(diag.apply(d, mock.Mock()))
            with open(os.path.join(d, "ProjectZomboid64.json"), encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data["vmArgs"], ["-Xms4096m", *diag.ARGS])
            self.assertEqual(data["windows"]["10.0.17134"]["vmArgs"], diag.GC)
            self.assertEqual(data["windows"]["6.1"]["vmArgs"], ["-XX:+UseG1GC"])
            self.assertTrue(os.path.isfile(os.path.join(d, "swl_anterior.jfr")))

    def test_el_zip_lleva_todo(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            os.mkdir(os.path.join(d, "swl_jfr"))
            for name in ("swl_gc.log", "swl_gc.log.0", "swl_jfr/a.jfr"):
                open(os.path.join(d, name), "w").close()
            with mock.patch.object(support, "support_root", lambda: out):
                folder, copied = support.build_package(d, "informe")
            with zipfile.ZipFile(folder + ".zip") as z:
                for name in ("swl_gc.log", "swl_gc.log.0", "swl_jfr/a.jfr"):
                    self.assertIn(name, z.namelist())
                    self.assertIn(name, copied)
