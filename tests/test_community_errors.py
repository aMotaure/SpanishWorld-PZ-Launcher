import unittest
import urllib.error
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


if __name__ == "__main__":
    unittest.main()
