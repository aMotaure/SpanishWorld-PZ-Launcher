import json
import os
import tempfile
import unittest
from unittest import mock

from swl import diag, support


class Diagnostico(unittest.TestCase):
    def test_parametros_una_sola_vez_y_sin_volcado_con_disco_justo(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "ProjectZomboid64.json"), "w", encoding="utf-8") as f:
                json.dump({"mainClass": "x", "vmArgs": ["-Xms4096m"]}, f)

            def args():
                with open(os.path.join(d, "ProjectZomboid64.json"), encoding="utf-8") as f:
                    return json.load(f)["vmArgs"]

            with mock.patch.object(diag.shutil, "disk_usage", return_value=mock.Mock(free=100 * 1024 ** 3)):
                self.assertTrue(diag.apply(d, mock.Mock()))
                self.assertFalse(diag.apply(d, mock.Mock()))
            self.assertEqual(args(), ["-Xms4096m", diag.GC_ARG, *diag.DUMP_ARGS])
            with mock.patch.object(diag.shutil, "disk_usage", return_value=mock.Mock(free=1024 ** 3)):
                self.assertTrue(diag.apply(d, mock.Mock()))
            self.assertEqual(args(), ["-Xms4096m", diag.GC_ARG])

    def test_soporte_lleva_el_registro_y_no_el_volcado(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("swl_gc.log", "swl_gc.log.0", "swl_heap.hprof"):
                open(os.path.join(d, name), "w").close()
            names = support.candidate_files(d)
            self.assertIn("swl_gc.log", names)
            self.assertIn("swl_gc.log.0", names)
            self.assertNotIn("swl_heap.hprof", names)
