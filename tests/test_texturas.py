import os
import tempfile
import unittest
from unittest import mock

from swl import launch


class Texturas(unittest.TestCase):
    def test_eleccion_en_fichero_y_options(self):
        with tempfile.TemporaryDirectory() as d:
            options = os.path.join(d, "options.ini")
            with open(options, "wb") as f:
                f.write(b"a=1\r\ntextureCompression=true\r\nb=2\r\n")
            with mock.patch.object(launch, "options_path", lambda: options):
                for compress, word, value in ((False, b"sin_compresion", b"false"), (True, b"con_compresion", b"true")):
                    launch.apply_textures(compress, mock.Mock())
                    with open(os.path.join(d, "Lua", "SWLauncher_texturas.txt"), "rb") as f:
                        self.assertEqual(f.read(), word)
                    with open(options, "rb") as f:
                        self.assertEqual(f.read(), b"a=1\r\ntextureCompression=" + value + b"\r\nb=2\r\n")
