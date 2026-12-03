import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from swl import suggestions


class ErrorTest(unittest.TestCase):
    def test_un_429_o_un_fallo_se_dicen_en_vez_de_quedarse_cargando(self):
        client = suggestions.Client("https://example.invalid", "Ana", "x")
        error = urllib.error.HTTPError("https://example.invalid", 429, "Too Many Requests", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=error):
            self.assertEqual(client.ranking(), {"error": "rate_limited"})
        with mock.patch("urllib.request.urlopen", side_effect=OSError()):
            self.assertEqual(client.rules(), {"error": "unavailable"})

    def test_sin_servicio_se_ensena_lo_ultimo_visto(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = suggestions.Client("https://example.invalid", "Ana", "x", cache=Path(tmp))
            with mock.patch.object(client, "_post", return_value={"categorias": {"muertes": 1}}):
                client.ranking()
            with mock.patch.object(client, "_post", return_value={"error": "unavailable"}):
                self.assertEqual(client.ranking(), {"categorias": {"muertes": 1}})
                self.assertEqual(client.rules(), {"error": "unavailable"})
            with mock.patch.object(client, "_post", return_value={"result": "bad_password"}):
                self.assertEqual(client.ranking(), {"result": "bad_password"})


if __name__ == "__main__":
    unittest.main()
